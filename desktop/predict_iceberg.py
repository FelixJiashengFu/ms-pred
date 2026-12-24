import argparse
import csv
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time

from workbench_paths import MODELS, PREDICTIONS, REFERENCE, ROOT

CAFFEINE = "Cn1c(=O)c2c(ncn2C)n(C)c1=O"
ADDUCTS = ("[M+H]+", "[M-H]-")
INSTRUMENTS = ("QTOF", "Orbitrap")
MAX_RUNS = 100

os.environ.setdefault("DGLBACKEND", "pytorch")
os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
sys.path.insert(0, str(ROOT / "src"))


def normalize(peaks):
    peak_height = max(intensity for _, intensity in peaks)
    return [(mz, 100 * intensity / peak_height) for mz, intensity in sorted(peaks)]


def read_reference(path):
    record = path.read_text(encoding="utf-8").splitlines()
    fields = dict(line.split(": ", 1) for line in record if ": " in line)
    start = next(index for index, line in enumerate(record) if line.startswith("PK$PEAK:"))
    peak_lines = record[start + 1 : start + 1 + int(fields["PK$NUM_PEAK"])]
    peaks = [tuple(map(float, line.split()[:2])) for line in peak_lines]
    attribution = (
        "MassBank BML00705 · Cuthbertson, Johnson & Lange · CC BY-SA"
    )
    return normalize(peaks), attribution


