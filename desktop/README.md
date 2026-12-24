# ICEBERG 2.0 分子质谱工作台

**中文** | [English](README.en.md)

在 Windows 上从分子的 SMILES 预测串联质谱（MS/MS）。输入一个中性分子的结构，选择离子形式、仪器和碰撞能量，工作台就会用本机 CPU 生成谱峰的位置与相对强度。

工作台 **v1.2.0** 支持中英文切换。安装后，预测、对照实测谱、候选排序和阅读模型原理都可以离线完成。模型仍使用 ICEBERG 2.0 公开的 MassSpecGym 权重。

![工作台展示咖啡因在 20 eV 下的预测谱与 MassBank 实测谱](assets/workbench.png)

## 跟着一个峰理解模型

咖啡因在 20 eV 下的预测基峰为 **m/z 138.06619**。点开下面任一页，可以从自己感兴趣的环节开始。

1. [从中性分子到带电碎片](theory/PHYSICS-CHEMISTRY.md)　用同位素质量计算前体，理解碰撞能量、碎裂和仪器读数。
2. [从分子图到预测强度](theory/MODEL.md)　跟踪生成器和强度模型的输入、计算和输出。
3. [查看基峰的实际推断记录](theory/TRACE.md)　把同一预测峰追溯到模型保留的原子子图。
4. [用原始文件复算咖啡因](theory/CAFFEINE.md)　逐行比对实测峰，计算 ppm 误差，检验改变匹配容差会发生什么。

## 安装和启动

1. 将本版本完整源码或工作台 ZIP 解压到可写目录，保留根目录下的 `src` 和 `desktop`。如果已在当前目录安装好依赖和模型，可直接执行第 3 步。
2. 在 **64 位 Windows** 中双击 `desktop\Install.cmd`。首次安装需要联网。安装程序会准备 uv 和 64 位 Python 3.11，将依赖装入仓库根目录的 `.venv`，从作者公开的 MassSpecGym 下载包获取两份模型权重，并校验 SHA-256。权重保存在 `models\iceberg-2.0`。
3. 双击 `desktop\Run-Workbench.cmd` 打开工作台并在工具栏选择语言。窗口使用 Microsoft Edge WebView2 Runtime。系统缺少该组件时，可安装 Microsoft 的 Evergreen Runtime。[WebView2 下载页](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section)

如果已经下载 `iceberg_dag_gen_msg_best.ckpt` 和 `iceberg_dag_inten_msg_best.ckpt`，可将它们放入同一目录，并在**仓库根目录**打开 PowerShell 执行以下命令。将示例路径替换为自己的权重目录。

```powershell
.\desktop\Install.cmd -WeightsDirectory "D:\Downloads\ICEBERG-weights"
```

## 跑一次咖啡因预测

在左侧选择 **载入示例 → 咖啡因**，点击结构图可放大查看。保持 `[M+H]+`、`QTOF` 和 `20 eV`，点击 **运行预测**。本机 Windows 单线程 CPU 验证得到前体离子 **m/z 195.08765**，基峰 **m/z 138.06619**，共 **284 个预测峰**。开启 **实测谱** 可以看到 MassBank 在相同碰撞能量下记录的基峰 **m/z 138.0657**。[咖啡因示例文件](examples/caffeine/) · [MassBank 实测记录 BML00705](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705)

要预测自己的分子，可粘贴一个连通、电中性的 SMILES，选择 `[M+H]+` 或 `[M-H]-`、`QTOF` 或 `Orbitrap`，并以 eV 填入碰撞能量。预测期间可以查看运行日志或取消。预测完成后可查看按强度排序的峰表，通过 **历史记录** 恢复以前的参数和结果。

- **查看细节**　将鼠标移至谱峰查看读数，按住 Ctrl 滚动鼠标滚轮可缩放界面。
- **导出**　选择 3600 × 1728 的 PNG 或可放大的 SVG 保存图像，使用 CSV 或 MGF 保存峰数据。
- **查找结果**　从导出菜单选择 **打开结果文件夹**。面板运行记录位于 `%LOCALAPPDATA%\ICEBERG-Workbench\runs`，命令行预测默认位于同一应用目录下的 `predictions`。可用环境变量 `ICEBERG_DATA_DIR` 自定义应用数据目录。

## 用一张实测谱比较多个结构

