/*! Liquid Glass for Web by kwlck, MIT, see LICENSE.txt. Source: https://github.com/kwlck/liquid-glass-web/tree/a77866771c280eb3edfc108111a01541db6634dc */
var LiquidGlass = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // work/glass-material-src/liquid-glass.js
  var liquid_glass_exports = {};
  __export(liquid_glass_exports, {
    createLiquidGlass: () => createLiquidGlass,
    defaults: () => defaults
  });

  // work/glass-material-src/geometry.js
  var clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  function distance(x, y, width, height, radius, shape) {
    const a = width / 2;
    const b = height / 2;
    if (shape === "ellipse") {
      if (x === 0 && y === 0) return -Math.min(a, b);
      const k0 = Math.hypot(x / a, y / b);
      const k1 = Math.hypot(x / (a * a), y / (b * b));
      return k0 * (k0 - 1) / k1;
    }
    const r = shape === "pill" ? Math.min(a, b) : clamp(radius, 0, Math.min(a, b));
    const qx = Math.abs(x) - a + r;
    const qy = Math.abs(y) - b + r;
    return Math.min(Math.max(qx, qy), 0) + Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) - r;
  }
  function displacementMap(width, height, radius, shape, resolution = 1) {
    const w = Math.max(1, Math.round(width * resolution));
    const h = Math.max(1, Math.round(height * resolution));
    const pixels = new Uint8ClampedArray(w * h * 4);
    const bevel = Math.min(32, Math.min(width, height) * 0.16);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = (x + 0.5) / w * width - width / 2;
        const py = (y + 0.5) / h * height - height / 2;
        const sdf = distance(px, py, width, height, radius, shape);
        const gx = distance(px + 0.5, py, width, height, radius, shape) - distance(px - 0.5, py, width, height, radius, shape);
        const gy = distance(px, py + 0.5, width, height, radius, shape) - distance(px, py - 0.5, width, height, radius, shape);
        const length = Math.hypot(gx, gy) || 1;
        const t = clamp(-sdf / bevel, 0, 1);
        const curvature = Math.pow(1 - t * t * (3 - 2 * t), 1.65);
        const inside = sdf <= 0 ? 1 : 0;
        const index = (y * w + x) * 4;
        pixels[index] = 128 - gx / length * curvature * inside * 127;
        pixels[index + 1] = 128 - gy / length * curvature * inside * 127;
        pixels[index + 2] = 128;
        pixels[index + 3] = 255;
      }
    }
    return { width: w, height: h, pixels };
  }

  // work/glass-material-src/liquid-glass.js
  var SVG = "http://www.w3.org/2000/svg";
  var instances = /* @__PURE__ */ new WeakMap();
  var nextId = 0;
  var defaults = Object.freeze({ refraction: 100, blur: 0, light: 22, radius: 24, shape: "rounded", mode: "auto", pointer: true, resolution: 1 });
  function optionsFrom(current, changes) {
    const value = { ...current, ...changes };
    for (const key of ["refraction", "blur", "light", "radius", "resolution"]) {
      if (typeof value[key] !== "number" || !Number.isFinite(value[key])) throw new TypeError(`${key} must be a finite number`);
    }
    if (!["rounded", "pill", "ellipse"].includes(value.shape)) throw new TypeError("shape must be rounded, pill or ellipse");
    if (!["auto", "svg", "css"].includes(value.mode)) throw new TypeError("mode must be auto, svg or css");
    if (typeof value.pointer !== "boolean") throw new TypeError("pointer must be a boolean");
    value.refraction = Math.max(0, Math.min(100, value.refraction));
    value.blur = Math.max(0, Math.min(40, value.blur));
    value.light = Math.max(0, Math.min(100, value.light));
    value.radius = Math.max(0, value.radius);
    value.resolution = Math.max(0.25, Math.min(2, value.resolution));
    return Object.freeze(value);
  }
  function svgElement(document2, tag, attributes = {}) {
    const element = document2.createElementNS(SVG, tag);
    for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, String(value));
    return element;
  }
  function createLiquidGlass(target, options = {}) {
    const element = typeof target === "string" ? document.querySelector(target) : target;
    if (!element || element.nodeType !== 1) throw new TypeError("Target must be an existing HTML element");
    if (element.namespaceURI !== "http://www.w3.org/1999/xhtml") throw new TypeError("Target must be an HTML element");
    if (/^(AREA|BASE|BR|COL|EMBED|HR|IMG|INPUT|LINK|META|PARAM|SOURCE|TRACK|WBR|SELECT|TEXTAREA|TABLE|TR|THEAD|TBODY|TFOOT)$/.test(element.tagName)) throw new TypeError("Target must be a container such as a div, article, nav or button");
    if (instances.has(element)) return instances.get(element).update(options);
    const instance = new LiquidGlass(element, options);
    instances.set(element, instance);
    return instance;
  }
  var LiquidGlass = class {
    constructor(element, options) {
      this.element = element;
      this.options = optionsFrom(defaults, options);
      this.document = element.ownerDocument;
      this.window = this.document.defaultView;
      this.destroyed = false;
      this.frame = 0;
      this.pointerFrame = 0;
      this.savedStyles = /* @__PURE__ */ new Map();
      this.hadClass = element.classList.contains("lg-host");
      this.savedRenderer = element.getAttribute("data-lg-renderer");
      this.layer = this.document.createElement("span");
      this.sheen = this.document.createElement("span");
      this.layer.className = "lg-layer";
      this.sheen.className = "lg-sheen";
      this.layer.setAttribute("aria-hidden", "true");
      this.sheen.setAttribute("aria-hidden", "true");
      element.prepend(this.layer);
      element.append(this.sheen);
      element.classList.add("lg-host");
      const computed = this.window.getComputedStyle(element);
      if (computed.position === "static") this.setStyle("position", "relative");
      if (computed.zIndex === "auto") this.setStyle("z-index", "0");
      this.id = `liquid-glass-${++nextId}`;
      this.svg = svgElement(this.document, "svg", { "aria-hidden": "true", width: 0, height: 0 });
      this.svg.style.cssText = "position:absolute;pointer-events:none;overflow:hidden;";
      this.filter = svgElement(this.document, "filter", { id: this.id, filterUnits: "userSpaceOnUse", "color-interpolation-filters": "sRGB" });
      this.image = svgElement(this.document, "feImage", { result: "map", preserveAspectRatio: "none" });
      this.displacement = svgElement(this.document, "feDisplacementMap", { in: "SourceGraphic", in2: "map", xChannelSelector: "R", yChannelSelector: "G", result: "refracted" });
      this.blur = svgElement(this.document, "feGaussianBlur", { in: "refracted", stdDeviation: 0 });
      this.filter.append(this.image, this.displacement, this.blur);
      const defs = svgElement(this.document, "defs");
      defs.append(this.filter);
      this.svg.append(defs);
      const root = element.getRootNode();
      (root.nodeType === 11 ? root : this.document.body).append(this.svg);
      this.canvas = this.document.createElement("canvas");
      this.onPointer = (event) => {
        if (!this.options.pointer || this.window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const rect = element.getBoundingClientRect();
        this.pointer = { x: (event.clientX - rect.left) / (rect.width || 1) * 100, y: (event.clientY - rect.top) / (rect.height || 1) * 100 };
        if (!this.pointerFrame) this.pointerFrame = this.window.requestAnimationFrame(() => {
          this.pointerFrame = 0;
          this.setStyle("--lg-pointer-x", `${this.pointer.x}%`);
          this.setStyle("--lg-pointer-y", `${this.pointer.y}%`);
        });
      };
      element.addEventListener("pointermove", this.onPointer, { passive: true });
      this.onResize = () => this.refresh();
      if (this.window.ResizeObserver) {
        this.observer = new this.window.ResizeObserver(this.onResize);
        this.observer.observe(element);
      } else this.window.addEventListener("resize", this.onResize);
      this.applyOptions();
      this.refresh();
    }
    setStyle(name, value) {
      if (!this.savedStyles.has(name)) this.savedStyles.set(name, { value: this.element.style.getPropertyValue(name), priority: this.element.style.getPropertyPriority(name) });
      this.element.style.setProperty(name, value);
    }
    get renderer() {
      return this.element.getAttribute("data-lg-renderer");
    }
    applyOptions() {
      const options = this.options;
      const ua = this.window.navigator.userAgent;
      const blink = /Chrome|Chromium|Edg\//.test(ua) && !/iPhone|iPad|iPod/.test(ua);
      const renderer = options.mode === "svg" || options.mode === "auto" && blink ? "svg" : "css";
      this.element.setAttribute("data-lg-renderer", renderer);
      this.setStyle("--lg-filter", `url("#${this.id}")`);
      this.setStyle("--lg-blur", `${options.blur}px`);
      this.setStyle("--lg-light", String(options.light / 100));
      this.displacement.setAttribute("scale", String(options.refraction / 100 * 86));
      this.blur.setAttribute("stdDeviation", String(options.blur / 2));
      if (!options.pointer) {
        this.window.cancelAnimationFrame(this.pointerFrame);
        this.pointerFrame = 0;
        this.setStyle("--lg-pointer-x", "25%");
        this.setStyle("--lg-pointer-y", "10%");
      }
    }
    update(changes = {}) {
      if (this.destroyed) throw new Error("This glass instance has been destroyed");
      const before = this.options;
      this.options = optionsFrom(before, changes);
      this.applyOptions();
      if (before.radius !== this.options.radius || before.shape !== this.options.shape || before.resolution !== this.options.resolution || before.mode !== this.options.mode) this.refresh();
      return this;
    }
    refresh() {
      if (this.destroyed || this.frame) return this;
      this.frame = this.window.requestAnimationFrame(() => {
        this.frame = 0;
        const width = this.element.offsetWidth;
        const height = this.element.offsetHeight;
        if (!width || !height) return;
        const { shape, radius, resolution } = this.options;
        this.setStyle("--lg-radius", shape === "ellipse" ? "50%" : `${shape === "pill" ? Math.min(width, height) / 2 : Math.min(radius, width / 2, height / 2)}px`);
        if (this.renderer === "css") return;
        const density = Math.min(resolution, 1024 / width, 1024 / height);
        const map = displacementMap(width, height, radius, shape, density);
        this.canvas.width = map.width;
        this.canvas.height = map.height;
        const context = this.canvas.getContext("2d");
        if (!context) {
          this.element.setAttribute("data-lg-renderer", "css");
          return;
        }
        const data = context.createImageData(map.width, map.height);
        data.data.set(map.pixels);
        context.putImageData(data, 0, 0);
        for (const node of [this.filter, this.image]) {
          node.setAttribute("x", "0");
          node.setAttribute("y", "0");
          node.setAttribute("width", String(width));
          node.setAttribute("height", String(height));
        }
        this.image.setAttribute("href", this.canvas.toDataURL());
      });
      return this;
    }
    destroy() {
      if (this.destroyed) return;
      this.destroyed = true;
      this.window.cancelAnimationFrame(this.frame);
      this.window.cancelAnimationFrame(this.pointerFrame);
      this.observer?.disconnect();
      this.window.removeEventListener("resize", this.onResize);
      this.element.removeEventListener("pointermove", this.onPointer);
      this.layer.remove();
      this.sheen.remove();
      this.svg.remove();
      for (const [name, saved] of this.savedStyles) {
        if (saved.value) this.element.style.setProperty(name, saved.value, saved.priority);
        else this.element.style.removeProperty(name);
      }
      if (!this.hadClass) this.element.classList.remove("lg-host");
      if (this.savedRenderer === null) this.element.removeAttribute("data-lg-renderer");
      else this.element.setAttribute("data-lg-renderer", this.savedRenderer);
      instances.delete(this.element);
    }
  };
  return __toCommonJS(liquid_glass_exports);
})();
