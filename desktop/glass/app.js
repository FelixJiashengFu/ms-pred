"use strict";

(() => {
  const get = (id) => document.getElementById(id);
  const i18n = window.WorkbenchText;
  const t = i18n.text;
  const tabs = [...document.querySelectorAll("[data-tab]")];
  const panes = [...document.querySelectorAll("[data-pane]")];
  const plot = new SpectrumPlot(get("chart"));
  const editIds = ["name", "smiles", "energy", "adduct", "instrument", "preset"];
  const run = get("run");
  const runCaption = get("runCaption");
  let api, presets, current, busy = false, cancelling = false, connecting = false;
  let previewVersion = 0, previewTimer, started = 0;
  let updating = false, progress = "";
  const analysis = window.SpectrumAnalysis.setup({analyze, chooseRun, focus: focusPeak, issue,
    startBatch: batch => startJob({batch}, t("batch"))});
  let formulaMessage, seenHistory = [], statusEntry = {key: "loading"};
  const logEntries = [];

  function moleculeName(name) {
    if (name === "Caffeine") return t("caffeine");
    if (name === "Aspirin") return t("aspirin");
    return name;
  }
  function message(entry) {
    if (entry.raw !== undefined) return i18n.diagnostic(entry.raw);
    const values = {...entry.values};
    if (values.name) values.name = moleculeName(values.name);
    return t(entry.key, values);
  }
  function status(key, values) {
    statusEntry = {key, values};
    get("status").textContent = message(statusEntry);
  }
  function appendLog(entry) {
    logEntries.push(entry);
    const log = get("log");
    log.textContent += (log.textContent ? "\n" : "") + message(entry);
    log.scrollTop = log.scrollHeight;
  }
  function issue(error) {
    statusEntry = {raw: error?.message || String(error)};
    get("status").textContent = message(statusEntry);
    appendLog(statusEntry);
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
    get("attribution").textContent = show ? analysis.referenceInfo() : "";
  }
  function focusPeak(mass, sign) {
    if (sign < 0) get("reference").checked = true;
    selectTab("spectrum");
    plot.focusPeak(mass, sign);
    get("chart").querySelector("svg").focus();
  }
  function resultHeading(result) {
    const name = moleculeName(result.name);
    get("resultName").textContent = name;
    get("resultMeta").textContent = [
      name !== result.name && result.name, result.adduct, result.instrument, result.energy + " eV",
    ].filter(Boolean).join("   ·   ");
  }
  function display(result, target = "spectrum") {
    current = result;
    const ranked = [...result.peaks].sort((a, b) => b[1] - a[1]);
    resultHeading(result);
    get("precursor").textContent = Number(result.precursor).toFixed(5);
    get("basepeak").textContent = ranked[0][0].toFixed(5);
    get("count").textContent = ranked.length.toLocaleString();
    const rows = document.createDocumentFragment();
    ranked.forEach(([mz, intensity], i) => {
      const row = document.createElement("tr");
      row.insertCell().textContent = i + 1;
      analysis.peakLink(row.insertCell(), mz);
      row.insertCell().textContent = Number(intensity.toPrecision(5));
      rows.appendChild(row);
    });
    get("peaks").replaceChildren(rows);
    get("referenceLabel").hidden = !result.reference.length;
    analysis.render(result, true);
    selectTab(target);
    if (result.analysis_error) issue(result.analysis_error);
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
      formulaMessage = null;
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
      formulaMessage = smiles ? "invalidStructure" : "waitingStructure";
      get("formula").textContent = t(formulaMessage);
    }
    get("molmass").textContent = p.valid ? p.mass + " Da" : "";
    return p.valid;
  }
  function refreshControls() {
    for (const id of [...editIds, "history", "export", "importSpectrum", "addMeasurement", "batch",
                      "sweep", "unit", "tolerance", "applyTolerance"]) {
      get(id).disabled = busy || updating || !api;
    }
    for (const button of get("series").querySelectorAll("button")) button.disabled = busy || updating;
    run.disabled = !api || cancelling || updating;
    run.dataset.running = String(busy);
    runCaption.textContent = t(cancelling ? "cancelling" : busy ? "cancel" : "run");
  }
  async function updateJob() {
    try {
      const state = await api.poll();
      (state.logs || []).forEach(raw => {
        progress = /^\[(\d+\/\d+)\]/.exec(raw)?.[1] || progress;
        appendLog({raw});
      });
      if (state.result) {
        const n = state.result.series.length;
        if (n > 1) {
          status("batchDone", {n});
          display(state.result, "series");
          await inputs(state.result);
        } else {
          status("done", {name: state.result.name});
          display(state.result);
          if (state.result.grouped) await inputs(state.result);
        }
      } else if (state.error) {
        issue(state.error);
        selectTab("log");
      } else if (state.cancelled) {
        status("cancelled");
        appendLog({key: "cancelled"});
      } else if (state.running) {
        status(cancelling ? "cancelling" : progress ? "batchActive" : "running",
               {seconds: Math.floor((Date.now() - started) / 1000), n: progress});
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
    const values = config.energy.split(/[,，]/).map(v => v.trim());
    const energies = values.map(Number);
    config.name ||= "Molecule";
    if (values.length > 100 || new Set(energies).size !== values.length ||
        values.some((v, i) => !/^[+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(v)
          || !Number.isFinite(energies[i]) || energies[i] <= 0)) {
      get("energy").setAttribute("aria-invalid", "true");
      get("energy").focus();
      status("invalidEnergy");
      return;
    }
    config.energy = energies[0];
    if (energies.length > 1) config.energies = energies.join(",");
    await startJob(config, config.name + "  ·  " + energies.join(", ") + " eV");
  }
  async function startJob(config, label) {
    if (busy || updating) return;
    updating = true;
    refreshControls();
    try {
      if (!config.batch && !await preview()) {
        updating = false;
        refreshControls();
        get("smiles").focus();
        status("invalidSmiles");
        return;
      }
      const response = await api.start(config);
      if (!response.ok) throw Error(response.error || t("startFailed"));
      started = Date.now();
      busy = true;
      progress = "";
      appendLog({raw: new Date().toLocaleTimeString() + "   " + label});
      selectTab("log");
      status("starting");
      setTimeout(updateJob, 50);
    } finally { updating = false; refreshControls(); }
  }
  async function analyze(source, text, name, tolerance, unit) {
    if (updating || busy) return;
    updating = true;
    refreshControls();
    const tab = document.querySelector('[data-tab][aria-selected=true]').dataset.tab;
    status("analyzing");
    try {
      const result = await api.analyze(source, text, name, tolerance, unit);
      if (result.error) throw Error(result.error);
      if (source !== "keep") get("reference").checked = true;
      display(result, source === "keep" || ["series", "matches"].includes(tab) ? tab : "spectrum");
      status(source === "keep" ? "analysisDone" : "measuredLoaded", {value: tolerance, unit});
    } catch (error) {
      if (get("dataDialog").open) issue(error);
      throw error;
    } finally { updating = false; refreshControls(); }
  }
  async function chooseRun(index) {
    if (updating || busy) return;
    updating = true;
    refreshControls();
    try {
      const result = await api.select_candidate(index);
      if (result.error) throw Error(result.error);
      display(result);
      await inputs(result);
      status("restored", {name: result.name});
    } finally { updating = false; refreshControls(); }
  }
  function renderHistory() {
    const list = get("historyList");
    list.replaceChildren();
    for (const choice of seenHistory) {
      const option = document.createElement("button");
      option.type = "button";
      option.textContent = choice.id === "sample"
        ? [t("caffeine"), t("sample"), presets.caffeine.adduct, presets.caffeine.energy + " eV"].join("   ·   ")
        : moleculeName(choice.name) + "   ·   " + choice.label;
      if (choice.count > 1) option.textContent += "   ·   " + t("batchHistory", {n: choice.count});
      option.onclick = () => restore(choice.id).catch(issue);
      list.appendChild(option);
    }
  }
  async function showHistory() {
    seenHistory = await api.history();
    renderHistory();
    get("historyDialog").showModal();
  }
  async function restore(id) {
    const result = await api.restore(id);
    if (result.error) throw Error(result.error);
    display(result, result.series.length > 1 ? "series" : "spectrum");
    if (result.smiles) await inputs(result);
    get("historyDialog").close();
    status("restored", {name: result.name});
  }
  async function exportFile() {
    const select = get("export");
    const format = select.value;
    select.value = "";
    if (!format || updating || busy) return;
    updating = true;
    refreshControls();
    try {
      const response = await api.export_file(format, get("reference").checked);
      if (response.error) throw Error(response.error);
      if (response.ok && !response.cancelled) {
        const ext = {report: "JSON", library: "MGF", matches: "CSV", ranking: "CSV"}[format] || format.toUpperCase();
        status(format === "folder" ? "folderOpened" : "exported", {format: ext});
      }
    } finally { updating = false; refreshControls(); }
  }
  function applyLanguage(language) {
    get("language").value = i18n.apply(language);
    get("status").textContent = message(statusEntry);
    get("log").textContent = logEntries.map(message).join("\n");
    if (formulaMessage) get("formula").textContent = t(formulaMessage);
    if (current) {
      resultHeading(current);
      analysis.render(current);
      refreshControls();
    }
    if (get("historyDialog").open) renderHistory();
    runCaption.textContent = t(cancelling ? "cancelling" : busy ? "cancel" : "run");
    draw();
  }
  async function changeLanguage() {
    const control = get("language");
    control.disabled = true;
    applyLanguage(control.value);
    try {
      const response = await api.set_language(i18n.language);
      if (!response.ok) throw Error(response.error || t("preferenceFailed"));
    } finally { control.disabled = false; }
  }
  async function connect() {
    if (connecting || !window.pywebview?.api) return;
    connecting = true;
    try {
      const bridge = window.pywebview.api;
      const init = await bridge.bootstrap();
      applyLanguage(init.language);
      if (!init.sample || !init.presets) throw Error(init.error || t("sampleFailed"));
      api = bridge;
      presets = init.presets;
      await inputs(presets.caffeine);
      display(init.sample);
      status("sampleLoaded");
      appendLog({key: "sampleLog"});
      get("language").disabled = false;
      get("openTheory").disabled = false;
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
    if (id === "isomers") {
      updating = true;
      refreshControls();
      return restore(id).catch(issue).finally(() => { updating = false; refreshControls(); });
    }
    if (presets?.[id]) {
      inputs(presets[id]).catch(issue);
      status("presetLoaded", {name: presets[id].name});
    }
  };
  get("smiles").oninput = () => {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => preview().catch(issue), 160);
  };
  get("energy").oninput = () => get("energy").removeAttribute("aria-invalid");
  get("sweep").onclick = () => {
    get("energy").value = "10, 20, 40";
    get("energy").oninput();
    get("energy").focus();
    status("sweepTip");
  };
  run.onclick = () => predict().catch(issue);
  document.addEventListener("keydown", e => {
    if (e.ctrlKey && e.key === "Enter" && !busy && !document.querySelector("dialog[open]")) {
      e.preventDefault();
      predict().catch(issue);
    }
  });
  get("history").onclick = () => showHistory().catch(issue);
  get("language").onchange = () => changeLanguage().catch(issue);
  get("openTheory").onclick = async () => {
    try {
      const response = await api.open_theory(i18n.language);
      if (!response.ok) throw Error(response.error || t("guideFailed"));
    } catch (error) { issue(error); }
  };
  get("closeHistory").onclick = () => get("historyDialog").close();
  get("zoomMolecule").onclick = () => get("moleculeDialog").showModal();
  get("closeMolecule").onclick = () => get("moleculeDialog").close();
  get("export").onchange = () => exportFile().catch(issue);
  applyLanguage("zh");
  refreshControls();
  window.addEventListener("pywebviewready", connect);
  connect();
})();
