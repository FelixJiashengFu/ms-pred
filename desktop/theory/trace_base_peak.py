"""Replay the caffeine prediction and report which atom subsets contribute to its base peak."""

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from predict_iceberg import CAFFEINE, MODELS  # also loads the workbench source and model settings

import torch
from rdkit import Chem
from rdkit.Chem import Descriptors, rdDepictor
from rdkit.Chem.Draw import rdMolDraw2D
from ms_pred import common
from ms_pred.dag_pred.joint_model import JointModel


def draw_candidates(molecule, contributions, total, path):
    rdDepictor.Compute2DCoords(molecule)
    legends, atom_lists, bond_lists = [], [], []
    atom_colors, bond_colors = [], []
    for mask, intensity in contributions:
        atoms = [atom.GetIdx() for atom in molecule.GetAtoms() if mask & (1 << atom.GetIdx())]
        bonds = [bond.GetIdx() for bond in molecule.GetBonds()
                 if bond.GetBeginAtomIdx() in atoms and bond.GetEndAtomIdx() in atoms]
        legends.append(f"mask {mask}   |   {100 * intensity / total:.2f}%")
        atom_lists.append(atoms)
        bond_lists.append(bonds)
        color = (0.47, 0.83, 0.77)
        atom_colors.append(dict.fromkeys(atoms, color))
        bond_colors.append(dict.fromkeys(bonds, color))
    panel_width = 440
    drawer = rdMolDraw2D.MolDraw2DSVG(panel_width * len(legends), 310, panel_width, 310)
    options = drawer.drawOptions()
    options.addAtomIndices = True
    options.legendFontSize = 20
    drawer.DrawMolecules([molecule] * len(legends), legends=legends,
                         highlightAtoms=atom_lists, highlightBonds=bond_lists,
                         highlightAtomColors=atom_colors, highlightBondColors=bond_colors)
    drawer.FinishDrawing()
    path.write_text(drawer.GetDrawingText(), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path, help="Also write a labeled molecule diagram as SVG.")
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.manual_seed(42)
    model = JointModel.from_checkpoints(
        str(MODELS / "iceberg_dag_gen_msg_best.ckpt"),
        str(MODELS / "iceberg_dag_inten_msg_best.ckpt"),
    )
    # Use the same standardized atom order as JointModel.predict_mol.
    canonical = common.smiles_from_inchi(common.inchi_from_smiles(common.rm_stereo(CAFFEINE)))
    molecule = Chem.MolFromSmiles(canonical)
    precursor = Descriptors.ExactMolWt(molecule) + common.ion2mass["[M+H]+"]
    settings = dict(collision_eng=20, precursor_mz=precursor, adduct="[M+H]+",
                    instrument="QTOF", device="cpu", threshold=0.0, max_nodes=100)
    with torch.inference_mode():
        result = model.predict_mol(canonical, canonical_root_smi=True, adduct_shift=True, **settings)
        # The joint output gives a mask for each channel. Replay generation to read its node records.
        nodes = model.gen_model_obj.predict_mol(canonical, canonical_root_smi=True, **settings)
    node_by_mask = {node["frag"]: node for node in nodes.values()}
    by_mass = defaultdict(lambda: defaultdict(float))
    for (mz, intensity), mask in zip(result["spec"].tolist(), result["frag"], strict=True):
        if mz > 0 and intensity > 0:
            by_mass[round(mz, 5)][mask] += intensity
    base_mz = max(by_mass, key=lambda mass: sum(by_mass[mass].values()))
    contributions = sorted(by_mass[base_mz].items(), key=lambda item: -item[1])
    total = sum(intensity for _, intensity in contributions)
    print(f"{canonical} | [M+H]+ | QTOF | 20 eV")
    print(f"{len(nodes)} fragment nodes | {len(by_mass)} peaks | base peak {base_mz:.5f} | total {total:.8f}")
    for mask, intensity in contributions:
        node = node_by_mask[mask]
        atoms = [atom.GetIdx() for atom in molecule.GetAtoms() if mask & (1 << atom.GetIdx())]
        print(f"mask={mask} | atoms={atoms} | form={node['form']} | depth={node['tree_depth']} | "
              f"prob_gen={node['prob_gen']:.6f} | intensity={intensity:.8f} | share={100 * intensity / total:.2f}%")
    if args.figure:
        draw_candidates(molecule, contributions, total, args.figure)


if __name__ == "__main__":
    main()
