(() => {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const BLUE = "#1766b2";
  const AMBER = "#b85823";
  const INK = "#364e63";
  const NUMERALS = '"Segoe UI", "Microsoft YaHei UI", sans-serif';
  const t = window.WorkbenchText.text;
  const local = (zh, en) => window.WorkbenchText.language === "en" ? en : zh;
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

  function axisRange(center, span, limit) {
    // Do not let repeated zooming turn the domain into a single floating-point value.
    const width = pad(span, Math.max(0.0001, limit * 1e-12), limit);
    const low = pad(center - width / 2, 0, limit - width);
    return [low, low + width];
  }

  function peakDetails(peak, row) {
    const intensity = n => (n > 0 && n < 0.01 ? n.toPrecision(3) : n.toFixed(2)) + "%";
    const signed = (n, decimals) => {
      const tiny = n !== 0 && Math.abs(n) < 10 ** -decimals;
      return (n > 0 ? "+" : "") + (tiny ? n.toPrecision(3) : n.toFixed(decimals));
    };
    const kind = t(peak.sign > 0 ? "peakKind" : "measuredKind");
    if (row?.predicted_mz != null) {
      return [
        `${t("peakKind")}   ${row.predicted_mz.toFixed(5)}   ·   ${intensity(row.predicted_intensity)}`,
        `${t("measuredKind")}   ${row.observed_mz.toFixed(5)}   ·   ${intensity(row.observed_intensity)}`,
        `Δm/z   ${signed(row.da, 5)}   ·   ${signed(row.ppm, 2)} ppm`,
      ];
    }
    const lines = [`${kind}   ${peak.mass.toFixed(5)} m/z`, `${t("relative")}   ${intensity(peak.intensity)}`];
    if (row) lines.push(local("容差内未配对", "No match within tolerance"));
    return lines;
  }

  class SpectrumPlot {
    constructor(element) {
      this.element = element;
      this.svg = node("svg", {
        width: "100%", height: "100%", role: "img", tabindex: 0,
        "font-family": NUMERALS, "aria-label": t("chartAria"),
      });
      this.svg.style.cssText = "display:block;width:100%;height:100%;font-variant-numeric:tabular-nums;outline-offset:-2px;user-select:none;touch-action:pan-y;cursor:crosshair";
      element.replaceChildren(this.svg);
      this.result = null;
      this.showReference = true;
      this.frame = 0;
      this.targets = [];
      this.hovered = null;
      this.range = null;
      this.pending = null;
      this.drag = null;
      this.resize = new ResizeObserver(() => this.schedule());
      this.resize.observe(element);
      this.svg.addEventListener("pointermove", e => this.track(e));
      this.svg.addEventListener("pointerdown", e => this.beginZoom(e));
      this.svg.addEventListener("pointerup", e => this.endZoom(e));
      for (const type of ["pointercancel", "lostpointercapture"]) {
        this.svg.addEventListener(type, e => {
          if (e.pointerId === this.drag?.id) this.cancelZoom();
        });
      }
      this.svg.addEventListener("dblclick", () => this.resetZoom());
      this.svg.addEventListener("pointerleave", e => {
        if (!this.drag && e.pointerType !== "touch") this.clearHover();
      });
      this.svg.addEventListener("blur", () => {
        this.cancelZoom();
        this.clearHover();
      });
      this.svg.addEventListener("keydown", e => this.navigate(e));
    }

    setResult(result, showReference = true) {
      if (result?.peaks !== this.result?.peaks || result?.reference !== this.result?.reference) {
        this.range = this.pending = this.hovered = null;
      }
      this.result = result;
      this.showReference = showReference;
      this.schedule();
    }

    resetZoom() {
      this.cancelZoom();
      this.range = this.pending = null;
      this.clearHover();
      this.schedule();
    }

    focusPeak(mass, sign = 1) {
      // A table action can arrive before the spectrum tab has a layout.
      if (!Number.isFinite(mass) || mass <= 0) return;
      this.pending = { mass, sign };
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
      this.label = t("chartAria") + " " + local("加减键缩放，0 键复位。", "Press + or − to zoom and 0 to reset.");
      this.svg.setAttribute("aria-label", this.label);
      const width = this.element.clientWidth;
      const height = this.element.clientHeight;
      if (width < 100 || height < 100) return;
      this.cancelZoom();
      const selected = this.pending || this.hovered;
      this.width = width;
      this.height = height;
      this.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
      this.svg.replaceChildren();
      this.targets = [];
      this.positions = new Map();
      this.rows = new Map();
      this.hovered = null;
      const predicted = this.result?.peaks || [];
      const measured = this.showReference ? this.result?.reference || [] : [];
      if (!predicted.length) {
        this.axis = null;
        text(this.svg, width / 2, height / 2, t("waitingResult"), { "text-anchor": "middle" });
        return;
      }
      // Use the sign of the mirror plot to separate identical masses on opposite sides.
      if (measured.length) {
        for (const row of this.result.comparison?.rows || []) {
          this.rows.set(-row.observed_mz, row);
          if (row.predicted_mz != null) this.rows.set(row.predicted_mz, row);
        }
      }
      const left = width < 450 ? 43 : 53;
      const right = width - 30;
      const top = Math.min(44, height * 0.22);
      const bottom = height - Math.min(59, height * 0.3);
      const baseline = measured.length ? (top + bottom) / 2 : bottom;
      const amplitude = Math.max(1, baseline - top);
      this.baseline = baseline;
      let maxMz = Math.max(this.result.precursor || 0, 1);
      for (const series of [predicted, measured]) {
        for (const [mass] of series) maxMz = Math.max(maxMz, mass);
      }
      const step = tickInterval(maxMz / Math.max(2, Math.floor((right - left) / 75)));
      const limit = Math.ceil(maxMz * 1.02 / step) * step;
      if (this.range?.[1] > limit) this.range = null;
      if (this.pending) {
        const { mass, sign } = this.pending;
        const row = this.rows.get(sign * mass);
        const other = (sign > 0 ? row?.observed_mz : row?.predicted_mz) ?? mass;
        const span = this.range ? this.range[1] - this.range[0] : limit;
        this.range = axisRange((mass + other) / 2, Math.max(Math.min(span, 10), 3 * Math.abs(mass - other)), limit);
      }
      const [low, high] = this.range || [0, limit];
      const span = high - low;
      const interval = this.range ? tickInterval(span / Math.max(2, Math.floor((right - left) / 100))) : step;
      const xAt = mass => left + (right - left) * (mass - low) / span;
      this.axis = { left, right, low, high, top, bottom, limit };

      text(this.svg, left - 4, 17, t("intensityPercent"), { "font-weight": 600 });
      if (width >= 230) {
        const hint = this.range ? local("双击复位", "Double-click to reset") : local("横向拖选放大", "Drag to zoom");
        const narrow = width < 420;
        text(this.svg, narrow ? left : right + 3, narrow ? height - 6 : 17, hint,
             { "text-anchor": narrow ? "start" : "end", "font-size": 13, fill: "#526d82" });
      }
      text(this.svg, right + 3, height - 6, "m/z", { "text-anchor": "end", "font-weight": 600 });
      const yTicks = measured.length ? [-100, -50, 0, 50, 100] : [0, 25, 50, 75, 100];
      for (const value of yTicks) {
        const y = baseline - value * amplitude / 100;
        if (value !== 0) line(this.svg, left, y, right, y, "#dce5ee");
        text(this.svg, left - 10, y + 4, Math.abs(value), { "text-anchor": "end" });
      }
      const first = Math.ceil(low / interval - 1e-9);
      const last = Math.floor(high / interval + 1e-9);
      for (let i = first; i <= last; i++) {
        const mass = i * interval;
        const x = xAt(mass);
        line(this.svg, x, bottom + 12, x, bottom + 16, "#9fb1c1");
        const caption = String(Number(mass.toFixed(8)));
        const half = caption.length * 4.3;
        text(this.svg, pad(x, half, width - half), bottom + 34, caption, { "text-anchor": "middle" });
      }

      const peaksLayer = node("g", {});
      const labelsLayer = node("g", {});
      this.svg.append(peaksLayer, labelsLayer);
      for (const [peaks, sign, color] of [[predicted, 1, BLUE], [measured, -1, AMBER]]) {
        const visible = [];
        const paths = [[], []];
        for (const [mass, intensity] of peaks) {
          if (mass < low || mass > high) continue;
          const length = amplitude * intensity / 100;
          const x = xAt(mass);
          const y = baseline - sign * length;
          const peak = { x, y, mass, intensity, color, sign };
          // Keep sub-pixel peaks addressable by table actions without inflating their heights.
          this.positions.set(sign * mass, peak);
          if (length < 0.45) continue;
          visible.push(peak);
          this.targets.push(peak);
          paths[intensity < 10 ? 0 : 1].push(`M${x.toFixed(3)},${baseline}V${y.toFixed(3)}`);
        }
        paths.forEach((path, group) => {
          peaksLayer.append(node("path", {
            d: path.join(" "), stroke: color, fill: "none",
            "stroke-width": group ? 2.4 : 1.4, "stroke-linecap": "round",
          }));
        });
        this.labelPeaks(labelsLayer, visible, left, right);
      }
      line(this.svg, left, baseline, right, baseline, "#94a6b6", 1.15);
      if (!this.positions.size) {
        text(this.svg, (left + right) / 2, top + (bottom - top) * 0.38,
             local("此范围内无峰", "No peaks in this range"), { "text-anchor": "middle" });
      }
      this.overlay = node("g", { "pointer-events": "none", "aria-hidden": "true" });
      this.svg.append(this.overlay);
      if (selected) {
        const peak = this.positions.get(selected.sign * selected.mass);
        if (peak) {
          if (this.pending) this.svg.focus();
          this.showHover(peak);
        }
      }
      this.pending = null;
    }

    labelPeaks(layer, peaks, left, right) {
      const placed = [];
      const candidates = peaks.filter(p => p.intensity >= 12).sort((a, b) => b.intensity - a.intensity);
      const count = Math.min(4, Math.max(1, Math.floor((right - left) / 160)));
      for (const p of candidates) {
        const caption = p.mass.toFixed(this.range ? 5 : 4);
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
      if (this.label) this.svg.setAttribute("aria-label", this.label);
    }

    pointer(event) {
      const rect = this.svg.getBoundingClientRect();
      return {
        x: (event.clientX - rect.left) * this.width / rect.width,
        y: (event.clientY - rect.top) * this.height / rect.height,
      };
    }

    beginZoom(event) {
      if (!this.axis || !event.isPrimary || event.button !== 0 || this.drag) return;
      const { x, y } = this.pointer(event);
      const { left, right, top, bottom } = this.axis;
      if (x < left || x > right || y < top - 8 || y > bottom + 8) return;
      this.svg.focus({ preventScroll: true });
      this.svg.setPointerCapture(event.pointerId);
      this.clearHover();
      const band = node("rect", {
        y: top, height: bottom - top, width: 0, fill: BLUE, "fill-opacity": 0.1, stroke: BLUE,
      });
      this.drag = { id: event.pointerId, start: x, band };
      this.overlay.append(band);
    }

    cancelZoom() {
      if (!this.drag) return;
      const { id, band } = this.drag;
      this.drag = null;
      band.remove();
      if (this.svg.hasPointerCapture(id)) this.svg.releasePointerCapture(id);
    }

    endZoom(event) {
      if (event.pointerId !== this.drag?.id) return;
      const { start } = this.drag;
      this.cancelZoom();
      const { left, right, low, high, limit } = this.axis;
      const end = pad(this.pointer(event).x, left, right);
      if (Math.abs(end - start) < 8) {
        this.track(event);
        return;
      }
      const scale = (high - low) / (right - left);
      const center = low + ((start + end) / 2 - left) * scale;
      this.range = axisRange(center, Math.abs(end - start) * scale, limit);
      this.schedule();
    }

    track(event) {
      if (!this.axis || !event.isPrimary) return;
      const { x, y } = this.pointer(event);
      if (this.drag) {
        const { start, band } = this.drag;
        const end = pad(x, this.axis.left, this.axis.right);
        band.setAttribute("x", Math.min(start, end));
        band.setAttribute("width", Math.abs(start - end));
        return;
      }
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
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key === "Escape") {
        this.cancelZoom();
        this.clearHover();
        return;
      }
      if (event.key === "0" || event.key === "Home") {
        event.preventDefault();
        this.resetZoom();
        return;
      }
      if (!this.axis || this.drag) return;
      if (["+", "=", "-"].includes(event.key)) {
        event.preventDefault();
        const { low, high, limit } = this.axis;
        const center = this.hovered?.mass ?? (low + high) / 2;
        const span = (high - low) * (event.key === "-" ? 2 : 0.5);
        this.range = span >= limit ? null : axisRange(center, span, limit);
        this.schedule();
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
      const row = this.rows.get(peak.sign * peak.mass);
      const other = row?.predicted_mz == null ? null :
        this.positions.get(peak.sign > 0 ? -row.observed_mz : row.predicted_mz);
      for (const p of [peak, other]) {
        if (!p) continue;
        line(this.overlay, p.x, this.baseline, p.x, p.y, p.color, 3);
        this.overlay.append(node("circle", { cx: p.x, cy: p.y, r: 4, fill: p.color, stroke: "#fff", "stroke-width": 2 }));
      }
      const details = peakDetails(peak, row);
      this.svg.setAttribute("aria-label", details.join(". ") + ". " + this.label);
      const box = node("g", {});
      this.overlay.append(box);
      const labels = details.map((value, i) => text(box, 12, 21 + i * 21, value, {
        fill: i ? "#e3eff8" : "#fff", "font-weight": i ? 400 : 650,
      }));
      const lengths = labels.map(label => label.getComputedTextLength());
      const w = Math.min(this.width - 4, Math.ceil(Math.max(...lengths)) + 24);
      const h = 12 + 21 * labels.length;
      labels.forEach((label, i) => {
        if (lengths[i] > w - 24) {
          label.setAttribute("textLength", w - 24);
          label.setAttribute("lengthAdjust", "spacingAndGlyphs");
        }
      });
      const left = Math.min(peak.x, other?.x ?? peak.x);
      const right = Math.max(peak.x, other?.x ?? peak.x);
      const { top, bottom } = this.axis;
      let x = right + w + 52 <= this.width ? right + 50 : left - w - 50;
      let y = pad(peak.y - h / 2, top, bottom - h);
      if (x < this.axis.left) {
        // Prefer the largest open vertical gap so that both markers stay visible.
        x = pad(peak.x - w / 2, Math.min(this.axis.left, this.width - w - 2), this.width - w - 2);
        const edges = [top, peak.y, other?.y ?? peak.y, bottom].sort((a, b) => a - b);
        let best = -1;
        for (let i = 1; i < edges.length; i++) {
          const gap = edges[i] - edges[i - 1];
          if (gap > best) {
            best = gap;
            y = (edges[i] + edges[i - 1] - h) / 2;
          }
        }
      }
      box.setAttribute("transform", `translate(${x} ${pad(y, 2, this.height - h - 2)})`);
      box.prepend(node("rect", { width: w, height: h, rx: 10, fill: "#183344", "fill-opacity": 0.97 }));
    }
  }

  window.SpectrumPlot = SpectrumPlot;
})();
