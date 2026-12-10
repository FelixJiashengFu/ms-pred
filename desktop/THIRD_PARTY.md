# Software, models and reference data

## ICEBERG 2.0

The workbench runs the fragment generator and intensity predictor from the Coley Group's `ms-pred` implementation. Its upstream code carries the MIT license, copyright © 2023 Samuel Goldman. The fork's `iceberg-2.0-rust` branch is the base for this desktop release. [Upstream ICEBERG 2.0 code](https://github.com/coleygroup/ms-pred/tree/74b510345015d0df24da9797d26842488931b36c) · [Repository license](../LICENSE)

For research using ICEBERG 2.0, cite Runzhong Wang, Mrunali Manjrekar, Babak Mahjour and colleagues, *Neural spectral prediction for structure annotation with tandem mass spectrometry*, Nature Methods (2026). [Paper and citation details](https://doi.org/10.1038/s41592-026-03376-4)

The Windows installer retrieves the authors' public MassSpecGym-trained checkpoints from their distribution, or accepts local copies verified against the same SHA-256 hashes. The checkpoint files are distributed separately from this repository. Access to checkpoints trained on licensed NIST data follows the authors' process. [Authors' model download and licensing instructions](https://github.com/coleygroup/ms-pred/tree/74b510345015d0df24da9797d26842488931b36c#demo)

## Caffeine reference spectrum

The experimental spectrum is MassBank record **MSBNK-Washington_State_Univ-BML00705**, by **D. J. Cuthbertson, S. R. Johnson and B. M. Lange**, Institute of Biological Chemistry, Washington State University. The record describes protonated caffeine measured by LC-ESI-QTOF at 20 eV. The text record declares CC BY-SA, and the MassBank record page identifies version 4.0 in its dataset metadata. [MassBank record](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705) · [Source text](https://github.com/MassBank/MassBank-data/blob/dev/Washington_State_Univ/MSBNK-Washington_State_Univ-BML00705.txt) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

The workbench scales the measured intensities to a base peak of 100 and displays them below the baseline in mirror plots. The original experimental data and the adapted experimental trace in the example figures and screenshot are provided under CC BY-SA 4.0. The upper trace is an ICEBERG model prediction. [Bundled reference record](examples/caffeine/massbank-BML00705.txt)

## Glass interface

The toolbar and view selector use **Liquid Glass for Web**, copyright © 2026 kwlck, MIT license, at revision `a77866771c280eb3edfc108111a01541db6634dc`. The desktop package contains its locally bundled JavaScript, stylesheet and MIT notice. The component implements Apple-inspired glass in the WebView2 renderer. [Component source](https://github.com/kwlck/liquid-glass-web/tree/a77866771c280eb3edfc108111a01541db6634dc) · [Bundled license](glass/vendor/LICENSE.txt) · [Apple's design overview](https://developer.apple.com/documentation/technologyoverviews/liquid-glass)
