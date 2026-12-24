"""ICEBERG desktop window and local bridge for the WebView2 workbench."""

import base64
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading

from iceberg_panel_engine import (
    CancelledError, PRESETS, run_prediction, sample_result,
)
from workbench_paths import DATA, DESKTOP, ISOMERS, RUNS, SAMPLE
from compare_spectra import (SpectrumWorkspace, caffeine_record, load_group, measurement,
                             write_matches, write_ranking, write_report)


EXPORTS = {"png": "spectrum-HD.png", "svg": "spectrum.svg",
           "matches": "matches.csv", "ranking": "ranking.csv", "report": "report.json", "library": "library.mgf",
           "csv": "predicted-peaks.csv", "mgf": "predicted-spectrum.mgf"}
WINDOW_TITLES = {"zh": "ICEBERG 2.0  ·  分子质谱工作台",
                 "en": "ICEBERG 2.0  ·  Molecular MS/MS Workbench"}


def _saved_language():
    try:
        language = (DATA / "language.txt").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return "zh"
    return language if language in WINDOW_TITLES else "zh"


def _render_chart(path, result, language):
    import matplotlib
    matplotlib.use("Agg")
    from predict_iceberg import plot_spectrum

    reference = None
    label = None
    if result["reference"]:
        record = result["measurement"]
        reference = (result["reference"], record["label"][:90])
        if record["source"] != "caffeine":
            label = "导入实测谱" if language == "zh" else "Imported measurement"
    with matplotlib.rc_context({"font.sans-serif": ["Microsoft YaHei", "DejaVu Sans"],
                                "text.parse_math": False}):
        plot_spectrum(path, result["name"], result["adduct"], result["energy"],
                      result["precursor"], result["peaks"], reference, language=language,
                      reference_label=label)


def _grouped(directory):
    return directory.parent.parent == RUNS or directory.parent == ISOMERS


def _wire(result):
    return {**result, "path": str(result["path"]), "grouped": _grouped(result["path"])}


