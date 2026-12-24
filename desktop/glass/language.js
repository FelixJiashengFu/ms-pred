"use strict";

window.WorkbenchText = (() => {
  const labels = {
    pageTitle: ["ICEBERG 2.0 · 分子质谱工作台", "ICEBERG 2.0 · MS/MS Workbench"],
    workbench: ["分子质谱工作台", "MS/MS Workbench"],
    engine: ["本地 CPU", "Local CPU"],
    guide: ["模型原理", "Model guide"],
    language: ["界面语言", "Interface language"],
    history: ["历史记录", "History"],
    parameters: ["预测参数", "Prediction parameters"],
    moleculeInput: ["分子输入", "Molecule"],
    examples: ["载入示例", "Examples"],
    caffeine: ["咖啡因", "Caffeine"],
    aspirin: ["阿司匹林", "Aspirin"],
    name: ["分子名称", "Molecule name"],
    enterName: ["输入分子名称", "Enter a molecule name"],
    enterSmiles: ["输入分子的 SMILES 结构", "Enter a SMILES string"],
    zoom: ["放大分子结构", "Enlarge molecular structure"],
    structure: ["分子结构", "Molecular structure"],
    conditions: ["采集条件", "Acquisition settings"],
    sweep: ["多能量扫描", "Energy sweep"],
    sweepTip: ["多个能量用逗号分隔，例如 10, 20, 40", "Separate energies with commas, e.g. 10, 20, 40"],
    batch: ["CSV 批量预测", "Predict from CSV"],
    import: ["导入实测谱", "Import spectrum"],
    matches: ["峰匹配", "Matches"],
    series: ["批次", "Batch"],
    matchesCSV: ["逐峰匹配 CSV", "Peak matches CSV"],
    ranking: ["批次排名 CSV", "Batch ranking CSV"],
    isomers: ["同分异构体对比", "Compare isomers"],
    library: ["整批谱库 MGF", "Batch library MGF"],
    report: ["分析报告 JSON", "Analysis report JSON"],
    cosine: ["余弦相似度", "Cosine"],
    coverage: ["强度覆盖率", "Coverage"],
    pairs: ["匹配峰", "Matched"],
    median: ["|ppm| 中位数", "Median |ppm|"],
    tolerance: ["容差", "Tolerance"],
    units: ["容差单位", "Tolerance unit"],
    apply: ["应用", "Apply"],
    filter: ["筛选实测峰", "Filter measured peaks"],
    all: ["全部实测峰", "All measured"],
    paired: ["已匹配", "Matched"],
    unpaired: ["未匹配", "Unmatched"],
    more: ["显示更多", "Show more"],
    noRows: ["当前筛选下没有峰", "No peaks match this filter."],
    noMeasurement: ["导入一张实测谱，逐峰检查质量误差和强度差异。", "Import a measured spectrum to inspect mass errors and intensities."],
    measuredMz: ["实测 m/z", "Obs. m/z"],
    predictedMz: ["预测 m/z", "Pred. m/z"],
    measuredI: ["实测 %", "Obs. %"],
    predictedI: ["预测 %", "Pred. %"],
    matchHelp: ["点击 m/z 定位谱峰。误差按预测值减实测值计算，ppm 以实测值为分母。", "Select an m/z to inspect the peak. Errors are predicted minus measured. Ppm uses measured m/z."],
    rankingHelp: ["点击名称查看结果。按余弦相似度排序，电荷不符或前体差超过 0.05 Da 的结果不参与排名。相似度不能单独确证结构。", "Select a name to inspect a run. Ranking by cosine excludes charge mismatches and precursor differences above 0.05 Da. A score alone cannot identify a structure."],
    noRanking: ["按输入顺序显示。导入一张实测谱即可比较整批结果。", "In input order. Import one measured spectrum to rank this batch."],
    window: ["采集范围", "Scan range"],
    fullRange: ["全谱", "Full range"],
    inRange: ["范围内预测峰 {n}", "{n} predicted in range"],
    charge: ["电荷不符", "Charge mismatch"],
    precursorMismatch: ["前体质量不符", "Precursor mismatch"],
    excluded: ["{reason}，此项不参与排名。请检查实测谱和离子形式。", "{reason}. Excluded from ranking. Check the spectrum and adduct."],
    close: ["关闭", "Close"],
    choose: ["选择文件", "Choose file"],
    paste: ["或粘贴文本", "Or paste text"],
    clearData: ["恢复自动匹配", "Use auto"],
    useCaffeine: ["载入咖啡因实测谱", "Load caffeine"],
    exampleBatch: ["填入示例", "Fill example"],
    importHelp: ["支持单张 MGF、MSP、MassBank 或两列峰表（m/z、强度）。限 2 MiB，UTF-8。导入后本次会话会一直用这张谱做对照，直至恢复自动匹配。", "One MGF, MSP, MassBank record or a two-column peak list (m/z, intensity). UTF-8, up to 2 MiB. The spectrum stays active for this session until you choose Use auto."],
    batchHelp: ["UTF-8 CSV，最多 100 行，1 MiB。必填 smiles。省略采集条件时使用 [M+H]+、QTOF、20 eV。点击下方示例查看完整列名。", "UTF-8 CSV, up to 100 runs and 1 MiB. Only smiles is required. Defaults are [M+H]+, QTOF and 20 eV. Fill example shows every column."],
    fileError: ["请选择符合大小限制的 UTF-8 文本文件。", "Choose a UTF-8 text file within the size limit."],
    noData: ["请先选择文件或粘贴数据。", "Choose a file or paste data first."],
    invalidTolerance: ["请输入大于零的有限容差。", "Enter a finite, positive tolerance."],
    analyzing: ["正在匹配谱峰…", "Matching peaks…"],
    measuredLoaded: ["实测谱已更新", "Measured spectrum updated"],
    analysisDone: ["已按 {value} {unit} 重新匹配", "Recalculated at {value} {unit}"],
    batchDone: ["已保存 {n} 个预测结果", "Saved {n} predictions"],
    batchHistory: ["{n} 个结果", "{n} runs"],
    batchActive: ["正在预测第 {n} 项  ·  {seconds} 秒", "Predicting {n}  ·  {seconds} s"],
    activeRef: ["固定对照", "Pinned"],
    autoRef: ["自动对照", "Auto"],
    focusMz: ["在谱图中查看 {mass}", "Inspect {mass} on the spectrum"],
    adduct: ["离子形式", "Adduct"],
    instrument: ["仪器类型", "Instrument"],
    energy: ["碰撞能量", "Collision energy"],
    run: ["运行预测", "Run prediction"],
    cancel: ["取消预测", "Cancel prediction"],
    cancelling: ["正在取消…", "Cancelling…"],
    result: ["预测结果", "Prediction"],
    export: ["导出结果", "Export"],
    png: ["高清 PNG", "High-resolution PNG"],
    svg: ["SVG 矢量图", "SVG vector graphic"],
    csv: ["CSV 峰表", "CSV peak table"],
    mgf: ["MGF 质谱", "MGF spectrum"],
    folder: ["打开结果文件夹", "Open results folder"],
    precursor: ["前体离子", "Precursor"],
    basePeak: ["基峰", "Base peak"],
    peakCount: ["预测峰数", "Predicted peaks"],
    analysis: ["谱图分析", "Spectrum analysis"],
    views: ["结果视图", "Result views"],
    spectrum: ["谱图", "Spectrum"],
    peaks: ["峰表", "Peaks"],
    log: ["日志", "Log"],
    predicted: ["预测谱", "Predicted"],
    overlay: ["实测谱", "Measured"],
    rank: ["强度排名", "Intensity rank"],
    intensityPercent: ["相对强度 (%)", "Relative intensity (%)"],
    loading: ["正在载入工作台…", "Loading workbench…"],
    weights: ["MassSpecGym 权重", "MassSpecGym weights"],
    closeHistory: ["关闭历史记录", "Close history"],
    closeStructure: ["关闭分子结构", "Close molecular structure"],
    enlarged: ["放大的分子结构", "Enlarged molecular structure"],
    reference: ["实测谱", "Measured spectrum"],
    invalidStructure: ["无法解析结构", "Invalid structure"],
    waitingStructure: ["等待分子结构", "Enter a structure"],
    sample: ["初始示例", "Built-in example"],
    done: ["预测完成  ·  {name}  ·  已保存", "Prediction complete  ·  {name}  ·  Saved"],
    cancelled: ["预测已取消", "Prediction cancelled"],
    running: ["本地 CPU 正在预测  ·  {seconds} 秒", "Predicting on local CPU  ·  {seconds} s"],
    invalidEnergy: ["请输入 1–100 个不重复的正数能量 (eV)，多个值用逗号隔开。", "Enter 1–100 distinct positive energies (eV), separated by commas."],
    invalidSmiles: ["请填写一个有效的中性分子 SMILES", "Enter a valid SMILES for a neutral molecule."],
    startFailed: ["预测启动失败", "Unable to start prediction."],
    starting: ["正在启动本地模型…", "Starting local model…"],
    restored: ["已载入  ·  {name}", "Loaded  ·  {name}"],
    folderOpened: ["已打开结果文件夹", "Opened results folder"],
    exported: ["已导出 {format} 文件", "Exported {format} file"],
    sampleFailed: ["无法载入示例与模型参数", "Unable to load the example and model settings."],
    sampleLoaded: ["已载入咖啡因示例谱", "Loaded the caffeine example spectrum"],
    sampleLog: ["已载入咖啡因示例谱  ·  本地 CPU", "Loaded the caffeine example spectrum  ·  Local CPU"],
    presetLoaded: ["已载入{name}参数", "Loaded settings for {name}"],
    chartAria: ["MS/MS 质谱。可用左右方向键浏览峰位。", "MS/MS spectrum. Use the left and right arrow keys to browse peaks."],
    waitingResult: ["等待预测结果", "Waiting for a prediction"],
    peakKind: ["预测", "Predicted"],
    measuredKind: ["实测", "Measured"],
    relative: ["相对强度", "Relative intensity"],
    guideFailed: ["无法打开模型原理", "Unable to open the model guide."],
    preferenceFailed: ["无法保存语言选择", "Unable to save the language preference."],
    inferenceSummary: ["{name}：{peaks} 个峰，前体 m/z {mz}，模型加载与推断耗时 {seconds} 秒",
                       "{name}: {peaks} peaks, precursor m/z {mz}, model load + inference {seconds} s"],
  };

  // Native engine diagnostics stay intact when they contain filenames or external library output.
  const diagnostics = [
    ["请等待当前任务结束", "Wait for the current job to finish."],
    ["缺少预测参数", "Prediction parameters are missing."],
    ["历史记录已不存在", "This history entry is no longer available."],
    ["请等待当前预测结束", "Wait for the current prediction to finish."],
    ["尚无可导出的预测结果", "Run a prediction before exporting."],
    ["请选择 PNG、SVG、CSV 或 MGF 格式", "Choose PNG, SVG, CSV or MGF."],
    ["请为高清导出选择新文件名，以保留原始谱图", "Choose a new filename to preserve the original spectrum."],
    ["分子名称必须为单行可显示文字。", "Enter a printable molecule name on one line."],
    ["请填写单行 SMILES 结构。", "Enter a SMILES string on one line."],
    ["碰撞能量必须是大于零的数值。", "Collision energy must be a number greater than zero."],
    ["碰撞能量必须是大于零的有限数值。", "Collision energy must be a finite number greater than zero."],
    ["请选择正离子或负离子加合物。", "Select a positive or negative ion adduct."],
    ["请选择 QTOF 或 Orbitrap。", "Select QTOF or Orbitrap."],
    ["峰表中没有数据。", "The peak table is empty."],
    ["预测已取消。", "Prediction cancelled."],
    ["无法识别该 SMILES，请输入一个完整、连通的分子结构。", "Enter a valid SMILES for a single connected molecule."],
    ["请输入分子的电中性结构，通过加合离子设置电离方式。", "Enter the neutral structure and specify ionization with the adduct."],
    ["预测进程未生成谱图文件。", "The prediction did not produce a spectrum file."],
    ["本地原理文档缺失", "Local model guide is missing."],
    ["未发现有效谱图", "No spectrum found."],
    ["请选择 UTF-8 文本。", "Expected UTF-8 text."],
    ["文件超过 2 MiB。", "Spectrum exceeds the 2 MiB limit."],
    ["谱峰表行数过多。", "Too many lines in spectrum."],
    ["单张谱最多 20,000 个峰。", "At most 20,000 peaks per spectrum."],
    ["请输入 m/z 和强度两列。", "Specify one m/z column and one intensity column."],
    ["每次只能导入一张实测谱。", "Import one spectrum at a time."],
    ["请选择单条 MassBank 记录。", "Import one MassBank record at a time."],
    ["请选择单条 MSP 记录。", "Import one MSP entry at a time."],
    ["请只导入一个完整的 BEGIN IONS … END IONS 离子块。", "Import exactly one complete BEGIN IONS … END IONS block."],
    ["请选择一张二级质谱。", "Select a tandem MS/MS (MS2) spectrum."],
    ["没有强度大于零的峰。", "No positive-intensity peaks found."],
    ["采集范围内没有实测峰。", "No measured peaks inside the scan window."],
    ["请缩小容差或采集范围，候选峰对过多。", "Too many candidate pairs. Reduce the tolerance or scan range."],
    ["前体电荷数据相互矛盾。", "Conflicting precursor charges."],
    ["前体质量数据相互矛盾。", "Conflicting precursor masses."],
    ["前体电荷不能为零。", "Precursor charge must be nonzero."],
    ["请填写一个前体电荷，例如 1+ 或 2-。", "Specify one precursor charge, for example 1+ or 2-."],
    ["采集范围格式应为 m/z 100-1000。", "Expected a scan range such as m/z 100-1000."],
    ["请选择一份最多 1 MiB 的 CSV。", "Expected a CSV file up to 1 MiB."],
    ["无效的质量容差。", "Invalid tolerance."],
    ["批次不完整，请检查带编号的预测文件夹。", "Incomplete batch. Check numbered prediction folders."],
    ["预测文件夹与 summary.csv 不一致。", "Prediction folders do not match summary.csv."]
  ];
  const diagnosticPrefixes = [
    ["正在本地 CPU 上运行 ICEBERG 2.0 · ", "Running ICEBERG 2.0 on local CPU · "],
    ["结果已保存到 ", "Results saved to "],
    ["找不到本地 ICEBERG 环境：", "Local ICEBERG environment not found: "],
  ];
  const attributes = ["aria-label", "title", "placeholder", "alt"];
  let language = "zh";

  function text(key, values = {}) {
    return labels[key][language === "en" ? 1 : 0].replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
  }
  function apply(value) {
    language = value === "en" ? "en" : "zh";
    document.documentElement.lang = language === "en" ? "en" : "zh-CN";
    for (const element of document.querySelectorAll("[data-copy]")) element.textContent = text(element.dataset.copy);
    for (const attr of attributes) {
      for (const element of document.querySelectorAll("[data-" + attr + "-key]")) {
        element.setAttribute(attr, text(element.getAttribute("data-" + attr + "-key")));
      }
    }
    return language;
  }
  function diagnostic(original) {
    const index = language === "en" ? 1 : 0;
    for (const pair of diagnostics) if (pair.includes(original)) return pair[index];
    if (language === "zh") {
      const peak = /^Invalid peak (\d+):/.exec(original);
      if (peak) return "第 " + peak[1] + " 个峰无效，m/z 应大于零，强度须为非负有限数值。";
      const count = /^Expected (\d+) columns on data row (\d+)\./.exec(original);
      if (count) return "第 " + count[2] + " 行格式有误，需要 " + count[1] + " 列数据。";
      if (original.startsWith("Declared peak count")) return "记录中声明的峰数与实际行数不一致。";
      if (original.startsWith("Duplicate ")) return "发现重复字段，请检查是否混入了多张谱图。";
    }
    for (const key of ["guideFailed", "preferenceFailed", "sampleFailed", "startFailed"]) {
      if (labels[key].includes(original)) return text(key);
    }
    for (const pair of diagnosticPrefixes) {
      const prefix = pair.find(value => original.startsWith(value));
      if (prefix) return pair[index] + original.slice(prefix.length);
    }
    const code = /^(?:预测进程退出，状态码为 (\d+)。|Prediction process exited with status (\d+)\.)$/.exec(original);
    if (code) {
      const value = code[1] || code[2];
      return language === "en" ? "Prediction process exited with status " + value + "." : "预测进程退出，状态码为 " + value + "。";
    }
    const summary = /^(.+): (\d+) peaks, precursor m\/z (\d+\.\d+), model load \+ inference (\d+\.\d+) s$/.exec(original);
    if (summary) {
      const [, name, peaks, mz, seconds] = summary;
      return text("inferenceSummary", {name, peaks, mz, seconds});
    }
    return original;
  }
  return {apply, text, diagnostic, get language() { return language; }};
})();
