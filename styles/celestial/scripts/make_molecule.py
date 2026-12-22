"""Generate 3D molecule data (atoms + bonds) for CELESTIAL science scenes.

Usage: python3 make_molecule.py <name> "<SMILES>" <out.json> [seed]
Coordinates: RDKit ETKDGv3 multi-conformer embedding (50) + MMFF94 optimisation; the lowest-energy
conformer is kept (e.g. the 4C1 chair for beta-D-glucopyranose). Angstrom, centred at the centroid.
Deterministic for a given RDKit version + seed. Records provenance in the JSON.
"""
import json
import sys

import rdkit
from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

name, smiles, out = sys.argv[1], sys.argv[2], sys.argv[3]
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 42

mol = Chem.AddHs(Chem.MolFromSmiles(smiles))
params = AllChem.ETKDGv3()
params.randomSeed = seed
cids = list(AllChem.EmbedMultipleConfs(mol, numConfs=50, params=params))
assert cids, "embedding failed"
res = AllChem.MMFFOptimizeMoleculeConfs(mol, maxIters=4000)
energies = [(e if conv == 0 else float("inf"), cid) for (conv, e), cid in zip(res, cids)]
best_e, best = min(energies)
assert best_e < float("inf"), "MMFF did not converge"
conf = mol.GetConformer(best)
pts = [conf.GetAtomPosition(i) for i in range(mol.GetNumAtoms())]
cx = sum(p.x for p in pts) / len(pts)
cy = sum(p.y for p in pts) / len(pts)
cz = sum(p.z for p in pts) / len(pts)
atoms = [
    {"el": a.GetSymbol(), "x": round(pts[a.GetIdx()].x - cx, 4), "y": round(pts[a.GetIdx()].y - cy, 4), "z": round(pts[a.GetIdx()].z - cz, 4)}
    for a in mol.GetAtoms()
]
bonds = []
for b in mol.GetBonds():
    order = b.GetBondTypeAsDouble()
    bonds.append({"a": b.GetBeginAtomIdx(), "b": b.GetEndAtomIdx(), "order": order, "aromatic": b.GetIsAromatic()})
data = {
    "name": name,
    "smiles": smiles,
    "formula": rdMolDescriptors.CalcMolFormula(mol),
    "molWeight": round(Descriptors.MolWt(mol), 3),
    "units": "angstrom",
    "provenance": f"RDKit {rdkit.__version__} ETKDGv3 x50 conformers (seed {seed}) + MMFF94; lowest-energy conformer ({best_e:.2f} kcal/mol)",
    "atoms": atoms,
    "bonds": bonds,
}
with open(out, "w") as f:
    json.dump(data, f, indent=1)
from rdkit.Chem import rdMolTransforms as T
for ring in mol.GetRingInfo().AtomRings():
    n = len(ring)
    tors = [round(T.GetDihedralDeg(conf, ring[i], ring[(i + 1) % n], ring[(i + 2) % n], ring[(i + 3) % n]), 1) for i in range(n)]
    print("ring torsions", tors)
print(data["formula"], len(atoms), "atoms", len(bonds), "bonds", f"E={best_e:.2f}")
