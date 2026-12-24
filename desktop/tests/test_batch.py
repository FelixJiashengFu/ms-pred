"""CLI contract tests. Fake the heavy model and plotter, exercise real file I/O."""

import contextlib
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))
import predict_iceberg as cli
from iceberg_panel_engine import read_result


class PeakTests(unittest.TestCase):
    def predict(self, raw):
        model = Mock()
        model.predict_mol.return_value = {"spec": SimpleNamespace(tolist=lambda: raw)}
        job = cli._job("Sample", "CCO", "[M+H]+", "QTOF", 20)
        torch = SimpleNamespace(inference_mode=contextlib.nullcontext)
        with patch.dict(sys.modules, {"torch": torch}):
            return cli._predict(model, job, 47.04914)

    def test_peak_merge_precedes_normalization(self):
        peaks = self.predict([(45, 5), (30.123451, 3), (30.123452, 7), (-2, 42), (32, 0)])
        self.assertEqual(peaks, [(30.12345, 100), (45, 50)])

    def test_reject_invalid_model_output(self):
        for raw in ([], [(0, 5)], [(30, float("nan"))], [(float("inf"), 30)]):
            with self.subTest(raw=raw), self.assertRaises(RuntimeError):
                self.predict(raw)


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.batch = self.directory / "molecules.csv"
        self.output = self.directory / "test output"
        self.log = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.log))
        self.enterContext(contextlib.redirect_stderr(self.log))
        self.precursor = self.enterContext(patch.object(cli, "_precursor", return_value=195.087652))
        self.load = self.enterContext(patch.object(cli, "_load_model"))
        self.predict = self.enterContext(patch.object(cli, "_predict", return_value=[(45, 1.5), (138.06619, 100)]))
        self.plot = self.enterContext(patch.object(cli, "plot_spectrum", side_effect=lambda path, *_: path.touch()))

    def run_cli(self, *args):
        cli.main([*args, "--output-dir", str(self.output)])

    def test_energy_validation(self):
        self.assertEqual(cli.parse_energies("30, 10.5,20"), [30, 10.5, 20])
        for values in ("", "10,", "20,20.0", "nan", "inf", "0,-1", "10,abc",
                       ",".join(str(i + 1) for i in range(cli.MAX_RUNS + 1))):
            with self.subTest(values=values), self.assertRaises(ValueError):
                cli.parse_energies(values)

    def test_file_defaults_and_quotes(self):
        self.batch.write_text('SMILES,Name,Energy\nCCO,"乙醇, e",\nCC,,40\n', encoding="utf-8-sig")
        jobs = cli.read_batch(self.batch, energy=30, adduct="[M-H]-", instrument="Orbitrap")
        self.assertEqual(jobs[0], dict(name="乙醇, e", smiles="CCO", energy=30,
                                       adduct="[M-H]-", instrument="Orbitrap"))
        self.assertEqual(jobs[1]["name"], "Molecule 2")
        self.assertEqual(jobs[1]["energy"], 40)

    def test_invalid_csv(self):
        for content in ("", "smiles\n", "name\nM\n", "smiles,SMILES\nCC,CC\n", "smiles,bad\nCC,x\n",
                        "smiles\nCC,x\n", "smiles,name\nCC\n", "smiles,name\n,M\n",
                        "smiles,adduct\nCC,1+\n", "smiles,instrument\nCC,X\n",
                        "smiles,energy\nCC,nan\n", 'smiles,name\nCC,"a\nb"\n',
                        'smiles,name\nCC,"unfinished', "smiles\n" + "CC\n" * (cli.MAX_RUNS + 1)):
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.batch.write_text(content, encoding="utf-8")
                cli.read_batch(self.batch)

    def test_conflicting_inputs(self):
        for args in (("--energies", "10,20", "--energy", "30"),
                     ("--batch", "x", "--name", "M"),
                     ("--batch", "x", "--smiles", "CC"),
                     ("--batch", "x", "--energies", "10")):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.run_cli(*args)
        self.load.assert_not_called()

    def test_single_compatible_with_original_format(self):
        self.run_cli()
        self.assertEqual({p.name for p in self.output.iterdir()},
                         {"spectrum.png", "predicted-peaks.csv", "predicted-spectrum.mgf", "run.json"})
        result = read_result(self.output)
        self.assertEqual(result["name"], "Caffeine")
        self.assertEqual(result["instrument"], "QTOF")
        self.assertEqual(result["smiles"], cli.CAFFEINE)
        self.assertEqual(result["peaks"], [(45.0, 1.5), (138.06619, 100.0)])
        self.assertEqual(result["precursor"], 195.087652)
        self.assertEqual(len(self.plot.call_args.args[-1][0]), 14)

    def test_sweep_keeps_order_and_reuses_model(self):
        self.run_cli("--energies", "35,20,10")
        self.load.assert_called_once()
        self.assertEqual(self.predict.call_count, 3)
        for call in self.predict.call_args_list:
            self.assertIs(call.args[0], self.load.return_value)
        self.assertEqual([bool(call.args[-1]) for call in self.plot.call_args_list], [False, True, False])
        with (self.output / "summary.csv").open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([row["run"] for row in rows], ["001", "002", "003"])
        self.assertEqual([float(row["energy"]) for row in rows], [35, 20, 10])
        self.assertEqual(rows[0]["base_peak_mz"], "138.06619")
        self.assertEqual(rows[0]["peak_count"], "2")
        self.assertIn("[3/3] Caffeine", self.log.getvalue())
        expected = b"".join((self.output / row["run"] / "predicted-spectrum.mgf").read_bytes() for row in rows)
        self.assertEqual((self.output / "library.mgf").read_bytes(), expected)

    def test_batch_roundtrips_with_desktop(self):
        self.precursor.side_effect = [195.087652, 179.03498]
        self.run_cli("--batch", str(DESKTOP / "examples" / "batch.csv"))
        self.load.assert_called_once()
        self.assertEqual(len(read_result(self.output / "001")["reference"]), 14)
        aspirin = read_result(self.output / "002")
        self.assertEqual(aspirin["name"], "Aspirin")
        self.assertEqual(aspirin["adduct"], "[M-H]-")
        self.assertEqual(aspirin["energy"], 25)
        self.assertEqual(aspirin["instrument"], "QTOF")
        self.assertEqual(aspirin["precursor"], 179.03498)
        self.assertEqual(aspirin["reference"], [])
        self.assertIn("CHARGE=1-", (self.output / "library.mgf").read_text(encoding="utf-8"))

    def test_one_row_batch_keeps_name_and_uses_cli_defaults(self):
        self.batch.write_text("name,smiles\n=1+1,CCO\n", encoding="utf-8")
        self.run_cli("--batch", str(self.batch), "--energy", "14", "--instrument", "Orbitrap")
        metadata = json.loads((self.output / "001" / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["name"], "=1+1")
        self.assertEqual(metadata["energy"], 14)
        self.assertEqual(metadata["instrument"], "Orbitrap")
        self.assertIn("'=1+1", (self.output / "summary.csv").read_text(encoding="utf-8"))

    def test_last_invalid_smiles_stops_before_loading(self):
        self.precursor.side_effect = [195.087652, ValueError("Invalid SMILES")]
        with self.assertRaises(SystemExit):
            self.run_cli("--batch", str(DESKTOP / "examples" / "batch.csv"))
        self.load.assert_not_called()
        self.assertIn("Run 2 (Aspirin)", self.log.getvalue())
        self.assertFalse(self.output.exists())

    def test_failure_does_not_publish_partial_batch(self):
        self.predict.side_effect = [[(123, 100)], RuntimeError("Failed prediction")]
        with self.assertRaisesRegex(RuntimeError, "Failed prediction"):
            self.run_cli("--energies", "20,30")
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_existing_destination_is_untouched(self):
        self.output.mkdir()
        with self.assertRaises(SystemExit):
            self.run_cli("--energies", "10,30")
        self.assertEqual(list(self.output.iterdir()), [])
        self.load.assert_not_called()

    def test_retry_only_for_temporary_windows_write_lock(self):
        source = Mock()
        source.rename.side_effect = [PermissionError(), None]
        with patch.object(cli.os, "name", "nt"), patch.object(cli.time, "sleep") as sleep:
            cli.publish_directory(source, self.output)
        self.assertEqual(source.rename.call_count, 2)
        sleep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
