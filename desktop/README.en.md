# ICEBERG 2.0 molecular mass spectrometry workbench

[中文](README.md) | **English**

Predict a tandem mass spectrum (MS/MS) from a molecule's SMILES on Windows. Enter a neutral molecular structure and select the ion form, instrument and collision energy. The workbench uses your CPU to predict peak positions and relative intensities.

In workbench **v1.2.0**, use **中文 / English** to switch languages. **Model guide** opens the offline guide. Prediction, spectrum matching and candidate ranking run locally using the original ICEBERG 2.0 MassSpecGym weights.

![Workbench showing the caffeine prediction at 20 eV alongside its measured MassBank spectrum](assets/workbench.en.png)

## Follow a peak through the model

Caffeine's predicted base peak at 20 eV is **m/z 138.06619**. Start with the question you want to answer.

1. [From a neutral molecule to charged fragments](theory/PHYSICS-CHEMISTRY.en.md) covers precursor mass, collision energy, fragmentation and instrument readout.
2. [From a molecular graph to predicted intensities](theory/MODEL.en.md) follows the inputs, computations and outputs of the generator and intensity model.
3. [Trace the two contributions to the base peak](theory/TRACE.en.md) identifies the atom subsets in a live model run.
4. [Recalculate the caffeine comparison from raw files](theory/CAFFEINE.en.md) compares all measured peaks, calculates signed mass errors in ppm and tests the effect of changing the matching tolerance.

## Install and launch

1. Extract this version of the workbench or its source archive to a writable directory. Keep `src` and `desktop` together under the archive root. Skip to step 3 if this checkout already has its environment and checkpoints.
2. On **Windows x64**, double-click `desktop\Install.cmd`. Initial installation requires internet access. The installer prepares uv and 64-bit Python 3.11, installs dependencies in the repository's `.venv`, retrieves the two model checkpoints from the authors' public MassSpecGym archive and verifies their SHA-256 hashes. The checkpoints are stored in `models\iceberg-2.0`.
3. Double-click `desktop\Run-Workbench.cmd` to open the workbench and choose your language in the toolbar. The window uses Microsoft Edge WebView2 Runtime. If it is missing, install Microsoft's Evergreen Runtime. [WebView2 downloads](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section)

If you already have `iceberg_dag_gen_msg_best.ckpt` and `iceberg_dag_inten_msg_best.ckpt`, place them together in a directory. Open PowerShell in the **repository root** and substitute that directory for the example path below.

```powershell
.\desktop\Install.cmd -WeightsDirectory "D:\Downloads\ICEBERG-weights"
```

## Predict caffeine's spectrum

Choose **Examples → Caffeine** on the left. Click the molecule to enlarge its structure. Keep `[M+H]+`, `QTOF` and `20 eV`, then click **Run prediction**. A single-threaded Windows CPU run produced a precursor at **m/z 195.08765**, a base peak at **m/z 138.06619** and **284 predicted peaks**. Turn on **Measured** to see the corresponding MassBank base peak at **m/z 138.0657** at the same collision energy. [Caffeine example files](examples/caffeine/) · [MassBank record BML00705](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705)

For your own molecule, enter a connected, electrically neutral SMILES. Choose `[M+H]+` or `[M-H]-`, select `QTOF` or `Orbitrap`, and enter the collision energy in eV. You can view the run log or cancel a running prediction. After a run, the peak table is sorted by intensity. **History** restores earlier settings and results.

- **Inspect a peak.** Hover over a peak for its values. Hold Ctrl and scroll the mouse wheel to zoom the interface.
- **Export.** Save a 3600 × 1728 PNG or a scalable SVG image. Choose CSV or MGF for peak data.
- **Find the output.** Choose **Open results folder** from the export menu. Desktop runs are stored under `%LOCALAPPDATA%\ICEBERG-Workbench\runs`. Command-line predictions default to the `predictions` directory under the same application data directory. Set `ICEBERG_DATA_DIR` to use a different application data directory.

## Rank several predictions against one spectrum

