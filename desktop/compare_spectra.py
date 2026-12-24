"""Score a run or a complete ICEBERG library against one measured spectrum, offline."""

import argparse
import csv
import json
import math
from pathlib import Path

from iceberg_panel_engine import read_result
from spectrum_analysis import MAX_BYTES, compare_spectra, parse_spectrum
from workbench_paths import ISOMERS, REFERENCE, SAMPLE

CREDIT = "MassBank BML00705 · 20 eV · Cuthbertson, Johnson & Lange · CC BY-SA"
PRECURSOR_LIMIT_DA = 0.05  # screening guard only, independent of the fragment tolerance


def measurement(text, name=""):
    data = parse_spectrum(text)
    data["source"] = "import"
    data["label"] = str(name).strip()[:160] or data["title"][:160] or data["format"]
    return data


def caffeine_record():
    data = measurement(REFERENCE.read_text(encoding="utf-8"), CREDIT)
    data["source"] = "caffeine"
    return data


def load_group(directory):
    directory = Path(directory).resolve()
    if (directory / "predicted-peaks.csv").is_file():
        return [read_result(directory)]
    folders = sorted(directory.glob("[0-9][0-9][0-9]"))
    if not 1 <= len(folders) <= 100 or any(p.resolve().parent != directory for p in folders):
        raise ValueError("Select an ICEBERG prediction or batch directory.")
    expected = [f"{i:03d}" for i in range(1, len(folders) + 1)]
    if [p.name for p in folders] != expected:
        raise ValueError("Incomplete batch. Check numbered prediction folders.")
    summary = directory / "summary.csv"
    if summary.is_file():
        with summary.open(encoding="utf-8-sig", newline="") as file:
            if [row.get("run") for row in csv.DictReader(file)] != expected:
                raise ValueError("Prediction folders do not match summary.csv.")
    return [read_result(p) for p in folders]


def mismatch(result, measured):
    if measured.get("charge") not in (None, 1 if result["adduct"].endswith("+") else -1):
        return "charge"
    if measured["precursor"] is not None:
        delta = abs(result["precursor"] - measured["precursor"])
        if delta > PRECURSOR_LIMIT_DA + 1e-12:
            return "precursor"
    return ""


def score(result, measured, tolerance, unit):
    return compare_spectra(result["peaks"], measured["peaks"], tolerance, unit, measured["window"])


def summarize(results, measured, tolerance, unit, selected):
    """Keep all rows for only the active run, never N copies of the input peak list."""
    items, details = [], None
    for index, result in enumerate(results):
        item = {k: result[k] for k in ("name", "smiles", "instrument", "energy", "adduct", "precursor")}
        item.update(index=index, peak_count=len(result["peaks"]),
                    base_mz=max(result["peaks"], key=lambda p: p[1])[0], mismatch="")
        if measured:
            item["mismatch"] = mismatch(result, measured)
            if index == selected or not item["mismatch"]:
                comparison = score(result, measured, tolerance, unit)
                if index == selected:
                    details = comparison
                if not item["mismatch"]:
                    item.update({k: v for k, v in comparison.items() if k != "rows"})
        items.append(item)
    if measured:
        items.sort(key=lambda row: (-row.get("cosine", -1), -row.get("coverage", -1), row["index"]))
        for i, row in enumerate(items, 1):
            if not row["mismatch"]:
                row["rank"] = i
    return items, details


class SpectrumWorkspace:
    """One session reference, local prediction group and active selection."""

    def __init__(self):
        self.external = None
        self.auto = None
        self.tolerance = 0.01
        self.unit = "Da"
        self.results = []
        self.active = 0
        self.summary = []
        self.view = None

    def load(self, results, active=0):
        if type(active) is not int or not 0 <= active < len(results):
            raise ValueError("Invalid prediction index.")
        # Only auto-attach the bundled measurement to its own molecule and settings.
        auto = None
        first = results[0]
        if all(r["path"].parent == ISOMERS for r in results):
            auto = caffeine_record()
        elif any(r["reference"] for r in results) and all(
            all(r[key] == first[key] for key in ("smiles", "instrument", "adduct")) for r in results
        ):
            auto = caffeine_record()
        self.results, self.active, self.auto = results, active, auto
        try:
            return self.configure(self.external, self.tolerance, self.unit)
        except ValueError as exc:
            # An overly dense imported spectrum must not make a completed run inaccessible.
            view = self.configure(None, 0.01, "Da")
            return {**view, "analysis_error": str(exc)}

    def configure(self, external, tolerance, unit):
        try:
            tolerance = float(tolerance)
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid tolerance.") from exc
        if unit not in ("Da", "ppm") or not math.isfinite(tolerance) or tolerance <= 0:
            raise ValueError("Invalid tolerance.")
        record = external or self.auto
        items, details = summarize(self.results, record, tolerance, unit, self.active)
        self.summary, self.external = items, external
        self.tolerance, self.unit = tolerance, unit
        return self._present(self.active, details)

    def select(self, index):
        if type(index) is not int or not 0 <= index < len(self.results):
            raise ValueError("Invalid prediction index.")
        record = self.external or self.auto
        details = score(self.results[index], record, self.tolerance, self.unit) if record else None
        return self._present(index, details)

    def _present(self, index, details):
        record = self.external or self.auto
        result = self.results[index]
        self.active = index
        self.view = dict(result, reference=record["peaks"] if record else [],
                         measurement={k: v for k, v in record.items() if k != "peaks"} if record else None,
                         pinned=bool(self.external), comparison=details,
                         tolerance=self.tolerance, unit=self.unit,
                         mismatch=mismatch(result, record) if record else "",
                         series=self.summary, selected=index)
        return self.view


