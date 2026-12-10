# Trace the two contributions to caffeine's base peak

[中文](TRACE.md) | **English**

**Which atoms contribute to the predicted peak at m/z 138.06619?** For protonated caffeine $[M+H]^+$ at 20 eV on a QTOF, the workbench's two public MassSpecGym checkpoints retained **99 fragment graph nodes**. The resulting spectrum contained **284 distinct positive-intensity peak positions**. At the strongest peak, the joint model returned two different sets of atoms. The drawings highlight those sets on the same caffeine structure. [Joint model output](../../src/ms_pred/dag_pred/joint_model.py) · [Reproduction script](trace_base_peak.py)

![Two caffeine atom subsets. The left drawing retains atoms 2 through 11 and the right drawing retains atoms 0 through 9.](caffeine-base-peak.svg)

Teal marks the retained atoms and bonds between them. The small numbers are zero-based atom indices in the standardized SMILES. The same numbering applies to both drawings. The integer `mask` encodes the atom set. Bit $j$ is 1 when the model retains atom $j$. The drawings use the parent molecule's bond and atom labels to identify each location. Assigning the proton position, electron rearrangement and final bond orders of an actual product ion requires more chemical evidence.

## 1. Why do the two subgraphs fall at the same peak position?

The mask on the left is $4092=\sum_{j=2}^{11}2^j$, and the mask on the right is $1023=\sum_{j=0}^{9}2^j$. The retained atoms occupy different positions in caffeine. Counting the hydrogens inherited by the model gives the same base formula $\mathrm{C_6H_7N_3O}$ for both sets and a mass of 137.058911844 u. In the protonated channel, both are compatible with the same singly charged peak position.

$$
137.058911844+1.007276452=138.066188296
\quad\longrightarrow\quad m/z\ 138.06619 .
$$

Element counts explain the equal masses. The weights assigned to the two subgraphs come from the same neural network prediction. The workbench merges peak positions rounded to five decimal places, so several contributions can enter one exported peak. [Mass channel construction](../../src/ms_pred/dag_pred/dag_data.py) · [Workbench peak merger](../predict_iceberg.py)

## 2. How much intensity does the model assign to each subgraph?

| Base peak source | Generation depth | Generation path score `prob_gen` | Model intensity at this peak before normalization | Share of this peak's total intensity |
| --- | ---: | ---: | ---: | ---: |
| Subgraph 4092 | 2 | 0.739459 | 0.65227842 | 99.73% |
| Subgraph 1023 | 2 | 0.660213 | 0.00175434 | 0.27% |

The generator uses path scores to select candidate subgraphs. The intensity model then predicts their signals. For example, the subgraph in the second row has a generation score of 0.660213 and contributes only 0.27% of the predicted signal at this peak. The two intensities sum to approximately **0.65403276**. Base-peak normalization gives **100** in the exported table. Under the same conditions, the measured MassBank base peak is **138.0657**. Its position supports the mass assignment. A single routine MS/MS measurement cannot resolve those two model fractions for products of equal mass. [Model mathematics](MODEL.en.md) · [Original predicted peaks](../examples/caffeine/predicted-peaks.csv) · [Compare each measured peak](CAFFEINE.en.md)

## 3. Reproduce the inference

After installing the workbench from the branch or release that includes this page, run the command below from the repository root. The script predicts the spectrum using the standardized structure and acquisition settings, then runs the generator again to retrieve its node records. It prints the node count, base peak, atom indices, generation scores, intensity contributions and fractions. Append `--figure caffeine-base-peak.svg` to reproduce the drawing as well. [Installation](../README.en.md) · [Script source](trace_base_peak.py)

```powershell
.\.venv\Scripts\python.exe .\desktop\theory\trace_base_peak.py
```
