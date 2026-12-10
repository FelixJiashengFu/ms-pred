# ICEBERG 2.0 的完整数学推导

**中文** · [English](MODEL.en.md)

咖啡因在 QTOF、20 eV 下的预测基峰为什么落在 *m/z* 138.06619？元素组成与电荷决定哪些峰位可达，生成网络挑选值得计算的碎片，强度网络决定各个候选获得多少信号。下面从原子特征推到最终峰表，再推导两个网络怎样从训练谱中学习。所有维数和默认路径对应本工作台的两份 MassSpecGym 权重。[物理与化学背景](PHYSICS-CHEMISTRY.md) · [工作台入口](../predict_iceberg.py) · [原始论文](https://www.nature.com/articles/s41592-026-03376-4)

## 1. 从输入到模型张量

记母体为分子图 $M=(V,E)$，碎片为其保留的原子子集 $F$，实验条件为离子形式、仪器类别和碰撞能量 $E_c$（eV）。工作台要求一个连通、电中性的输入分子。联合模型默认删除立体标记，经 InChI 往返得到统一的原子顺序。被这一步消去的立体差异无法从后续输入恢复。对单电荷前体，工作台从中性单同位素质量加上所选的离子质量偏移。这个前体值传入模型接口；此版本编码器拼入节点的实验条件是离子形式、仪器和能量。[输入检查](../predict_iceberg.py) · [联合模型](../../src/ms_pred/dag_pred/joint_model.py)

| 实际权重和张量 | Generate | Score |
| --- | ---: | ---: |
| 每个原子的结构特征数 | 46 | 32 |
| 附加的离子、能量、仪器特征 | 19 + 64 + 2 | 19 + 64 + 2 |
| 输入投影 → 隐藏维数 | 131 → 512 | 117 → 256 |
| 门控图消息传递轮数 | 6 | 4 |
| 碎片集合 Transformer | 无 | 3 层，每层 8 头 |
| 任务输出 | 每个真实原子 1 个展开评分 | 每个碎片 26 个强度分值和 26 个分配分值 |

共同的 32 维由元素类别（18 维）、元素组别（8 维）和附着氢数（6 维）组成。每条键产生两个方向的边。Generate 额外计算 14 个随机游走特征。设 $w_{vu}$ 为实现中的键类型权重，以出边总权重归一化得到转移矩阵 $P$，则第 $k$ 个特征是从原子 $v$ 出发、走 $k$ 步回到自身的概率。无出边的行取零。[图特征构造](../../src/ms_pred/dag_pred/dag_data.py) · [随机游走实现](../../src/ms_pred/nn_utils/nn_utils.py)

$$
P_{vu}=\frac{w_{vu}}{\sum_j w_{vj}},\qquad
\rho_v=\big((P^1)_{vv},\ldots,(P^{14})_{vv}\big).
$$

离子形式用 11 个类别位和 8 个附加属性位编码，面板提供其中两个单电荷选项。仪器使用二元 one-hot。下面的 32 个尺度各产生一个正弦和一个余弦特征，一共 64 维。相同结构在不同能量下沿用相同的图，但每个原子获得不同的条件输入。代码为缺失能量预留全零向量，面板要求输入有限正数。[特征常数](../../src/ms_pred/common/chem_utils.py) · [条件编码](../../src/ms_pred/dag_pred/gen_model.py)

$$
d_j=10000^{2j/64},\quad j=0,\ldots,31,\qquad
e(E_c)=\big((\sin(E_c/d_j))_j,(\cos(E_c/d_j))_j\big).
$$

## 2. 原子怎样交换信息

将结构特征与条件向量拼接为 $x_v$，先作线性投影 $h_v^{(0)}=W_0x_v+b_0$。在一次门控图神经网络（GGNN）更新中，每种键类型 $b$ 有自己的仿射变换。向原子 $v$ 传入的所有邻居消息相加，得到 $a_v$。写 $h=h_v^{(t)}$，$a=a_v$，符号 $\odot$ 表示逐元素乘法。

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

重置门 $r$ 调节旧状态对候选状态的贡献，更新门 $z$ 调节保留多少旧状态。图卷积在各轮复用参数。对于图 $F$，对最后一轮的原子状态取平均得到 $g_F$，同样计算母体表示 $g_M$。在同一阶段内，母体和碎片共用编码器；Generate 和 Score 各自具有独立学习的权重。[门控卷积](../../src/ms_pred/nn_utils/dgl_modules.py) · [图网络与读取](../../src/ms_pred/nn_utils/nn_utils.py)

$$
g_F=\frac{1}{|V_F|}\sum_{v\in V_F}h_v^{(T)}.
$$

## 3. 从原子评分得到候选碎片图

设 $f_F$ 是碎片的 18 维元素计数，$b_F$ 是节点记录的累计断键权重。对常规计数 $n=0,\ldots,254$，每个元素的数目用 8 个绝对正弦表示；对所有元素拼接得到 $\phi(f)$ 的 144 维。这样，网络同时得到保留部分和缺失部分的组成。断键特征 $o_F$ 是 $\min(b_F,6)$ 的 7 维 one-hot。用 $\Vert$ 表示拼接，生成器在每个原子上构造向量并计算评分。[计数编码](../../src/ms_pred/nn_utils/form_embedder.py) · [生成器前向计算](../../src/ms_pred/dag_pred/gen_model.py)

$$
\begin{aligned}
\phi_j(n)&=\left|\sin(2\pi n/2^j)\right|,\quad j=2,\ldots,9,\\
t_v&=g_M\Vert(g_M-g_F)\Vert h_v^{(T)}\Vert o_F\Vert\phi(f_F)\Vert\phi(f_M-f_F),\\
s_v&=w_2^\top\operatorname{ReLU}(W_1t_v+b_1)+b_2,\qquad p_v=\sigma(s_v).
\end{aligned}
$$

这里 $t_v$ 的长度为 $3\times512+7+2\times144=1831$。每个原子独立经过 sigmoid，因此多个原子都可能得到高分。移除一个原子后，在剩余图中枚举非空连通分量，每个分量成为候选子图。每一步的原子集都严格缩小。不同移除顺序可能到达相同子图，所以合并路径后得到有向无环图。根分数为 1，沿已探索路径依次乘上所选原子的评分。

$$
P_{\mathrm{new}}=P_{\mathrm{parent}}\,p_v,\qquad
P(\pi)=\prod_{j\in\pi}p_j .
$$

解码器逐层按候选展开评分排序。结构哈希相同的记录保留已遇到的较高分数，并记录父节点。对同一分子式，另一个经验准则保留原图边界切割代价最低的候选，允许并列。令 $\partial F$ 为原图中恰好一端在 $F$ 内的键，$w_e$ 为实现的键类型权重（单、双、三键为 1、2、3），则

$$
C(F)=\sum_{e\in\partial F}w_e
\begin{cases}2,&e\text{ is C--C},\\1,&\text{otherwise}.\end{cases}
$$

初始阈值为 0，候选数足够多时以当前第 100 名的分数剪枝。母体深度为 0，默认搜索到深度 3，最后至多将 100 个节点交给 Score。图中一条边代表一次搜索操作。要把某一条路径解释为实验中的反应机理，需要独立化学证据。[搜索与剪枝](../../src/ms_pred/dag_pred/gen_model.py) · [连通分量与断键代价](../../src/ms_pred/magma/fragmentation.py)

## 4. 从原子集合推导候选峰位

记 $m_0(F)$ 为保留的原子及它们在母体上所带氢的单同位素质量，$h_F$ 和 $h_M$ 分别为碎片与母体的原有氢数。设 $k$ 为氢原子数的整数偏移，$s=+1$ 对应正离子，$s=-1$ 对应负离子。两份工作台离子选项都只有一个电荷。对其两类通道，峰位数值与允许的整数范围为

$$
\begin{aligned}
x(F,k,c)&=m_0(F)+k\,m({}^{1}\mathrm H)+\Delta_c,\\
\Delta_{\mathrm{adduct}}&=s\,[m({}^{1}\mathrm H)-m_e],\qquad
\Delta_{\mathrm{electron}}=-s\,m_e,\\
-\min(6,b_F,h_F)&\le k\le \min(6,b_F,h_M-h_F).
\end{aligned}
$$

第一类沿用所选质子化或去质子化的质量偏移，第二类只作电荷对应的电子质量修正，容纳电荷迁移的候选解释。每个碎片分配 $2\times13=26$ 个槽，再用上式屏蔽无效槽。根节点的 $b_F=0$，因而只允许 $k=0$。$b_F$ 来自解码器逐步记录的键权重，与上一节对原图边界重新计算的 $C(F)$ 含义不同。[氢数与基础质量](../../src/ms_pred/magma/fragmentation.py) · [电荷与质量通道](../../src/ms_pred/dag_pred/dag_data.py)

## 5. 从整组碎片推导各通道的强度

Score 用自己的四轮 GGNN 再次编码母体和碎片。它将 $g_M$、$g_M-g_F$、$g_F$、$o_F$ 和两组分子式编码拼接，得到 $3\times256+7+2\times144=1063$ 维。经过线性层、ReLU 和输出线性层后，每个碎片成为一行 256 维向量，组成矩阵 $X$。训练用到的 dropout 在工作台评估模式中关闭。[强度网络](../../src/ms_pred/dag_pred/inten_model.py)

在一层集合注意力中，头 $h$ 把每行分别投影为查询、键和值（偏置略写）。八个头各用 $d_h=32$ 维。$M_{\mathrm{pad}}$ 在有效键位置为 0，在填充键位置屏蔽该列；softmax 在每个查询行上运算。

$$
\begin{aligned}
Q_h&=XW_{Qh},\quad K_h=XW_{Kh},\quad V_h=XW_{Vh},\\
A_h&=\operatorname{softmax}_{\mathrm{row}}
\left(Q_hK_h^\top/\sqrt{32}+M_{\mathrm{pad}}\right)V_h,\\
Y&=\operatorname{LN}\big(X+[A_1\Vert\cdots\Vert A_8]W_O+b_O\big),\\
X'&=\operatorname{LN}\big(Y+\operatorname{FFN}(Y)\big).
\end{aligned}
$$

前馈网络为 256 → 1024 → 256，两层之间用 ReLU；两次层归一化都位于残差相加之后。连续三层让某个碎片的输出随同一母体的其他候选而变化。最终两个独立线性头各将 256 维映成 26 维，得到每个通道 $i=(F,k,c)$ 的强度分值 $u_i$ 和分配分值 $a_i$。[注意力与层归一化](../../src/ms_pred/nn_utils/transformer_layer.py) · [双输出头](../../src/ms_pred/dag_pred/inten_model.py)

模型内部用 0 至 1500 的 15,000 个等距边界组织附近的质量值。令 $b_j=1500j/14999$，$j=0,\ldots,14999$。推断时选择第一个大于或等于候选质量的边界，高于上界时归入末组。设 $B$ 为同组有效通道的集合。先对 $a_i$ 做组内 softmax，再加权合并强度分值并经过 sigmoid，最后按原权重分回各通道。空组输出零。

$$
\alpha_i=\frac{e^{a_i}}{\sum_{j\in B}e^{a_j}},\qquad
\bar u_B=\sum_{j\in B}\alpha_j u_j,\qquad
I_B=\sigma(\bar u_B),\qquad I_i=\alpha_i I_B .
$$

因为权重和为 1，分回各通道后仍有 $\sum_{i\in B}I_i=I_B$。例如池化后的强度为 0.6，两项分配权重为 0.8 和 0.2，就得到 0.48 和 0.12。由 softmax 的导数可进一步得出下面两式。提高一个通道的分配分数，只有在该通道的强度分值超过组均值时才会提高整组强度；与此同时，该通道自身的分配份额会上升。[分组、屏蔽与强度分配](../../src/ms_pred/dag_pred/inten_model.py)

$$
\frac{\partial I_B}{\partial u_j}=I_B(1-I_B)\alpha_j,\qquad
\frac{\partial I_B}{\partial a_j}=I_B(1-I_B)\alpha_j(u_j-\bar u_B).
$$

## 6. 从模型输出到可复核的谱峰

联合模型在同一原子掩码下，将与已记录质量相差小于 0.0001 的重复通道累加强度。工作台再保留正质量、正强度条目，将质量舍入到小数点后五位，并按该键合并。设 $\tilde I_r$ 与 $\tilde x_r$ 是第一轮合并后的强度和峰位，最终 CSV 的相对强度为

$$
J(x)=\sum_{r:\,\operatorname{round}(\tilde x_r,5)=x}\tilde I_r,\qquad
R(x)=100\,\frac{J(x)}{\max_y J(y)} .
$$

内部约 0.1 的分组用于分配信号。导出的横坐标仍由各个候选质量计算，五位小数表示输出精度。工作台直接按模型强度归一化。[联合模型合峰](../../src/ms_pred/dag_pred/joint_model.py) · [工作台峰表](../predict_iceberg.py)

**用真实中间值走完一次推断。** 咖啡因的中性质量为 194.080375560 u。选 $[M+H]^+$ 后前体为 195.087652012。QTOF、20 eV 的推断保留 99 个节点。两个掩码 4092 与 1023 表示不同原子子集，基础组成都为 $\mathrm{C_6H_7N_3O}$。在质子化质量约定下，加上 1.007276452 u 得 138.066188296。两者生成路径评分分别为 0.739459 和 0.660213，在该峰位的强度贡献分别是 0.65227842 和 0.00175434。

$$
J(138.06619)\simeq0.65227842+0.00175434=0.65403276,\qquad
100\,\frac{0.65227842}{0.65403276}\simeq99.73\% .
$$

这是 284 个预测峰中最强的一项，导出相对强度为 100。MassBank 基峰在 138.0657，以实测为分母的偏差为 +3.55 ppm。峰位符合所提元素组成；图中的 99.73% 和 0.27% 由模型分配，实验谱只给出这个位置的合计信号。[子图、原子编号与推断脚本](TRACE.md) · [14 个实测峰的逐项比较](CAFFEINE.md)

## 7. 如何从训练数据学习这些参数

### 7.1 生成器的监督与二元交叉熵

训练集提供母体结构和实测谱。预处理枚举候选碎片，以质量匹配和经验断键代价选择能解释实测峰的子图，裁剪出连接这些子图的路径。在有监督的父片段中，生成器以其记录的可移除原子为正例，其他真实原子为负例。记 $y_v\in\{0,1\}$，有效原子总数为 $N$，则独立伯努利似然取负对数后得到

$$
\begin{aligned}
\mathcal L_{\mathrm{gen}}
&=-\frac1N\sum_v[y_v\ln p_v+(1-y_v)\ln(1-p_v)]\\
&=\frac1N\sum_v[\operatorname{softplus}(s_v)-y_vs_v],\qquad
\frac{\partial\mathcal L_{\mathrm{gen}}}{\partial s_v}=\frac{p_v-y_v}{N}.
\end{aligned}
$$

第二行由 $p_v=\sigma(s_v)$ 推出。若正例得到过低分数，导数为负，梯度下降提高其评分。代码在 sigmoid 后计算 BCE 并屏蔽填充原子。标签来自计算注释，实验没有直接标出原子移除的顺序。[碎片注释](../../src/ms_pred/magma/run_magma.py) · [原子标签](../../src/ms_pred/dag_pred/dag_data.py) · [生成损失](../../src/ms_pred/dag_pred/gen_model.py)

### 7.2 强度模型与余弦损失

本工作台的 Score 权重元数据写明 `binned_targs=True`、`loss_fn='cosine'`。分桶训练从带注释的树读取实验峰，目标桶内留最高强度。仓库的原始谱预处理包含基峰归一化和平方根变换。训练目标的生成方式和第 6 节导出时的归一化是两个步骤。实现细节上，目标使用 NumPy 默认 `digitize`，推断使用 PyTorch `bucketize(right=False)`；精确等于某个内部边界的值会落在相邻两侧。[原始谱预处理](../../src/ms_pred/common/misc_utils.py) · [分桶目标](../../src/ms_pred/dag_pred/dag_data.py)

令 $x$ 为模型预测的分桶强度向量，$y$ 为实测目标，均为非零；以下导数取范数高于数值保护阈值的情形。余弦比较归一化后方向的夹角。对内积和范数求导可得

$$
c=\frac{x^\top y}{\|x\|_2\|y\|_2},\qquad
\mathcal L_{\mathrm{spec}}=1-c,\qquad
\nabla_x\mathcal L_{\mathrm{spec}}
=\frac{cx}{\|x\|_2^2}-\frac{y}{\|x\|_2\|y\|_2}.
$$

结果满足 $x^\top\nabla_x\mathcal L_{\mathrm{spec}}=0$。将整张预测谱乘正数不会改变损失，而把强度移到目标谱没有的峰会改变方向。通过第 5 节的链式法则，误差即可回传给输出头、集合注意力和 Score 编码器。两阶段分别训练。桌面推断冻结参数，并用生成器筛选出的离散节点作为 Score 的输入。[余弦目标](../../src/ms_pred/dag_pred/inten_model.py) · [冻结与预测](../../src/ms_pred/dag_pred/joint_model.py)

### 7.3 谱熵与有干扰候选的训练

论文还研究了谱熵和对比微调。以下写出仓库的分桶形式。将两个非空谱的非负强度分别除以总强度成为分布 $p$、$q$，令 $m=(p+q)/2$。采用自然对数，约定 $0\ln0=0$。从 KL 散度展开可得归一化的 Jensen–Shannon 散度（谱熵距离）

$$
\begin{aligned}
H(p)&=-\sum_i p_i\ln p_i,\\
D(p,q)&=\frac{\operatorname{KL}(p\|m)+\operatorname{KL}(q\|m)}{\ln4}
=\frac{2H(m)-H(p)-H(q)}{\ln4}.
\end{aligned}
$$

同谱时 $D=0$；两者非零强度的支持集完全不重叠时 $D=1$。在 $p_i,q_i>0$ 时，未施加总和约束的偏导数为 $\partial D/\partial p_i=\ln(p_i/m_i)/\ln4$。从原始强度到归一化概率还有一次链式求导。代码还提供加权熵选项，先以单谱熵确定幂指数，再对强度作幂变换和总和归一化。[分桶熵实现](../../src/ms_pred/dag_pred/inten_model.py)

在包含干扰结构的批次中，候选 1 为真结构。给每个候选预测谱，计算它对同一张目标谱的熵距离 $d_i$。取升序距离 $d_{(j)}$，它们在排序后停止梯度传播。定义候选 $i$ 对第 $j$ 个名次的相容性，以温度 $\tau$ 平滑，并在有效候选上做 Sinkhorn 归一化，让行与列的和逼近 1。令 $P_{11}$ 为真结构占据首位的软分配量。

$$
K_{ij}=\exp\!\left(-\frac{|d_i-d_{(j)}|}{\tau}\right),\qquad
P=\operatorname{Sinkhorn}(K),\qquad
\mathcal L=\mathcal L_{\mathrm{spec,true}}+
\lambda\max\{0,-\ln(P_{11}+0.5)\}.
$$

这里的 Sinkhorn 写成对指数核交替归一化，代码等价地把负绝对差和温度传入库函数。$P_{11}\ge0.5$ 时附加项为零。公开 Score 权重记录 $\tau=0.05$、$\lambda=1$。这些值与基本余弦损失可从检查点核对；完整训练批次、是否对这一份权重执行过每种可选微调，不能只靠配置重建。论文成绩需与论文对应的数据、训练流程和候选集合一起理解。[有干扰结构的损失](../../src/ms_pred/dag_pred/inten_model.py) · [论文中的训练与检索](https://www.nature.com/articles/s41592-026-03376-4)

### 7.4 参数怎样更新

代码使用 Adam。记参数为 $\theta$，梯度为 $g_t$（实现启用权重衰减时包含相应项）。一阶矩估计梯度方向，二阶矩调节不同参数的步长。初始化为零时，偏差修正抵消初期矩估计偏小的问题。

$$
\begin{aligned}
m_t&=\beta_1m_{t-1}+(1-\beta_1)g_t,&
v_t&=\beta_2v_{t-1}+(1-\beta_2)g_t^{\odot2},\\
\hat m_t&=m_t/(1-\beta_1^t),&
\hat v_t&=v_t/(1-\beta_2^t),\\
\theta_t&=\theta_{t-1}-\eta_t\,\hat m_t/(\sqrt{\hat v_t}+\epsilon).
\end{aligned}
$$

两份权重记录的初始学习率基准 $\eta_0$ 分别为 0.000996 与 0.000736，权重衰减分别为 0 与 $10^{-7}$。仓库的调度器以 $t$ 为优化步数，在前 1000 步取因子 $1-e^{-t/1000}$，此后取 $\gamma^{\lfloor(t-1000)/5000\rfloor}$，再乘基准学习率。Generate、Score 的 $\gamma$ 分别为 0.7214、0.825。工作台加载训练好的数值执行前向计算。[生成优化器](../../src/ms_pred/dag_pred/gen_model.py) · [强度优化器](../../src/ms_pred/dag_pred/inten_model.py) · [学习率调度](../../src/ms_pred/nn_utils/nn_utils.py)

## 8. 怎样从谱图得到候选结构排名

工作台给定一个结构，输出一张预测谱。另行运行上游检索时，需要一张或多张实测谱、对应碰撞能量和候选结构集。上游代码对每个候选逐一预测，按能量对齐，实验谱分桶取最大值，候选预测在同桶相加。默认距离为谱熵距离，默认还裁去前体附近及更高质量的桶（从约前体 *m/z* 减 1 开始）。在非空实测谱中，记 $n_e$ 为裁剪后能量 $e$ 的非零桶数，上游以此加权。

$$
\begin{aligned}
w_e&=\mathbf{1}[n_e\ge1]+3\mathbf{1}[n_e\ge5],\\
D_{\mathrm{candidate}}&=\frac{\sum_e w_e\,D(p_e,q_e)}{\sum_e w_e},\qquad \sum_e w_e>0 .
\end{aligned}
$$

在这个规则下，含至少 5 个观测桶的碰撞能量权重为 4，含 1–4 个为 1。依 $D_{\mathrm{candidate}}$ 从小到大排序；若真实结构没有进入候选集，就无法在排名中找到它。给定一组带真值的查询，top-$k$ 指正确结构名次不超过 $k$ 的比例。它与谱峰强度百分比、单个未知物的身份置信度有不同定义。咖啡因逐峰示例另外演示了按质量容差配对的线性余弦，便于检查每条实测峰。[检索入口](../../src/ms_pred/dag_pred/iceberg_elucidation.py) · [多能量谱距](../../src/ms_pred/retrieval/retrieval_benchmark.py) · [逐峰对照](CAFFEINE.md)

## 9. 核对模型配置与数值

在已安装的工作台根目录执行以下 PowerShell 命令即可核对网络层数、隐藏维度、损失配置以及实际投影矩阵的形状。两份权重的 SHA-256 由安装器核验。重现本文的咖啡因主峰可运行 `desktop/theory/trace_base_peak.py`；只复算实测峰匹配则可用标准库脚本 `desktop/theory/reproduce_caffeine.py`。[权重摘要与安装器](../install.ps1) · [模型中间量](TRACE.md) · [实验数据与脚本](CAFFEINE.md)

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
