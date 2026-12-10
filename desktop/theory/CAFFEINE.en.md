# How much of caffeine's 20 eV tandem mass spectrum can we calculate by hand?

[中文](CAFFEINE.md) | **English**

Caffeine's molecular formula determines the theoretical $m/z$ of its protonated precursor. A proposed fragment formula likewise gives an expected peak position. Predicting which fragment gives the base peak and how strong the other peaks are requires a model, and a measured spectrum allows us to test its predictions. The original files preserve the numbers for all three steps. [Predicted peak table](../examples/caffeine/predicted-peaks.csv) · [Predicted MGF](../examples/caffeine/predicted-spectrum.mgf) · [MassBank record](../examples/caffeine/massbank-BML00705.txt)

![Mirror spectrum with the ICEBERG caffeine prediction above the baseline and the MassBank measurement below it. Both base peaks fall near m/z 138.066.](../examples/caffeine/spectrum.png)

The model inputs are caffeine, positive $[M+H]^+$, QTOF and 20 eV. D. J. Cuthbertson, S. R. Johnson and B. M. Lange of Washington State University recorded the reference spectrum on an Agilent 6520 QTOF with nitrogen as the collision gas. The product-ion scan spans $m/z$ 100–1000. The mirror plot draws the measurement downward for comparison. Both spectra have positive intensities. [MassBank record BML00705](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705) · [Data credit and license](../THIRD_PARTY.md)

## 1. Calculate the precursor from the formula

The neutral formula is $\mathrm{C_8H_{10}N_4O_2}$. The following monoisotopic masses are those used by the workbench's RDKit version. We carry extra digits through the calculation. The original measurement and exported prediction each have their own reported precision. [Mass table and ion corrections](../../src/ms_pred/common/chem_utils.py) · [Precursor calculation](../predict_iceberg.py)

| Isotope | Atomic mass / u | Atom count | Mass contribution / u |
| --- | ---: | ---: | ---: |
| ¹²C | 12.000000000 | 8 | 96.000000000 |
| ¹H | 1.007825032 | 10 | 10.078250320 |
| ¹⁴N | 14.003074000 | 4 | 56.012296000 |
| ¹⁶O | 15.994914620 | 2 | 31.989829240 |
| **Neutral caffeine** | | | **194.080375560** |

For protonation, the workbench uses the neutral hydrogen atom mass minus the electron mass, $1.007825032-0.00054858=1.007276452$ u. The charge is +1, so

$$
(m/z)_{\mathrm{prec}}=\frac{194.080375560+1.007276452}{1}=195.087652012.
$$

The predicted MGF gives **195.087652** for the precursor. MassBank lists **195.0877** in its precursor metadata and **195.0867** as a residual precursor peak in the product-ion peak list. The peak comparison below uses the latter entry, while the theoretical precursor calculation uses the molecular formula. [Original peak list and precursor fields](../examples/caffeine/massbank-BML00705.txt)

## 2. Test a composition hypothesis for the base peak

The predicted base peak is at **138.06619** and the observed base peak is at **138.0657**. With a single positive charge on both precursor and product, their numerical $m/z$ difference gives the neutral loss in u. Subtracting the predicted base peak from the predicted precursor gives **57.021462012 u**. Subtracting $\mathrm{C_2H_3NO}$ from the precursor ion formula $\mathrm{C_8H_{11}N_4O_2^+}$ leaves $\mathrm{C_6H_8N_3O^+}$. The same isotope masses give

$$
m(\mathrm{C_2H_3NO})=2(12)+3(1.007825032)+14.003074+15.994914620=57.021463716\ \mathrm{u},
$$

$$
(m/z)_{\mathrm{candidate}}=195.087652012-57.021463716=138.066188296.
$$

The candidate ion mass rounds to the exported base peak at five decimal places and conserves both elements and charge. This provides a hypothesis for the **elemental composition of the net neutral loss**. Different structures or successive losses can have that same composition. Assigning the bond cleavages, proton transfers or their sequence would require additional evidence. [Predicted peaks](../examples/caffeine/predicted-peaks.csv) · [Measured peaks](../examples/caffeine/massbank-BML00705.txt)

Let $m_p$ be the predicted position and $m_o$ the observed position. The signed relative error of the base peak is

$$
\delta_{\mathrm{ppm}}=10^6\frac{m_p-m_o}{m_o}
=10^6\frac{138.06619-138.0657}{138.0657}=+3.55\ \mathrm{ppm}.
$$

The positive sign means the predicted peak lies slightly higher in mass. Intensities give a separate test of agreement.

