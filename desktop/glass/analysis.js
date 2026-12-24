"use strict";

window.SpectrumAnalysis = (() => {
  const get = id => document.getElementById(id);
  const t = window.WorkbenchText.text;
  const signed = (value, places) => value === null ? "—" : (value > 0 ? "+" : "") + value.toFixed(places);
  const percent = value => (value * 100).toFixed(2) + "%";
  const reason = code => t(code === "charge" ? "charge" : "precursorMismatch");
  const example = "name,smiles,adduct,instrument,energy\n" +
    "Caffeine,Cn1c(=O)c2c(ncn2C)n(C)c1=O,[M+H]+,QTOF,20\n" +
    "Aspirin,CC(=O)Oc1ccccc1C(=O)O,[M-H]-,QTOF,25";

  function link(cell, text, callback) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "action-link";
    button.textContent = text;
    button.onclick = callback;
    cell.append(button);
    return button;
  }

  function peakLink(cell, mass, sign, focus) {
    if (mass === null) { cell.textContent = "—"; return; }
    const text = mass.toFixed(5);
    const button = link(cell, text, () => focus(mass, sign));
    button.title = t("focusMz", {mass: text});
    if (sign < 0) button.classList.add("observed");
  }

  function setup({analyze, startBatch, chooseRun, focus, issue}) {
    let current, mode, fileToken = 0;
    let limit = 200;
    const dialog = get("dataDialog");
    const file = get("localFile");
    const input = get("dataText");

    function openDialog(kind) {
      mode = kind;
      const batch = kind === "batch";
      get("dataTitle").textContent = t(kind);
      get("dataHelp").textContent = t(batch ? "batchHelp" : "importHelp");
      get("submitData").textContent = t(batch ? "run" : "import");
      get("exampleData").textContent = t(batch ? "exampleBatch" : "useCaffeine");
      get("clearData").hidden = batch || !current.pinned;
      file.accept = batch ? ".csv,.txt" : ".mgf,.msp,.csv,.txt,.tsv,.ms";
      get("dataError").textContent = get("fileName").textContent = "";
      file.value = input.value = "";
      input.placeholder = batch ? example : "m/z,intensity\n110.0712,1973\n138.0657,7595\n195.0867,1942";
      dialog.showModal();
    }
    function lockDialog(value) {
      for (const control of dialog.querySelectorAll("button, textarea")) control.disabled = value;
    }
    file.onchange = async () => {
      if (!file.files.length) return;
      const selected = file.files[0], token = ++fileToken;
      file.value = "";
      get("dataError").textContent = "";
      input.value = get("fileName").textContent = "";
      lockDialog(true);
      try {
        if (selected.size > (mode === "batch" ? 1 : 2) * 1024 ** 2) throw Error();
        const text = new TextDecoder("utf-8", {fatal: true}).decode(await selected.arrayBuffer());
        if (token !== fileToken) return;
        input.value = text;
        get("fileName").textContent = selected.name;
      } catch {
        get("dataError").textContent = t("fileError");
      } finally { lockDialog(false); }
    };
    async function submit(source) {
      if (source === "import" && !input.value.trim()) {
        get("dataError").textContent = t("noData");
        input.focus();
        return;
      }
      lockDialog(true);
      try {
        if (mode === "batch") await startBatch(input.value);
        else await analyze(source, input.value, get("fileName").textContent, current.tolerance, current.unit);
        dialog.close();
      } catch (err) {
        get("dataError").textContent = window.WorkbenchText.diagnostic(err.message);
      } finally { lockDialog(false); }
    }
    get("closeData").onclick = () => dialog.close();
    dialog.oncancel = event => { if (input.disabled) event.preventDefault(); };
    dialog.onclose = () => {
      ++fileToken;
      input.value = get("fileName").textContent = "";
    };
    get("batch").onclick = () => openDialog("batch");
    get("importSpectrum").onclick = get("addMeasurement").onclick = () => openDialog("import");
    get("chooseFile").onclick = () => file.click();
    input.oninput = () => { get("fileName").textContent = get("dataError").textContent = ""; };
    get("submitData").onclick = () => submit("import");
    get("exampleData").onclick = () => {
      if (mode !== "batch") return submit("caffeine");
      input.value = example;
      input.oninput();
    };
    get("clearData").onclick = () => submit("default");
    get("unit").onchange = () => {
      get("tolerance").value = get("unit").value === current.unit ? current.tolerance :
        get("unit").value === "Da" ? 0.01 : 10;
    };
    get("toleranceForm").onsubmit = async event => {
      event.preventDefault();
      const value = get("tolerance").valueAsNumber;
      if (!Number.isFinite(value) || value <= 0) {
        issue(Error(t("invalidTolerance")));
        get("tolerance").focus();
        return;
      }
      try { await analyze("keep", "", "", value, get("unit").value); }
      catch (err) { issue(err); syncTolerance(); }
    };
    function syncTolerance() {
      get("tolerance").value = current.tolerance;
      get("unit").value = current.unit;
    }

    function matches() {
      if (!current.comparison) return;
      const filter = get("matchFilter").value;
      const data = current.comparison.rows.filter(r => filter === "all" ||
        (filter === "paired") === (r.predicted_mz !== null));
      const body = get("matches");
      body.replaceChildren();
      for (const item of data.slice(0, limit)) {
        const row = body.insertRow();
        peakLink(row.insertCell(), item.observed_mz, -1, focus);
        row.insertCell().textContent = item.observed_intensity.toFixed(3);
        peakLink(row.insertCell(), item.predicted_mz, 1, focus);
        row.insertCell().textContent = item.predicted_intensity?.toFixed(3) ?? "—";
        row.insertCell().textContent = signed(item.da, 6);
        row.insertCell().textContent = signed(item.ppm, 2);
      }
      get("more").hidden = data.length <= limit;
      if (!data.length) {
        const cell = body.insertRow().insertCell();
        cell.colSpan = 6;
        cell.textContent = t("noRows");
      }
    }
    get("matchFilter").onchange = () => { limit = 200; matches(); };
    get("more").onclick = () => { limit += 200; matches(); };

    function series() {
      const body = get("series");
      body.replaceChildren();
      get("seriesCaption").textContent = current.measurement ? referenceInfo() : t("noRanking");
      for (const item of current.series) {
        const row = body.insertRow();
        row.classList.toggle("selected", item.index === current.selected);
        row.insertCell().textContent = current.comparison ? item.rank ?? "—" : item.index + 1;
        const name = row.insertCell();
        const button = link(name, item.name, () => chooseRun(item.index).catch(issue));
        button.title = item.smiles;
        const meta = document.createElement("small");
        meta.textContent = [item.adduct, item.instrument, item.precursor.toFixed(5)].join(" · ");
        name.append(meta);
        row.insertCell().textContent = item.energy;
        row.insertCell().textContent = item.base_mz.toFixed(5);
        if (item.mismatch) {
          const cell = row.insertCell();
          cell.colSpan = 2;
          cell.textContent = reason(item.mismatch);
          cell.className = "observed";
        } else {
          const cell = row.insertCell();
          cell.textContent = item.cosine?.toFixed(6) ?? "—";
          if (item.cosine !== undefined) cell.style.setProperty("--score", percent(item.cosine));
          row.insertCell().textContent = item.coverage !== undefined ? percent(item.coverage) : "—";
        }
      }
    }
    function referenceInfo() {
      const m = current.measurement;
      if (!m) return "";
      const span = m.window ? t("window") + " " + m.window.join("–") : t("fullRange");
      return [t(current.pinned ? "activeRef" : "autoRef"), m.label, span,
              t("inRange", {n: current.comparison.predicted_count}),
              current.tolerance + " " + current.unit].join("  ·  ");
    }
    function render(result, reset = false) {
      current = result;
      const c = result.comparison;
      const group = result.grouped;
      document.querySelector('[data-tab="series"]').hidden = !group;
      get("seriesCount").textContent = result.series.length;
      get("export").querySelector('[value="library"]').disabled = !group;
      get("export").querySelector('[value="matches"]').disabled = !c;
      get("export").querySelector('[value="ranking"]').disabled = !c || !group;
      get("noMeasurement").hidden = !!c;
      get("matchDetails").hidden = !c;
      get("quality").hidden = !c;
      get("mismatch").hidden = !result.mismatch;
      get("mismatch").textContent = result.mismatch ? t("excluded", {reason: reason(result.mismatch)}) : "";
      if (reset) { syncTolerance(); get("matchFilter").value = "all"; limit = 200; }
      if (c) {
        get("cosine").textContent = c.cosine.toFixed(6);
        get("coverage").textContent = percent(c.coverage);
        get("pairs").textContent = c.matched + "/" + c.observed_count;
        get("median").textContent = c.median_abs_ppm?.toFixed(2) ?? "—";
        get("measurementInfo").textContent = referenceInfo();
        matches();
      }
      if (group) series();
      else get("series").replaceChildren();
    }
    return {render, referenceInfo, peakLink: (cell, mass) => peakLink(cell, mass, 1, focus)};
  }
  return {setup};
})();
