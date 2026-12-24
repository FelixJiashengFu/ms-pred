"""Import one centroid MS/MS spectrum and compare it to a prediction, offline."""

from bisect import bisect_left, bisect_right
import csv
from decimal import Decimal
import math
import re
from statistics import median


MAX_BYTES = 2 * 1024 * 1024
MAX_PEAKS = 20_000
MAX_CANDIDATES = 250_000
_MSP_COUNT = re.compile(r"num[ _]*peaks\s*:", re.I)


def _number(value, label):
    try:
        if isinstance(value, bool) or (isinstance(value, str) and "_" in value):
            raise ValueError
        number = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"Invalid {label}.") from exc
    if not math.isfinite(number):
        raise ValueError(f"Non-finite {label}.")
    return number


def _mz(value):
    mass = _number(value, "m/z")
    # Keep plotted coordinates and ppm differences finite even for erroneous files.
    if not 1e-9 <= mass <= 1e9:
        raise ValueError("Expected a positive m/z between 1e-9 and 1e9.")
    return mass


def _window(bounds):
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
        raise ValueError("Expected a scan window [low, high].")
    low, high = (_number(value, "scan bound") for value in bounds)
    if not 0 <= low < high:
        raise ValueError("Scan bounds must satisfy 0 ≤ low < high.")
    return [low, high]


def _normalize(peaks):
    """Sum duplicate centroids before scaling. Zero signal is never a hit."""
    if isinstance(peaks, (str, bytes, dict)) or not hasattr(peaks, "__iter__"):
        raise ValueError("Expected a sequence of [m/z, intensity] pairs.")
    merged = {}
    for index, peak in enumerate(peaks, 1):
        if index > MAX_PEAKS:
            raise ValueError(f"At most {MAX_PEAKS:,} peaks per spectrum.")
        try:
            if isinstance(peak, (str, bytes, dict)):
                raise ValueError
            mass, intensity = peak
            mass = _mz(mass)
            intensity = _number(intensity, "intensity")
            if intensity < 0:
                raise ValueError("Negative intensity.")
            if intensity:
                merged[mass] = _number(merged.get(mass, 0.0) + intensity, "summed intensity")
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid peak {index}: expected positive m/z and nonnegative intensity.") from exc
    if not merged:
        raise ValueError("No positive-intensity peaks found.")
    base = max(merged.values())
    if base == 100:
        return [[mass, height] for mass, height in sorted(merged.items())]
    result = [[mass, intensity / base * 100] for mass, intensity in sorted(merged.items())]
    if any(height == 0 for _, height in result):
        raise ValueError("Intensity range is too large to normalize.")
    return result


def _key(label):
    return re.sub(r"[\s_./%()-]+", "", label.lower())


def _table(lines):
    """Read two numeric columns, optionally identified by a header."""
    first = lines[0]
    delimiter = next((d for d in ("\t", ",", ";") if d in first), None)
    kind = {"\t": "TSV", None: "Text"}.get(delimiter, "CSV")
    rows = csv.reader(lines, delimiter=delimiter, strict=True, skipinitialspace=True) if delimiter else (
        line.split() for line in lines
    )
    data, identifiers, fields = [], {}, {}
    mz, intensity, width = 0, 1, 2
    mass_names = {"mz", "mass", "masscharge", "masstochargeratio", "质荷比"}
    height_names = {"intensity", "int", "abundance", "relint", "relativeintensity",
                    "relativeintensitypercent", "relativeabundance", "强度", "相对强度"}
    try:
        for index, row in enumerate(rows):
            if index == 0:
                header = [_key(name) for name in row]
                if any(name in mass_names for name in header):
                    masses = [i for i, name in enumerate(header) if name in mass_names]
                    heights = [i for i, name in enumerate(header) if name in height_names]
                    if len(masses) != 1 or len(heights) != 1:
                        raise ValueError("Specify one m/z column and one intensity column.")
                    mz, intensity, width = masses[0], heights[0], len(row)
                    identifiers = {i: name for i, name in enumerate(header) if name in (
                        "scan", "scanid", "scans", "scannumber", "spectrum", "spectrumid",
                        "title", "precursormz", "precursor", "pepmass", "featureid",
                        "precursorcharge", "precursortype", "mslevel", "scanrange"
                    )}
                    continue
            if len(row) != width:
                raise ValueError(f"Expected {width} columns on data row {index + 1}.")
            for i, name in identifiers.items():
                value = row[i].strip()
                if name in fields and fields[name] != value:
                    raise ValueError("Import one spectrum at a time.")
                fields[name] = value
            data.append((row[mz], row[intensity]))
    except csv.Error as exc:
        raise ValueError(f"Malformed peak table: {exc}") from exc
    return kind, {k: v for k, v in fields.items() if v}, data


