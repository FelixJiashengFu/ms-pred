"""Run with python -m unittest discover -s desktop/tests from the repository root."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))
import spectrum_analysis as analysis
from spectrum_analysis import compare_spectra, parse_spectrum


def example(name):
    return (DESKTOP / "examples" / "caffeine" / name).read_text(encoding="utf-8")


class CaffeineRegression(unittest.TestCase):
    def test_bundled_prediction_and_massbank(self):
        prediction = parse_spectrum(example("predicted-spectrum.mgf"))
        table = parse_spectrum(example("predicted-peaks.csv"))
        measured = parse_spectrum(example("massbank-BML00705.txt"))
        self.assertEqual(table["peaks"], prediction["peaks"])
        self.assertEqual(len(prediction["peaks"]), 284)
        self.assertEqual(prediction["precursor"], 195.087652)
        self.assertIn("BML00705", measured["title"])
        self.assertEqual(measured["format"], "MassBank")
        self.assertEqual(measured["precursor"], 195.0877)
        self.assertEqual(measured["window"], [100, 1000])
        self.assertEqual(measured["charge"], 1)
        self.assertEqual(len(measured["peaks"]), 14)
        self.assertAlmostEqual(measured["peaks"][0][1], 100 * 294 / 7595)
        # Values independently calculated by desktop/theory/reproduce_caffeine.py.
        for tolerance, pairs, coverage, cosine in (
            (0.010, 8, 0.962340, 0.937372),
            (0.001, 7, 0.951447, 0.937365),
        ):
            result = compare_spectra(prediction["peaks"], measured["peaks"],
                                     tolerance, window=measured["window"])
            self.assertEqual(result["predicted_count"], 198)
            self.assertEqual(result["observed_count"], 14)
            self.assertEqual(result["matched"], pairs)
            self.assertAlmostEqual(result["coverage"], coverage, places=6)
            self.assertAlmostEqual(result["cosine"], cosine, places=6)
            base = result["rows"][7]
            self.assertEqual(base["predicted_mz"], 138.06619)
            self.assertEqual(base["observed_mz"], 138.0657)
            self.assertAlmostEqual(base["ppm"], 3.55, places=2)
            json.dumps(result, allow_nan=False)


class SpectrumFormats(unittest.TestCase):
    def test_tables_and_optional_headers(self):
        for kind, text in (
            ("CSV", '\ufeff"m/z","Relative intensity (%)"\r\n100,2\r\n120,4'),
            ("CSV", "rank;intensity;mz\n1;4;120\n2;2;100"),
            ("TSV", "质荷比\t强度\n100\t2e0\n120\t4"),
            ("Text", "# measured MS/MS\n100 2\n\n120   4"),
            ("Text", "mz intensity\n100 2\n120 4"),
        ):
            with self.subTest(kind=kind):
                self.assertEqual(parse_spectrum(text), dict(format=kind, title="", precursor=None,
                                                            charge=None, window=None,
                                                            peaks=[[100, 50], [120, 100]]))

    def test_merge_sum_before_scaling_and_drop_zero(self):
        data = parse_spectrum("102 4\n103 0\n101 3\n102.00 2")
        self.assertEqual(data["peaks"], [[101, 50], [102, 100]])

    def test_named_precursor_metadata(self):
        table = parse_spectrum("precursor_mz,precursor_charge,mz,intensity,charge\n"
                               "450,-2,80,5,-1\n450,-2,100,10,-1")
        self.assertEqual(table["precursor"], 450)
        self.assertEqual(table["charge"], -2)
        block = parse_spectrum("BEGIN IONS\nPEPMASS=450 1000 2-\n80 5\n100 10\nEND IONS")
        self.assertEqual(block["charge"], -2)
        self.assertEqual(block["peaks"], table["peaks"])

    def test_msp(self):
        data = parse_spectrum('Name: Example\nPrecursor_m/z: 400.5\nPrecursor_type: [M-2H]2-\n'
                              'Num Peaks: 3\n100 2; 90 1;\n120 4 "annotation"')
        self.assertEqual(data, dict(format="MSP", title="Example", precursor=400.5, charge=-2,
                                    window=None, peaks=[[90, 25], [100, 50], [120, 100]]))

    def test_mgf(self):
        data = parse_spectrum("COM=single scan\nbegin ions\nTITLE=乙醇\nPEPMASS=47.05 12345\n"
                              "CHARGE=-1\nSCAN_RANGE=20-200\nNum peaks=1\n31 512\nend ions")
        self.assertEqual(data, dict(format="MGF", title="乙醇", precursor=47.05, charge=-1,
                                    window=[20, 200], peaks=[[31, 100]]))

    def test_reject_multiple_spectra(self):
        for data in (example("predicted-spectrum.mgf"), example("massbank-BML00705.txt"),
                     "Name: compound\nNum Peaks: 1\n10 1"):
            with self.assertRaisesRegex(ValueError, "one"):
                parse_spectrum(data + "\n" + data)
        with self.assertRaisesRegex(ValueError, "one"):
            parse_spectrum("scan,mz,intensity\n1,10,1\n2,11,2")

    def test_reject_malformed(self):
        for text in (
            "", "# empty", "12 0", "0 10", "12 -0.1", "31 1\nNaN 2", "1 inf", "10 1\n11",
            "1 2\n3 4 5", "m/z,other\n10,20", "mz,intensity\n10,", "12 2\x00",
            "10 1e308\n10 1e308", "10 1\n11 1\nEND IONS", "BEGIN IONS\n10 1",
            "Num Peaks: 2\n12 4", "PK$NUM_PEAK: 2\nPK$PEAK: m/z int.\n10 2\n//",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_spectrum(text)
        for field in ("PEPMASS=nan", "CHARGE=0", "CHARGE=1+ and 2+", "SCAN_RANGE=50-30",
                      "CHARGE=1+\nCHARGE=1+", "MSLEVEL=1", "ADDUCT=[M-H]-\nCHARGE=1+",
                      "PEPMASS=100 10 2+\nCHARGE=1+", "PEPMASS=100\nPRECURSORMZ=105"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                parse_spectrum(f"BEGIN IONS\n{field}\n10 1\nEND IONS")

    def test_size_limits(self):
        with self.assertRaisesRegex(ValueError, "MiB"):
            parse_spectrum("x" * (analysis.MAX_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "peaks"):
            parse_spectrum("10 1\n" * (analysis.MAX_PEAKS + 1))


class Matching(unittest.TestCase):
    def test_inclusive_da_and_ppm_relative_to_observed(self):
        predicted = [(99.999, 10), (200.002, 10), (300.003001, 10)]
        reference = [(100, 1), (200, 1), (300, 1)]
        result = compare_spectra(predicted, reference, 10, "ppm")
        self.assertEqual([row["ppm"] for row in result["rows"]], [-10, 10, None])
        self.assertEqual(result["median_abs_ppm"], 10)
        result = compare_spectra(predicted, reference, 0.001, "Da")
        self.assertEqual([row["da"] for row in result["rows"]], [-0.001, None, None])

    def test_one_to_one_closest_first_including_ties(self):
        result = compare_spectra([(100, 1)], [(99.99, 10), (100.001, 1)])
        self.assertEqual([row["predicted_mz"] for row in result["rows"]], [None, 100])
        self.assertEqual(result["matched"], 1)
        result = compare_spectra([(100, 1)], [(100.01, 1), (99.99, 10)])
        self.assertEqual([row["predicted_mz"] for row in result["rows"]], [100, None])
        result = compare_spectra([(100.01, 10), (99.99, 1)], [(100, 1)])
        self.assertEqual(result["rows"][0]["predicted_mz"], 99.99)

    def test_unmatched_signal_in_both_norms_and_inclusive_window(self):
        result = compare_spectra([(10, 3), (20, 4), (30, 30)],
                                 [(1, 80), (10, 4), (15, 3)], window=[10, 20])
        self.assertEqual((result["predicted_count"], result["observed_count"]), (2, 2))
        self.assertAlmostEqual(result["cosine"], 12 / 25)
        self.assertAlmostEqual(result["coverage"], 4 / 7)
        self.assertEqual(result["rows"][0]["observed_intensity"], 5)
        self.assertEqual(result["rows"][0]["predicted_intensity"], 10)

    def test_no_predictions_in_range(self):
        result = compare_spectra([(10, 1)], [(12, 1)], window=[11, 13])
        self.assertEqual(result["predicted_count"], 0)
        for key in ("cosine", "coverage", "matched"):
            self.assertEqual(result[key], 0)
        self.assertIsNone(result["median_abs_ppm"])
        for key in ("predicted_mz", "predicted_intensity", "da", "ppm"):
            self.assertIsNone(result["rows"][0][key])

    def test_invalid_parameters_and_dense_windows(self):
        peaks = [(12, 1), (13, 2)]
        for params in (dict(tolerance=0), dict(tolerance=float("nan")), dict(tolerance=-1),
                       dict(unit="eV"), dict(window=[9, 8]), dict(window=[0, 1]),
                       dict(window=[1, float("inf")])):
            with self.subTest(params=params), self.assertRaises(ValueError):
                compare_spectra(peaks, peaks, **params)
        with patch.object(analysis, "MAX_CANDIDATES", 3), self.assertRaisesRegex(ValueError, "pairs"):
            compare_spectra(peaks, peaks, 1)


if __name__ == "__main__":
    unittest.main()