## 3. Compare each measured peak in position and intensity

The prediction contains **284** peaks. Of these, **198** fall in the measured scan range and **86** lie below $m/z$ 100. The measured spectrum lists **14** peaks. Compare only the acquired range and normalize each spectrum's base peak to 100. For example, the measured intensity at $m/z$ 110.0712 is $100\times1973/7595=25.978$ using the raw intensity column. [Acquisition range and raw intensities](../examples/caffeine/massbank-BML00705.txt)

To reproduce the pairing, list every candidate pair satisfying $|m_p-m_o|\leq 0.010$. Take the closest pairs first. Each peak from either spectrum may appear in at most one pair. Break equal differences by the smaller measured $m/z$ and then the smaller predicted $m/z$. Keep the residual precursor peak and all in-range intensities on a linear scale. A dash denotes an unpaired measured peak under this rule. [Peak-matching script](reproduce_caffeine.py)

| Measured $m/z$ | Measured relative intensity | Predicted $m/z$ | Predicted relative intensity | Error / ppm |
| ---: | ---: | ---: | ---: | ---: |
| 109.0403 | 3.871 | 109.03964 | 2.329 | −6.05 |
| 109.0641 | 0.540 | 109.06345 | 2.437 | −5.96 |
| 110.0712 | 25.978 | 110.07127 | 41.380 | +0.64 |
| 110.1050 | 0.513 | — | — | — |
| 110.1684 | 0.513 | — | — | — |
| 111.0550 | 2.265 | 111.05529 | 1.854 | +2.61 |
| 123.0427 | 2.778 | 123.04272 | 13.793 | +0.16 |
| **138.0657** | **100.000** | **138.06619** | **100.000** | **+3.55** |
| 138.0978 | 1.843 | 138.09000 | 0.048 | −56.48 |
| 138.1043 | 1.132 | — | — | — |
| 138.1218 | 1.606 | — | — | — |
| 138.1466 | 0.698 | — | — | — |
| 138.1747 | 1.909 | — | — | — |
| 195.0867 | 25.569 | 195.08765 | 65.953 | +4.87 |

**A close match in position can still have a large intensity error.** At $m/z$ 123.0427 the difference is only **+0.16 ppm**, but the predicted relative intensity is about **5 times** the measured value. Each base peak is 100 by normalization. The informative comparison is which $m/z$ becomes the base peak.

## 4. Summarize the agreement with a score

Let $\mathcal P$ contain all predicted peaks in the scan range, $\mathcal O$ all observed peaks and $\mathcal M$ the matched pairs. For predicted intensity $p_i$ and observed intensity $o_j$, the cosine of the linear intensity vectors is given below. An unmatched peak contributes zero to the numerator but remains in its spectrum's norm.

$$
S=\frac{\sum_{(i,j)\in\mathcal M}p_i o_j}
{\sqrt{\sum_{i\in\mathcal P}p_i^2}\sqrt{\sum_{j\in\mathcal O}o_j^2}}.
$$

Observed-intensity coverage is the sum of the matched observed intensities divided by the sum of all observed intensities. Tightening the matching tolerance shows how removing a weak pair affects coverage and cosine separately.

| Allowed absolute $m/z$ difference | Matched / observed peaks | Matched / in-range predicted peaks | Observed-intensity coverage | Linear cosine |
| ---: | ---: | ---: | ---: | ---: |
| 0.010 | 8 / 14 | 8 / 198 | 96.2340% | 0.937372 |
| 0.001 | 7 / 14 | 7 / 198 | 95.1447% | 0.937365 |

With the tighter window, the observed peak at $m/z$ 138.0978 loses its match. The predicted partner has a relative intensity of only **0.048**, so its contribution to the cosine was small. The score **0.937372** describes this spectrum pair under the specified scan range, tolerance and intensity treatment. Ranking structures for an unknown compound requires a candidate set and the same comparison rule for every candidate. [Matching and scoring implementation](reproduce_caffeine.py)

## Reproduce the comparison

Run this command from the repository root using Python 3.8 or later. The script uses the standard library and reads the included prediction CSV and MassBank record. It prints the mass calculation, all 14 peak comparisons and the scores at both tolerances.

~~~sh
python desktop/theory/reproduce_caffeine.py
~~~

To regenerate the predicted peaks with the model, run the command below after installing the workbench. Its defaults specify caffeine, positive mode, QTOF and 20 eV. [Installation and usage](../README.en.md)

~~~powershell
.\desktop\Run-Prediction.cmd
~~~
