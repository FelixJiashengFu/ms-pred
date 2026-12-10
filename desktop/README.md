# ICEBERG 2.0 分子质谱工作台

**中文** | [English](README.en.md)

在 Windows 上从分子的 SMILES 预测串联质谱（MS/MS）。输入一个中性分子的结构，选择离子形式、仪器和碰撞能量，工作台就会用本机 CPU 生成谱峰的位置与相对强度。

工作台 **v1.1.0** 的顶部工具栏可以切换 **中文 / English**，也可以打开当前语言的**模型原理**。安装后，阅读原理和运行预测都可以离线进行。在浏览器打开 `desktop\theory\guide.zh.html` 或 `guide.en.html` 也可阅读本地教程。GitHub 上的每页教程也有对应语言的切换链接。

![工作台展示咖啡因在 20 eV 下的预测谱与 MassBank 实测谱](assets/workbench.png)

## 跟着一个峰理解模型

咖啡因在 20 eV 下的预测基峰为 **m/z 138.06619**。点开下面任一页，可以从自己感兴趣的环节开始。

1. [从中性分子到带电碎片](theory/PHYSICS-CHEMISTRY.md)　用同位素质量计算前体，理解碰撞能量、碎裂和仪器读数。
2. [从分子图到预测强度](theory/MODEL.md)　跟踪生成器和强度模型的输入、计算和输出。
3. [查看基峰的实际推断记录](theory/TRACE.md)　把同一预测峰追溯到模型保留的原子子图。
4. [用原始文件复算咖啡因](theory/CAFFEINE.md)　逐行比对实测峰，计算 ppm 误差，检验改变匹配容差会发生什么。

## 安装和启动

1. 下载完整的工作台发布包并解压到可写目录，保留根目录下的 `src` 和 `desktop`。也可以下载这个分支的源码 ZIP。[v1.1.0 发布包](https://github.com/FelixJiashengFu/ms-pred/releases/tag/workbench-v1.1.0) · [工作台分支 ZIP](https://github.com/FelixJiashengFu/ms-pred/archive/refs/heads/iceberg-2.0-workbench.zip)
2. 在 **64 位 Windows** 中双击 `desktop\Install.cmd`。首次安装需要联网。安装程序会准备 uv 和 64 位 Python 3.11，将依赖装入仓库根目录的 `.venv`，从作者公开的 MassSpecGym 下载包获取两份模型权重，并校验 SHA-256。权重保存在 `models\iceberg-2.0`。
3. 双击 `desktop\Run-Workbench.cmd` 打开工作台并在工具栏选择语言。窗口使用 Microsoft Edge WebView2 Runtime。系统缺少该组件时，可安装 Microsoft 的 Evergreen Runtime。[WebView2 下载页](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section)

如果已经下载 `iceberg_dag_gen_msg_best.ckpt` 和 `iceberg_dag_inten_msg_best.ckpt`，可将它们放入同一目录，并在**仓库根目录**打开 PowerShell 执行以下命令。将示例路径替换为自己的权重目录。

```powershell
.\desktop\Install.cmd -WeightsDirectory "D:\Downloads\ICEBERG-weights"
```

## 跑一次咖啡因预测

在左侧选择 **载入示例 → 咖啡因**，点击结构图可放大查看。保持 `[M+H]+`、`QTOF` 和 `20 eV`，点击 **运行预测**。本机 Windows 单线程 CPU 验证得到前体离子 **m/z 195.08765**，基峰 **m/z 138.06619**，共 **284 个预测峰**。切换 **叠加实测谱** 可以看到 MassBank 在相同碰撞能量下记录的基峰 **m/z 138.0657**。[咖啡因示例文件](examples/caffeine/) · [MassBank 实测记录 BML00705](https://massbank.eu/MassBank/RecordDisplay?id=MSBNK-Washington_State_Univ-BML00705)

要预测自己的分子，可粘贴一个连通、电中性的 SMILES，选择 `[M+H]+` 或 `[M-H]-`、`QTOF` 或 `Orbitrap`，并以 eV 填入碰撞能量。预测期间可以查看运行日志或取消。预测完成后可查看按强度排序的峰表，通过 **历史记录** 恢复以前的参数和结果。

- **查看细节**　将鼠标移至谱峰查看读数，按住 Ctrl 滚动鼠标滚轮可缩放界面。
- **导出**　选择 3600 × 1728 的 PNG 或可放大的 SVG 保存图像，使用 CSV 或 MGF 保存峰数据。
- **查找结果**　从导出菜单选择 **打开结果文件夹**。面板运行记录位于 `%LOCALAPPDATA%\ICEBERG-Workbench\runs`，命令行预测默认位于同一应用目录下的 `predictions`。可用环境变量 `ICEBERG_DATA_DIR` 自定义应用数据目录。

## 命令行预测

在仓库根目录运行下面的阿司匹林示例。Windows 单线程 CPU 验证得到前体离子 **m/z 179.03498**、**262 个预测峰**。

```powershell
.\desktop\Run-Prediction.cmd --name Aspirin --smiles "CC(=O)Oc1ccccc1C(=O)O" --adduct "[M-H]-" --instrument QTOF --energy 25
```

工作台使用 ICEBERG 2.0 的公开 MassSpecGym 权重。NIST 训练权重由模型作者按其授权流程提供。引用研究或复用参考谱时，请查看模型、软件和数据各自的出处。[论文](https://doi.org/10.1038/s41592-026-03376-4) · [上游模型说明](https://github.com/coleygroup/ms-pred/tree/iceberg_2.0#demo) · [第三方署名](THIRD_PARTY.md)
