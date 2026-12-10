# ICEBERG 2.0 mathematical derivation

[中文](MODEL.md) · **English**

Why does the predicted base peak of caffeine at 20 eV on a QTOF fall at *m/z* 138.06619? Composition and charge determine which masses are possible. A generator chooses fragments to evaluate, and an intensity network allocates signal among them. This derivation follows the path from atomic features to the exported peak list, then derives the objectives used to train the two networks. Dimensions and runtime choices refer to the workbench’s two MassSpecGym checkpoints. [Physics and chemistry](PHYSICS-CHEMISTRY.en.md) · [Workbench entry point](../predict_iceberg.py) · [Research paper](https://www.nature.com/articles/s41592-026-03376-4)

## 1. From input to model tensors

Let $M=(V,E)$ be the parent molecular graph and $F$ a retained subset of its atoms. The experimental conditions are the adduct, instrument class and collision energy $E_c$ in eV. The workbench accepts a single connected neutral molecule. By default the joint model removes stereochemical marks and canonicalizes through an InChI round trip. Stereochemical differences lost at this step cannot be recovered downstream. For a singly charged precursor, the workbench adds the selected ion mass shift to the neutral monoisotopic mass. It passes this precursor value through the model interface. The experimental conditions concatenated to the atom features in this version are the adduct, instrument and energy. [Input validation](../predict_iceberg.py) · [Joint model](../../src/ms_pred/dag_pred/joint_model.py)

| Checkpoint and tensor dimensions | Generate | Score |
| --- | ---: | ---: |
| Structural features per atom | 46 | 32 |
| Additional adduct, energy and instrument features | 19 + 64 + 2 | 19 + 64 + 2 |
| Input projection → hidden dimension | 131 → 512 | 117 → 256 |
| Gated graph message-passing steps | 6 | 4 |
| Transformer over the fragment set | None | 3 layers, 8 heads each |
| Task output | 1 expansion score per real atom | 26 intensity logits and 26 allocation logits per fragment |

The shared 32 dimensions encode element identity (18), element group (8) and attached hydrogen count (6). Each bond gives two directed edges. Generate also computes 14 random-walk features. If $w_{vu}$ is the bond-type weight in the implementation, normalize by the total outgoing weight to obtain $P$. Feature $k$ is the probability of returning to the starting atom $v$ after $k$ steps. An atom with no outgoing edges has a zero row. [Graph features](../../src/ms_pred/dag_pred/dag_data.py) · [Random-walk implementation](../../src/ms_pred/nn_utils/nn_utils.py)

$$
P_{vu}=\frac{w_{vu}}{\sum_j w_{vj}},\qquad
\rho_v=\big((P^1)_{vv},\ldots,(P^{14})_{vv}\big).
$$

The adduct uses 11 identity bits and 8 additional attribute bits. The interface exposes two singly charged options. The instrument uses a two-class one-hot vector. Each of 32 scales below yields one sine and one cosine, for 64 entries. The graph is unchanged when energy changes, but every atom receives a different conditioning vector. The code reserves a zero vector for missing energy. The workbench requires a finite positive energy. [Feature constants](../../src/ms_pred/common/chem_utils.py) · [Condition encoding](../../src/ms_pred/dag_pred/gen_model.py)

$$
d_j=10000^{2j/64},\quad j=0,\ldots,31,\qquad
e(E_c)=\big((\sin(E_c/d_j))_j,(\cos(E_c/d_j))_j\big).
$$

## 2. How atoms exchange information

Concatenate the structural and condition features into $x_v$, then project them as $h_v^{(0)}=W_0x_v+b_0$. In each gated graph neural network (GGNN) step, each bond type $b$ has its own affine map. Summing incoming neighbor messages gives $a_v$. Write $h=h_v^{(t)}$ and $a=a_v$, and let $\odot$ denote elementwise multiplication.

$$
a_v=\sum_{u\in\mathcal N(v)}(W_{b(u,v)}h_u^{(t)}+b_{b(u,v)}).
$$

$$
\begin{aligned}
r&=\sigma(W_r a+b_r+U_r h+c_r),\\
z&=\sigma(W_z a+b_z+U_z h+c_z),\\
n&=\tanh\big(W_n a+b_n+r\odot(U_n h+c_n)\big),\\
h_v^{(t+1)}&=(1-z)\odot n+z\odot h .
\end{aligned}
$$

The reset gate $r$ sets how much of the old state enters the candidate state. The update gate $z$ sets how much of the old state survives. The graph convolution reuses its parameters across steps. Averaging final atom states gives the fragment vector $g_F$ and, separately, the parent vector $g_M$. Within one stage, the parent and fragments share an encoder. Generate and Score have independently learned weights. [Gated convolution](../../src/ms_pred/nn_utils/dgl_modules.py) · [Graph network and readout](../../src/ms_pred/nn_utils/nn_utils.py)

$$
g_F=\frac{1}{|V_F|}\sum_{v\in V_F}h_v^{(T)}.
$$

## 3. From atom scores to a candidate fragmentation graph

Let $f_F$ be the 18-element count vector and $b_F$ the accumulated break weight recorded for a node. For ordinary counts $n=0,\ldots,254$, eight absolute sine features represent each element count. Concatenation over elements gives a 144-dimensional $\phi(f)$. The network sees the compositions of both the retained part and the loss. The break feature $o_F$ is a seven-dimensional one-hot vector for $\min(b_F,6)$. With $\Vert$ denoting concatenation, the generator scores each atom as follows. [Count encoding](../../src/ms_pred/nn_utils/form_embedder.py) · [Generator forward pass](../../src/ms_pred/dag_pred/gen_model.py)

$$
\begin{aligned}
\phi_j(n)&=\left|\sin(2\pi n/2^j)\right|,\quad j=2,\ldots,9,\\
t_v&=g_M\Vert(g_M-g_F)\Vert h_v^{(T)}\Vert o_F\Vert\phi(f_F)\Vert\phi(f_M-f_F),\\
s_v&=w_2^\top\operatorname{ReLU}(W_1t_v+b_1)+b_2,\qquad p_v=\sigma(s_v).
\end{aligned}
$$

The length of $t_v$ is $3\times512+7+2\times144=1831$. Each atom has its own sigmoid, so several atoms may score highly. After removing an atom, the generator enumerates the nonempty connected components that remain. Each becomes a possible child. The atom set strictly shrinks at each step. Different removal orders can reach the same fragment, giving a directed acyclic graph after merging paths. The root score is 1. Along an explored path the generator multiplies the selected atom scores.

$$
P_{\mathrm{new}}=P_{\mathrm{parent}}\,p_v,\qquad
P(\pi)=\prod_{j\in\pi}p_j .
$$

The decoder orders expansions within each search level. Records with the same structural hash keep the larger score encountered and record their parents. For fragments of the same composition, a separate heuristic retains candidates with the lowest boundary-cut cost, allowing ties. Let $\partial F$ contain parent-graph bonds with exactly one endpoint in $F$, and let $w_e$ be the bond-type weight (1, 2 or 3 for single, double or triple). Then

$$
C(F)=\sum_{e\in\partial F}w_e
\begin{cases}2,&e\text{ is C--C},\\1,&\text{otherwise}.\end{cases}
$$

The initial threshold is zero. Once enough candidates exist, the current 100th score sets the pruning threshold. The root is at depth zero, the default search reaches depth three, and up to 100 nodes reach Score. A graph edge records a search operation. Interpreting any particular path as a reaction mechanism requires independent chemical evidence. [Search and pruning](../../src/ms_pred/dag_pred/gen_model.py) · [Components and cut cost](../../src/ms_pred/magma/fragmentation.py)

## 4. From an atom set to possible peak positions

Let $m_0(F)$ be the monoisotopic mass of the retained atoms and their original attached hydrogens. Let $h_F$ and $h_M$ be their counts of original hydrogens for the fragment and parent. Let $k$ be an integer hydrogen-atom shift, and set $s=+1$ in positive mode and $s=-1$ in negative mode. Both workbench adducts are singly charged. The two channel families have the following numerical *m/z* values and allowed integer shifts.

$$
\begin{aligned}
x(F,k,c)&=m_0(F)+k\,m({}^{1}\mathrm H)+\Delta_c,\\
\Delta_{\mathrm{adduct}}&=s\,[m({}^{1}\mathrm H)-m_e],\qquad
\Delta_{\mathrm{electron}}=-s\,m_e,\\
-\min(6,b_F,h_F)&\le k\le \min(6,b_F,h_M-h_F).
\end{aligned}
$$

The first family applies the selected protonation or deprotonation shift. The second makes only the charge-dependent electron correction and accommodates possible charge migration. Each fragment has $2\times13=26$ slots before masking by the stated bounds. At the root $b_F=0$, so only $k=0$ survives. The decoder accumulates $b_F$ along expansion steps. The boundary cost $C(F)$ above is recomputed on the parent graph and serves a separate purpose. [Hydrogen bounds and base mass](../../src/ms_pred/magma/fragmentation.py) · [Charge and mass channels](../../src/ms_pred/dag_pred/dag_data.py)

## 5. From the fragment set to channel intensities

Score re-encodes the parent and fragments with its own four-step GGNN. It concatenates $g_M$, $g_M-g_F$, $g_F$, $o_F$ and the two formula encodings. This gives $3\times256+7+2\times144=1063$ inputs. A linear layer, ReLU and output linear layer turn each fragment into one 256-dimensional row of $X$. Dropout used in training is disabled in workbench evaluation. [Intensity network](../../src/ms_pred/dag_pred/inten_model.py)

In one set-attention layer, head $h$ projects each row into a query, key and value (biases omitted below). Each of the eight heads uses $d_h=32$ dimensions. The padding mask $M_{\mathrm{pad}}$ is zero for valid keys and suppresses columns for padding. Softmax acts across each query row.

$$
\begin{aligned}
Q_h&=XW_{Qh},\quad K_h=XW_{Kh},\quad V_h=XW_{Vh},\\
A_h&=\operatorname{softmax}_{\mathrm{row}}
\left(Q_hK_h^\top/\sqrt{32}+M_{\mathrm{pad}}\right)V_h,\\
Y&=\operatorname{LN}\big(X+[A_1\Vert\cdots\Vert A_8]W_O+b_O\big),\\
X'&=\operatorname{LN}\big(Y+\operatorname{FFN}(Y)\big).
\end{aligned}
$$

The feed-forward dimensions are 256 → 1024 → 256 with ReLU between the two affine maps. Both layer normalizations follow the residual addition. Three such layers make each fragment’s output depend on the other candidates from the same parent. Finally, two independent linear heads each map 256 to 26, producing an intensity logit $u_i$ and an allocation logit $a_i$ for every channel $i=(F,k,c)$. [Attention and layer normalization](../../src/ms_pred/nn_utils/transformer_layer.py) · [Output heads](../../src/ms_pred/dag_pred/inten_model.py)

The network organizes nearby masses with 15,000 evenly spaced boundaries between 0 and 1500. Let $b_j=1500j/14999$ for $j=0,\ldots,14999$. In inference, a mass goes to its first greater-or-equal boundary, with overflow clamped to the last group. For the valid channels in group $B$, a within-group softmax over $a_i$ gives allocation weights. The network combines intensity logits, applies a sigmoid, then allocates the result back to the channels. An empty group outputs zero.

$$
\alpha_i=\frac{e^{a_i}}{\sum_{j\in B}e^{a_j}},\qquad
\bar u_B=\sum_{j\in B}\alpha_j u_j,\qquad
I_B=\sigma(\bar u_B),\qquad I_i=\alpha_i I_B .
$$

The allocation weights sum to one, so $\sum_{i\in B}I_i=I_B$. For example, a group intensity of 0.6 with weights 0.8 and 0.2 gives contributions of 0.48 and 0.12. Differentiating the softmax gives the following identities. Increasing an allocation logit raises the group intensity only if that channel’s intensity logit exceeds the group average. The channel also receives a larger fraction when competing with other channels. [Bucketing, masks and allocation](../../src/ms_pred/dag_pred/inten_model.py)

$$
\frac{\partial I_B}{\partial u_j}=I_B(1-I_B)\alpha_j,\qquad
\frac{\partial I_B}{\partial a_j}=I_B(1-I_B)\alpha_j(u_j-\bar u_B).
$$

## 6. From model outputs to a verifiable peak

The joint model adds duplicate channels for the same atom mask when their mass is within 0.0001 of a recorded mass. The workbench keeps positive masses and intensities, rounds mass to five decimal places, and adds entries sharing the rounded key. Let $\tilde I_r$ and $\tilde x_r$ denote intensity and mass after the first merge. The final relative intensity in the CSV is

$$
J(x)=\sum_{r:\,\operatorname{round}(\tilde x_r,5)=x}\tilde I_r,\qquad
R(x)=100\,\frac{J(x)}{\max_y J(y)} .
$$

The internal groups, about 0.1 apart, serve signal allocation. Exported mass coordinates still come from the candidate masses. Five decimal places describe file precision. The workbench normalizes the model intensities directly. [Joint-model merge](../../src/ms_pred/dag_pred/joint_model.py) · [Workbench peak list](../predict_iceberg.py)

**Follow one actual prediction.** Neutral caffeine has mass 194.080375560 u. Selecting $[M+H]^+$ yields precursor *m/z* 195.087652012. At 20 eV on QTOF, 99 nodes survive. Masks 4092 and 1023 retain different atom subsets with the same base composition $\mathrm{C_6H_7N_3O}$. Adding 1.007276452 u under the protonated mass convention gives 138.066188296. Their generation path scores are 0.739459 and 0.660213. Their intensity contributions at this mass are 0.65227842 and 0.00175434.

$$
J(138.06619)\simeq0.65227842+0.00175434=0.65403276,\qquad
100\,\frac{0.65227842}{0.65403276}\simeq99.73\% .
$$

This is the largest of 284 predicted peaks, so the exported relative intensity is 100. The MassBank base peak is 138.0657, giving a signed error of +3.55 ppm relative to the measurement. The mass supports the proposed elemental composition. The 99.73% and 0.27% are model allocations. The experimental spectrum measures their unresolved signal at this mass. [Atom maps and inference replay](TRACE.en.md) · [All 14 measured peaks](CAFFEINE.en.md)

## 7. How training determines the parameters

### 7.1 Generator supervision and binary cross-entropy

The training data pair parent structures with measured spectra. Preprocessing enumerates fragments, chooses subgraphs explaining observed peaks using mass matches and cut costs, and prunes paths connecting those subgraphs. In each supervised parent fragment, recorded removable atoms receive positive labels and other real atoms receive negative labels. With binary labels $y_v$ and $N$ valid atoms, taking the negative logarithm of the independent Bernoulli likelihood gives

$$
\begin{aligned}
\mathcal L_{\mathrm{gen}}
&=-\frac1N\sum_v[y_v\ln p_v+(1-y_v)\ln(1-p_v)]\\
&=\frac1N\sum_v[\operatorname{softplus}(s_v)-y_vs_v],\qquad
\frac{\partial\mathcal L_{\mathrm{gen}}}{\partial s_v}=\frac{p_v-y_v}{N}.
\end{aligned}
$$

The second line follows from $p_v=\sigma(s_v)$. A positive example with a low score has a negative derivative, so gradient descent raises its score. The implementation computes BCE after sigmoid and masks padded atoms. The labels are computational annotations. The mass spectrometer does not observe the order of atom removals. [Fragment annotation](../../src/ms_pred/magma/run_magma.py) · [Atom labels](../../src/ms_pred/dag_pred/dag_data.py) · [Generator loss](../../src/ms_pred/dag_pred/gen_model.py)

### 7.2 Intensity training and cosine loss

The Score checkpoint records `binned_targs=True` and `loss_fn='cosine'`. Binned training reads the experimental target from the annotated tree and retains the strongest target intensity in each bin. Upstream raw-spectrum preprocessing includes base-peak normalization and a square-root transform. Constructing a training target and normalizing the workbench export in section 6 are separate operations. One implementation detail matters exactly on internal boundaries. Targets use NumPy’s default `digitize`, while inference uses PyTorch `bucketize(right=False)`, placing an exact boundary value on opposite sides. [Raw-spectrum preprocessing](../../src/ms_pred/common/misc_utils.py) · [Binned targets](../../src/ms_pred/dag_pred/dag_data.py)

Let $x$ be the predicted binned intensities and $y$ the target, both nonzero. The derivative below assumes norms above the numerical safeguard. Cosine compares their directions after normalization. Differentiating the dot product and norm gives

$$
c=\frac{x^\top y}{\|x\|_2\|y\|_2},\qquad
\mathcal L_{\mathrm{spec}}=1-c,\qquad
\nabla_x\mathcal L_{\mathrm{spec}}
=\frac{cx}{\|x\|_2^2}-\frac{y}{\|x\|_2\|y\|_2}.
$$

The result satisfies $x^\top\nabla_x\mathcal L_{\mathrm{spec}}=0$. Multiplying all predicted intensities by a positive constant leaves the loss unchanged. Moving signal to a peak absent from the target changes the direction. The chain rule through section 5 propagates errors to the heads, set attention and Score graph encoder. The two stages train separately. Workbench inference freezes both sets of parameters and passes the generator’s discrete retained nodes to Score. [Cosine objective](../../src/ms_pred/dag_pred/inten_model.py) · [Freezing and prediction](../../src/ms_pred/dag_pred/joint_model.py)

### 7.3 Spectral entropy and training with decoys

The paper also studies spectral entropy and contrastive fine-tuning. The following is the repository’s binned formulation. Divide each nonempty, nonnegative spectrum by its total intensity to obtain distributions $p$ and $q$, and let $m=(p+q)/2$. Use natural logarithms with $0\ln0=0$. Expanding the KL divergences gives the normalized Jensen–Shannon divergence used as spectral entropy distance.

$$
\begin{aligned}
H(p)&=-\sum_i p_i\ln p_i,\\
D(p,q)&=\frac{\operatorname{KL}(p\|m)+\operatorname{KL}(q\|m)}{\ln4}
=\frac{2H(m)-H(p)-H(q)}{\ln4}.
\end{aligned}
$$

Identical spectra have $D=0$ and spectra with disjoint nonzero supports have $D=1$. In the positive interior, the ambient partial derivative before enforcing the unit-sum constraint is $\partial D/\partial p_i=\ln(p_i/m_i)/\ln4$. Differentiating with respect to raw intensities also requires the normalization step. A weighted-entropy option uses each spectrum’s entropy to choose an exponent, raises intensities to that power and renormalizes their sum. [Binned entropy implementation](../../src/ms_pred/dag_pred/inten_model.py)

In a batch containing decoys, candidate 1 is the true structure. Predict a spectrum for each candidate and compute its entropy distance $d_i$ to the same target spectrum. Sort the distances into $d_{(j)}$ and stop gradients through the sorted copy. The compatibility of candidate $i$ with rank $j$ is smoothed by a temperature $\tau$ and Sinkhorn-normalized over valid candidates to approach unit row and column sums. Let $P_{11}$ be the soft assignment of the true structure to first place.

$$
K_{ij}=\exp\!\left(-\frac{|d_i-d_{(j)}|}{\tau}\right),\qquad
P=\operatorname{Sinkhorn}(K),\qquad
\mathcal L=\mathcal L_{\mathrm{spec,true}}+
\lambda\max\{0,-\ln(P_{11}+0.5)\}.
$$

Here Sinkhorn denotes alternating normalization of the exponentiated kernel. The code equivalently passes negative absolute differences and the temperature to the library. The added term vanishes for $P_{11}\ge0.5$. The public Score checkpoint stores $\tau=0.05$ and $\lambda=1$ alongside the base cosine loss. Metadata alone cannot recover the training batches or establish which optional fine-tuning stages ran for this particular file. Paper benchmarks depend on their datasets, training protocols and candidate sets. [Decoy-batch objective](../../src/ms_pred/dag_pred/inten_model.py) · [Training and retrieval in the paper](https://www.nature.com/articles/s41592-026-03376-4)

### 7.4 Parameter updates

The training code uses Adam. Let $\theta$ denote parameters and $g_t$ the gradient including the optimizer’s weight-decay term when enabled. The first moment estimates gradient direction and the second adapts step sizes by parameter. Bias correction compensates for zero-initialized moments early in training.

$$
\begin{aligned}
m_t&=\beta_1m_{t-1}+(1-\beta_1)g_t,&
v_t&=\beta_2v_{t-1}+(1-\beta_2)g_t^{\odot2},\\
\hat m_t&=m_t/(1-\beta_1^t),&
\hat v_t&=v_t/(1-\beta_2^t),\\
\theta_t&=\theta_{t-1}-\eta_t\,\hat m_t/(\sqrt{\hat v_t}+\epsilon).
\end{aligned}
$$

The two checkpoints record base learning rates $\eta_0$ of 0.000996 and 0.000736 and weight decays of 0 and $10^{-7}$. At optimizer step $t$, the repository scheduler multiplies the base rate by $1-e^{-t/1000}$ for the first 1000 steps and by $\gamma^{\lfloor(t-1000)/5000\rfloor}$ thereafter. The Generate and Score values of $\gamma$ are 0.7214 and 0.825. The workbench loads trained parameters for forward computation. [Generate optimizer](../../src/ms_pred/dag_pred/gen_model.py) · [Score optimizer](../../src/ms_pred/dag_pred/inten_model.py) · [Learning-rate schedule](../../src/ms_pred/nn_utils/nn_utils.py)

## 8. From spectra to candidate structure ranks

The workbench predicts one spectrum from one structure. Running upstream retrieval separately requires measured spectra, their energies and a candidate set. It predicts each candidate, aligns spectra by energy, keeps maxima in measured bins and sums candidate predictions per bin. The default metric is spectral entropy distance. The default precursor exclusion also removes bins starting about one *m/z* below the precursor and continuing above it. Let $n_e$ be the number of nonzero measured bins remaining at energy $e$. Upstream code weights energy-specific distances accordingly.

$$
\begin{aligned}
w_e&=\mathbf{1}[n_e\ge1]+3\mathbf{1}[n_e\ge5],\\
D_{\mathrm{candidate}}&=\frac{\sum_e w_e\,D(p_e,q_e)}{\sum_e w_e},\qquad \sum_e w_e>0 .
\end{aligned}
$$

An energy with at least five observed bins gets weight 4 and an energy with one to four gets weight 1. Sort candidates by increasing $D_{\mathrm{candidate}}$. A structure missing from the candidate set cannot appear in the ranking. Across queries with known answers, top-$k$ accuracy is the fraction whose correct candidate ranks at or above the cutoff. This aggregate has a different definition from a peak-intensity percentage or confidence in a single identification. The caffeine comparison separately illustrates tolerance-matched linear cosine so readers can inspect every measured peak. [Retrieval entry point](../../src/ms_pred/dag_pred/iceberg_elucidation.py) · [Multi-energy distances](../../src/ms_pred/retrieval/retrieval_benchmark.py) · [Peak-by-peak comparison](CAFFEINE.en.md)

## 9. Verify the configuration and numbers

Run the following PowerShell in the installed workbench root to verify the graph depths, widths, loss configuration and learned projection shapes. The installer verifies SHA-256 for both checkpoints. Run `desktop/theory/trace_base_peak.py` to replay the base-peak contributions, or use the standard-library script `desktop/theory/reproduce_caffeine.py` to recompute the measured-peak comparison. [Checkpoint hashes and installer](../install.ps1) · [Model trace](TRACE.en.md) · [Experimental data and script](CAFFEINE.en.md)

```powershell
@'
from pathlib import Path
import torch

keys = ("hidden_size", "layers", "gnn_layers", "frag_set_layers", "pe_embed_k",
        "loss_fn", "binned_targs", "include_unshifted_mz", "sk_tau", "contr_weight")
for path in sorted(Path("models/iceberg-2.0").glob("*.ckpt")):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    params = checkpoint["hyper_parameters"]
    print(path.name, {key: params[key] for key in keys if key in params})
    for key in ("gnn.input_project.weight", "output_map.input_layer.weight",
                "intermediate_out.input_layer.weight", "output_map.weight"):
        if key in checkpoint["state_dict"]:
            print(key, tuple(checkpoint["state_dict"][key].shape))
'@ | .\.venv\Scripts\python.exe -
```
