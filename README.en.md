# ICEBERG 2.0 Workbench

[中文](README.md) · **English**

This Windows workbench predicts a tandem mass spectrum from a molecular structure using the public MassSpecGym checkpoints. Enter a neutral molecule as SMILES, select the ion, instrument and collision energy, then run the prediction on the local CPU. The toolbar lets you switch between English and Chinese and open the offline model guide. [Download for Windows](https://github.com/FelixJiashengFu/ms-pred/releases/tag/workbench-v1.1.0) · [Installation and usage](desktop/README.en.md)

## How does a peak arise?

The monoisotopic neutral mass of caffeine, $\mathrm{C_8H_{10}N_4O_2}$, is 194.080376 u. Adding a proton gives a precursor at *m/z* 195.087652. Under the QTOF, 20 eV setting, ICEBERG predicts a base peak at **138.06619**. The measured MassBank base peak is **138.0657**, a signed difference of **+3.55 ppm**. The predicted intensity at this mass comes from two distinct atom subsets with the same elemental composition. [Measured spectrum](desktop/examples/caffeine/massbank-BML00705.txt)

![Two atom subsets that contribute to the predicted caffeine base peak](desktop/theory/caffeine-base-peak.svg)

| Question | Guide |
| --- | --- |
| How does an instrument measure a fragment ion? | [Ionization, collision energetics, kinetics, QTOF and Orbitrap](desktop/theory/PHYSICS-CHEMISTRY.en.md) |
| How do structure and conditions become a spectrum? | [End-to-end mathematical derivation of ICEBERG-Generate and ICEBERG-Score](desktop/theory/MODEL.en.md) |
| Which atoms contributed to the base peak? | [An actual prediction traced to two atom subsets](desktop/theory/TRACE.en.md) |
| How well do the spectra agree? | [All 14 measured peaks, mass errors, coverage, cosine and code](desktop/theory/CAFFEINE.en.md) |

Identifying an unknown also requires a set of candidate structures and an experimental spectrum. Researchers predict a spectrum for each candidate and rank the candidates by similarity. For the NIST’20 protonated-molecule retrieval subset, the paper reports 40% top-1 and 92% top-10 accuracy. These statistics describe rankings across multiple queries. [Research article](https://www.nature.com/articles/s41592-026-03376-4) · [Upstream models and optional Rust acceleration](README.md#optional-rust-acceleration-for-iceberg-20)