def _record(lines, kind):
    """Read one MGF block, MassBank record or MSP entry."""
    fields, peaks = {}, []
    if kind == "MGF":
        markers = [line.upper() for line in lines if line.upper() in ("BEGIN IONS", "END IONS")]
        if markers != ["BEGIN IONS", "END IONS"] or lines[-1].upper() != "END IONS":
            raise ValueError("Import exactly one complete BEGIN IONS … END IONS block.")
        lines = lines[:-1]
    elif kind == "MassBank" and lines[-1] == "//":
        lines = lines[:-1]
    if kind == "MassBank" and "//" in lines:
        raise ValueError("Import one MassBank record at a time.")
    if kind == "MSP" and sum(bool(_MSP_COUNT.match(s)) for s in lines) != 1:
        raise ValueError("Import one MSP entry at a time.")

    reading = False
    for line in lines:
        if kind == "MGF" and line.upper() == "BEGIN IONS":
            reading = True
            continue
        if reading and not (kind == "MGF" and line[0].isalpha() and "=" in line):
            # MassBank supplies both raw and rounded relative intensities.
            # Keep the raw column. MSP may include quoted ion annotations.
            pairs = line.rstrip(";").split(";") if kind == "MSP" and '"' not in line else [line]
            for pair in pairs:
                values = pair.split(maxsplit=2)
                if len(values) < 2:
                    raise ValueError(f"Missing m/z or intensity at peak {len(peaks) + 1}.")
                peaks.append(values[:2])
                if len(peaks) > MAX_PEAKS:
                    raise ValueError(f"At most {MAX_PEAKS:,} peaks per spectrum.")
            continue
        key, separator, value = line.partition("=" if kind == "MGF" else ":")
        if not separator:
            raise ValueError(f"Invalid {kind} record. Select only one spectrum.")
        key, value = _key(key), value.strip()
        if key in ("ms$focusedion", "ac$massspectrometry"):
            parts = value.split(maxsplit=1)
            if len(parts) != 2:
                continue
            key, value = _key(parts[0]), parts[1]
        if key == "pk$peak":
            reading = True
        if key in ("pk$numpeak", "numpeaks"):
            key = "count"
            if kind == "MSP":
                reading = True
        if key in ("count", "accession", "title", "charge", "precursorcharge", "precursormz", "pepmass",
                   "precursortype", "mslevel", "mstype", "scanrange", "scanning") and key in fields:
            raise ValueError(f"Duplicate {key} field. Import one spectrum at a time.")
        fields[key] = value
    if "count" in fields and fields["count"] != str(len(peaks)):
        raise ValueError(f"Declared peak count does not match the {len(peaks)} rows.")
    if "count" not in fields and kind != "MGF":
        raise ValueError(f"Missing {kind} peak count.")
    return kind, fields, peaks


def _charge(value):
    value = value.replace("−", "-")
    if not re.fullmatch(r"(?:[+-]?\d{1,3}|\d{1,3}[+-]|[+-])", value):
        raise ValueError("Specify one precursor charge, for example 1+ or 2-.")
    charge = int(value.strip("+-") or 1) * (-1 if "-" in value else 1)
    if not charge:
        raise ValueError("Precursor charge must be nonzero.")
    return charge


def _metadata(fields):
    level = fields.get("mslevel", fields.get("mstype", "2")).upper()
    if level not in ("2", "MS2", "MS/MS", "MSMS"):
        raise ValueError("Select a tandem MS/MS (MS2) spectrum.")
    title = fields.get("title") or fields.get("recordtitle") or fields.get("name", "")
    if "accession" in fields:
        title = " · ".join(filter(None, (fields["accession"], title)))

    precursor = _mz(fields["precursormz"]) if "precursormz" in fields else None
    charges = {_charge(fields[key]) for key in ("charge", "precursorcharge") if key in fields}
    if "pepmass" in fields:
        # MGF may provide precursor intensity and charge after precursor m/z.
        parts = fields["pepmass"].split()
        if not 1 <= len(parts) <= 3:
            raise ValueError("Invalid PEPMASS field.")
        mass = _mz(parts[0])
        if precursor is not None and mass != precursor:
            raise ValueError("Conflicting precursor masses.")
        precursor = mass
        if len(parts) >= 2:
            _number(parts[1], "precursor intensity")
        if len(parts) == 3:
            charges.add(_charge(parts[2]))
    adduct = fields.get("precursortype", fields.get("adduct", "")).replace("−", "-")
    match = re.search(r"\](\d{0,3}[+-])$", adduct)
    if match:
        charges.add(_charge(match[1]))
    if len(charges) > 1:
        raise ValueError("Conflicting precursor charges.")
    charge = next(iter(charges), None)
    window = None
    scan = fields.get("scanrange", fields.get("scanning", ""))
    if scan:
        bounds = re.fullmatch(r"(?:m/z\s*)?([\d.]+)\s*(?:[-–,]|to)\s*([\d.]+)(?:\s*m/z)?", scan, re.I)
        if not bounds:
            raise ValueError("Expected a scan range such as m/z 100-1000.")
        window = _window(bounds.groups())
    return dict(title=title, precursor=precursor, charge=charge, window=window)


