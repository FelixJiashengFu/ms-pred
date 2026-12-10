import pickle
import random

import pytest

from ms_pred.magma import fragmentation
from ms_pred.magma.fragmentation import FragmentEngine


@pytest.fixture
def rust_enabled(monkeypatch):
    pytest.importorskip("ms_pred_wl")
    monkeypatch.delenv("MS_PRED_DISABLE_RUST", raising=False)


@pytest.mark.parametrize(
    "smiles",
    ["[Na+]", "CC(=O)O", "C#CC=C", "c1ccccc1Cl", "C1CC2CCC1C2", "[13CH3]CO.[Na+]"],
)
def test_every_fragment_mask_matches_reference(rust_enabled, monkeypatch, smiles):
    engine = FragmentEngine(smiles)
    masks = range(engine.get_root_frag() + 1)
    expected = [engine._wl_hash_python(mask) for mask in masks]

    def unexpected_fallback(*args):
        pytest.fail("supported fragment was sent to the Python backend")

    monkeypatch.setattr(FragmentEngine, "_wl_hash_python", unexpected_fallback)
    assert [engine.wl_hash(mask) for mask in masks] == expected


def test_isotopic_dummy_atom_matches_reference(rust_enabled):
    engine = FragmentEngine("[1*]C", mol_str_canonicalized=True)
    assert engine.atom_symbols == ["*", "C"]
    for mask in range(engine.get_root_frag() + 1):
        assert engine.wl_hash(mask) == engine._wl_hash_python(mask)


@pytest.mark.parametrize("smiles", ["c1ccc2ccccc2c1", "CCOC(=O)NCCc1ccccc1", "CC(=O)O.[Na+]"])
def test_generated_fragment_graph_matches_reference(rust_enabled, monkeypatch, smiles):
    monkeypatch.setenv("MS_PRED_DISABLE_RUST", "1")
    reference = FragmentEngine(smiles)
    reference.generate_fragments()
    monkeypatch.delenv("MS_PRED_DISABLE_RUST")
    accelerated = FragmentEngine(smiles)
    accelerated.generate_fragments()
    assert list(reference.frag_to_entry) == list(accelerated.frag_to_entry)
    assert reference.frag_to_entry == accelerated.frag_to_entry
    keys = list(reference.frag_to_entry)
    assert reference.export_edges(keys) == accelerated.export_edges(keys)


def test_mask_width_and_pickle(rust_enabled):
    random_source = random.Random(704)
    for size in (64, 65, 128, 129):
        # Use small fragments of a long chain to exercise high bits cheaply.
        engine = FragmentEngine("C" * size, mol_str_canonicalized=True)
        masks = [1 << (size - 1), -1, (1 << (size + 4)) | 1]
        masks.extend(sum(1 << bit for bit in random_source.sample(range(size), 4)) for _ in range(5))
        expected = [engine._wl_hash_python(mask) for mask in masks]
        assert [engine.wl_hash(mask) for mask in masks] == expected
        reopened = pickle.loads(pickle.dumps(engine))
        assert [reopened.wl_hash(mask) for mask in masks] == expected


def test_python_backend_can_be_forced(rust_enabled, monkeypatch):
    monkeypatch.setenv("MS_PRED_DISABLE_RUST", "1")
    engine = fragmentation.FragmentEngine("CCO")
    monkeypatch.setattr(engine, "_wl_hash_python", lambda mask: str(mask))
    assert engine.wl_hash(3) == "3"


def test_legacy_single_atom_hash_without_extension(monkeypatch):
    monkeypatch.setattr(fragmentation, "_RustWlGraph", None)
    engine = FragmentEngine("[Na+]")
    # Golden output from the original iceberg_2.0 implementation.
    assert engine.wl_hash(1) == "7397cbd6c8b7bc47e7279284ba80b0d2c1f1fd8a4d378477f7a8aba3c976b2b7"