def plot_spectrum(path, name, adduct, energy, precursor, peaks, reference, language="en",
                  reference_label=None):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    ax.set_title(f"{name}  |  {adduct}  |  {energy:g} eV", loc="left", fontweight="bold",
                 parse_math=False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#bfc9d3")
    ax.spines["bottom"].set_color("#bfc9d3")
    ax.axhline(0, color="#8995a3", linewidth=0.8)
    ax.grid(axis="y", alpha=0.15)
    ax.set_axisbelow(True)
    ax.set_xlabel("m/z")
    ax.set_ylabel("相对强度 (%)" if language == "zh" else "Relative intensity (%)")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{abs(value):g}"))

    def draw(spectrum, sign, color, label):
        mz, intensity = zip(*spectrum)
        ax.vlines(mz, 0, [sign * value for value in intensity], color=color,
                  linewidth=1.6, label=label)
        major = sorted(spectrum, key=lambda peak: -peak[1])[:3]
        for mass, height in major:
            ax.annotate(f"{mass:.4f}", (mass, sign * height),
                        xytext=(0, 5 * sign), textcoords="offset points", ha="center",
                        va="bottom" if sign > 0 else "top", color=color, fontsize=8)

    predicted = "ICEBERG 2.0 预测谱 · MassSpecGym 权重" if language == "zh" else "ICEBERG 2.0 prediction · MassSpecGym weights"
    draw(peaks, 1, "#08668d", predicted)
    ax.set_ylim(0, 130)
    masses = [precursor, *(mz for mz, _ in peaks)]
    if reference:
        measured, attribution = reference
        label = reference_label or ("MassBank 实测谱 · BML00705" if language == "zh"
                                    else "MassBank measurement · BML00705")
        masses.extend(mz for mz, _ in measured)
        draw(measured, -1, "#ab4b21", label)
        ax.set_ylim(-130, 130)
        fig.supxlabel(attribution, fontsize=8, color="#4a5661", parse_math=False)
    ax.set_xlim(left=max(0, min(masses) - 10), right=max(masses) + 15)
    legend = ax.legend(loc="upper left", frameon=False, fontsize=9)
    for text in legend.get_texts():
        text.set_parse_math(False)
    try:
        fig.savefig(path, dpi=360)
    finally:
        plt.close(fig)


def _energy(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = math.nan
    if not math.isfinite(number) or number <= 0:
        raise ValueError("--energy must be a positive, finite number")
    return number


def parse_energies(value):
    """Keep acquisition order and reject duplicates, including e.g. 10 and 10.0."""
    items = value.split(",")
    if len(items) > MAX_RUNS:
        raise ValueError(f"At most {MAX_RUNS} energies are allowed.")
    energies = [_energy(item) for item in items]
    if len(set(energies)) != len(energies):
        raise ValueError("Please specify each collision energy only once.")
    return energies


def _job(name, smiles, adduct, instrument, energy):
    if not name.isprintable() or not name.strip():
        raise ValueError("--name must be a single line of printable text")
    if not smiles or not smiles.isprintable():
        raise ValueError("--smiles must represent one connected molecule")
    if adduct not in ADDUCTS:
        raise ValueError(f"Choose an adduct from {ADDUCTS}.")
    if instrument not in INSTRUMENTS:
        raise ValueError(f"Choose an instrument from {INSTRUMENTS}.")
    return dict(name=name, smiles=smiles, adduct=adduct, instrument=instrument, energy=_energy(energy))


def read_batch(path, *, energy=20, adduct="[M+H]+", instrument="QTOF"):
    """Parse run settings without importing the scientific Python environment."""
    jobs = []
    allowed = {"name", "smiles", "adduct", "instrument", "energy"}
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        try:
            header = [key.strip().lower() for key in next(reader, [])]
            if ("smiles" not in header or len(set(header)) != len(header)
                    or not set(header) <= allowed):
                raise ValueError("CSV requires smiles and accepts name, adduct, instrument, energy once each.")
            for fields in reader:
                if not fields:
                    continue
                if len(jobs) >= MAX_RUNS:
                    raise ValueError(f"At most {MAX_RUNS} rows are allowed.")
                if len(fields) != len(header):
                    raise ValueError(f"CSV line {reader.line_num} does not match the header.")
                row = dict(zip(header, (value.strip() for value in fields)))
                try:
                    jobs.append(_job(row.get("name") or f"Molecule {len(jobs) + 1}",
                                     row["smiles"], row.get("adduct") or adduct,
                                     row.get("instrument") or instrument, row.get("energy") or energy))
                except ValueError as exc:
                    raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
        except csv.Error as exc:
            raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    if not jobs:
        raise ValueError("CSV contains no molecules.")
    return jobs


def _precursor(smiles, adduct):
    from rdkit import Chem
    from rdkit.Chem import Descriptors
    from ms_pred.common import VALID_ELEMENTS, ion2mass

    params = Chem.SmilesParserParams()
    params.parseName = False
    molecule = Chem.MolFromSmiles(smiles, params)
    if molecule is None or not molecule.GetNumAtoms() or len(Chem.GetMolFrags(molecule)) != 1:
        raise ValueError("--smiles must represent one connected molecule")
    if Chem.GetFormalCharge(molecule) != 0:
        raise ValueError("Enter the neutral structure and set the ion with --adduct")
    unsupported = {atom.GetSymbol() for atom in molecule.GetAtoms()} - set(VALID_ELEMENTS)
    if unsupported:
        raise ValueError("Unsupported ICEBERG elements: " + ", ".join(sorted(unsupported)))
    return Descriptors.ExactMolWt(molecule) + ion2mass[adduct]


def _load_model():
    import torch
    from ms_pred.dag_pred.joint_model import JointModel

    torch.set_num_threads(1)
    torch.manual_seed(42)
    return JointModel.from_checkpoints(
        str(MODELS / "iceberg_dag_gen_msg_best.ckpt"),
        str(MODELS / "iceberg_dag_inten_msg_best.ckpt"),
    )


def _predict(model, job, precursor):
    import torch

    with torch.inference_mode():
        result = model.predict_mol(
            job["smiles"], collision_eng=job["energy"], precursor_mz=precursor, adduct=job["adduct"],
            instrument=job["instrument"], threshold=0.0, device="cpu", max_nodes=100,
            adduct_shift=True,
        )
    by_mass = {}
    for mz, intensity in result["spec"].tolist():
        if not math.isfinite(mz) or not math.isfinite(intensity):
            raise RuntimeError("The model returned a non-finite mass or intensity.")
        mass = round(mz, 5)
        if mass > 0 and intensity > 0:
            by_mass[mass] = by_mass.get(mass, 0) + intensity
    if not by_mass:
        raise RuntimeError("The model returned no finite peaks with positive intensity.")
    return normalize(list(by_mass.items()))


def _save_spectrum(destination, job, precursor, peaks):
    name, adduct, energy = job["name"], job["adduct"], job["energy"]
    destination.mkdir()
    with (destination / "predicted-peaks.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["mz", "relative_intensity_percent"])
        writer.writerows((f"{mz:.5f}", f"{height:.8g}") for mz, height in peaks)
    charge = "1+" if adduct.endswith("+") else "1-"
    with (destination / "predicted-spectrum.mgf").open("w", encoding="utf-8") as file:
        file.write(f"BEGIN IONS\nTITLE={name} | ICEBERG 2.0 | {adduct} | {energy:g} eV\n"
                   f"PEPMASS={precursor:.6f}\nCHARGE={charge}\n")
        file.writelines(f"{mz:.5f} {height:.8g}\n" for mz, height in peaks)
        file.write("END IONS\n")

    reference = None
    if job["smiles"] == CAFFEINE and energy == 20 and adduct == "[M+H]+" and job["instrument"] == "QTOF":
        reference = read_reference(REFERENCE)
    plot_spectrum(destination / "spectrum.png", name, adduct, energy, precursor, peaks, reference)


def _write_library(directory, rows):
    with (
        (directory / "summary.csv").open("w", encoding="utf-8", newline="") as summary,
        (directory / "library.mgf").open("wb") as library,
    ):
        writer = csv.DictWriter(summary, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            # Keep spreadsheet software from interpreting imported names as formulas.
            name = row["name"]
            safe_name = "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name
            writer.writerow({**row, "name": safe_name})
            library.write((directory / row["run"] / "predicted-spectrum.mgf").read_bytes())


def publish_directory(source, destination):
    """Windows can briefly lock a newly written file against a directory rename."""
    for delay in (0.05, 0.10, 0.20, 0.40, None):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"Directory already exists: {destination}")
        try:
            source.rename(destination)
            return
        except PermissionError:
            if os.name != "nt" or delay is None:
                raise
            time.sleep(delay)


def run_predictions(jobs, destination, *, bulk):
    """Preflight every molecule, load once and publish only a complete directory."""
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Directory already exists: {destination}")
    precursors = []
    for index, job in enumerate(jobs, 1):
        try:
            precursors.append(_precursor(job["smiles"], job["adduct"]))
        except ValueError as exc:
            raise ValueError(f"Run {index} ({job['name']}): {exc}") from exc

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".iceberg-predict-", dir=destination.parent) as staging:
        output = Path(staging) / "result"
        if bulk:
            output.mkdir()
        rows = []
        load_started = time.perf_counter()
        model = _load_model()
        for index, (job, precursor) in enumerate(zip(jobs, precursors), 1):
            name = job["name"]
            if bulk:
                print(f"[{index}/{len(jobs)}] {name} · {job['adduct']} · {job['instrument']} · "
                      f"{job['energy']:g} eV", flush=True)
            start = time.perf_counter()
            peaks = _predict(model, job, precursor)
            finished = time.perf_counter()
            run = output / f"{index:03d}" if bulk else output
            _save_spectrum(run, job, precursor, peaks)
            metadata = dict(**job, elapsed_seconds=round(finished - start, 3))
            (run / "run.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            if bulk:
                rows.append(dict(run=run.name, **metadata, precursor_mz=f"{precursor:.6f}",
                                 peak_count=len(peaks), base_peak_mz=f"{max(peaks, key=lambda p: p[1])[0]:.5f}"))
            else:
                print(f"{name}: {len(peaks)} peaks, precursor m/z {precursor:.6f}, "
                      f"model load + inference {finished - load_started:.2f} s")
        if bulk:
            _write_library(output, rows)
        publish_directory(output, destination)
    print(destination.resolve())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Predict molecular MS/MS spectra with ICEBERG 2.0.")
    parser.add_argument("--smiles", help="Molecular SMILES. Defaults to caffeine.")
    parser.add_argument("--name", help="Name to use in the spectrum title.")
    energies = parser.add_mutually_exclusive_group()
    energies.add_argument("--energy", type=float, default=20, help="Collision energy in eV (default: 20).")
    energies.add_argument("--energies", help=f"Up to {MAX_RUNS} comma-separated energies in eV, e.g. 10,20,40.")
    parser.add_argument("--batch", type=Path, help=f"UTF-8 CSV of up to {MAX_RUNS} runs. Requires smiles, "
                        "optional name, adduct, instrument, energy. Missing settings use CLI defaults.")
    parser.add_argument("--adduct", default=ADDUCTS[0], choices=ADDUCTS)
    parser.add_argument("--instrument", default=INSTRUMENTS[0], choices=INSTRUMENTS)
    parser.add_argument("--output-dir", type=Path, help="New destination directory. Defaults to the workbench user data predictions folder.")
    args = parser.parse_args(argv)
    bulk = args.batch is not None or args.energies is not None
    try:
        if args.batch is not None:
            if any(value is not None for value in (args.name, args.smiles, args.energies)):
                parser.error("--batch cannot be used with --name, --smiles or --energies")
            jobs = read_batch(args.batch, energy=_energy(args.energy),
                              adduct=args.adduct, instrument=args.instrument)
            slug = "batch"
        else:
            smiles = args.smiles if args.smiles is not None else CAFFEINE
            name = args.name or ("Caffeine" if args.smiles is None else "Molecule")
            values = parse_energies(args.energies) if bulk else [args.energy]
            jobs = [_job(name, smiles, args.adduct, args.instrument, value) for value in values]
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:64] or "spectrum"
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        destination = args.output_dir or PREDICTIONS / f"{slug}-{timestamp}"
        run_predictions(jobs, destination, bulk=bulk)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