class Bridge:
    def __init__(self):
        self._window = None
        self._lock = threading.RLock()
        self._render_lock = threading.Lock()
        self._worker = None
        self._cancel = threading.Event()
        self._closing = False
        self._session = SpectrumWorkspace()
        self._logs = []
        self._completed = None
        self._error = None
        self._cancelled = False
        self._language = _saved_language()

    def bootstrap(self):
        with self._lock:
            if self._session.view is None:
                self._session.load([sample_result()])
            return {"presets": PRESETS, "sample": _wire(self._session.view), "language": self._language}

    def analyze(self, source, text, name, tolerance, unit):
        """Only accept text supplied by the user, never an arbitrary local path."""
        with self._lock:
            if not self._session.view or self._worker or self._completed:
                return {"error": "请等待当前预测结束"}
            try:
                if source == "import":
                    record = measurement(text, name)
                elif source == "default":
                    record = None
                elif source == "caffeine":
                    record = caffeine_record()
                elif source == "keep":
                    record = self._session.external
                else:
                    raise ValueError("Unknown spectrum source.")
                return _wire(self._session.configure(record, tolerance, unit))
            except (ValueError, TypeError) as exc:
                return {"error": str(exc)}

    def select_candidate(self, index):
        with self._lock:
            if self._worker or self._completed:
                return {"error": "请等待当前预测结束"}
            try:
                return _wire(self._session.select(index))
            except ValueError as exc:
                return {"error": str(exc)}

    def set_language(self, language):
        if language not in ("zh", "en"):
            return {"ok": False, "error": "Choose 中文 or English."}
        with self._lock:
            DATA.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=DATA, delete=False) as tmp:
                staging = Path(tmp.name)
            try:
                staging.write_text(language, encoding="utf-8")
                staging.replace(DATA / "language.txt")
            finally:
                staging.unlink(missing_ok=True)
            self._language = language
        if self._window:
            self._window.set_title(WINDOW_TITLES[language])
        return {"ok": True}

    def open_theory(self, language):
        if language not in ("zh", "en"):
            return {"ok": False, "error": "Choose 中文 or English."}
        path = DESKTOP / "theory" / f"guide.{language}.html"
        if not path.is_file():
            return {"ok": False, "error": "本地原理文档缺失" if language == "zh" else "Local model guide is missing."}
        os.startfile(str(path))
        return {"ok": True}

    def preview(self, smiles):
        from rdkit import Chem, rdBase
        from rdkit.Chem import Descriptors, rdMolDescriptors
        from rdkit.Chem.Draw import rdMolDraw2D

        invalid = {"valid": False, "image": "", "formula": "", "mass": ""}
        if not isinstance(smiles, str) or not smiles.strip():
            return {**invalid, "error": "输入 SMILES 后显示分子结构"}
        try:
            parser = Chem.SmilesParserParams()
            parser.parseName = False
            with rdBase.BlockLogs():
                mol = Chem.MolFromSmiles(smiles.strip(), parser)
            if (mol is None or not mol.GetNumAtoms() or Chem.GetFormalCharge(mol)
                    or len(Chem.GetMolFrags(mol)) != 1):
                return {**invalid, "error": "请输入单个中性分子的有效 SMILES"}
            # Generate paths from the molecular graph without carrying user-supplied
            # CXSMILES labels, properties or XML content into the vector drawing.
            graph = Chem.MolFromSmiles(Chem.MolToSmiles(mol))
            drawer = rdMolDraw2D.MolDraw2DSVG(228, 136)
            options = drawer.drawOptions()
            options.clearBackground = False
            options.bondLineWidth = 2.15
            options.baseFontSize = 0.72
            options.padding = 0.045
            rdMolDraw2D.PrepareAndDrawMolecule(drawer, graph)
            drawer.FinishDrawing()
            image = base64.b64encode(drawer.GetDrawingText().encode("utf-8")).decode("ascii")
            return {"valid": True, "image": "data:image/svg+xml;base64," + image,
                    "formula": rdMolDescriptors.CalcMolFormula(mol),
                    "mass": f"{Descriptors.ExactMolWt(mol):.5f}"}
        except (ValueError, RuntimeError):
            return {**invalid, "error": "无法生成此分子的结构预览"}

    def start(self, config):
        with self._lock:
            if self._closing or self._worker or self._completed or self._error or self._cancelled:
                return {"ok": False, "error": "请等待当前任务结束"}
            if not isinstance(config, dict):
                return {"ok": False, "error": "缺少预测参数"}
            self._cancel = threading.Event()
            self._logs.clear()
            self._worker = threading.Thread(target=self._run, args=(dict(config), self._cancel),
                                            name="iceberg-prediction")
            self._worker.start()
            return {"ok": True}

    def _run(self, config, event):
        result = error = None
        cancelled = False
        try:
            result = run_prediction(config, self._append_log, event)
            if "energies" in config or "batch" in config:
                group = load_group(result["path"].parent)
            else:
                group = [result]
            result = self._session.load(group)
        except CancelledError:
            cancelled = True
        except Exception as exc:
            result = None
            error = str(exc)
        with self._lock:
            if result is not None:
                self._completed = _wire(result)
            self._error = error
            self._cancelled = cancelled
            self._worker = None

    def _append_log(self, message):
        with self._lock:
            self._logs.append(str(message))

    def cancel(self):
        with self._lock:
            self._cancel.set()
        return {"ok": True}

    def poll(self):
        with self._lock:
            state = {"running": self._worker is not None, "logs": self._logs,
                     "result": self._completed, "error": self._error, "cancelled": self._cancelled}
            self._logs = []
            self._completed = self._error = None
            self._cancelled = False
        return state

    def history(self):
        entries = []
        files = [*RUNS.glob("*/run.json"), *RUNS.glob("*/001/run.json")]
        for metadata in sorted(files, reverse=True):
            try:
                folder = metadata.parent
                grouped = folder.name == "001" and folder.parent.parent == RUNS
                root = folder.parent if grouped else folder
                if root.name.startswith(".") or root.resolve().parent != RUNS.resolve() or metadata.resolve() != metadata:
                    continue
                record = json.loads(metadata.read_text(encoding="utf-8"))
                stamp = datetime.fromtimestamp(metadata.stat().st_mtime).strftime("%m-%d %H:%M")
                count = len(list(root.glob("[0-9][0-9][0-9]/run.json"))) if grouped else 1
                entries.append({"id": root.name, "name": record["name"], "count": count,
                                "label": f"{stamp}  ·  {record['adduct']}  ·  {record['energy']:g} eV"})
            except (OSError, ValueError, TypeError, KeyError):
                continue
        entries.append({"id": "sample", "name": "咖啡因", "label": "初始示例  ·  [M+H]+  ·  20 eV"})
        return entries

    def restore(self, id):
        if id == "sample":
            path = SAMPLE
        elif id == "isomers":
            path = ISOMERS
        else:
            known = {entry["id"] for entry in self.history()}
            if id not in known:
                raise ValueError("历史记录已不存在")
            path = RUNS / id
        with self._lock:
            if self._worker or self._completed:
                raise ValueError("请等待当前预测结束")
            group = load_group(path)
            return _wire(self._session.load(group, active=1 if path == ISOMERS else 0))

    def _pick_destination(self, directory, kind):
        import webview
        from System import Action

        selected = None

        def show_dialog():
            nonlocal selected
            ext = Path(EXPORTS[kind]).suffix[1:]
            selected = self._window.create_file_dialog(
                webview.FileDialog.SAVE, directory=str(directory), save_filename=EXPORTS[kind],
                file_types=(f"{ext.upper()} (*.{ext})",),
            )

        # The JS bridge executes on a worker. WinForms owns the file picker on its STA thread.
        if self._window.native.InvokeRequired:
            self._window.native.Invoke(Action(show_dialog))
        else:
            show_dialog()
        return selected

    def export_file(self, kind, show_reference=True):

        with self._lock:
            if self._session.view is None:
                return {"ok": False, "error": "尚无可导出的预测结果"}
            result = self._session.view
            language = self._language
            directory = result["path"]
            grouped = _grouped(directory)
            if kind == "library" and not grouped:
                return {"ok": False, "error": "No batch library."}
        try:
            if kind == "folder":
                os.startfile(str(directory.parent if grouped else directory))
                return {"ok": True}
            if kind not in EXPORTS:
                return {"ok": False, "error": "请选择 PNG、SVG、CSV 或 MGF 格式"}
            filename = EXPORTS[kind]
            initial_directory = DATA / "exports"
            initial_directory.mkdir(parents=True, exist_ok=True)
            selected = self._pick_destination(initial_directory, kind)
            if not selected:
                return {"ok": False, "cancelled": True}
            destination = Path(selected if isinstance(selected, str) else selected[0])
            source = (directory.parent if kind == "library" else directory) / filename
            if kind in ("csv", "mgf", "library") and source.resolve() == destination.resolve():
                return {"ok": True, "path": str(destination)}
            if destination.exists() and (destination.resolve().is_relative_to(RUNS)
                                         or destination.resolve().is_relative_to(SAMPLE.parent)):
                return {"ok": False, "error": "请为高清导出选择新文件名，以保留原始谱图"}
            with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=Path(filename).suffix, delete=False) as tmp:
                staging = Path(tmp.name)
            try:
                if kind in ("png", "svg"):
                    with self._render_lock:
                        _render_chart(staging, result if show_reference else dict(result, reference=[]), language)
                elif kind == "report":
                    write_report(staging, result)
                elif kind == "matches":
                    write_matches(staging, result)
                elif kind == "ranking":
                    write_ranking(staging, result)
                else:
                    shutil.copyfile(source, staging)
                staging.replace(destination)
            finally:
                staging.unlink(missing_ok=True)
            return {"ok": True, "path": str(destination)}
        except (OSError, ValueError, RuntimeError) as exc:
            return {"ok": False, "error": str(exc)}

    def _shutdown(self):
        with self._lock:
            self._closing = True
            self._cancel.set()
            worker = self._worker
        if worker:
            worker.join()


