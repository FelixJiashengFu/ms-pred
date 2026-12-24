"""Local ICEBERG prediction and result access for the desktop panel."""

import csv
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from uuid import uuid4


from workbench_paths import DESKTOP, REFERENCE, ROOT, RUNS, SAMPLE

PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
PRESETS = {
    "caffeine": {"name": "Caffeine", "smiles": "Cn1c(=O)c2c(ncn2C)n(C)c1=O",
                 "energy": 20.0, "instrument": "QTOF", "adduct": "[M+H]+"},
    "aspirin": {"name": "Aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                "energy": 25.0, "instrument": "QTOF", "adduct": "[M-H]-"},
}


class CancelledError(Exception):
    """The operator cancelled a prediction."""


def _settings(config):
    name = str(config.get("name", "")).strip() or "Molecule"
    smiles = str(config.get("smiles", "")).strip()
    if not name.isprintable():
        raise ValueError("分子名称必须为单行可显示文字。")
    if not smiles or not smiles.isprintable():
        raise ValueError("请填写单行 SMILES 结构。")
    try:
        energy = float(config["energy"])
    except (KeyError, ValueError, TypeError) as error:
        raise ValueError("碰撞能量必须是大于零的数值。") from error
    if not math.isfinite(energy) or energy <= 0:
        raise ValueError("碰撞能量必须是大于零的有限数值。")
    adduct = config.get("adduct")
    instrument = config.get("instrument")
    if adduct not in ("[M+H]+", "[M-H]-"):
        raise ValueError("请选择正离子或负离子加合物。")
    if instrument not in ("QTOF", "Orbitrap"):
        raise ValueError("请选择 QTOF 或 Orbitrap。")
    return dict(name=name, smiles=smiles, energy=energy, adduct=adduct, instrument=instrument)


def _matches_reference(settings):
    caffeine = PRESETS["caffeine"]
    return all(settings.get(key) == caffeine[key] for key in ("smiles", "energy", "adduct", "instrument"))


def read_result(path):
    """Read one completed result, including an older CLI spectrum directory."""
    path = Path(path).resolve()
    fields = {}
    with (path / "predicted-spectrum.mgf").open(encoding="utf-8") as mgf:
        for line in mgf:
            if line[:1].isdigit():
                break
            key, separator, value = line.strip().partition("=")
            if separator:
                fields[key] = value
    name, _, adduct, collision = fields["TITLE"].rsplit(" | ", 3)
    settings = dict(name=name, adduct=adduct, energy=float(collision.split()[0]),
                    instrument="", smiles="")
    if path == SAMPLE:
        settings.update(PRESETS["caffeine"])
    metadata = path / "run.json"
    elapsed = None
    if metadata.is_file():
        record = json.loads(metadata.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError("Invalid prediction metadata.")
        settings.update(_settings(record))
        elapsed = record.get("elapsed_seconds")
    with (path / "predicted-peaks.csv").open(encoding="utf-8", newline="") as peak_file:
        try:
            peaks = [(float(row["mz"]), float(row["relative_intensity_percent"]))
                     for row in csv.DictReader(peak_file)]
        except (TypeError, ValueError, KeyError, csv.Error) as exc:
            raise ValueError("Invalid prediction peak table.") from exc
    precursor = float(fields["PEPMASS"])
    if (not math.isfinite(precursor) or precursor <= 0 or not math.isfinite(settings["energy"])
            or settings["energy"] <= 0 or any(not math.isfinite(v) or v <= 0 for p in peaks for v in p)):
        raise ValueError("Invalid mass, intensity or collision energy in prediction.")
    if elapsed is not None and (not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed < 0):
        raise ValueError("Invalid elapsed time in prediction.")
    if not peaks:
        raise ValueError("峰表中没有数据。")
    reference = []
    if _matches_reference(settings):
        from predict_iceberg import read_reference
        reference, _ = read_reference(REFERENCE)
    return dict(**settings, path=path, precursor=precursor,
                peaks=peaks, reference=reference, elapsed_seconds=elapsed)


def sample_result():
    return read_result(SAMPLE)


def _stop(process):
    if process.poll() is None:
        if os.name == "nt":
            # Windows venv executables can spawn a redirector child.
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        if process.poll() is None:
            process.kill()
        process.wait()


def _execute(command, env, on_log, cancel_event):
    lines = Queue()
    process = subprocess.Popen(command, cwd=DESKTOP, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                               text=True, encoding="utf-8", errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def collect():
        with process.stdout as stream:
            for line in stream:
                lines.put(line.rstrip())
        lines.put(None)

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    last_line = ""
    try:
        while True:
            if cancel_event.is_set():
                raise CancelledError("预测已取消。")
            try:
                line = lines.get(timeout=0.15)
            except Empty:
                continue
            if line is None:
                break
            if line:
                last_line = line
                on_log(line)
        status = process.wait()
        if status:
            if "--smiles must represent one connected molecule" in last_line:
                raise ValueError("无法识别该 SMILES，请输入一个完整、连通的分子结构。")
            if "Enter the neutral structure" in last_line:
                raise ValueError("请输入分子的电中性结构，通过加合离子设置电离方式。")
            raise RuntimeError(last_line or f"预测进程退出，状态码为 {status}。")
    finally:
        _stop(process)
        reader.join()


def run_prediction(config, on_log, cancel_event, output_root=None):
    """Run on a worker thread. Publish a result directory after all files validate."""
    batch = config.get("batch")
    energies = config.get("energies")
    if batch is not None and energies is not None:
        raise ValueError("Choose a CSV batch or an energy sweep.")
    if batch is not None and (not isinstance(batch, str) or len(batch.encode("utf-8")) > 2**20):
        raise ValueError("Expected a CSV file up to 1 MiB.")
    if energies is not None:
        from predict_iceberg import parse_energies
        if not isinstance(energies, str) or len(energies) > 2048:
            raise ValueError("Invalid list of collision energies.")
        values = parse_energies(energies)
        config = {**config, "energy": values[0]}
    settings = None if batch is not None else _settings(config)
    if cancel_event.is_set():
        raise CancelledError("预测已取消。")
    if not PYTHON.is_file():
        raise FileNotFoundError(f"找不到本地 ICEBERG 环境：{PYTHON}")
    root = (Path(output_root) if output_root is not None else RUNS).resolve()
    root.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", PYTHONHASHSEED="0", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", MPLBACKEND="Agg")
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=".iceberg-", dir=root) as staging:
        results = Path(staging) / "result"
        command = [str(PYTHON), "-u", str(Path(__file__).resolve()), "--output-dir", str(results)]
        if batch is not None:
            source = Path(staging) / "batch.csv"
            source.write_text(batch, encoding="utf-8", newline="")
            command.extend(["--batch", str(source)])
        else:
            command.extend(["--name=" + settings["name"], "--adduct=" + settings["adduct"],
                            "--instrument=" + settings["instrument"]])
            if energies is not None:
                command.append("--energies=" + energies)
            else:
                command.extend(["--energy", str(settings["energy"])])
            if settings["smiles"] != PRESETS["caffeine"]["smiles"]:
                command.append("--smiles=" + settings["smiles"])
            label = energies if energies is not None else format(settings["energy"], "g")
            on_log(f"正在本地 CPU 上运行 ICEBERG 2.0 · {settings['instrument']} · {label} eV")

        def forward_log(line):
            if line != str(results):
                on_log(line)

        _execute(command, env, forward_log, cancel_event)
        if batch is not None or energies is not None:
            folders = sorted(results.glob("[0-9][0-9][0-9]"))
            if not folders or not all((results / f).is_file() for f in ("summary.csv", "library.mgf")):
                raise RuntimeError("Incomplete prediction batch.")
        else:
            metadata_file = results / "run.json"
            metadata = json.loads(metadata_file.read_text(encoding="utf-8")) if metadata_file.exists() else {}
            metadata.update(settings, elapsed_seconds=round(time.perf_counter() - started, 2))
            metadata_file.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            folders = [results]
        for folder in folders:
            if cancel_event.is_set():
                raise CancelledError("预测已取消。")
            read_result(folder)
            if not (folder / "spectrum.png").is_file() or not (folder / "run.json").is_file():
                raise RuntimeError("预测进程未生成谱图文件。")
        if cancel_event.is_set():
            raise CancelledError("预测已取消。")
        target = root / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:10]}"
        from predict_iceberg import publish_directory
        publish_directory(results, target)
        parsed = read_result(target / folders[0].relative_to(results))
    on_log(f"结果已保存到 {target}")
    return parsed


if __name__ == "__main__":
    # The child uses the model environment, independent of the desktop UI runtime.
    from predict_iceberg import main as predict
    import matplotlib
    matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans"]
    predict()
