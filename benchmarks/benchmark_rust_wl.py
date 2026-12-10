"""Compare both WL backends on a fixed sample of upstream MassSpecGym structures."""

import argparse
from contextlib import contextmanager
import csv
import json
import os
from pathlib import Path
import platform
import random
from statistics import median
from time import perf_counter

from rdkit import Chem, rdBase

from ms_pred.magma.fragmentation import FragmentEngine


ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "data/spec_datasets/msg/labels.tsv"
SEED = 704
ATOM_RANGES = ((5, 10), (11, 15), (16, 20), (21, 28))


@contextmanager
def backend(name):
    key = "MS_PRED_DISABLE_RUST"
    old_value = os.environ.get(key)
    if name == "python":
        os.environ[key] = "1"
    else:
        os.environ.pop(key, None)
    try:
        yield
    finally:
        if old_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old_value


def select_structures(per_range):
    with LABELS.open(newline="") as source:
        first_spectrum = {}
        for row in csv.DictReader(source, delimiter="\t"):
            first_spectrum.setdefault(row["smiles"], row["spec"])
    pool = list(first_spectrum)
    random.Random(SEED).shuffle(pool)
    groups = {bounds: [] for bounds in ATOM_RANGES}
    for smiles in pool:
        molecule = Chem.MolFromSmiles(smiles)
        if molecule is None:
            continue
        count = molecule.GetNumAtoms()
        for (lower, upper), group in groups.items():
            if lower <= count <= upper and len(group) < per_range:
                group.append({"smiles": smiles, "spectrum": first_spectrum[smiles], "atoms": count})
        if all(len(group) == per_range for group in groups.values()):
            return [row for group in groups.values() for row in group]
    raise ValueError("Could not fill the requested number of structures per atom range")


def prepare(structures, depth):
    """Record the actual mask workload and reference graphs before timing."""
    cases = []
    with backend("python"):
        for row in structures:
            reference = FragmentEngine(row["smiles"], max_tree_depth=depth)
            hash_fragment = reference.wl_hash
            masks = []
            hashes = []

            def record(mask):
                value = hash_fragment(mask)
                masks.append(mask)
                hashes.append(value)
                return value

            reference.wl_hash = record
            reference.generate_fragments()
            cases.append((masks, hashes, reference.frag_to_entry))
    return cases


def run_hashes(engines, cases):
    return [[engine.wl_hash(mask) for mask in masks] for engine, (masks, _, _) in zip(engines, cases)]


def run_graphs(structures, depth):
    graphs = []
    for row in structures:
        engine = FragmentEngine(row["smiles"], max_tree_depth=depth)
        engine.generate_fragments()
        graphs.append(engine.frag_to_entry)
    return graphs


def time_run(function, *args):
    start = perf_counter()
    result = function(*args)
    return perf_counter() - start, result


def require_equal(actual, expected, workload):
    if actual != expected:
        raise AssertionError(f"Backend output differs for {workload}")


def summarize(times):
    medians = {name: median(values) for name, values in times.items()}
    return {"seconds": times, "median_seconds": medians, "speedup": medians["python"] / medians["rust"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-range", type=int, default=3)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.per_range < 1 or args.depth < 0 or args.repeats < 2:
        parser.error("Use --per-range >= 1, --depth >= 0 and --repeats >= 2")

    structures = select_structures(args.per_range)
    cases = prepare(structures, args.depth)
    expected_hashes = [hashes for _, hashes, _ in cases]
    expected_graphs = [graph for _, _, graph in cases]
    engines = {}
    hash_times = {"python": [], "rust": []}
    graph_times = {"python": [], "rust": []}

    # Refuse to time a silently unavailable extension.
    with backend("rust"):
        probe = FragmentEngine(structures[0]["smiles"])

        def unexpected_fallback(mask):
            raise RuntimeError("Rust backend unavailable. Install ./native/iceberg_wl first")

        probe._wl_hash_python = unexpected_fallback
        probe.wl_hash(probe.get_root_frag())

    for name in hash_times:
        with backend(name):
            engines[name] = [FragmentEngine(row["smiles"]) for row in structures]
            require_equal(run_hashes(engines[name], cases), expected_hashes, "hash warm-up")
            require_equal(run_graphs(structures, args.depth), expected_graphs, "graph warm-up")

    for trial in range(args.repeats):
        order = ("python", "rust") if trial % 2 == 0 else ("rust", "python")
        for name in order:
            with backend(name):
                elapsed, result = time_run(run_hashes, engines[name], cases)
                require_equal(result, expected_hashes, "hash trial")
                hash_times[name].append(elapsed)
                elapsed, result = time_run(run_graphs, structures, args.depth)
                require_equal(result, expected_graphs, "graph trial")
                graph_times[name].append(elapsed)

    print(json.dumps({
        "platform": platform.platform(),
        "python": platform.python_version(),
        "rdkit": rdBase.rdkitVersion,
        "source": str(LABELS.relative_to(ROOT)),
        "seed": SEED,
        "depth": args.depth,
        "structures": structures,
        "hash_calls_per_trial": sum(len(masks) for masks, _, _ in cases),
        "graph_nodes_per_trial": sum(len(graph) for graph in expected_graphs),
        "wl_hash": summarize(hash_times),
        "fragment_graph": summarize(graph_times),
    }, indent=2))


if __name__ == "__main__":
    main()
