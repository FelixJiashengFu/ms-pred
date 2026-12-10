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
    log: ["运行日志", "Run log"],
    predicted: ["预测谱", "Predicted"],
    overlay: ["叠加实测谱", "Show measured spectrum"],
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
    invalidEnergy: ["请输入大于零的碰撞能量 (eV)", "Enter a collision energy greater than zero (eV)."],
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
