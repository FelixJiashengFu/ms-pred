"""Exercise the native bridge without creating a window or importing the ML stack."""

import json
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))
from iceberg_panel_engine import CancelledError, PRESETS, run_prediction


class BridgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        bridge_type = runpy.run_path(str(DESKTOP / "iceberg_glass.pyw"))["Bridge"]
        self.enterContext(patch.dict(bridge_type.__init__.__globals__,
                                     DATA=self.folder, RUNS=self.folder / "runs"))
        self.bridge = bridge_type()
        self.addCleanup(self.bridge._shutdown)
        self.bridge._pick_destination = lambda directory, kind: str(self.folder / kind)
        self.initial = self.bridge.bootstrap()["sample"]

    def test_cancelled_and_invalid_job_never_publish(self):
        event = threading.Event()
        event.set()
        with self.assertRaises(CancelledError):
            run_prediction(PRESETS["caffeine"], print, event, output_root=self.folder)
        with self.assertRaises(ValueError):
            run_prediction({"batch": "x" * (2**20 + 1)}, print, threading.Event(), output_root=self.folder)
        self.assertFalse(any(self.folder.iterdir()))

    def test_analysis_does_not_replace_data_on_failed_import(self):
        text = "BEGIN IONS\nTITLE=Measured\nPEPMASS=195.087652\n138.0657 100\nEND IONS"
        good = self.bridge.analyze("import", text, "test.mgf", 10, "ppm")
        self.assertEqual(good["comparison"]["matched"], 1)
        bad = self.bridge.analyze("import", text + "\n" + text, "bad.mgf", 10, "ppm")
        self.assertIn("error", bad)
        self.assertEqual(self.bridge.bootstrap()["sample"], good)
        self.assertEqual(self.bridge.analyze("default", "", "", .01, "Da"), self.initial)

    def test_library_selection_and_export(self):
        self.assertFalse(self.bridge.export_file("library")["ok"])
        view = self.bridge.restore("isomers")
        self.assertTrue(view["grouped"])
        self.assertEqual(view["name"], "Caffeine")
        self.assertIn("error", self.bridge.select_candidate(-1))
        view = self.bridge.select_candidate(2)
        self.assertEqual(view["name"], "Isomer B")
        self.assertEqual(view["series"][1]["rank"], 2)
        for kind in ("matches", "report", "ranking", "library", "csv", "mgf"):
            self.assertTrue(self.bridge.export_file(kind)["ok"])
        report = json.loads((self.folder / "report").read_text(encoding="utf-8"))
        self.assertEqual(report["name"], "Isomer B")
        self.assertEqual((self.folder / "library").read_bytes().count(b"BEGIN IONS"), 3)
        self.assertEqual((self.folder / "mgf").read_bytes().count(b"BEGIN IONS"), 1)
        self.assertEqual(self.bridge.restore("sample"), self.initial)

    def test_incomplete_history_and_unknown_ids(self):
        runs = self.folder / "runs"
        for name in (".staging", "unreadable"):
            folder = runs / name
            folder.mkdir(parents=True)
            content = json.dumps(PRESETS["caffeine"]) if name.startswith(".") else "invalid"
            (folder / "run.json").write_text(content, encoding="utf-8")
        self.assertEqual([item["id"] for item in self.bridge.history()], ["sample"])
        with self.assertRaises(ValueError):
            self.bridge.restore("unknown")
        self.assertEqual(self.bridge.bootstrap()["sample"], self.initial)


if __name__ == "__main__":
    unittest.main()