def write_report(path, view):
    """Reproducible JSON without machine-specific paths or transient UI state."""
    report = {k: v for k, v in view.items() if k not in ("path", "pinned")}
    report.update(schema="iceberg-workbench/1", model="ICEBERG 2.0 / MassSpecGym",
                  precursor_limit_da=PRECURSOR_LIMIT_DA,
                  method="one-to-one by absolute mass error, ppm relative to measured m/z, linear cosine")
    Path(path).write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2),
                          encoding="utf-8")


def write_matches(path, view):
    if not view["comparison"]:
        raise ValueError("Import a measured spectrum first.")
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        fields = ["observed_mz", "observed_intensity", "predicted_mz", "predicted_intensity", "da", "ppm"]
        writer = csv.writer(stream)
        writer.writerow(fields + ["tolerance", "unit", "cosine", "coverage", "mismatch", "source",
                                  "scan_min", "scan_max", "adduct", "instrument", "energy_eV"])
        comp = view["comparison"]
        scan = view["measurement"]["window"] or (None, None)
        for row in comp["rows"]:
            writer.writerow([row[k] for k in fields] + [view["tolerance"], view["unit"],
                            comp["cosine"], comp["coverage"], view["mismatch"],
                            _cell(view["measurement"]["label"]), *scan, view["adduct"],
                            view["instrument"], view["energy"]])


def _cell(value):
    return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value


def write_ranking(path, view):
    if not view["comparison"]:
        raise ValueError("Import a measured spectrum first.")
    fields = ("rank", "name", "smiles", "adduct", "instrument", "energy", "precursor", "base_mz",
              "peak_count", "cosine", "coverage", "matched", "observed_count", "predicted_count",
              "median_abs_ppm", "mismatch")
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["run", *fields, "source", "tolerance", "unit", "precursor_limit_da"])
        for row in view["series"]:
            writer.writerow([row["index"] + 1, *(_cell(row.get(key)) for key in fields),
                             _cell(view["measurement"]["label"]), view["tolerance"], view["unit"],
                             PRECURSOR_LIMIT_DA])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prediction", type=Path, nargs="?", default=SAMPLE, help="Run or batch folder")
    parser.add_argument("--measured", type=Path, help="One spectrum, UTF-8. Required for custom predictions.")
    parser.add_argument("--tolerance", type=float, default=0.01)
    parser.add_argument("--unit", choices=("Da", "ppm"), default="Da")
    parser.add_argument("--output-dir", type=Path, help="New directory for report.json, ranking.csv and matches.csv")
    args = parser.parse_args()
    if args.measured is None:
        if args.prediction.resolve() != SAMPLE:
            parser.error("Provide --measured when comparing your own predictions.")
        args.measured = REFERENCE
    try:
        if args.measured.stat().st_size > MAX_BYTES:
            raise ValueError("Measured file exceeds 2 MiB.")
        record = (caffeine_record() if args.measured.resolve() == REFERENCE.resolve() else
                  measurement(args.measured.read_text(encoding="utf-8-sig"), args.measured.name))
        session = SpectrumWorkspace()
        session.results = load_group(args.prediction)
        session.configure(record, args.tolerance, args.unit)
        view = session.select(session.summary[0]["index"])
        print(f'{record["label"]} | {args.tolerance:g} {args.unit}')
        for row in session.summary:
            title = f'{row["name"]} | {row["adduct"]} | {row["instrument"]} | {row["energy"]:g} eV'
            if row["mismatch"]:
                print(f'Excluded ({row["mismatch"]} mismatch) | {title}')
            else:
                print(f'#{row["rank"]} {title} | cosine={row["cosine"]:.6f} | '
                      f'coverage={row["coverage"]:.4%} | pairs={row["matched"]}/{row["observed_count"]}')
        if args.output_dir:
            args.output_dir.mkdir(parents=True, exist_ok=False)
            write_matches(args.output_dir / "matches.csv", view)
            write_ranking(args.output_dir / "ranking.csv", view)
            write_report(args.output_dir / "report.json", view)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