1. Try **Examples → Compare isomers**. These three saved CPU predictions share a neutral monoisotopic mass of 194.080376 Da and the same protonated QTOF settings at 20 eV. [Input CSV](examples/isomers.csv) · [Prediction summary](examples/isomers/summary.csv)
2. Select a name in **Batch** to inspect it. The upper blue trace is predicted, the lower orange trace is measured. Drag horizontally to zoom. Double-click or press 0 to reset. Use the arrow keys to browse peaks and + or − to zoom. **Matches** can filter unpaired peaks. Select an m/z to locate it on the plot.
3. **Import spectrum** accepts one MGF block, MSP entry, MassBank text record or two-column m/z and intensity table (CSV, TSV or spaces). Use UTF-8, up to 2 MiB and 20,000 peaks. Duplicate masses are summed and zero-intensity peaks are discarded. An imported spectrum stays pinned across predictions and history until you choose **Use auto** or close the app.
4. **Predict from CSV** accepts [1–100 rows](examples/batch.csv), up to 1 MiB in the GUI. Only `smiles` is required. Default settings are `[M+H]+`, QTOF and 20 eV. For a single molecule enter `10,20,40` under collision energy. The model loads once and predicts each spectrum separately. History restores the batch.
5. **Export** saves peak matches or ranking as CSV, the complete batch library as MGF, or a JSON report containing the selected structure, settings, both peak lists, matches and batch summary. Check the data before sharing. PNG and SVG show the full m/z range and respect the measured trace switch.

### Interpreting the scores

Choose Da or ppm and select **Apply**. Ppm uses measured m/z as the denominator. Eligible pairs include the tolerance boundary and are taken by ascending absolute mass difference, using each peak once. Both spectra are scored inside the recorded scan window if supplied, otherwise over the full range. Zooming does not affect scores. Linear cosine divides the matched dot product by both full in-window L₂ norms. Coverage is the fraction of measured intensity assigned to pairs.

Rows sort by descending cosine, then coverage and input order. A conflicting charge or a known precursor difference above 0.05 Da excludes a row from ranking. You can still inspect its spectrum. This screening rule is independent of fragment tolerance. Missing metadata disables that check. Verify instrument, energy and adduct separately. A ranking is limited to the candidates supplied and gives no identification probability.

| Against caffeine BML00705 at 0.01 Da | Base m/z | Pairs | Cosine |
| --- | ---: | ---: | ---: |
| Caffeine, 20 eV | 138.06619 | 8/14 | 0.937372 |
| Isomer B, 20 eV | 138.06619 | 8/14 | 0.868326 |
| Isomer A, 20 eV | 124.05054 | 8/14 | 0.159875 |

Only caffeine has a measured spectrum here. A and B are constructed candidates. A separate caffeine sweep at 10, 20 and 40 eV scored 0.517640, 0.937372 and 0.835559 against the same **20 eV** measurement.

## Reproduce from the repository root

Scoring existing results requires only the Python 3.11+ standard library. Use new output directories.

```powershell
python desktop\compare_spectra.py
python desktop\compare_spectra.py desktop\examples\isomers --measured desktop\examples\caffeine\massbank-BML00705.txt --output-dir .\scores
.\desktop\Run-Prediction.cmd --energies "10,20,40" --output-dir .\sweep
.\desktop\Run-Prediction.cmd --batch desktop\examples\isomers.csv --output-dir .\candidates
python desktop\compare_spectra.py .\candidates --measured desktop\examples\caffeine\massbank-BML00705.txt --unit ppm --tolerance 10 --output-dir .\scores-ppm
```

Batch output contains numbered run folders in input order, `summary.csv` and `library.mgf`. Scoring writes `ranking.csv`, `matches.csv` and `report.json`. The CLI selects the top-ranked candidate, or the first excluded row with a mismatch flag if none qualify.

From the repository root, run the aspirin example below. A single-threaded Windows CPU run gave a precursor at **m/z 179.03498** and **262 predicted peaks**.

```powershell
.\desktop\Run-Prediction.cmd --name Aspirin --smiles "CC(=O)Oc1ccccc1C(=O)O" --adduct "[M-H]-" --instrument QTOF --energy 25
```

## Developer checks

Run `python -m unittest discover -s desktop/tests` from the repository root for offline parsing, scoring, ranking, batch and export checks. After installation, `.\.venv\Scripts\python.exe desktop\tests\smoke_windows.py --inference` exercises WebView2 and real CPU inference in a temporary data directory on Windows, with export destinations selected automatically.

The workbench uses the public ICEBERG 2.0 MassSpecGym checkpoints. The model authors provide access to weights trained on licensed NIST data through their own licensing process. Consult the individual software and data sources when citing the work or reusing the reference spectrum. [Paper](https://doi.org/10.1038/s41592-026-03376-4) · [Upstream model instructions](https://github.com/coleygroup/ms-pred/tree/iceberg_2.0#demo) · [Third-party credits](THIRD_PARTY.md)
