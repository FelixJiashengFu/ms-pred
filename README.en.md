# ICEBERG 2.0 Workbench

[中文](README.md) · **English**

**Workbench 1.2.0** compares your measured tandem mass spectrum with ICEBERG 2.0 predictions from the public MassSpecGym checkpoints. Run a collision energy sweep or up to 100 local CPU predictions from a CSV. Import an MGF, MSP, MassBank record or peak list, then inspect matched fragments and rank the candidates. [Installation and usage](desktop/README.en.md) · [Candidate CSV](desktop/examples/isomers.csv)

Choose **Examples → Compare isomers** to open three saved predictions for C₈H₁₀N₄O₂. All three match eight of the same fourteen measured peaks at 0.01 Da. Their intensity patterns give different cosine scores, with caffeine at 0.937372, isomer B at 0.868326 and isomer A at 0.159875. This small example illustrates candidate ranking. It cannot establish identification accuracy on new queries.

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
