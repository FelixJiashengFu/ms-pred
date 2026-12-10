# From a neutral molecule to a tandem mass spectrum

[中文](PHYSICS-CHEMISTRY.md) | **English**

Neutral caffeine has a monoisotopic mass of about 194.08038 Da. Why does the workbench give *m/z* 195.08765 for its precursor, while the strongest peak in the measured spectrum is at 138.0657? They describe the neutral molecule, its charged precursor and the most intense product ion detected after collisions, respectively. [Original caffeine record](../examples/caffeine/massbank-BML00705.txt)

## 1. How does electrospray charge the molecule?

Electrospray ionization (ESI) uses an electric field between a spray emitter and a counterelectrode to produce charged droplets. Solvent evaporation and ion release produce gas-phase ions. The workbench takes a connected, electrically neutral molecular structure. You select the protonated molecule $[M+H]^+$ in positive mode or the deprotonated molecule $[M-H]^-$ in negative mode. Both carry one unit of charge in magnitude. Functional groups, solvent and acid–base conditions influence where a molecule can gain or lose a proton. Selecting the ion form specifies the precursor for this prediction. [IUPAC mass spectrometry terminology, entry 158](https://publications.iupac.org/pac/pdf/2013/pdf/8507x1515.pdf) · [Input validation and mass calculation](../predict_iceberg.py)

## 2. How do element counts give precursor m/z?

For caffeine with no explicit isotope labels, take the most abundant isotopes ¹²C, ¹H, ¹⁴N and ¹⁶O. If $n_a$ counts the atoms of element $a$ and $m_a$ is the neutral atomic mass of its selected isotope, then $M_0=\sum_a n_a m_a$. The workbench uses RDKit's ExactMolWt for the neutral mass. The values below reproduce the calculation in the packaged version. [RDKit molecular descriptors](https://www.rdkit.org/docs/source/rdkit.Chem.Descriptors.html) · [NIST isotopic masses](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ascii=ascii&isotype=all)

| Isotope | ¹²C | ¹H | ¹⁴N | ¹⁶O |
| --- | ---: | ---: | ---: | ---: |
| Neutral atomic mass / Da | 12.000000000 | 1.007825032 | 14.003074000 | 15.994914620 |

The workbench approximates the mass added by a proton as the neutral hydrogen atom's mass minus the electron mass, neglecting the tiny binding-energy correction. Using the constants in the code gives

$$
\delta_H=(1.007825032-0.00054858)\,\mathrm{Da}=1.007276452\,\mathrm{Da}.
$$

The numerical value of *m/z* is the ion mass in Da divided by the magnitude of its charge number. Both ion forms in the workbench have a denominator of 1. [Mass constants and ion forms](../../src/ms_pred/common/chem_utils.py)

| Molecule and ion | Neutral monoisotopic mass / Da | Calculated precursor m/z |
| --- | --- | --- |
| Caffeine C₈H₁₀N₄O₂, $[M+H]^+$ | $8(12)+10(1.007825032)+4(14.003074)+2(15.99491462)=194.080375560$ | $194.080375560+1.007276452=195.087652012$ |
| Aspirin C₉H₈O₄, $[M-H]^-$ | $9(12)+8(1.007825032)+4(15.99491462)=180.042258736$ | $180.042258736-1.007276452=179.034982284$ |

Natural samples contain several isotopes. Replacing one ¹²C with ¹³C shifts a peak by about $1.003355/\lvert z\rvert$. An abundance-weighted mass gives the mean across a natural population. A specified isotope composition gives one exact mass. The workbench uses this latter quantity for the precursor and omits the natural isotope envelope from its standard output. [How to read the NIST isotope tables](https://physics.nist.gov/PhysRefData/Compositions/notes.html) · [Workbench output](../predict_iceberg.py)

## 3. How much of 20 eV reaches the ion?

In the caffeine QTOF experiment, a quadrupole selects the precursor and sends it into a nitrogen-filled collision cell. Collision-induced dissociation (CID) converts some of the relative translational energy into internal energy. Consider an ion of mass $m_i$ moving at speed $v$ toward a nearly stationary gas molecule of mass $m_g$. The reduced mass $\mu=m_i m_g/(m_i+m_g)$ gives the following energies for one nonrelativistic collision.

$$
E_{\mathrm{lab}}=\tfrac12 m_i v^2,\qquad
E_{\mathrm{cm}}=\tfrac12\mu v^2
=E_{\mathrm{lab}}\frac{m_g}{m_i+m_g}.
$$

Treating the recorded 20 eV as laboratory-frame ion kinetic energy, use approximately 195 Da for protonated caffeine and 28 Da for nitrogen. The center-of-mass relative kinetic energy is $20\times28/(195+28)=2.51$ eV. This is an **upper bound on energy available for conversion in one collision**. The ion's internal energy also depends on its initial state, how energy is partitioned in each collision and subsequent collisions. The panel takes energy in eV. Converting an instrument's normalized collision energy (NCE, %) requires its calibration convention, the precursor mass and the charge. [Laboratory and center-of-mass collision energy](https://pmc.ncbi.nlm.nih.gov/articles/PMC7249026/) · [Caffeine acquisition conditions](../examples/caffeine/massbank-BML00705.txt) · [Thermo Fisher's NCE convention](https://docs.thermofisher.com/r/Orbitrap-Exploris-120-Software-Manual/2075570571v2en-US)

### Why are some products more intense?

Suppose a population of precursors at fixed internal energy $E$ can dissociate through several irreversible first-order channels with rate constants $k_j(E)$. If heating stops and products undergo no further fragmentation, the overall rate is $K=\sum_j k_j$. The precursor count obeys $\mathrm dN/\mathrm dt=-KN$. Integrating the formation of product $j$ up to time $t$ gives

$$
\frac{N_j(t)}{N(0)}=\frac{k_j}{K}\bigl(1-e^{-Kt}\bigr), \qquad K>0.
$$

The expression shows how competing channels and observation time influence product abundances. In an actual collision cell, ions have a distribution of internal energies and products can fragment again. Charge location, hydrogen transfer and rearrangement affect the accessible products. Detection requires a charged product, and transmission and detection efficiencies influence the measured intensity. ICEBERG learns relative intensities from data. Recovering channel-specific rate constants $k_j$ would require separate kinetic measurements. [Experimental and kinetic aspects of small-molecule CID](https://www.sciencedirect.com/science/article/pii/S1044030509004334) · [Tutorial on small-molecule ESI-MS/MS interpretation](https://pmc.ncbi.nlm.nih.gov/articles/PMC6099382/)

## 4. How do instruments obtain m/z?

**A QTOF measures flight time.** A quadrupole selects the precursor, a collision cell produces fragments and a time-of-flight analyzer separates the product ions. In an ideal straight flight path, let $m$ be the ion mass, $q=\lvert z\rvert e$ its charge magnitude, $U$ the accelerating potential difference in magnitude and $L$ the drift length. Neglecting initial kinetic energy and combining $qU=mv^2/2$ with $t=L/v$ gives

$$
t=L\sqrt{\frac{m}{2qU}}.
$$

At the same accelerating potential, flight time increases with $\sqrt{m/q}$. Real instruments calibrate the arrival time against ions of known *m/z* and use ion optics to compensate for initial energy spread. [Agilent's guide to QTOF instrumentation](https://www.agilent.com/en/product/liquid-chromatography-mass-spectrometry-lc-ms/lcms-fundamentals/lcms-instrument-types)

**An Orbitrap measures axial oscillation frequency.** Ions travel around a central electrode and undergo approximately harmonic oscillation along its axis. Let $x$ be the axial displacement and $\kappa$ the magnitude of the effective electric potential curvature. From $m\ddot x=-q\kappa x$, the frequency is

$$
f=\frac{1}{2\pi}\sqrt{\frac{q\kappa}{m}}.
$$

The oscillating ions induce an image current on the electrodes. A Fourier transform converts the signal over time into frequencies, which the instrument converts to *m/z*. The workbench takes QTOF or Orbitrap as an input category and predicts peak positions and intensities directly. Arrival times and image currents are measurements of the actual instrument. [Makarov's original Orbitrap paper](https://doi.org/10.1021/ac991131p) · [Joint prediction model](../../src/ms_pred/dag_pred/joint_model.py)

## 5. What can one spectrum establish?

The caffeine record lists the precursor at *m/z* 195.0877 and its strongest product at *m/z* 138.0657. Both ions carry a single positive charge, so subtracting the two gives a neutral loss of about 57.0220 Da. This constrains the elements the molecule may have lost. Assigning specific bonds, atom connectivity and a hydrogen-transfer sequence requires independent evidence, such as isotope labeling or isolating a product for another fragmentation step. Comparisons across spectra also depend on polarity, collision energy and scan range. The measured record covers *m/z* 100–1000 and therefore gives no evidence about predicted peaks below 100. [Acquisition range and measured peaks](../examples/caffeine/massbank-BML00705.txt) · [Structural interpretation and supporting evidence](https://pmc.ncbi.nlm.nih.gov/articles/PMC6099382/)