1. 先试 **载入示例 → 同分异构体对比**。工作台直接打开三次已保存的模型推断。三个结构的中性单同位素质量均为 194.080376 Da，预测采用相同的正离子、QTOF 和 20 eV 条件。[原始输入](examples/isomers.csv) · [预测汇总](examples/isomers/summary.csv)
2. 在 **批次** 中点击名称，查看该结构。正向蓝线对应预测，反向橙线对应实测。拖选横轴区间放大，双击或按 0 复位。左右方向键浏览峰，加减键缩放。在 **峰匹配** 内筛选未匹配的峰，点击任一 m/z 可定位到图上。
3. 点击 **导入实测谱** 选择文件或粘贴文本。支持单个 MGF 离子块、MSP 记录、MassBank 文本或两列 m/z 和强度（CSV、TSV、空格）。文件采用 UTF-8，最多 2 MiB、20,000 个峰。等质量峰先累加强度，零强度峰不计入匹配。重复导入覆盖当前会话的对照谱。关闭程序不会自动保存导入的峰表。通过 **恢复自动匹配** 解除固定。
4. 选择 **CSV 批量预测**，按[模板](examples/batch.csv)输入 1–100 行。仅 `smiles` 必填，默认使用 `[M+H]+`、QTOF、20 eV。桌面导入的 CSV 限 1 MiB。每批只加载一次模型。单个分子可直接在碰撞能量栏输入 `10,20,40`。每个能量单独推断，结果不合并。历史记录可以恢复整批预测。
5. 从 **导出结果** 保存逐峰 CSV、排名 CSV、JSON 分析报告或整批 MGF 谱库。JSON 包含当前结构、条件、两张峰表、匹配详情和整批摘要。分享前请检查这些数据是否适合公开。PNG 和 SVG 保存完整质量范围，并遵循实测谱显示开关。

### 如何理解分数

修改容差后点击 **应用**。ppm 的分母是实测 m/z。容差边界计入匹配，所有可选峰对按绝对质量差从小到大分配，每个峰只用一次。若实测文件提供扫描窗口，两张谱都在该范围内评分，否则使用全谱。缩放只改变视图。余弦分子为配对强度乘积之和，分母用范围内两张谱各自的全部线性强度计算 L₂ 范数。覆盖率为匹配实测强度占实测总强度的比例。

按余弦降序排名，同分时比较覆盖率，再保留输入顺序。已知电荷不符、或前体差超过 0.05 Da 时只允许查看，跳过排名。这是工作台的筛选规则，与碎片匹配容差分开。缺少前体或电荷时无法执行对应检查。仪器、碰撞能量与离子形式仍需自行核对。排序只覆盖输入候选，不给出结构确证或置信概率。

| 咖啡因对照 BML00705，0.01 Da | 基峰 m/z | 匹配 | 余弦相似度 |
| --- | ---: | ---: | ---: |
| 咖啡因，20 eV | 138.06619 | 8/14 | 0.937372 |
| 异构体 B，20 eV | 138.06619 | 8/14 | 0.868326 |
| 异构体 A，20 eV | 124.05054 | 8/14 | 0.159875 |

仅咖啡因有实测对照。A、B 是为本例构造的候选结构。咖啡因能量扫描中，10、20、40 eV 的余弦相似度分别为 0.517640、0.937372、0.835559，均与同一张 **20 eV** 实测谱比较。

## 命令行预测与复算

在仓库根目录执行下面的命令。对照已有预测只需 Python 3.11+ 标准库。输出目录须为新目录。

```powershell
python desktop\compare_spectra.py
python desktop\compare_spectra.py desktop\examples\isomers --measured desktop\examples\caffeine\massbank-BML00705.txt --output-dir .\scores
.\desktop\Run-Prediction.cmd --energies "10,20,40" --output-dir .\sweep
.\desktop\Run-Prediction.cmd --batch desktop\examples\isomers.csv --output-dir .\candidates
python desktop\compare_spectra.py .\candidates --measured desktop\examples\caffeine\massbank-BML00705.txt --unit ppm --tolerance 10 --output-dir .\scores-ppm
```

批量目录按输入顺序存放 `001`、`002` 等子目录及 `summary.csv`、`library.mgf`。评分输出包含 `ranking.csv`、`matches.csv`、`report.json`。命令行默认展示排名最高的候选，全部排除时展示带有排除原因的第一项。

在仓库根目录运行下面的阿司匹林示例。Windows 单线程 CPU 验证得到前体离子 **m/z 179.03498**、**262 个预测峰**。

```powershell
.\desktop\Run-Prediction.cmd --name Aspirin --smiles "CC(=O)Oc1ccccc1C(=O)O" --adduct "[M-H]-" --instrument QTOF --energy 25
```

## 开发验证

在仓库根目录执行 `python -m unittest discover -s desktop/tests` 可离线验证解析、匹配、排序、批处理和导出。安装完成后，在 Windows 上运行 `.\.venv\Scripts\python.exe desktop\tests\smoke_windows.py --inference` 可在临时数据目录中测试 WebView2 和真实 CPU 推断。测试会自动选择临时导出位置。

工作台使用 ICEBERG 2.0 的公开 MassSpecGym 权重。NIST 训练权重由模型作者按其授权流程提供。引用研究或复用参考谱时，请查看模型、软件和数据各自的出处。[论文](https://doi.org/10.1038/s41592-026-03376-4) · [上游模型说明](https://github.com/coleygroup/ms-pred/tree/iceberg_2.0#demo) · [第三方署名](THIRD_PARTY.md)