def parse_spectrum(text):
    """Parse one measured UTF-8 spectrum into JSON-compatible data.

    The input may be an MGF, MassBank or MSP record, or a peak table.
    No scan limits, precursor m/z or charge are guessed from peak positions.
    """
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("Expected UTF-8 text.")
    if len(text) > MAX_BYTES or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Spectrum exceeds the 2 MiB limit.")
    lines = [line.strip() for line in text.removeprefix("\ufeff").splitlines()
             if line.strip() and not line.lstrip().startswith(("#", "!", ";"))]
    if not lines:
        raise ValueError("No spectrum found.")
    if len(lines) > MAX_PEAKS + 2000:
        raise ValueError("Too many lines in spectrum.")
    if any(line.upper() in ("BEGIN IONS", "END IONS") for line in lines):
        kind, fields, data = _record(lines, "MGF")
    elif any(line.upper().startswith(("PK$PEAK:", "PK$NUM_PEAK:")) for line in lines):
        kind, fields, data = _record(lines, "MassBank")
    elif any(_MSP_COUNT.match(line) for line in lines):
        kind, fields, data = _record(lines, "MSP")
    else:
        kind, fields, data = _table(lines)
    return dict(format=kind, peaks=_normalize(data), **_metadata(fields))


def compare_spectra(predicted, observed, tolerance=0.01, unit="Da", window=None):
    """Match closest pairs once each. Thresholds include the exact boundary.

    Both inputs contain [m/z, intensity] pairs. Intensities are normalized over
    each full spectrum for display. Only in-window peaks contribute to scores.
    Ppm errors and eligibility use observed m/z as the denominator.
    """
    tolerance = _number(tolerance, "tolerance")
    if tolerance <= 0 or unit not in ("Da", "ppm"):
        raise ValueError("Specify a positive tolerance in Da or ppm.")
    low, high = _window(window) if window is not None else (0, math.inf)

    def selected(peaks):
        return [(Decimal(str(mass)), height) for mass, height in _normalize(peaks)
                if low <= mass <= high]

    predictions, measurements = selected(predicted), selected(observed)
    if not measurements:
        raise ValueError("No measured peaks inside the scan window.")
    delta = Decimal(str(tolerance))
    masses = [mass for mass, _ in predictions]
    candidates = []
    for oi, (mass, _) in enumerate(measurements):
        radius = delta if unit == "Da" else mass * delta / 1_000_000
        start = bisect_left(masses, mass - radius)
        stop = bisect_right(masses, mass + radius)
        if len(candidates) + stop - start > MAX_CANDIDATES:
            raise ValueError("Too many candidate pairs. Reduce the tolerance or scan range.")
        candidates.extend((abs(masses[pi] - mass), oi, pi) for pi in range(start, stop))

    # Both lists are sorted by m/z, so the indices implement the guide's tie rule.
    matches, used = {}, set()
    for _, oi, pi in sorted(candidates):
        if oi not in matches and pi not in used:
            matches[oi] = pi
            used.add(pi)

    rows, errors = [], []
    for oi, (mass, height) in enumerate(measurements):
        row = dict(observed_mz=float(mass), observed_intensity=height,
                   predicted_mz=None, predicted_intensity=None, da=None, ppm=None)
        if oi in matches:
            predicted_mz, predicted_height = predictions[matches[oi]]
            diff = predicted_mz - mass
            ppm = float(diff * 1_000_000 / mass)
            row.update(predicted_mz=float(predicted_mz), predicted_intensity=predicted_height,
                       da=float(diff), ppm=ppm)
            errors.append(abs(ppm))
        rows.append(row)

    measured_norm = math.hypot(*(height for _, height in measurements))
    predicted_norm = math.hypot(*(height for _, height in predictions))
    cosine = math.fsum((measurements[oi][1] / measured_norm) * (predictions[pi][1] / predicted_norm)
                       for oi, pi in matches.items())
    coverage = math.fsum(measurements[oi][1] for oi in matches) / math.fsum(h for _, h in measurements)
    return dict(cosine=min(1.0, cosine), coverage=coverage, matched=len(matches),
                observed_count=len(measurements), predicted_count=len(predictions),
                median_abs_ppm=median(errors) if errors else None, rows=rows)
