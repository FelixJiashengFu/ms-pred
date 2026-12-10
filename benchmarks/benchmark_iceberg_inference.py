"""Time and verify CPU joint prediction and retrieval with the public 2.0 weights."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import random
from statistics import median
import subprocess
import sys
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks/data/csf_c10h21n5o3.json"
UPSTREAM_COMMIT = "74b510345015d0df24da9797d26842488931b36c"
CPU_FIX = "ec04eadf53028a6104e220fa976f4da1f3e985ea"
PREDICT_SCRIPT = "src/ms_pred/dag_pred/predict_smis.py"
WEIGHTS = {
    "iceberg_dag_gen_msg_best.ckpt": "57a79845fba4293ab2332c1960baa1f0978f8958ccd733a6a96d4f76097640bf",
    "iceberg_dag_inten_msg_best.ckpt": "ab07f9097fb09c09e87bdc2c08e5500995fd12c1fb2ea2ee4f85b39673b40c0c",
}
PREDICTION_GROUP = "pred_benchmark"
SEED = 42


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def prepare_labels(fixture, path, common):
    expected = {}
    with path.open("w", newline="") as stream:
        table = csv.writer(stream, delimiter="\t")
        table.writerow(["spec", "smiles", "ionization", "instrument", "precursor", "collision_energies"])
        masses = []
        for candidate in fixture["candidates"]:
            smiles = candidate["smiles"]
            key = common.inchikey_from_smiles(smiles)
            if key != candidate["inchikey"] or key in expected:
                raise ValueError(f"Unexpected candidate identity: {candidate}")
            if common.form_from_smi(smiles) != fixture["formula"]:
                raise ValueError(f"Candidate {key} has the wrong formula")
            mass = common.mass_from_smi(smiles) + common.ion2mass[fixture["adduct"]]
            masses.append(mass)
            energies = [f"{common.nce_to_ev(value, mass):.0f}" for value in fixture["collision_energies_nce"]]
            table.writerow(["benchmark", smiles, fixture["adduct"], fixture["instrument"], mass, energies])
            expected[key] = {"smiles": smiles, "collision_energies_ev": energies}
    return expected, common.merge_mz(masses, 20)


def worker(config):
    started = perf_counter()
    import dgl
    import h5py
    import numpy as np
    import pytorch_lightning as pl
    import torch
    from rdkit import rdBase

    from ms_pred import common
    from ms_pred.dag_pred import iceberg_elucidation, predict_smis
    from ms_pred.magma import fragmentation

    if Path(fragmentation.__file__).resolve().parent != Path.cwd() / "src/ms_pred/magma":
        raise RuntimeError("Fragmentation code came from a different checkout")
    if config["backend"] == "rust":
        if fragmentation._RustWlGraph is None:
            raise RuntimeError("Install the optional Rust extension before running this benchmark")

        def unexpected_fallback(*_):
            raise RuntimeError("A benchmark fragment unexpectedly used the Python fallback")

        fragmentation.FragmentEngine._wl_hash_python = unexpected_fallback
    elif hasattr(fragmentation.FragmentEngine, "_wl_hash_python"):
        raise RuntimeError("Python comparison requires the upstream checkout")

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    fixture = json.loads(Path(config["fixture"]).read_text())
    output = Path(config["output"])
    labels = output / "candidates.tsv"
    expected, precursor_mass = prepare_labels(fixture, labels, common)

    gen, inten = config["weights"]
    sys.argv = [PREDICT_SCRIPT, "--dataset-labels", str(labels), "--save-dir", str(output),
                "--gen-checkpoint", gen, "--inten-checkpoint", inten, "--seed", str(SEED),
                "--batch-size", str(config["batch_size"]), "--num-workers", "0", "--sparse-out", "--sparse-k", "100",
                "--adduct-shift", "--max-nodes", "100", "--threshold", "0.0"]
    prediction_start = perf_counter()
    predict_smis.predict()
    ranking_start = perf_counter()
    ranks = {}
    for query in fixture["queries"]:
        ranked = iceberg_elucidation.elucidation_over_candidates(
            str(output), str(ROOT / query["path"]), precursor_mass=precursor_mass,
            nce=True, real_smiles=fixture["reference"]["smiles"], topk=len(expected),
        )
        ranks[query["name"]] = [
            [common.inchikey_from_smiles(smiles), float(distance), bool(is_reference)]
            for smiles, distance, is_reference in ranked
        ]
    write_json(output / "ranks.json", ranks)
    finished = perf_counter()
    write_json(output / "trial.json", {
        "seconds": {
            "setup": prediction_start - started,
            "prediction": ranking_start - prediction_start,
            "ranking": finished - ranking_start,
            "end_to_end": finished - started,
        },
        "inputs": expected,
        "versions": {"python": platform.python_version(), "torch": torch.__version__,
                     "dgl": dgl.__version__, "lightning": pl.__version__, "numpy": np.__version__,
                     "rdkit": rdBase.rdkitVersion, "h5py": h5py.__version__},
    })


def verify_outputs(output, trial, fixture):
    import h5py
    import numpy as np

    digest = hashlib.sha256()
    count = peak_count = 0
    expected = trial["inputs"]
    if set(expected) != {candidate["inchikey"] for candidate in fixture["candidates"]}:
        raise ValueError(f"Incorrect prediction input set in {output}")
    with h5py.File(output / "preds.hdf5", "r") as predictions:
        candidates = predictions[PREDICTION_GROUP]
        if set(candidates) != {f"ikey {key}" for key in expected}:
            raise ValueError(f"Candidate mismatch in {output}")
        for key, values in sorted(expected.items()):
            spectra = candidates[f"ikey {key}"]
            if set(spectra) != {f"collision {ce}" for ce in values["collision_energies_ev"]}:
                raise ValueError(f"Missing/unexpected spectrum for {key} in {output}")
            for ce in sorted(values["collision_energies_ev"]):
                record = spectra[f"collision {ce}"]
                peaks = record["spec"][:]
                fragments = json.loads(record["frag"][0])
                if record.attrs["ikey"] != key or record.attrs["smiles"] != values["smiles"]:
                    raise ValueError(f"Wrong metadata for {key} at {ce} eV")
                if (peaks.ndim != 2 or peaks.shape[1] != 2 or not 0 < len(peaks) <= 100
                        or len(fragments) != len(peaks) or not np.isfinite(peaks).all()):
                    raise ValueError(f"Invalid predictions for {key} at {ce} eV")
                digest.update(json.dumps([key, ce, peaks.dtype.str, peaks.shape, fragments]).encode())
                digest.update(peaks.tobytes())
                count += 1
                peak_count += len(peaks)

    ranks = json.loads((output / "ranks.json").read_text())
    if set(ranks) != {query["name"] for query in fixture["queries"]}:
        raise ValueError(f"Ranking does not cover both experimental queries in {output}")
    for name, ranking in ranks.items():
        if len(ranking) != len(expected) or {row[0] for row in ranking} != set(expected):
            raise ValueError(f"Ranking does not cover every candidate for {name} in {output}")
        if [row[0] for row in ranking if row[2]] != [fixture["reference"]["inchikey"]]:
            raise ValueError(f"Ranking does not identify the reference for {name} in {output}")
    return {"predicted_spectra": count, "exported_peaks": peak_count,
            "prediction_sha256": digest.hexdigest(), "rankings": ranks}


def verify_baseline(checkout):
    def git(*args, cwd=checkout):
        return subprocess.check_output(["git", *args], cwd=cwd)

    if git("rev-parse", "HEAD").decode().strip() != UPSTREAM_COMMIT:
        raise ValueError(f"Baseline must be checked out at {UPSTREAM_COMMIT}")
    if git("diff", "HEAD", "--", "src", ":(exclude)" + PREDICT_SCRIPT):
        raise ValueError("Baseline source is modified outside the shared CPU fix")
    fixed = git("show", f"{CPU_FIX}:{PREDICT_SCRIPT}", cwd=ROOT)
    if (checkout / PREDICT_SCRIPT).read_bytes() != fixed or (ROOT / PREDICT_SCRIPT).read_bytes() != fixed:
        raise ValueError("Apply the same CPU compatibility fix to both checkouts")


def run_benchmark(args):
    upstream = args.upstream_root.resolve()
    verify_baseline(upstream)
    output = args.output_dir.resolve()
    output.mkdir(parents=True)
    fixture = args.fixture.resolve()
    fixture_data = json.loads(fixture.read_text())
    for query in fixture_data["queries"]:
        if sha256_file(ROOT / query["path"]) != query["sha256"]:
            raise ValueError(f"Experimental spectrum differs from the fixture: {query['path']}")
    if args.candidate_count is not None:
        candidates = fixture_data["candidates"]
        if not 2 <= args.candidate_count <= len(candidates):
            raise ValueError("--candidate-count must be between 2 and the fixture size")
        reference_key = fixture_data["reference"]["inchikey"]
        reference = [candidate for candidate in candidates if candidate["inchikey"] == reference_key]
        other = [candidate for candidate in candidates if candidate["inchikey"] != reference_key]
        sample = random.Random(SEED).sample(other, args.candidate_count - 1)
        fixture_data["candidates"] = sorted(reference + sample, key=lambda candidate: candidate["inchikey"])
    trial_fixture = output / "inputs.json"
    write_json(trial_fixture, fixture_data)
    weights = [(args.weights_dir / name).resolve() for name in WEIGHTS]
    for path in weights:
        if sha256_file(path) != WEIGHTS[path.name]:
            raise ValueError(f"Checkpoint does not match the public ICEBERG 2.0 weight: {path}")
    # Replace the caller's PYTHONPATH so each trial loads its own checkout.
    env = dict(os.environ, PYTHONHASHSEED="0", DGLBACKEND="pytorch", CUDA_VISIBLE_DEVICES="",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", MPLBACKEND="Agg")
    env.pop("MS_PRED_DISABLE_RUST", None)
    checkouts = {"python": upstream, "rust": ROOT}
    trials = {"python": [], "rust": []}
    reference_output = None
    for trial_index in range(args.repeats):
        order = ("python", "rust") if trial_index % 2 == 0 else ("rust", "python")
        for backend in order:
            run_dir = output / f"{trial_index + 1:02d}-{backend}"
            run_dir.mkdir()
            config = run_dir / "config.json"
            write_json(config, {"backend": backend, "output": str(run_dir), "fixture": str(trial_fixture),
                                "weights": [str(path) for path in weights], "batch_size": args.batch_size})
            checkout = checkouts[backend]
            env["PYTHONPATH"] = str(checkout / "src")
            with (run_dir / "run.log").open("w") as log:
                result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(config)],
                                        cwd=checkout, env=env, stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f"{backend} trial failed. See {run_dir / 'run.log'}")
            trial = json.loads((run_dir / "trial.json").read_text())
            actual = verify_outputs(run_dir, trial, fixture_data)
            if reference_output is None:
                reference_output = actual
            elif actual != reference_output:
                differences = [key for key in actual if actual[key] != reference_output[key]]
                raise ValueError(f"Parity failed in {run_dir}: {', '.join(differences)}")
            trials[backend].append(trial["seconds"])
            print(f"{run_dir.name}: {trial['seconds']['end_to_end']:.3f} s, outputs match", flush=True)

    medians = {backend: {key: median(row[key] for row in timings) for key in timings[0]}
               for backend, timings in trials.items()}
    write_json(output / "report.json", {
        "baseline_commit": UPSTREAM_COMMIT, "shared_cpu_fix": CPU_FIX,
        "settings": {"threads": 1, "batch_size": args.batch_size, "max_nodes": 100, "sparse_k": 100, "seed": SEED},
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "platform": platform.platform(), "versions": trial["versions"], "checkpoint_sha256": WEIGHTS,
        "candidate_fixture_sha256": sha256_file(fixture),
        "candidate_inchikeys": [candidate["inchikey"] for candidate in fixture_data["candidates"]],
        "queries_sha256": {row["name"]: sha256_file(ROOT / row["path"]) for row in fixture_data["queries"]},
        "trial_seconds": trials, "median_seconds": medians,
        "speedup": medians["python"]["end_to_end"] / medians["rust"]["end_to_end"],
        "parity": reference_output,
    })
    print(output / "report.json")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(json.loads(Path(sys.argv[2]).read_text()))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--weights-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="A new directory for outputs and timing logs")
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--candidate-count", type=int, help="Use the reference plus a fixed sample from the fixture")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1 or args.batch_size < 1:
        parser.error("--repeats and --batch-size must be positive")
    run_benchmark(args)


if __name__ == "__main__":
    main()
