#  Mass Spectrum Predictor

## Windows desktop workbench for ICEBERG 2.0

ICEBERG Workbench runs local CPU predictions from SMILES and displays the
fragment spectrum alongside its peak table. The Chinese Windows interface
includes a vector molecule viewer, run history and PNG, SVG, CSV and MGF export.

[下载 Windows 工作台](https://github.com/FelixJiashengFu/ms-pred/releases/tag/workbench-v1.0.0) · [安装与使用说明](desktop/README.md)

![ICEBERG Workbench showing the caffeine spectrum](desktop/assets/workbench.png)

### 一个质谱峰是怎样算出来的？

以咖啡因为例，分子式 $\mathrm{C_8H_{10}N_4O_2}$ 给出中性单同位素质量 $194.080376$ u。加一个质子后，单电荷前体的 $m/z$ 为 $195.087652$。给定 QTOF、20 eV，ICEBERG 生成一组候选碎片，再估计各个质量通道的强度。最强预测峰在 **138.06619**，同条件 MassBank 实测基峰在 **138.0657**，相差 **+3.55 ppm**。这个差值衡量峰位的吻合程度；碎片的结构归属还要结合其他证据。

| 想弄清的问题 | 可以看到什么 |
| --- | --- |
| 为什么离子有这个质量，又怎样被仪器测到？ | [从电喷雾、碰撞活化到 QTOF 与 Orbitrap 的读数](desktop/theory/PHYSICS-CHEMISTRY.md) |
| 神经网络从分子结构学到了什么？ | [从分子图、断裂位点和氢迁移到相对强度的数学推导](desktop/theory/MODEL.md) |
| 预测基峰究竟由哪些候选碎片贡献？ | [查看一次实际模型运行的中间结果](desktop/theory/TRACE.md) |
| 怎样自己检验预测与实测有多接近？ | [咖啡因逐峰对照、质量误差、覆盖率、余弦相似度与复算脚本](desktop/theory/CAFFEINE.md) |

论文中的未知物鉴定还需要候选结构集。对每个候选结构预测一张谱，再按与同一张实测谱的相似度排序。桌面工作台提供的是其中的单结构预测步骤。在论文的 NIST’20 质子化分子检索评估中，正确结构排名第一的比例为 40%，进入前十的比例为 92%。这两个比例统计的是许多查询的排名表现。评价咖啡因这一次结果，仍要看它的谱峰证据和备选结构。[原始论文](https://www.nature.com/articles/s41592-026-03376-4) · [咖啡因实测记录](desktop/examples/caffeine/massbank-BML00705.txt)

[![ICEBERG-WebUI](iceberg_teaser.png)](http://iceberg-ms.mit.edu/)

**Update 4/4/2026:** You can run ICEBERG structural elucidation easily at http://iceberg-ms.mit.edu/! By inputting the chemical formula and your experimental spectrum, the WebUI will rank it against all candidates from PubChem. No GPU is required.

## Optional Rust acceleration for ICEBERG 2.0

This branch is based on upstream ICEBERG 2.0 commit
[`74b5103`](https://github.com/coleygroup/ms-pred/commit/74b510345015d0df24da9797d26842488931b36c).
The optional extension accelerates the CPU graph hash called by
`FragmentEngine.wl_hash` while generating fragments. It reproduces the
upstream 2.0 output byte for byte by deriving each present atom's new label
from the original labels. The Python loop repeats that calculation without
feeding the new labels into the next pass.

With the upstream Python environment active and Rust/Cargo available, run
the following command from the repository root.

```sh
python -m pip install ./native/iceberg_wl
```

The existing ICEBERG entry points use the extension when installed. The
Python backend is used if the extension is absent, the molecule has more
than 128 atoms, or the mask is outside the native input range. Set
`MS_PRED_DISABLE_RUST=1` to force the Python backend.

Run the parity tests and benchmark from the repository root. The test command
requires `pytest` in the active Python environment.

```sh
PYTHONPATH=src python -m pytest -q tests/test_rust_wl.py
PYTHONHASHSEED=0 PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python benchmarks/benchmark_rust_wl.py --depth 3 --repeats 7
```

The benchmark uses a fixed, atom-count-stratified sample of real MassSpecGym
structures already shipped in this repository. It verifies hash strings and
fragment graph records against the Python backend for every run. Hash timings
reuse prepared molecule graphs and replay fragment masks observed in Python.
Fragment graph timings include RDKit preprocessing, graph initialization and
fragment generation. Both workloads exclude neural-network inference, spectral
ranking and model loading.

On one AMD EPYC 9V74 CPU thread with CPython 3.8.20 and RDKit 2022.09.5,
seven interleaved trials on 12 structures (9–28 atoms) at depth three gave
the following median wall-clock times. Each trial covered 27,288 hash calls
and 5,371 fragment graph nodes. These timings include the effect of skipping
redundant work in the upstream hash loop.

| Workload | Python | Rust enabled | Speedup |
| --- | ---: | ---: | ---: |
| Fragment hash replay | 1.725 s | 0.131 s | 13.12× |
| Fragment graph generation | 2.187 s | 0.520 s | 4.21× |

### End-to-end CPU inference benchmark

This benchmark pairs the official ICEBERG 2.0 MassSpecGym generator and intensity
checkpoints with experimental Orbitrap MS/MS from a cerebrospinal fluid sample
and the corresponding GABA-arginine standard. As in the upstream notebook, it
converts five normalized collision energies (10, 20, 30, 40 and 50) to eV.
[`csf_unknown.ms`](data/exp_specs/clinical/csf_unknown.ms) · [`gaba_arg_standard.ms`](data/exp_specs/clinical/gaba_arg_standard.ms) ·
[Upstream notebook](notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb)

The candidate fixture contains 60 distinct structures with formula C10H21N5O3.
The timed subset uses the reference structure plus seven other candidates sampled
with seed 42. Both queries reuse each trial's predictions for those candidates.
[Candidate fixture](benchmarks/data/csf_c10h21n5o3.json) · [Paper's frozen PubChem mapping](https://doi.org/10.5281/zenodo.15529765)

Each trial starts a fresh process. The timed interval covers library imports,
candidate preprocessing, both checkpoint loads, fragment generation, intensity
prediction, HDF5 output, and ranking both experimental spectra by entropy distance.
The script verifies the candidate and energy coverage and compares the exported
m/z values, intensities, fragment identifiers, complete candidate order and scores
after timing. The Python baseline is the upstream 2.0 checkout with the same CPU
device compatibility fix applied to both checkouts. Trials alternate which
backend goes first, using one CPU thread, a batch size of eight and a limit of
100 fragment nodes and 100 exported peaks per prediction. The native hash
implementation is from commit `99af933`.

#### Measured results

Three paired runs on one AMD EPYC 9V74 CPU core, using PyTorch 1.9.1+cpu and
DGL 0.8.2, gave these median wall-clock times.

| Timed stage | Upstream Python | Rust enabled |
| --- | ---: | ---: |
| Complete workflow | 64.082 s | 63.295 s |
| Checkpoint loading, prediction and HDF5 output | 61.398 s | 60.797 s |

The median end-to-end ratio was **1.012×** (1.2% lower latency). The paired
differences ranged from 0.002 to 1.369 seconds, so the measured differences
are too small and variable to establish a reliable end-to-end speedup.

All six runs produced byte-identical m/z and intensity arrays and the same
fragment identifiers for all 4,000 exported peak entries across 40 predictions.
Each query's full eight-candidate ranking and entropy scores matched exactly.
The reference GABA-arginine structure ranked first in both queries, with entropy
distances of 0.508695 for the CSF sample and 0.481223 for the standard.
[Per-trial timings, prediction digest and full rankings](benchmarks/reports/iceberg-2.0-cpu.json)

#### Reproduce on Linux x86-64

From this branch, use `uv`, Cargo, `curl`, `tar` and `unzip` to set up the pinned
CPU environment. The measured build used CPython 3.8.20 and Rust 1.100.1.

```sh
uv venv --python 3.8.20 .venv
uv pip install --python .venv/bin/python -r benchmarks/requirements-iceberg-cpu.txt
dgl_archive=.venv/dgl-0.8.2-py38_0.tar.bz2
curl -fL https://conda.anaconda.org/dglteam/linux-64/dgl-0.8.2-py38_0.tar.bz2 -o "$dgl_archive"
printf '%s  %s\n' 9b6958c70d6253d2cca3cef2fcef8bd46521ac02c7d668df7500c145e35b9430 "$dgl_archive" | sha256sum -c -
tar -xjf "$dgl_archive" -C .venv lib/python3.8/site-packages/dgl lib/python3.8/site-packages/dgl-0.8.2-py3.8.egg-info
uv pip install --python .venv/bin/python ./native/iceberg_wl
```

Download the weights from the upstream 2.0 README and prepare the Python baseline.
The benchmark checks the SHA-256 of both checkpoints before loading them.

```sh
bench_dir=$(mktemp -d)
curl -fL 'https://www.dropbox.com/scl/fo/d73o0o4u5ymr9ubtp3m7j/AL4r7e3p9ElV0ewBwDCScbM?rlkey=tr99zkzy208ol8aw0pfsdsf5v&dl=1' -o "$bench_dir/weights.zip"
unzip "$bench_dir/weights.zip" iceberg_dag_gen_msg_best.ckpt iceberg_dag_inten_msg_best.ckpt -d "$bench_dir/weights"
git worktree add --detach "$bench_dir/upstream" 74b510345015d0df24da9797d26842488931b36c
git show --format= ec04eadf53028a6104e220fa976f4da1f3e985ea -- src/ms_pred/dag_pred/predict_smis.py | git -C "$bench_dir/upstream" apply
```

Use a CPU in the current affinity set (`taskset -pc $$`). The command below
uses CPU 2, the core used for these measurements. Omit `--candidate-count 8`
to run the full 60-candidate fixture. The output directory contains `report.json`,
the predictions and ranking from each trial, and the logs.

```sh
taskset -c 2 .venv/bin/python benchmarks/benchmark_iceberg_inference.py \
  --upstream-root "$bench_dir/upstream" --weights-dir "$bench_dir/weights" \
  --output-dir "$bench_dir/run" --candidate-count 8 --repeats 3
```

------------

This repository contains implementations for the following spectrum simulator models predicting molecular tandem mass spectra from molecules: 

- 🧊 ICEBERG 2.0 🧊️: [Inferring CID by Estimating Breakage Events and Reconstructing their Graphs](http://arxiv.org/abs/2304.13136) and [Neural Spectral Prediction for Structure Elucidation with Tandem Mass Spectrometry](https://www.biorxiv.org/content/10.1101/2025.05.28.656653v1)
- 🏃‍ MARASON 🏃‍: [Neural Graph Matching Improves Retrieval Augmented Generation in Molecular Machine Learning](https://arxiv.org/html/2502.17874)
- 🧣 SCARF 🧣: [Subformula Classification for Autoregressively Reconstructing Fragmentations](https://arxiv.org/abs/2303.06470)

ICEBERG predicts spectra at the level of molecular fragments, whereas SCARF predicts spectra at the level of chemical formula. In order to fairly compare various spectra models, we implement a number of baselines and alternative models using equivalent settings across models (i.e., same covariates, hyperparameter sweeps for each, etc.):
 
1. *NEIMS* using both FFN and GNN encoders from [Rapid prediction of electron–ionization mass spectrometry using neural networks](https://pubs.acs.org/doi/full/10.1021/acscentsci.9b00085)    
2. *MassFormer* from [MassFormer: Tandem Mass Spectrum Prediction for Small Molecules using Graph Transformers](https://arxiv.org/abs/2111.04824)  
3. *3DMolMS* from [3DMolMS: Prediction of Tandem Mass Spectra from Three Dimensional Molecular Conformations](https://www.biorxiv.org/content/10.1101/2023.03.15.532823v1)  
4. *GrAFF-MS* from [Efficiently predicting high resolution mass spectra with graph neural networks](https://arxiv.org/pdf/2301.11419.pdf)
5. *CFM-ID* from [CFM-ID 4.0: More Accurate ESI-MS/MS Spectral Prediction and Compound Identification](https://pubs.acs.org/doi/10.1021/acs.analchem.1c01465) (not retrained; instructions for running are provided)


Contributors: Sam Goldman, Runzhong Wang, Rui-Xi Wang, Mrunali Manjrekar, John Bradshaw, Janet Li, Jiayi Xin, Connor W. Coley


![Model graphic](github_teaser.png)

## Contents


1. [Install](#setup)  
2. [Demo](#demo)
3. [Data](#data)
4. [Experiments](#experiments)    
5. [Analysis](#analysis)    
6. [Structural elucidation](#elucidation)    
7. [Citation](#citation)    


## Install & setup <a name="setup"></a>

Install and set up the conda environment using [mamba](https://mamba.readthedocs.io/en/latest/):

```
mamba env create -f environment.yml
mamba activate ms-gen
pip install -r requirements.txt
python3 setup.py develop
```
Installation will take ~5 minutes.

Note: if you are not using GPU, please comment the CUDA-based packages in ``envorinment.yaml``.

## Demo <a name="demo"></a>
To easily get started, you can run ICEBERG structural elucidation at the WebUI: http://iceberg-ms.mit.edu/

If you want more flexibility by doing some coding, a demo of how to use mass spectrum predictors (ICEBERG as an example) for structural elucidation campaigns can be found at [``notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb``](notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb).

Please go through the following prerequisites to run the demo:
* Clone the repository ``git clone https://github.com/coleygroup/ms-pred.git``.
* Start a jupyter notebook server (by ``jupyter notebook``), and navigate to ``notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb`` in the web UI.
* Get pretrained ICEBERG model weights.
    * You can either train the model by yourself (following instructions below);
    * Or if you have an NSIT'20 license (or newer), you can [email the maintainer with a proof of license](mailto:runzhong@mit.edu?subject=Inquiry%20of%20pretrianed%20ICEBERG%20on%20NIST20&body=My%20organization%20has%20a%20NIST'20%20(or%20newer)%20license%20and%20I%20would%20like%20to%20receive%20pretrained%20weights%20of%20ICEBERG%20on%20NIST'20.%20Please%20find%20the%20proof%20of%20purchase%20as%20attached.)
    * Or you can download the weights trained on the MassSpecGym dataset, publicly available via [Dropbox](https://www.dropbox.com/scl/fo/d73o0o4u5ymr9ubtp3m7j/AL4r7e3p9ElV0ewBwDCScbM?rlkey=tr99zkzy208ol8aw0pfsdsf5v&st=2zg9n01y&dl=0). Please keep in mind that MassSpecGym has undergone less manual curation and quality control compared to NIST, and the results of new predictions will be different.
* Update [``the configuration file``](configs/iceberg/iceberg_elucidation.yaml) based your local setting. Change ``python_path`` to your Python excutiable, and update ``gen_ckpt`` and ``inten_ckpt`` to the path of your pretrained models.
    * When you have a GPU with smaller RAM, set smaller numbers for ``batch_size`` and ``num_workers`` to fit the model into GPU RAM (``batch_size: 8``, ``num_workers: 6`` tested on NVIDIA RTX 4070M 8GB; ``batch_size: 8``, ``num_workers: 12`` tested on NVIDIA RTX A5000 24GB).
    * CPU-only inference is also feasible if you set ``cuda_devices: None``.
 
Running the demo takes <2 minutes with a regular desktop GPU.

## Data <a name="data"></a>

> We are retiring the support of the NPLIB1 dataset (also referred as CANOPUS sometimes) in the main branch. 
> You can checkout to the [``iceberg_analychem_2024`` branch](https://github.com/coleygroup/ms-pred/tree/iceberg_analychem_2024)
> with the legacy code that supports NPLIB1.

``nist20`` is a commercial dataset available for purchase through [several vendors worldwide](https://chemdata.nist.gov/dokuwiki/doku.php?id=chemdata:distributors).
Given the scale of effort required to purchase samples, run experiments, and collect such a large amount of spectra,
and that NIST’20 is the only database where all spectra have collision energy annotations, this dataset is a reasonable investment in mass spectrum-related research in the
absence of a thorough open-source replacement. 

After your purchase of NIST, export the raw data as ``.SDF``. A detailed instruction on NIST'20 could be found [here](https://github.com/Roestlab/massformer?tab=readme-ov-file#exporting-the-nist-data) 
(select ``.SDF`` in output format). The code to process raw data could be found at ``reformat_nist_lcmsms_sdf.py`` in [this repo](https://github.com/rogerwwww/ms-data-parser).
Once the dataset is processed, move the files to ``ms-pred/data/spec_datasets/nist20`` and make sure it looks like
```
└── nist20
    ├── labels.tsv
    ├── mgf_files
    ├── spec_files.hdf5
    └── splits
```


### SCARF Processing

Data should then be assigned to subformulae files using
`data_scripts/forms/assign_subformulae.py`, which will preprocess the data. We
produce two fragment versions of the molecule, `magma_subform_50` and
`no_subform`. The former strictly labels subformula based upon smiles structure
and the latter is permissive and allows all entries to pass.

```
. data_scripts/all_assign_subform.sh
```


### ICEBERG Processing

In addition to building processed subformulae, to train ICEBERG, we must
annotate substructures and create a labeled dataset over the breakage process, 
which we do with the MAGMa algorithm.

This can be done with the following script, specifying an appropriate dataset:

```

. data_scripts/dag/run_magma.sh

```

To get the PubChem-SMILES mapping that's required for contrastive finetuning, 
please download [pubchem_formulae_inchikey.hdf5](https://zenodo.org/records/15529765/files/pubchem_formulae_inchikey.hdf5)
and place it at ``data/pubchem/pubchem_formulae_inchikey.hdf5`` 
You don't need this if you decide to skip contrastive finetuning.


### Retrieval

To conduct retrieval experiments, libraries of smiles must be created. A PubChem
library is converted and each chemical formula is mapped to (smiles, inchikey)
pairs. Subsets are selected for evaluation.  Making formula subsets takes longer
(on the order of several hours, even parallelized) as it requires converting
each molecule in PubChem to a mol / InChI. 

```

source data_scripts/pubchem/01_download_smiles.sh
python data_scripts/pubchem/02_make_formula_subsets.py
python data_scripts/pubchem/03_dataset_subset.py --dataset-labels data/spec_datasets/nist20/labels.tsv # for nist20 dataset
python data_scripts/pubchem/04_make_retrieval_lists.py

```

 
## Experiments <a name="experiments"></a>

### ICEBERG

ICEBERG is our recommended model with a 40% top-1 retrieval accuracy with [M+H]+, benchmarked on the NIST'20 dataset. 
ICEBERG is trained in two parts: a learned fragment generator and an intensity predictor. The pipeline for training and evaluating this model can be accessed in `run_scripts/iceberg/`. 
There is an all-in-one script ``run_scripts/iceberg/run_all.sh`` that trains the up-to-date version of ICEBERG on NIST'20 dataset described in Wang et al. (2025). 
The archived version released with [Goldman et al. (2024)](http://arxiv.org/abs/2304.13136) is at the [``iceberg_analychem_2024`` branch](https://github.com/coleygroup/ms-pred/tree/iceberg_analychem_2024).
The internal pipeline used to conduct experiments can be followed below:

1. *Train dag model*: `run_scripts/iceberg/01_run_dag_gen_train.sh`   
2. *Sweep over the number of fragments to generate*: `run_scripts/iceberg/02_sweep_gen_thresh.py`     
3. *Use model 1 to predict model 2 training set*: `run_scripts/iceberg/03_run_dag_gen_predict.sh`   
4. *Train intensity model, including contrastive training*: `run_scripts/iceberg/04_train_dag_inten.sh`   
5. *Make and evaluate intensity predictions*: `run_scripts/iceberg/05_predict_dag_inten.py`  
6. *Run retrieval*: `run_scripts/iceberg/06_run_retrieval.py`

> The above scripts will only run for split_1_rnd1 (random split, seed=1), which is suitable if you want to train your own ICEBERG for structural elucidation applications.
> 
> If you want to replicate our reported result with random + scaffold splits and 3 random seeds, please uncomment
> all entries in the following files
> * ``configs/iceberg/*.yaml``
> * ``run_scripts/iceberg/02_sweep_gen_thresh.py``
> * ``run_scripts/iceberg/05_predict_dag_inten.py``
> * ``run_scripts/iceberg/06_run_retrieval.py``  
>
> Similarly, all the scripts also feature, but have commented out, the training commands to train on MassSpecGym. You can uncomment those in the corresponding configs and run_scripts.


> You need two GPUs with at least 24GB RAM to train ICEBERG (we used NVIDIA A5000 for development). If you are trying to
> train the model on a smaller GPU, try cutting down the batch size and skipping the contrastive 
> finetuning step. Note that changing training parameters will affect the model's performance.

Instead of running in batched pipeline model, individual gen training, inten
training, and predict calls can be  made using the following scripts respectively:

1. `python src/ms_pred/dag_pred/train_gen.py`
2. `python src/ms_pred/dag_pred/train_inten.py`
3. `python src/ms_pred/dag_pred/predict_smis.py`

An example of how to use ICEBERG for structural elucidation campaigns can be found at ``notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb``.

Replicating the retrieval metrics and CIs for the MassSpecGym spectrum challenge hit rate evaluation can be carried out by:
1) downloading the full and deduplicated candidate sets from [Dropbox](https://www.dropbox.com/scl/fo/d73o0o4u5ymr9ubtp3m7j/AL4r7e3p9ElV0ewBwDCScbM?rlkey=tr99zkzy208ol8aw0pfsdsf5v&st=2zg9n01y&dl=0) and placing them in `data/spec_datasets/msg`,
2) changing the retrieval script in `run_scripts/iceberg/06_run_retrieval.py` to use `src/ms_pred/retrieval/retrieval_benchmark_torchmetrics.py` and uncommenting the retrieval challenge config,
3) and upon completion of ranking, running `src/ms_pred/retrieval/bootstrap_metrics.py`.

### MARASON

MARASON is trained in two parts: a learned fragment generator (the same as the one in ICEBERG) and an RAG-based intensity predictor. The pipeline for training and evaluating this model can be accessed in `run_scripts/marason/`. 
There is an all-in-one script ``run_scripts/marason/run_all.sh`` that trains the up-to-date version of MARASON on NIST'20 and MassSpecGym dataset. 
The internal pipeline used to conduct experiments can be followed below:

1. *Train dag model*: `run_scripts/marason/01_run_marason_gen_train.sh`   
2. *Sweep over the number of fragments to generate*: `run_scripts/marason/02_sweep_gen_thresh.py`     
3. *Use model 1 to predict model 2 training set*: `run_scripts/marason/03_run_marason_gen_predict.sh`   
4. *Train intensity model*: `run_scripts/marason/04_train_marason_inten.sh`   
5. *Make and evaluate intensity predictions*: `run_scripts/marason/05_predict_marason_inten.py`  
6. *Run retrieval*: `run_scripts/marason/06_run_retrieval.sh`

> The above scripts will only run for split_1_rnd1 (random split, seed=1), which is suitable if you want to train your own MARASON for structural elucidation applications.
> 
> If you want to replicate our reported result with random + scaffold splits and 3 random seeds, please uncomment
> all entries in the following files
> * ``configs/marason/*.yaml``
> * ``run_scripts/marason/02_sweep_gen_thresh.py``
> * ``run_scripts/marason/05_predict_dag_inten.py``
> * ``run_scripts/marason/06_run_retrieval.py``

> Note that since the reference-target pairs can be pre-computed, you can save the computed pairs to a given directory by setting `save-reference` 
> to true and `reference-dir` to the desired directory in `configs/marason/marason_inten_train_nist.yaml` and 
> `configs/marason/marason_inten_train_msg_allev_entropy.yaml`. 
> Once the files are stored, you can load the precomputed pairs by setting `load-reference` to true in the corresponding config files 
> and skip the retrieval process.

> You need two GPUs with at least 24GB RAM to train MARASON (we used NVIDIA A5000 for development). If you are trying to
> train the model on a smaller GPU, try cutting down the hidden_size to 256. 
> Note that changing training parameters will affect the model performance.

Instead of running in batched pipeline model, individual gen training, inten
training, and predict calls can be made using the following scripts respectively:

1. `python src/ms_pred/marason/train_gen.py`
2. `python src/ms_pred/marason/train_inten.py`
3. `python src/ms_pred/marason/predict_smis.py`

You can use `python launcher_scripts/run_from_config.py configs/marason/marason_inten_test_nist.yaml` to generate relevant analysis and visualizations in the MARASON paper. You can draw the matching pattern and the spectra visualization by setting `draw` and `plot-spec` to be true respectively. If you want to do the similarity-grouped analysis described in the paper, set `draw` and `plot-spec` to be false. The bootstrap analysis for MassSpecGym retrieval task can be carried out by running `src/ms_pred/marason/bootstrap.py`.

### SCARF

SCARF models trained in two parts: a prefix tree generator and an intensity predictor. The pipeline for training and evaluating this model can be accessed in `run_scripts/scarf_model/`. The internal pipeline used to conduct experiments can be followed below:

1. *Train scarf model*: `run_scripts/scarf_model/01_run_scarf_gen_train.sh`
2. *Sweep number of prefixes to generate*: `run_scripts/scarf_model/02_sweep_scarf_gen_thresh.py`  
3. *Use model 1 to predict model 2 training set*: `run_scripts/scarf_model/03_scarf_gen_predict.sh`   
4. *Train intensity model*: `run_scripts/scarf_model/04_train_scarf_inten.sh`
5. *Make and evaluate intensity predictions*: `run_scripts/scarf_model/05_predict_form_inten.py`
6. *Run retrieval*: `run_scripts/scarf_model/06_run_retrieval.py`  
7. *Time scarf*: `run_scripts/scarf_model/07_time_scarf.py`  
8. *Export scarf forms* `run_scripts/scarf_model/08_export_forms.py`


Instead of running in batched pipeline model, individual gen training, inten
training, and predict calls can be  made using the following scripts respectively:

1. `python src/ms_pred/scarf_pred/train_gen.py`
2. `python src/ms_pred/scarf_pred/train_inten.py`
3. `python src/ms_pred/scarf_pred/predict_smis.py`

An additional notebook showcasing how to individually load models and make predictions can be found at `notebooks/scarf_2023_neurips/scarf_demo.ipynb`. 

We provide scripts showing how we conducted hyperparameter optimization as
well:

1. *Hyperopt scarf model*: `run_scripts/scarf_model/hyperopt_01_scarf.sh`  
2. *Hyperopt scarf inten model*: `run_scripts/scarf_model/02_sweep_scarf_gen_thresh.py`  


### FFN Spec 

Experiment pipeline utilized:  
1. *Train models*: `run_scripts/ffn_model/01_run_ffn_train.sh`
2. *Predict and eval*: `run_scripts/ffn_model/02_predict_ffn.py`
3. *Retrieval experiments*: `run_scripts/ffn_model/03_run_retrieval.py`
4. *Time ffn*: `run_scripts/ffn_model/04_time_ffn.py`

Hyperopt FFN: `run_scripts/ffn_model/hyperopt_01_ffn.sh`  


### Autoregressive baseline

Baseline used to show the effect of successively generating formula, rather
than decoding with SCARF. 

Experiment pipeline utilized:   
1. *Train models*: `run_scripts/autoregr_baseline/01_run_autoregr_train.sh`  
2. *Sweep model*: `run_scripts/autoregr_baseline/02_sweep_autoregr_thresh.py`  


Hyperparameter optimization: `run_scripts/autoregr_baseline/hyperopt_01_autoregr.sh`   

### GNN Spec 

Experiment pipeline:   

1. *Train models*: `run_scripts/gnn_model/01_run_gnn_train.sh`
2. *Predict and eval*: `run_scripts/gnn_model/02_predict_gnn.py`
3. *Retrieval experiments*: `run_scripts/gnn_model/03_run_retrieval.py`
4. *Time gnn*: `run_scripts/gnn_model/04_time_gnn.py`

Hyperopt GNN:  `run_scripts/gnn_model/hyperopt_01_gnn.sh`


### Massformer

Experiment pipeline:     
1. *Train models*: `run_scripts/massformer_model/01_run_massformer_train.sh`  
2. *Predict and eval*: `run_scripts/massformer_model/02_predict_massformer.py`  
3. *Retrieval experiments*: `run_scripts/massformer_model/03_run_retrieval.py`  
4. *Time massformer*: `run_scripts/massformer_model/04_time_massformer.py`   

Hyperopt Massformer: `run_scripts/massformer_model/hyperopt_01_massformer.sh`  


### 3DMolMS

We include a baseline implementation of 3DMolMS in which we utilize the same architecture as these authors. We note we do not include collision energy or machines as covariates for consistency with our other implemented models and data processing pipelines, which may affect performance. 

Experiment pipeline:   
1. *Train models*: `run_scripts/molnetms/01_run_ffn_train.sh`
2. *Predict and eval*: `run_scripts/molnetms/02_predict_ffn.py`
3. *Retrieval experiments*: `run_scripts/molnetms/03_run_retrieval.py`
4. *Time 3d mol ms*: `run_scripts/molnetms/04_time_molnetms.py`

Hyperopt 3DMolMS:  `run_scripts/molnetms/hyperopt_01_molnetms.sh`


### GrAFF-MS 

We include a baseline variation of GrAFF-MS in which we utilize a fixed formula vocabulary. We note we do not include collision energy or machines as covariates for consistency with our other implemented models and data processing pipelines, which may affect performance. In addition, because our data does not contain isotopic or varied adduct formula labels, we replace the marginal peak loss with a cosine similarity loss. Pleases see the [original paper](https://arxiv.org/abs/2301.11419) to better understand the release details.

Experiment pipeline:   
1. *Train models*: `run_scripts/graff_ms/01_run_ffn_train.sh`
2. *Predict and eval*: `run_scripts/graff_ms/02_predict_ffn.py`
3. *Retrieval experiments*: `run_scripts/graff_ms/03_run_retrieval.py`
4. *Time graff MS*: `run_scripts/graff_ms/04_time_graff_ms.py`

Hyperopt GrAFF-MS:  `run_scripts/graff_ms/hyperopt_01_graff_ms.sh`


### CFM-ID

CFM-ID is a well-established fragmentation-based mass spectra prediction model. We include brief instructions for utilizing this tool below

Build docker: 

```

docker pull wishartlab/cfmid:latest

```

Make prediction:

```

. run_scripts/cfm_id/run_cfm_id.py
. run_scripts/cfm_id/process_cfm.py
. run_scripts/cfm_id/process_cfm_pred.py

```

### MetFrag

MetFrag is a learning-free fragmentation method that is used for ranking candidate molecules w.r.t. mass spectra. To run MetFrag in our retrieval benchmark setting:

Download [MetFrag command line tool](https://github.com/ipb-halle/MetFragRelaunched/releases). It should look like

```
MetFragCommandLine-X.X.X.jar  # We used 2.5.6 for benchmarking
```

Make prediction:
```

. run_scripts/metfrag/run_metfrag.py
. run_scripts/metfrag/process_metfrag.py

```

### Freq baselines

As an addiitonal baseline to compare to the generative portion of our scarf
(thread), we include frequency baselines for generating form subsets:

```

. run_scripts/freq_baseline/predict_freq.py
. run_scripts/freq_baseline/predict_rand.py

```


## Analysis <a name="analysis"></a>

Analysis scripts can be found in `analysis` for evaluating both formula
predictios `analysis/form_pred_eval.py` and spectra predictions
`analysis/spec_pred_eval.py`.

Additional analyses used for figure generation were conducted in `notebooks/`.

## Structural elucidation <a name="elucidation"></a>

Forward models could be applied for structural elucidation tasks with a set of candidate structures. An example workflow by taking all PubChem structures with the same chemical formula is shown in [``notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb``](notebooks/iceberg_2025_biorxiv/iceberg_demo_pubchem_elucidation.ipynb). In this example, ICEBERG predicts simulated spectra for all candidates, then all candidates are ranked based on their entropy similarities to the experimental spectrum.

## Citation <a name="citation"></a>

We ask any user of this repository to cite the following works based upon the portion of the repository used.

🧣SCARF model:
```
@article{goldman2023prefix,
  title={Prefix-tree decoding for predicting mass spectra from molecules},
  author={Goldman, Samuel and Bradshaw, John and Xin, Jiayi and Coley, Connor},
  journal={Advances in neural information processing systems},
  volume={36},
  pages={48548--48572},
  year={2023}
}
```

🧊ICEBERG model:
```
@article{goldman2024generating,
  title={Generating molecular fragmentation graphs with autoregressive neural networks},
  author={Goldman, Samuel and Li, Janet and Coley, Connor W},
  journal={Analytical Chemistry},
  volume={96},
  number={8},
  pages={3419--3428},
  year={2024},
  publisher={ACS Publications}
}

@article{wang2025neuralspec,
	author={Wang, Runzhong and Manjrekar, Mrunali and Mahjour, Babak and Avila-Pacheco, Julian and Provenzano, Joules and Reynolds, Erin and Lederbauer, Magdalena and Mashin, Eivgeni and Goldman, Samuel L. and Wang, Mingxun and Weng, Jing-Ke and Plata, Desir{\'e}e L. and Clish, Clary B. and Coley, Connor W.},
	title={Neural Spectral Prediction for Structure Elucidation with Tandem Mass Spectrometry},
	elocation-id = {2025.05.28.656653},
	year={2025},
	URL={https://www.biorxiv.org/content/early/2025/06/01/2025.05.28.656653},
	eprint={https://www.biorxiv.org/content/early/2025/06/01/2025.05.28.656653.full.pdf},
	journal={bioRxiv}
}
```

🏃‍MARASON model:
```
@article{wang2025neuralgraph,
  title={Neural Graph Matching Improves Retrieval Augmented Generation in Molecular Machine Learning},
  author={Wang, Runzhong and Wang, Rui-Xi and Manjrekar, Mrunali and Coley, Connor W},
  journal={International Conference on Machine Learning},
  year={2025}
}
```

In addition, we utilize both the NEIMS approach for our binned FFN and GNN encoders, 3DMolMS, GRAFF-MS, Massformer, MAGMa for constructing formula labels, and CFM-ID as a baseline. We encourage considering the following additional citations:

1. Wei, Jennifer N., et al. "Rapid prediction of electron–ionization mass spectrometry using neural networks." ACS central science 5.4 (2019): 700-708.
2. Ridder, Lars, Justin JJ van der Hooft, and Stefan Verhoeven. "Automatic compound annotation from mass spectrometry data using MAGMa." Mass Spectrometry 3.Special_Issue_2 (2014): S0033-S0033.
3. Wang, Fei, et al. "CFM-ID 4.0: more accurate ESI-MS/MS spectral prediction and compound identification." Analytical chemistry 93.34 (2021): 11692-11700.
4. Hong, Yuhui, et al. "3DMolMS: Prediction of Tandem Mass Spectra from Three Dimensional Molecular Conformations." bioRxiv (2023): 2023-03.
5. Murphy, Michael, et al. "Efficiently predicting high resolution mass spectra with graph neural networks." arXiv preprint arXiv:2301.11419 (2023).
6. Young, Adamo, Bo Wang, and Hannes Röst. "MassFormer: Tandem mass spectrum prediction with graph transformers." arXiv preprint arXiv:2111.04824 (2021). 
