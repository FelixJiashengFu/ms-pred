import argparse
import csv
from datetime import datetime
import math
import os
from pathlib import Path
import re
import sys
import time


from workbench_paths import MODELS, PREDICTIONS, REFERENCE, ROOT

CAFFEINE = "Cn1c(=O)c2c(ncn2C)n(C)c1=O"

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


def plot_spectrum(path, name, adduct, energy, precursor, peaks, reference, language="en"):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    ax.set_title(f"{name}  |  {adduct}  |  {energy:g} eV", loc="left", fontweight="bold")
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
    if reference:
        measured, attribution = reference
        label = "MassBank 实测谱 · BML00705" if language == "zh" else "MassBank measurement · BML00705"
        draw(measured, -1, "#ab4b21", label)
        ax.set_ylim(-130, 130)
        fig.supxlabel(attribution, fontsize=8, color="#4a5661")
    ax.set_xlim(left=max(0, min(peaks[0][0], reference[0][0][0] if reference else precursor) - 10),
                right=max(peaks[-1][0], precursor) + 15)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.savefig(path, dpi=360)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Predict a small molecule MS/MS spectrum with ICEBERG 2.0.")
    parser.add_argument("--smiles", help="Molecular SMILES. Defaults to caffeine.")
    parser.add_argument("--name", help="Name to use in the spectrum title.")
    parser.add_argument("--energy", type=float, default=20, help="Collision energy in eV (default: 20).")
    parser.add_argument("--adduct", default="[M+H]+", choices=("[M+H]+", "[M-H]-"))
    parser.add_argument("--instrument", default="QTOF", choices=("QTOF", "Orbitrap"))
    parser.add_argument("--output-dir", type=Path, help="New destination directory. Defaults to the workbench user data predictions folder.")
    args = parser.parse_args()
    if not math.isfinite(args.energy) or args.energy <= 0:
        parser.error("--energy must be a positive, finite number")
    if args.output_dir and args.output_dir.exists():
        parser.error(f"Directory already exists: {args.output_dir}")
    if args.name and not args.name.isprintable():
        parser.error("--name must be a single line of printable text")

    import torch
    from rdkit import Chem
    from rdkit.Chem import Descriptors
    from ms_pred.common import ion2mass
    from ms_pred.dag_pred.joint_model import JointModel

    smiles = args.smiles if args.smiles is not None else CAFFEINE
    name = args.name or ("Caffeine" if args.smiles is None else "Molecule")
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None or not molecule.GetNumAtoms() or len(Chem.GetMolFrags(molecule)) != 1:
        parser.error("--smiles must represent one connected molecule")
    if Chem.GetFormalCharge(molecule) != 0:
        parser.error("Enter the neutral structure and set the ion with --adduct")
    precursor = Descriptors.ExactMolWt(molecule) + ion2mass[args.adduct]

    torch.set_num_threads(1)
    torch.manual_seed(42)
    start = time.perf_counter()
    model = JointModel.from_checkpoints(
        str(MODELS / "iceberg_dag_gen_msg_best.ckpt"),
        str(MODELS / "iceberg_dag_inten_msg_best.ckpt"),
    )
    with torch.inference_mode():
        result = model.predict_mol(
            smiles, collision_eng=args.energy, precursor_mz=precursor, adduct=args.adduct,
            instrument=args.instrument, threshold=0.0, device="cpu", max_nodes=100,
            adduct_shift=True,
        )
    elapsed = time.perf_counter() - start
    by_mass = {}
    for mz, intensity in result["spec"].tolist():
        if not math.isfinite(mz) or not math.isfinite(intensity):
            raise RuntimeError("The model returned a non-finite mass or intensity.")
        if mz > 0 and intensity > 0:
            mass = round(mz, 5)
            by_mass[mass] = by_mass.get(mass, 0) + intensity
    if not by_mass:
        raise RuntimeError("The model returned no finite peaks with positive intensity.")
    peaks = normalize(list(by_mass.items()))

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "spectrum"
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destination = args.output_dir or PREDICTIONS / f"{slug}-{timestamp}"
    destination.mkdir(parents=True)
    with (destination / "predicted-peaks.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["mz", "relative_intensity_percent"])
        writer.writerows((f"{mz:.5f}", f"{height:.8g}") for mz, height in peaks)
    charge = "1+" if args.adduct.endswith("+") else "1-"
    with (destination / "predicted-spectrum.mgf").open("w", encoding="utf-8") as file:
        file.write(f"BEGIN IONS\nTITLE={name} | ICEBERG 2.0 | {args.adduct} | {args.energy:g} eV\n"
                   f"PEPMASS={precursor:.6f}\nCHARGE={charge}\n")
        file.writelines(f"{mz:.5f} {height:.8g}\n" for mz, height in peaks)
        file.write("END IONS\n")

    reference = None
    if args.smiles is None and args.energy == 20 and args.adduct == "[M+H]+" and args.instrument == "QTOF":
        reference = read_reference(REFERENCE)
    plot_spectrum(destination / "spectrum.png", name, args.adduct, args.energy, precursor, peaks, reference)
    print(f"{name}: {len(peaks)} peaks, precursor m/z {precursor:.6f}, model load + inference {elapsed:.2f} s")
    print(destination.resolve())


if __name__ == "__main__":
    main()
