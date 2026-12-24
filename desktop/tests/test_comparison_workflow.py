"""Exercise the offline library workflow without RDKit, PyTorch or a GUI."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))
import compare_spectra as workflow
from workbench_paths import SAMPLE


MEASURED = "BEGIN IONS\nPEPMASS=150\nCHARGE=1+\n100 3\n101 4\nEND IONS\n"


def make_run(path, name, peaks, *, energy=20, precursor=150, adduct="[M+H]+"):
    """Write a tiny deterministic prediction in the on-disk workbench format."""
    path.mkdir(parents=True)
    settings = dict(name=name, smiles="CCO", adduct=adduct, energy=energy, instrument="Orbitrap")
    (path / "run.json").write_text(json.dumps(settings), encoding="utf-8")
    charge = "1+" if adduct.endswith("+") else "1-"
    mgf = (f"BEGIN IONS\nTITLE={name} | ICEBERG 2.0 | {adduct} | {energy} eV\n"
           f"PEPMASS={precursor}\nCHARGE={charge}\n")
    mgf += "".join(f"{mz} {height}\n" for mz, height in peaks) + "END IONS\n"
    (path / "predicted-spectrum.mgf").write_text(mgf, encoding="utf-8")
    with (path / "predicted-peaks.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["mz", "relative_intensity_percent"])
        writer.writerows(peaks)


class ComparisonWorkflow(unittest.TestCase):
    def test_bundled_isomers_same_precursor_different_spectra(self):
        session = workflow.SpectrumWorkspace()
        view = session.load(workflow.load_group(workflow.ISOMERS))
        self.assertEqual({r["precursor"] for r in view["series"]}, {195.087652})
        self.assertEqual([r["name"] for r in view["series"]], ["Caffeine", "Isomer B", "Isomer A"])
        self.assertEqual([round(r["cosine"], 6) for r in view["series"]], [0.937372, 0.868326, 0.159875])
        self.assertEqual([r["matched"] for r in view["series"]], [8, 8, 8])
        self.assertEqual(session.select(1)["peaks"], workflow.read_result(SAMPLE)["peaks"])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = self.root / "library test"
        # These spectra all have cosine 0.48. The second covers more signal.
        # Create them out of order to check that ties follow run IDs.
        make_run(self.library / "003", "Third", [(100, 100), (120, 75)], energy=30)
        make_run(self.library / "001", "First", [(100, 100), (120, 75)], energy=10)
        make_run(self.library / "002", "第二组", [(101, 75), (120, 100)])
        # Even a perfect fragment match cannot rescue incompatible precursors.
        make_run(self.library / "004", "Negative", [(100, 75), (101, 100)], adduct="[M-H]-")
        make_run(self.library / "005", "Heavy", [(100, 75), (101, 100)], precursor=151)
        self.record = workflow.measurement(MEASURED, "reference.mgf")
        self.session = workflow.SpectrumWorkspace()

    def test_load_single_batch_and_invalid_locations(self):
        single = workflow.load_group(self.library / "002")
        self.assertEqual(len(single), 1)
        self.assertEqual(single[0]["name"], "第二组")
        loaded = workflow.load_group(self.library)
        self.assertEqual([r["path"].name for r in loaded], ["001", "002", "003", "004", "005"])
        with self.assertRaises(ValueError):
            workflow.load_group(self.root)
        large = self.root / "oversized"
        for i in range(1, 102):
            (large / f"{i:03}").mkdir(parents=True)
        with self.assertRaises(ValueError):
            workflow.load_group(large)

    def test_rank_is_separate_from_selection_and_excludes_mismatches(self):
        view = self.session.load(workflow.load_group(self.library))
        self.assertIsNone(view["comparison"])
        self.assertTrue(all("rank" not in row for row in view["series"]))
        view = self.session.configure(self.record, 10, "ppm")
        self.assertEqual(view["selected"], 0)
        self.assertEqual(view["name"], "First")
        self.assertAlmostEqual(view["comparison"]["coverage"], 3 / 7)
        rows = view["series"]
        self.assertEqual([row["index"] for row in rows], [1, 0, 2, 3, 4])
        self.assertEqual([row.get("rank") for row in rows], [1, 2, 3, None, None])
        self.assertEqual([row["mismatch"] for row in rows], ["", "", "", "charge", "precursor"])
        for row in rows[:3]:
            self.assertAlmostEqual(row["cosine"], 0.48)
            self.assertNotIn("rows", row)
        self.assertNotIn("cosine", rows[3])
        self.assertNotIn("cosine", rows[4])
        best = self.session.select(rows[0]["index"])
        self.assertEqual(best["name"], "第二组")
        self.assertAlmostEqual(best["comparison"]["coverage"], 4 / 7)
        excluded = self.session.select(3)
        self.assertEqual(excluded["mismatch"], "charge")
        self.assertAlmostEqual(excluded["comparison"]["cosine"], 1)
        self.assertEqual(excluded["series"], rows)

    def test_primary_ranking_key_is_cosine(self):
        make_run(self.library / "006", "Closer", [(100, 100)])
        self.session.load(workflow.load_group(self.library))
        rows = self.session.configure(self.record, 0.01, "Da")["series"]
        self.assertEqual(rows[0]["name"], "Closer")
        self.assertGreater(rows[0]["cosine"], rows[1]["cosine"])
        self.assertLess(rows[0]["coverage"], rows[1]["coverage"])

    def test_missing_prediction_cannot_shift_run_numbers(self):
        batch = self.root / "missing"
        make_run(batch / "001", "First", [(100, 100)])
        (batch / "summary.csv").write_text("run\n001\n002\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "summary.csv"):
            workflow.load_group(batch)
        make_run(batch / "003", "Third", [(100, 100)])
        with self.assertRaisesRegex(ValueError, "Incomplete batch"):
            workflow.load_group(batch)

    def test_precursor_screening_is_independent_of_fragment_tolerance(self):
        sample = workflow.load_group(self.library / "001")[0]
        self.assertEqual(workflow.mismatch(sample, {**self.record, "precursor": 150.05}), "")
        self.assertEqual(workflow.mismatch(sample, {**self.record, "precursor": 149.949999}), "precursor")
        self.assertEqual(workflow.mismatch(sample, {**self.record, "charge": 2}), "charge")
        self.assertEqual(workflow.mismatch(sample, workflow.measurement("100 10")), "")

    def test_invalid_updates_do_not_change_active_view(self):
        library = workflow.load_group(self.library)
        self.session.load(library)
        initial = self.session.configure(self.record, 3, "ppm")
        for value, unit in ((-1, "ppm"), ("bad", "Da"), ("nan", "Da"), (1, "mDa"), (0, "Da")):
            with self.subTest(value=value, unit=unit), self.assertRaises(ValueError):
                self.session.configure(None, value, unit)
        with self.assertRaises(ValueError):
            self.session.configure({**self.record, "window": [500, 600]}, 1, "Da")
        for index in (-1, 5, 1.0, "1", True):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.session.select(index)
            with self.subTest(active=index), self.assertRaises(ValueError):
                self.session.load(library, active=index)
        with self.assertRaises(ValueError):
            self.session.load([])
        self.assertEqual(self.session.select(0), initial)

    def test_pinned_import_and_auto_reference_scope(self):
        sample = workflow.load_group(SAMPLE)
        library = workflow.load_group(self.library)
        view = self.session.load(sample)
        self.assertFalse(view["pinned"])
        self.assertEqual(view["measurement"]["source"], "caffeine")
        self.assertEqual(view["comparison"]["matched"], 8)
        mixed = self.session.load(sample + library)
        self.assertIsNone(mixed["measurement"])
        self.session.configure(self.record, 5, "ppm")
        imported = self.session.load(sample)
        self.assertTrue(imported["pinned"])
        self.assertEqual(imported["measurement"]["label"], "reference.mgf")
        self.assertEqual(imported["mismatch"], "precursor")
        self.assertEqual(imported["unit"], "ppm")
        restored = self.session.configure(None, 0.001, "Da")
        self.assertEqual(restored["comparison"]["matched"], 7)
        self.assertFalse(restored["pinned"])

    def test_dense_reference_cannot_hide_new_predictions(self):
        self.session.load(workflow.load_group(self.library / "001"))
        self.session.configure(self.record, 0.01, "Da")
        with patch("spectrum_analysis.MAX_CANDIDATES", 1):
            view = self.session.load(workflow.load_group(self.library / "004"))
        self.assertIn("analysis_error", view)
        self.assertEqual(view["name"], "Negative")
        self.assertIsNone(view["comparison"])
        self.assertFalse(view["pinned"])

    def test_exports_include_metadata_and_unmatched_rows_without_paths(self):
        path = self.root / "matches.csv"
        view = self.session.load(workflow.load_group(self.library))
        with self.assertRaises(ValueError):
            workflow.write_matches(path, view)
        self.assertFalse(path.exists())
        self.session.configure(self.record, 10, "ppm")
        view = self.session.select(1)
        workflow.write_matches(path, view)
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["predicted_mz"], "")
        self.assertEqual(rows[0]["ppm"], "")
        self.assertEqual(float(rows[1]["predicted_mz"]), 101)
        self.assertEqual(float(rows[1]["ppm"]), 0)
        self.assertEqual(rows[1]["unit"], "ppm")
        self.assertEqual(float(rows[1]["tolerance"]), 10)
        output = self.root / "report.json"
        workflow.write_report(output, view)
        report = json.loads(output.read_text(encoding="utf-8"))
        self.assertNotIn("path", report)
        self.assertNotIn("pinned", report)
        self.assertEqual(report["selected"], 1)
        self.assertEqual(report["measurement"]["label"], "reference.mgf")
        self.assertEqual(report["reference"], self.record["peaks"])
        self.assertEqual(report["comparison"], view["comparison"])
        self.assertEqual(report["series"], view["series"])
        self.assertEqual(report["precursor_limit_da"], workflow.PRECURSOR_LIMIT_DA)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(DESKTOP / "compare_spectra.py"),
                               *map(str, args)], cwd=self.root, text=True, capture_output=True,
                              encoding="utf-8", timeout=30)

    def test_cli_default_and_library_best_export(self):
        demo = self.run_cli()
        self.assertEqual(demo.returncode, 0, demo.stderr)
        self.assertIn("0.937372", demo.stdout)
        self.assertIn("8/14", demo.stdout)
        reference = self.root / "测试.mgf"
        reference.write_text(MEASURED, encoding="utf-8-sig")
        output = self.root / "score output"
        args = (self.library, "--measured", reference, "--tolerance", "10", "--unit", "ppm",
                "--output-dir", output)
        completed = self.run_cli(*args)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("#1 第二组", completed.stdout)
        self.assertIn("charge", completed.stdout)
        self.assertIn("precursor", completed.stdout)
        self.assertTrue((output / "matches.csv").is_file())
        report = json.loads((output / "report.json").read_text(encoding="utf-8"))
        with (output / "ranking.csv").open(encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([row["run"] for row in rows], ["2", "1", "3", "4", "5"])
        self.assertEqual(rows[3]["mismatch"], "charge")
        self.assertEqual(rows[4]["rank"], "")
        self.assertEqual(report["name"], "第二组")
        self.assertEqual(report["selected"], 1)
        (output / "report.json").write_text("preserve", encoding="utf-8")
        self.assertNotEqual(self.run_cli(*args).returncode, 0)
        self.assertEqual((output / "report.json").read_text(encoding="utf-8"), "preserve")

    def test_cli_rejects_invalid_data_before_export(self):
        reference = self.root / "multiple.mgf"
        reference.write_text(MEASURED * 2, encoding="utf-8")
        output = self.root / "invalid"
        for args in (("--tolerance", "nan"), ("--measured", reference), (self.library,)):
            failed = self.run_cli(*args, "--output-dir", output)
            self.assertNotEqual(failed.returncode, 0)
            self.assertNotIn("Traceback", failed.stderr)
            self.assertFalse(output.exists())

    def test_reject_nonfinite_prediction_data(self):
        for index, (precursor, intensity) in enumerate(((float("nan"), 100), (150, float("inf")))):
            path = self.root / f"invalid-{index}"
            make_run(path, "Invalid", [(100, intensity)], precursor=precursor)
            with self.assertRaises(ValueError):
                workflow.load_group(path)

    def test_reject_truncated_csv_and_non_object_metadata(self):
        for file, content in (
            ("predicted-peaks.csv", "mz,relative_intensity_percent\n42\n"),
            ("run.json", "[]"),
        ):
            path = self.root / f"bad-{file}"
            make_run(path, "Damaged", [(100, 100)])
            (path / file).write_text(content, encoding="utf-8")
            with self.subTest(file=file), self.assertRaises(ValueError):
                workflow.load_group(path)


if __name__ == "__main__":
    unittest.main()