def _window_size():
    user32 = ctypes.windll.user32
    work_area = wintypes.RECT()
    if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work_area), 0):
        scale = user32.GetDpiForSystem() / 96
        return (min(1450, int((work_area.right - work_area.left) / scale) - 24),
                min(940, int((work_area.bottom - work_area.top) / scale) - 24))
    return 1250, 800


def main():
    user32 = ctypes.windll.user32
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # Per-monitor V2
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ICEBERG.MSMS.Workbench")
    import webview

    page = DESKTOP / "glass" / "index.html"
    if not page.is_file():
        raise FileNotFoundError(page)
    bridge = Bridge()
    width, height = _window_size()
    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
    window = webview.create_window(
        WINDOW_TITLES[bridge._language], page.as_uri(), js_api=bridge,
        width=width, height=height, min_size=(min(740, width), min(500, height)),
        text_select=True, zoomable=True, background_color="#e4f0fc",
    )
    bridge._window = window
    def restrict_navigation():
        from System import Uri

        def on_navigation(sender, event):
            # Only the packaged application page may reach the Python bridge.
            event.Cancel = True
            uri = Uri(event.Uri)
            if uri.IsFile and not uri.IsUnc:
                event.Cancel = Path(str(uri.LocalPath)).resolve() != page

        window.native.webview.NavigationStarting += on_navigation

    window.events.before_show += restrict_navigation
    window.events.closing += bridge._shutdown
    try:
        webview.start(gui="edgechromium", icon=str(DESKTOP / "iceberg-panel.ico"),
                      http_server=False, private_mode=True)
    finally:
        bridge._shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        title = "ICEBERG 工作台启动失败" if _saved_language() == "zh" else "ICEBERG Workbench could not start"
        ctypes.windll.user32.MessageBoxW(None, str(exc), title, 0x10)
        raise
