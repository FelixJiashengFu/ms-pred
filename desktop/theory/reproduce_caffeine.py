"""Reproduce the caffeine comparison from the two bundled peak lists (stdlib only)."""

import csv
import math
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple


SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "caffeine"
D = Decimal


class Peak(NamedTuple):
    mz: Decimal
    intensity: float


def read_reference():
    lines = (SAMPLE / "massbank-BML00705.txt").read_text(encoding="utf-8").splitlines()
    scan = next(line for line in lines if "SCANNING m/z " in line)
    low, high = map(D, scan.split("SCANNING m/z ")[1].split("-"))
    count = int(next(line.split(": ")[1] for line in lines if line.startswith("PK$NUM_PEAK:")))
    start = next(i + 1 for i, line in enumerate(lines) if line.startswith("PK$PEAK:"))
    rows = [line.split() for line in lines[start:start + count]]
    base = max(float(row[1]) for row in rows)
    return [Peak(D(mz), 100 * float(intensity) / base) for mz, intensity, _ in rows], low, high


def compare(predicted, observed, tolerance, show_peaks=False):
    # Decimal comparisons preserve inclusive boundaries in the published decimal m/z values.
    candidates = sorted(
        (abs(p.mz - o.mz), o.mz, p.mz, oi, pi)
        for oi, o in enumerate(observed)
        for pi, p in enumerate(predicted)
        if abs(p.mz - o.mz) <= tolerance
    )
    matched = {}
    used_predictions = set()
    for _, _, _, oi, pi in candidates:
        if oi not in matched and pi not in used_predictions:
            matched[oi] = pi
            used_predictions.add(pi)

    dot = sum(observed[oi].intensity * predicted[pi].intensity for oi, pi in matched.items())
    observed_norm = math.sqrt(sum(o.intensity**2 for o in observed))
    predicted_norm = math.sqrt(sum(p.intensity**2 for p in predicted))
    cosine = dot / (observed_norm * predicted_norm)
    total_signal = sum(o.intensity for o in observed)
    covered = sum(observed[oi].intensity for oi in matched) / total_signal
    print(f"tolerance={tolerance}, pairs={len(matched)}, predicted={len(predicted)}, "
          f"observed={len(observed)}, observed signal covered={covered:.4%}, cosine={cosine:.6f}")
    if show_peaks:
        print("observed m/z   observed %   predicted m/z   predicted %   signed ppm")
        for oi, o in enumerate(observed):
            if oi in matched:
                p = predicted[matched[oi]]
                ppm = (p.mz - o.mz) / o.mz * 1_000_000
                print(f"{o.mz:12.4f} {o.intensity:12.3f} {p.mz:15.5f} "
                      f"{p.intensity:13.3f} {ppm:+12.2f}")
            else:
                print(f"{o.mz:12.4f} {o.intensity:12.3f}               -")


def main():
    # RDKit's most-common isotope masses and the electron mass used by ICEBERG (u).
    c, h, n, o = map(D, ("12", "1.007825032", "14.003074", "15.99491462"))
    electron = D("0.00054858")
    neutral = 8 * c + 10 * h + 4 * n + 2 * o
    adduct = h - electron
    precursor = neutral + adduct
    loss = 2 * c + 3 * h + n + o
    print(f"neutral mass={neutral} u, adduct={adduct} u, precursor m/z={precursor}")
    print(f"C2H3NO loss={loss} u, candidate product m/z={precursor-loss}")

    with (SAMPLE / "predicted-peaks.csv").open(encoding="utf-8", newline="") as file:
        predicted = [Peak(D(r["mz"]), float(r["relative_intensity_percent"]))
                     for r in csv.DictReader(file)]
    observed, low, high = read_reference()
    selected = [peak for peak in predicted if low <= peak.mz <= high]
    measured = [peak for peak in observed if low <= peak.mz <= high]
    print(f"MassBank acquisition window {low}..{high}; {len(selected)}/{len(predicted)} predicted peaks in range")
    compare(selected, measured, D("0.010"), show_peaks=True)
    compare(selected, measured, D("0.001"))


if __name__ == "__main__":
    main()
