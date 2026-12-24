# Mass Spectrum Predictors

[中文](README.md) · **English**

This fork contains molecular tandem mass spectrum predictors, including GLACIER and ICEBERG. [Upstream model collection](https://github.com/coleygroup/ms-pred)

## ICEBERG Workbench v1.2.0 · Windows x64

[Download the workbench ZIP](https://github.com/FelixJiashengFu/ms-pred/releases/download/workbench-v1.2.0/ICEBERG-Workbench-v1.2.0-Windows-x64.zip) · [Release notes and SHA-256](https://github.com/FelixJiashengFu/ms-pred/releases/tag/workbench-v1.2.0) · [Installation and usage](https://github.com/FelixJiashengFu/ms-pred/blob/workbench-v1.2.0/desktop/README.en.md)

Import one measured spectrum, predict up to 100 structures or collision energy settings on the local CPU, and match peaks in Da or ppm. Inspect mass errors on the mirror plot and export rankings, peak tables and an MGF library. The bilingual workbench uses the public ICEBERG 2.0 MassSpecGym weights, downloaded separately during installation.

Choose **Examples → Compare isomers**. All three candidates share a precursor mass and match eight of fourteen measured peaks. Select each name to see how peak intensities affect the ranking.

## From caffeine to a mass spectrum

Adding a proton to caffeine's monoisotopic neutral mass gives a precursor at *m/z* 195.087652. With QTOF and 20 eV as inputs, ICEBERG predicts its strongest peak at **138.06619**. MassBank reports **138.0657**, a difference of **+3.55 ppm**. Two different atom subsets map to this predicted mass. In this calculation they supply **99.73%** and **0.27%** of the peak's model intensity. The measured peak position can be compared directly, while the signal split is a model attribution.

![Caffeine atom subsets contributing to the predicted base peak](https://raw.githubusercontent.com/FelixJiashengFu/ms-pred/iceberg-2.0-workbench/desktop/theory/caffeine-base-peak.svg)

| What would you like to trace? | Read |
| --- | --- |
| Physics and chemistry | [Ionization, mass balance, collision energy and instrument physics](https://github.com/FelixJiashengFu/ms-pred/blob/iceberg-2.0-workbench/desktop/theory/PHYSICS-CHEMISTRY.en.md) |
| The complete model | [Mathematical derivation from molecular input through training and prediction](https://github.com/FelixJiashengFu/ms-pred/blob/iceberg-2.0-workbench/desktop/theory/MODEL.en.md) |
| An actual forward pass | [Atom subsets, fragment scores and intensity contributions](https://github.com/FelixJiashengFu/ms-pred/blob/iceberg-2.0-workbench/desktop/theory/TRACE.en.md) |
| Comparison with experiment | [All 14 measured peaks and a reproducible scoring calculation](https://github.com/FelixJiashengFu/ms-pred/blob/iceberg-2.0-workbench/desktop/theory/CAFFEINE.en.md) |

Choose **中文** or **English** at the top of any workbench guide page. The desktop language control also changes the application labels and remembers your choice. **Model guide** opens the formulas offline. [ICEBERG 2.0 paper](https://www.nature.com/articles/s41592-026-03376-4)
