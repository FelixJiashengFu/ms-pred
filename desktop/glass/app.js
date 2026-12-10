"use strict";

(() => {
  const get = (id) => document.getElementById(id);
  const tabs = [...document.querySelectorAll("[data-tab]")];
  const panes = [...document.querySelectorAll("[data-pane]")];
  const plot = new SpectrumPlot(get("chart"));
  const editIds = ["name", "smiles", "energy", "adduct", "instrument", "preset"];
  const run = get("run");
  const runCaption = [...run.childNodes].find(node => node.nodeType === Node.TEXT_NODE);
  const names = {Caffeine: "咖啡因", Aspirin: "阿司匹林"};
  let api, presets, current, busy = false, cancelling = false, connecting = false;
  let previewVersion = 0, previewTimer, started = 0;

  function status(text) { get("status").textContent = text; }
  function appendLog(text) {
    const log = get("log");
    log.textContent += (log.textContent ? "\n" : "") + text;
    log.scrollTop = log.scrollHeight;
  }
  function issue(error) {
    const message = error?.message || String(error);
    status(message);
    appendLog(message);
  }
  function selectTab(target) {
    for (const tab of tabs) tab.setAttribute("aria-selected", String(tab.dataset.tab === target));
    for (const pane of panes) pane.hidden = pane.dataset.pane !== target;
    if (target === "spectrum") draw();
  }
  function draw() {
    if (!current) return;
    const show = get("reference").checked && current.reference.length > 0;
    plot.setResult(current, show);
    get("attribution").textContent = show
      ? "实测谱  ·  MassBank BML00705  ·  Cuthbertson, Johnson & Lange  ·  CC BY-SA" : "";
  }
  function display(result) {
    current = result;
    const ranked = [...result.peaks].sort((a, b) => b[1] - a[1]);
    get("resultName").textContent = names[result.name] || result.name;
    get("resultMeta").textContent = [
      names[result.name] && result.name, result.adduct, result.instrument, result.energy + " eV",
    ].filter(Boolean).join("   ·   ");
    get("precursor").textContent = Number(result.precursor).toFixed(5);
    get("basepeak").textContent = ranked[0][0].toFixed(5);
    get("count").textContent = ranked.length.toLocaleString();
    const rows = document.createDocumentFragment();
    ranked.forEach(([mz, intensity], i) => {
      const row = document.createElement("tr");
      for (const value of [i + 1, mz.toFixed(5), Number(intensity.toPrecision(5))]) {
        row.insertCell().textContent = value;
      }
      rows.appendChild(row);
    });
    get("peaks").replaceChildren(rows);
    get("referenceLabel").hidden = !result.reference.length;
    selectTab("spectrum");
  }
  function inputs(config) {
    for (const id of editIds.filter(id => id !== "preset")) get(id).value = config[id] ?? "";
    get("smiles").removeAttribute("aria-invalid");
    get("energy").removeAttribute("aria-invalid");
    return preview();
  }
  async function preview() {
    const version = ++previewVersion;
    const smiles = get("smiles").value.trim();
    const p = await api.preview(smiles);
    if (version !== previewVersion || smiles !== get("smiles").value.trim()) return;
    get("smiles").setAttribute("aria-invalid", String(!!smiles && !p.valid));
    get("molecule").hidden = !p.valid;
    get("zoomMolecule").disabled = !p.valid;
    if (p.valid) {
      get("molecule").src = p.image;
      get("largeMolecule").src = p.image;
      get("largeFormula").textContent = p.formula;
      const formula = document.createDocumentFragment();
      for (const part of p.formula.split(/(\d+)/).filter(Boolean)) {
        if (/^\d+$/.test(part)) {
          const sub = document.createElement("sub");
          sub.textContent = part;
          formula.append(sub);
        } else formula.append(part);
      }
      get("formula").replaceChildren(formula);
    } else {
      get("molecule").removeAttribute("src");
      get("largeMolecule").removeAttribute("src");
      get("formula").textContent = smiles ? "无法解析结构" : "等待分子结构";
    }
    get("molmass").textContent = p.valid ? p.mass + " Da" : "";
    return p.valid;
  }
  function refreshControls() {
    for (const id of [...editIds, "history", "export"]) get(id).disabled = busy || !api;
    run.disabled = !api || cancelling;
    run.dataset.running = String(busy);
    runCaption.textContent = cancelling ? "正在取消…" : busy ? "取消预测" : "运行预测";
  }
  async function updateJob() {
    try {
      const state = await api.poll();
      (state.logs || []).forEach(appendLog);
      if (state.result) {
        display(state.result);
        status("预测完成  ·  " + state.result.name + "  ·  已保存");
      } else if (state.error) {
        issue(state.error);
        selectTab("log");
      } else if (state.cancelled) {
        status("预测已取消");
        appendLog("预测已取消");
      } else if (state.running) {
        status(cancelling ? "正在取消…" : "本地 CPU 正在预测  ·  " + Math.floor((Date.now() - started) / 1000) + " 秒");
      }
      if (state.running) { setTimeout(updateJob, 250); return; }
    } catch (error) { issue(error); }
    busy = cancelling = false;
    refreshControls();
  }
  async function predict() {
    if (!api || cancelling || run.disabled) return;
    if (busy) {
      cancelling = true;
      refreshControls();
      await api.cancel();
      return;
    }
    const config = Object.fromEntries(editIds.filter(id => id !== "preset").map(id => [id, get(id).value.trim()]));
    config.energy = Number(config.energy);
    config.name ||= "Molecule";
    if (!Number.isFinite(config.energy) || config.energy <= 0) {
      get("energy").setAttribute("aria-invalid", "true");
      get("energy").focus();
      status("请输入大于零的碰撞能量 (eV)");
      return;
    }
    run.disabled = true;
    try {
      if (!await preview()) {
        get("smiles").focus();
        status("请填写一个有效的中性分子 SMILES");
        return;
      }
      const response = await api.start(config);
      if (!response.ok) throw Error(response.error || "预测启动失败");
      started = Date.now();
      busy = true;
      appendLog(new Date().toLocaleTimeString() + "   " + config.name + "  ·  " + config.energy + " eV");
      selectTab("log");
      status("正在启动本地模型…");
      setTimeout(updateJob, 50);
    } finally { refreshControls(); }
  }
  async function showHistory() {
    const choices = await api.history();
    const list = get("historyList");
    list.replaceChildren();
    for (const choice of choices) {
      const option = document.createElement("button");
      option.type = "button";
      option.textContent = (names[choice.name] || choice.name) + "   ·   " + choice.label;
      option.onclick = () => restore(choice.id).catch(issue);
      list.appendChild(option);
    }
    get("historyDialog").showModal();
  }
  async function restore(id) {
    const result = await api.restore(id);
    if (result.error) throw Error(result.error);
    display(result);
    if (result.smiles) await inputs(result);
    get("historyDialog").close();
    status("已载入  ·  " + result.name);
  }
  async function exportFile() {
    const select = get("export");
    const format = select.value;
    select.value = "";
    if (!format) return;
    select.disabled = true;
    try {
      const response = await api.export_file(format);
      if (response.error) throw Error(response.error);
      if (response.ok && !response.cancelled) {
        status(format === "folder" ? "已打开结果文件夹" : "已导出 " + format.toUpperCase() + " 文件");
      }
    } finally { select.disabled = busy; }
  }
  async function connect() {
    if (connecting || !window.pywebview?.api) return;
    connecting = true;
    try {
      const bridge = window.pywebview.api;
      const init = await bridge.bootstrap();
      if (!init.sample || !init.presets) throw Error(init.error || "无法载入示例与模型参数");
      api = bridge;
      presets = init.presets;
      await inputs(presets.caffeine);
      display(init.sample);
      status("已载入咖啡因示例谱");
      appendLog("已载入咖啡因示例谱  ·  本地 CPU");
      refreshControls();
    } catch (error) { issue(error); }
  }
  for (const node of document.querySelectorAll("[data-glass]")) {
    if (!window.LiquidGlass) break;
    window.LiquidGlass.createLiquidGlass(node, {
      shape: node.dataset.glass === "pill" ? "pill" : "rounded",
      radius: Number(node.dataset.glassRadius || 24), refraction: 52, blur: 1.3, light: 25,
    });
  }
  for (const tab of tabs) tab.onclick = () => selectTab(tab.dataset.tab);
  get("reference").onchange = draw;
  get("preset").onchange = (event) => {
    const id = event.target.value;
    event.target.value = "";
    if (presets?.[id]) {
      inputs(presets[id]).catch(issue);
      status("已载入" + names[presets[id].name] + "参数");
    }
  };
  get("smiles").oninput = () => {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => preview().catch(issue), 160);
  };
  get("energy").oninput = () => get("energy").removeAttribute("aria-invalid");
  run.onclick = () => predict().catch(issue);
  document.addEventListener("keydown", e => {
    if (e.ctrlKey && e.key === "Enter" && !busy && !get("historyDialog").open) {
      e.preventDefault();
      predict().catch(issue);
    }
  });
  get("history").onclick = () => showHistory().catch(issue);
  get("closeHistory").onclick = () => get("historyDialog").close();
  get("zoomMolecule").onclick = () => get("moleculeDialog").showModal();
  get("closeMolecule").onclick = () => get("moleculeDialog").close();
  get("export").onchange = () => exportFile().catch(issue);
  refreshControls();
  window.addEventListener("pywebviewready", connect);
  connect();
})();
