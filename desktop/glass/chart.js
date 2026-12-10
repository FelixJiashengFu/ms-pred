(() => {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const BLUE = "#1766b2";
  const AMBER = "#b85823";
  const INK = "#364e63";
  const NUMERALS = '"Segoe UI", "Microsoft YaHei UI", sans-serif';
  const t = window.WorkbenchText.text;
  const pad = (value, low, high) => Math.max(low, Math.min(high, value));

  function node(tag, attrs, content) {
    const element = document.createElementNS(NS, tag);
    for (const [name, value] of Object.entries(attrs)) {
      element.setAttribute(name, value);
    }
    if (content !== undefined) element.textContent = content;
    return element;
  }

  function text(parent, x, y, caption, options = {}) {
    const item = node("text", { x, y, fill: INK, "font-size": 14, ...options }, caption);
    parent.append(item);
    return item;
  }

  function line(parent, x1, y1, x2, y2, color, width = 1, options = {}) {
    parent.append(node("line", { x1, y1, x2, y2, stroke: color, "stroke-width": width, ...options }));
  }

  function tickInterval(rough) {
    const scale = 10 ** Math.floor(Math.log10(rough));
    const factor = [1, 2, 2.5, 5, 10].find(n => n * scale >= rough);
    return (factor || 10) * scale;
  }

  class SpectrumPlot {
    constructor(element) {
      this.element = element;
      this.svg = node("svg", {
        width: "100%", height: "100%", role: "img", tabindex: 0,
        "font-family": NUMERALS, "aria-label": t("chartAria"),
      });
      this.svg.style.cssText = "display:block;width:100%;height:100%;font-variant-numeric:tabular-nums;outline-offset:-2px";
      element.replaceChildren(this.svg);
      this.result = null;
      this.showReference = true;
      this.frame = 0;
      this.targets = [];
      this.hovered = null;
      this.resize = new ResizeObserver(() => this.schedule());
      this.resize.observe(element);
      this.svg.addEventListener("pointermove", e => this.track(e));
      this.svg.addEventListener("pointerleave", () => this.clearHover());
      this.svg.addEventListener("blur", () => this.clearHover());
      this.svg.addEventListener("keydown", e => this.navigate(e));
    }

    setResult(result, showReference = true) {
      this.result = result;
      this.showReference = showReference;
      this.schedule();
    }

    schedule() {
      if (!this.frame) {
        this.frame = requestAnimationFrame(() => {
          this.frame = 0;
          this.draw();
        });
      }
    }

    draw() {
      this.svg.setAttribute("aria-label", t("chartAria"));
      const width = this.element.clientWidth;
      const height = this.element.clientHeight;
      if (width < 100 || height < 100) return;
      this.width = width;
      this.height = height;
      this.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
      this.svg.replaceChildren();
      this.targets = [];
      this.hovered = null;
      const predicted = this.result?.peaks || [];
      const measured = this.showReference ? this.result?.reference || [] : [];
      if (!predicted.length) {
        text(this.svg, width / 2, height / 2, t("waitingResult"), { "text-anchor": "middle" });
        return;
      }
      const left = width < 450 ? 43 : 53;
      const right = width - 27;
      const top = 44;
      const bottom = height - 59;
      const baseline = measured.length ? (top + bottom) / 2 : bottom;
      const amplitude = Math.max(1, baseline - top);
      this.baseline = baseline;
      const maxMz = Math.max(this.result.precursor || 0, ...predicted.map(p => p[0]),
                             ...measured.map(p => p[0]), 1);
      const interval = tickInterval(maxMz / Math.max(2, Math.floor((right - left) / 75)));
      const limit = Math.ceil(maxMz * 1.02 / interval) * interval;
      const xAt = mass => left + (right - left) * mass / limit;

      text(this.svg, left - 4, 17, t("intensityPercent"), { "font-weight": 600 });
      text(this.svg, right + 3, height - 3, "m/z", { "text-anchor": "end", "font-weight": 600 });
      const yTicks = measured.length ? [-100, -50, 0, 50, 100] : [0, 25, 50, 75, 100];
      for (const value of yTicks) {
        const y = baseline - value * amplitude / 100;
        if (value !== 0) line(this.svg, left, y, right, y, "#dce5ee");
        text(this.svg, left - 10, y + 4, Math.abs(value), { "text-anchor": "end" });
      }
      for (let i = 0; i <= Math.round(limit / interval); i++) {
        const mass = i * interval;
        const x = xAt(mass);
        line(this.svg, x, bottom + 12, x, bottom + 16, "#9fb1c1");
        text(this.svg, x, bottom + 34, String(Number(mass.toPrecision(8))), { "text-anchor": "middle" });
      }

      const peaksLayer = node("g", {});
      const labelsLayer = node("g", {});
      this.svg.append(peaksLayer, labelsLayer);
      for (const [peaks, sign, color] of [[predicted, 1, BLUE], [measured, -1, AMBER]]) {
        const visible = [];
        const paths = [[], []];
        for (const [mass, intensity] of peaks) {
          const length = amplitude * intensity / 100;
          if (length < 0.45) continue;
          const x = xAt(mass);
          const y = baseline - sign * length;
          const peak = { x, y, mass, intensity, color, sign };
          visible.push(peak);
          paths[intensity < 10 ? 0 : 1].push(`M${x.toFixed(3)},${baseline}V${y.toFixed(3)}`);
        }
        paths.forEach((path, group) => {
          peaksLayer.append(node("path", {
            d: path.join(" "), stroke: color, fill: "none",
            "stroke-width": group ? 2.4 : 1.4, "stroke-linecap": "round",
          }));
        });
        this.targets.push(...visible);
        this.labelPeaks(labelsLayer, visible, left, right);
      }
      line(this.svg, left, baseline, right, baseline, "#94a6b6", 1.15);
      this.overlay = node("g", { "pointer-events": "none", "aria-hidden": "true" });
      this.svg.append(this.overlay);
    }

    labelPeaks(layer, peaks, left, right) {
      const placed = [];
      const candidates = peaks.filter(p => p.intensity >= 12).sort((a, b) => b.intensity - a.intensity);
      const count = Math.min(4, Math.max(1, Math.floor((right - left) / 160)));
      for (const p of candidates) {
        const caption = p.mass.toFixed(4);
        const half = caption.length * 4.5 + 5;
        const x = pad(p.x, left + half, right - half);
        if (placed.some(([min, max]) => min < x + half && max > x - half)) continue;
        const y = p.sign > 0 ? p.y - 7 : p.y + 17;
        text(layer, x, y, caption, {
          "text-anchor": "middle", "font-size": 15, "font-weight": 650, fill: p.color,
          stroke: "#fff", "stroke-width": 3.5, "stroke-linejoin": "round", "paint-order": "stroke",
        });
        placed.push([x - half, x + half]);
        if (placed.length >= count) break;
      }
    }

    clearHover() {
      this.hovered = null;
      this.overlay?.replaceChildren();
    }

    track(event) {
      if (!this.targets.length) return;
      const rect = this.svg.getBoundingClientRect();
      const x = (event.clientX - rect.left) * this.width / rect.width;
      const y = (event.clientY - rect.top) * this.height / rect.height;
      const sign = y <= this.baseline ? 1 : -1;
      let nearest = null;
      let best = Infinity;
      for (const peak of this.targets) {
        if (peak.sign !== sign || Math.abs(x - peak.x) > 11) continue;
        const beyond = Math.max(0, (peak.y - y) * sign);
        if (beyond > 28) continue;
        const distance = Math.abs(x - peak.x) + beyond * 0.45;
        if (distance < best) {
          nearest = peak;
          best = distance;
        }
      }
      if (nearest !== this.hovered) {
        if (nearest) this.showHover(nearest);
        else this.clearHover();
      }
    }

    navigate(event) {
      if (event.key === "Escape") {
        this.clearHover();
        return;
      }
      if (!["ArrowLeft", "ArrowRight"].includes(event.key) || !this.targets.length) return;
      event.preventDefault();
      const direction = event.key === "ArrowRight" ? 1 : -1;
      const current = this.targets.indexOf(this.hovered);
      const index = current < 0 ? 0 : (current + direction + this.targets.length) % this.targets.length;
      this.showHover(this.targets[index]);
    }

    showHover(peak) {
      this.clearHover();
      this.hovered = peak;
      const w = window.WorkbenchText.language === "en" ? 196 : 166, h = 54;
      const x = pad(peak.x + w + 15 < this.width ? peak.x + 10 : peak.x - w - 10, 2, this.width - w - 2);
      const y = pad(peak.y - h / 2, 2, this.height - h - 2);
      line(this.overlay, peak.x, this.baseline, peak.x, peak.y, peak.color, 3);
      this.overlay.append(node("circle", { cx: peak.x, cy: peak.y, r: 4, fill: peak.color, stroke: "#fff", "stroke-width": 2 }));
      this.overlay.append(node("rect", { x, y, width: w, height: h, rx: 10, fill: "#183344", "fill-opacity": 0.97 }));
      text(this.overlay, x + 12, y + 21, `${t(peak.sign > 0 ? "peakKind" : "measuredKind")}  ${peak.mass.toFixed(5)} m/z`,
           { fill: "#fff", "font-weight": 650 });
      text(this.overlay, x + 12, y + 42, `${t("relative")}  ${peak.intensity.toFixed(2)}%`, { fill: "#e3eff8" });
    }
  }

  window.SpectrumPlot = SpectrumPlot;
})();
