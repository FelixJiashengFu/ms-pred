# ICEBERG 2.0 molecular mass spectrometry workbench

[中文](README.md) | **English**

Predict a tandem mass spectrum (MS/MS) from a molecule's SMILES on Windows. Enter a neutral molecular structure and select the ion form, instrument and collision energy. The workbench uses your CPU to predict peak positions and relative intensities.

In workbench **v1.1.0**, use **中文 / English** in the toolbar to switch languages. **Model guide** opens the guide in the selected language. Once installed, the guide and model predictions work offline. You can also open `desktop\theory\guide.en.html` or `guide.zh.html` in a browser. On GitHub, each guide page links to the same page in the other language.

![Workbench showing the caffeine prediction at 20 eV alongside its measured MassBank spectrum](assets/workbench.en.png)

## Follow a peak through the model

Caffeine's predicted base peak at 20 eV is **m/z 138.06619**. Start with the question you want to answer.

1. [From a neutral molecule to charged fragments](theory/PHYSICS-CHEMISTRY.en.md) covers precursor mass, collision energy, fragmentation and instrument readout.
2. [From a molecular graph to predicted intensities](theory/MODEL.en.md) follows the inputs, computations and outputs of the generator and intensity model.
3. [Trace the two contributions to the base peak](theory/TRACE.en.md) identifies the atom subsets in a live model run.
4. [Recalculate the caffeine comparison from raw files](theory/CAFFEINE.en.md) compares all measured peaks, calculates signed mass errors in ppm and tests the effect of changing the matching tolerance.

## Install and launch

1. Download the complete release archive and extract it to a writable directory. Keep the `src` and `desktop` directories together under the archive root. The workbench branch source ZIP also supports installation. [v1.1.0 release](https://github.com/FelixJiashengFu/ms-pred/releases/tag/workbench-v1.1.0) · [Workbench branch ZIP](https://github.com/FelixJiashengFu/ms-pred/archive/refs/heads/iceberg-2.0-workbench.zip)
2. On **Windows x64**, double-click `desktop\Install.cmd`. Initial installation requires internet access. The installer prepares uv and 64-bit Python 3.11, installs dependencies in the repository's `.venv`, retrieves the two model checkpoints from the authors' public MassSpecGym archive and verifies their SHA-256 hashes. The checkpoints are stored in `models\iceberg-2.0`.
3. Double-click `desktop\Run-Workbench.cmd` to open the workbench and choose your language in the toolbar. The window uses Microsoft Edge WebView2 Runtime. If it is missing, install Microsoft's Evergreen Runtime. [WebView2 downloads](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section)

If you already have `iceberg_dag_gen_msg_best.ckpt` and `iceberg_dag_inten_msg_best.ckpt`, place them together in a directory. Open PowerShell in the **repository root** and substitute that directory for the example path below.

```powershell
.\desktop\Install.cmd -WeightsDirectory "D:\Downloads\ICEBERG-weights"
```

## Predict caffeine's spectrum

Choose **Examples → Caffeine** on the left. Click the molecule to enlarge its structure. Keep `[M+H]+`, `QTOF` and `20 eV`, then click **Run prediction**. A single-threaded Windows CPU run produced a precursor at **m/z 195.08765**, a base peak at **m/z 138.06619** and **284 predicted peaks**. Turn on **Show measured spectrum** to see the corresponding MassBank base peak at **m/z 138.0657** at the same collision energy. [Caffeine example files](examples/caffeine/) · [MassBank record BML00705](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705)

For your own molecule, enter a connected, electrically neutral SMILES. Choose `[M+H]+` or `[M-H]-`, select `QTOF` or `Orbitrap`, and enter the collision energy in eV. You can view the run log or cancel a running prediction. After a run, the peak table is sorted by intensity. **History** restores earlier settings and results.

- **Inspect a peak.** Hover over a peak for its values. Hold Ctrl and scroll the mouse wheel to zoom the interface.
- **Export.** Save a 3600 × 1728 PNG or a scalable SVG image. Choose CSV or MGF for peak data.
- **Find the output.** Choose **Open results folder** from the export menu. Desktop runs are stored under `%LOCALAPPDATA%\ICEBERG-Workbench\runs`. Command-line predictions default to the `predictions` directory under the same application data directory. Set `ICEBERG_DATA_DIR` to use a different application data directory.

## Run a prediction from the command line

From the repository root, run the aspirin example below. A single-threaded Windows CPU run gave a precursor at **m/z 179.03498** and **262 predicted peaks**.

```powershell
.\desktop\Run-Prediction.cmd --name Aspirin --smiles "CC(=O)Oc1ccccc1C(=O)O" --adduct "[M-H]-" --instrument QTOF --energy 25
```

The workbench uses the public ICEBERG 2.0 MassSpecGym checkpoints. The model authors provide access to weights trained on licensed NIST data through their own licensing process. Consult the individual software and data sources when citing the work or reusing the reference spectrum. [Paper](https://doi.org/10.1038/s41592-026-03376-4) · [Upstream model instructions](https://github.com/coleygroup/ms-pred/tree/iceberg_2.0#demo) · [Third-party credits](THIRD_PARTY.md)
