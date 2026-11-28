/* ==========================================================================
   Qodely Studio v0.1.2 — Frontend Application
   English default + live EN/DE i18n, Persistent Memory (/api/memory),
   Local Saved API Key Vault (/api/ai/config), Multi-Mode (Python & JavaScript),
   AI Mode, Live Compression Meter, Syntax Highlighting, Autocomplete,
   Sandbox, Command Reference, and Motion Choreography.
   ========================================================================== */

(() => {
  "use strict";

  // =========================================================================
  // Motion & Frutiger Aero Optical Glass Lens Controller
  // (Respects prefers-reduced-motion; strictly exclusive to Aero themes)
  // =========================================================================

  const hasMotion = () =>
    typeof window.gsap !== "undefined" &&
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function isAeroTheme() {
    const attr = document.documentElement.getAttribute("data-theme");
    return attr === "aero-light" || attr === "aero-dark" || attr === "aero";
  }

  const AERO_LENS_FILTER_GROUPS = {
    pill: {
      ids: ["aero-lens-disp-r", "aero-lens-disp-g", "aero-lens-disp-b"],
      peak: { r: 9.5, g: 7.0, b: 4.8 },
    },
    row: {
      ids: ["aero-lens-row-disp-r", "aero-lens-row-disp-g", "aero-lens-row-disp-b"],
      peak: { r: 7.5, g: 5.5, b: 3.8 },
    },
    ring: {
      ids: ["aero-lens-ring-disp-r", "aero-lens-ring-disp-g", "aero-lens-ring-disp-b"],
      peak: { r: 18.0, g: 13.5, b: 9.5 },
    },
  };

  const aeroLensRuntime = {
    filtersReady: false,
    svgBackdropSupported: false,
    indicatorTimelines: new WeakMap(),
    softbodyRaf: new WeakMap(),
    softbodyState: new WeakMap(),
    filterTweens: { pill: null, row: null, ring: null },
    filterState: { pill: { v: 0 }, row: { v: 0 }, ring: { v: 0 } },
    activeDragSession: null,
    capsuleMapCache: new Map(),
    currentPillBucket: "",
  };

  function buildCapsuleRefractionMap(width = 384, height = 144, bevelRatio = 0.23, centerMag = 0.12) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return "";
    const img = ctx.createImageData(width, height);
    const data = img.data;

    const r = Math.min(width, height) * 0.5;
    const hx = Math.max(0, width * 0.5 - r);
    const hy = Math.max(0, height * 0.5 - r);
    const bevelPx = Math.max(4, Math.min(width, height) * bevelRatio);

    for (let y = 0; y < height; y++) {
      const py = y + 0.5 - height * 0.5;
      for (let x = 0; x < width; x++) {
        const px = x + 0.5 - width * 0.5;
        const qx = Math.abs(px) - hx;
        const qy = Math.abs(py) - hy;
        const ox = Math.max(qx, 0);
        const oy = Math.max(qy, 0);
        const outLen = Math.hypot(ox, oy);
        const sdf = outLen + Math.min(Math.max(qx, qy), 0) - r;

        let dx = 0;
        let dy = 0;
        if (sdf < 0) {
          let nx = 0;
          let ny = 0;
          if (outLen > 1e-4) {
            nx = (ox / outLen) * Math.sign(px);
            ny = (oy / outLen) * Math.sign(py);
          } else if (qx > qy) {
            nx = Math.sign(px);
          } else {
            ny = Math.sign(py);
          }
          const edgeDist = -sdf;
          const u = Math.min(1, edgeDist / bevelPx);
          const t = 1 - u;
          // Smooth Snell's-law quarter-circle bevel + genuine convex dome magnification
          const bevelSlope = t > 0 ? Math.sin(t * Math.PI * 0.5) * (1 - 0.12 * t * t) : 0;
          const domeCurve = Math.sin(u * Math.PI * 0.5);
          const magX = (px / (width * 0.5)) * centerMag * domeCurve;
          const magY = (py / (height * 0.5)) * centerMag * domeCurve;
          // Inward sampling (-normal) balloons interior content outward along rim
          dx = -(nx * bevelSlope + magX);
          dy = -(ny * bevelSlope + magY);
        }

        const idx = (y * width + x) * 4;
        data[idx] = Math.max(0, Math.min(255, Math.round(128 + dx * 127)));
        data[idx + 1] = Math.max(0, Math.min(255, Math.round(128 + dy * 127)));
        data[idx + 2] = 128;
        data[idx + 3] = 255;
      }
    }

    ctx.putImageData(img, 0, 0);
    return canvas.toDataURL("image/png");
  }

  function buildCircularRingRefractionMap(size = 256, innerRadius = 0.6, outerRadius = 0.98) {
    const canvas = document.createElement("canvas");
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext("2d");
    if (!ctx) return "";
    const img = ctx.createImageData(size, size);
    const data = img.data;
    const half = size * 0.5;
    const midR = (innerRadius + outerRadius) * 0.5;
    const bandHalf = Math.max(0.05, (outerRadius - innerRadius) * 0.5);

    for (let y = 0; y < size; y++) {
      const ny = (y + 0.5 - half) / half;
      for (let x = 0; x < size; x++) {
        const nx = (x + 0.5 - half) / half;
        const dist = Math.hypot(nx, ny);
        let dx = 0;
        let dy = 0;
        if (dist > innerRadius && dist < outerRadius && dist > 1e-4) {
          const normBand = (dist - midR) / bandHalf; // -1 inner edge .. +1 outer edge
          // Smooth convex toroidal lens ridge profile
          const slope = -Math.sin(normBand * Math.PI * 0.5) * Math.pow(1 - Math.abs(normBand) * 0.18, 1.2);
          dx = (nx / dist) * slope;
          dy = (ny / dist) * slope;
        }
        const idx = (y * size + x) * 4;
        data[idx] = Math.max(0, Math.min(255, Math.round(128 + dx * 127)));
        data[idx + 1] = Math.max(0, Math.min(255, Math.round(128 + dy * 127)));
        data[idx + 2] = 128;
        data[idx + 3] = 255;
      }
    }

    ctx.putImageData(img, 0, 0);
    return canvas.toDataURL("image/png");
  }

  function detectSvgBackdropSupport() {
    try {
      if (typeof window.getComputedStyle !== "function" || !document.body) return false;
      const probe = document.createElement("div");
      probe.style.cssText =
        "position:fixed;top:-9999px;left:-9999px;width:2px;height:2px;pointer-events:none;" +
        "backdrop-filter:url(#aero-glass-lens-filter);-webkit-backdrop-filter:url(#aero-glass-lens-filter);";
      document.body.appendChild(probe);
      const computed = window.getComputedStyle(probe);
      const val = computed.backdropFilter || computed.webkitBackdropFilter || "";
      probe.remove();
      const hasUrl = val.includes("url(");
      const ua = navigator.userAgent || "";
      const isGeckoOrWebKitOnly =
        (/Firefox\//i.test(ua) && !/Chrome\//i.test(ua)) ||
        (/Safari\//i.test(ua) && !/Chrome\//i.test(ua) && !/Chromium\//i.test(ua) && !/Edg\//i.test(ua));
      return hasUrl && !isGeckoOrWebKitOnly;
    } catch {
      return false;
    }
  }

  function assignFeImageDataUri(elementId, dataUri) {
    const node = document.getElementById(elementId);
    if (!node || !dataUri) return;
    node.setAttribute("href", dataUri);
    try {
      node.setAttributeNS("http://www.w3.org/1999/xlink", "xlink:href", dataUri);
    } catch {
      // Modern engines read href directly
    }
  }

  function syncFilterMapBox(feImageId, el, fallbackW, fallbackH) {
    const node = document.getElementById(feImageId);
    if (!node || !el) return;
    const w = Math.max(16, Math.round(el.offsetWidth || fallbackW));
    const h = Math.max(16, Math.round(el.offsetHeight || fallbackH));
    node.setAttribute("x", "0");
    node.setAttribute("y", "0");
    node.setAttribute("width", String(w));
    node.setAttribute("height", String(h));
  }

  function syncPillCapsuleMapAspect(indicatorEl) {
    if (!indicatorEl || !aeroLensRuntime.svgBackdropSupported) return;
    syncFilterMapBox("aero-lens-map-pill", indicatorEl, 100, 28);
    const w = Math.max(48, indicatorEl.offsetWidth || 96);
    const h = Math.max(20, indicatorEl.offsetHeight || 32);
    const aspect = w / h;
    // Bucket to nearest 0.33 aspect ratio increment for crisp semicircular caps without thrashing
    const bucket = Math.max(1.6, Math.min(5.2, Math.round(aspect * 3) / 3));
    const key = bucket.toFixed(2);
    if (aeroLensRuntime.currentPillBucket === key) return;
    aeroLensRuntime.currentPillBucket = key;
    let uri = aeroLensRuntime.capsuleMapCache.get(key);
    if (!uri) {
      const mapH = 144;
      const mapW = Math.max(192, Math.min(640, Math.round(mapH * bucket)));
      uri = buildCapsuleRefractionMap(mapW, mapH, 0.24, 0.14);
      aeroLensRuntime.capsuleMapCache.set(key, uri);
    }
    assignFeImageDataUri("aero-lens-map-pill", uri);
  }

  function initAeroOpticalFilters() {
    if (aeroLensRuntime.filtersReady) return;
    aeroLensRuntime.filtersReady = true;

    try {
      const defaultPillUri = buildCapsuleRefractionMap(384, 144, 0.24, 0.14);
      aeroLensRuntime.capsuleMapCache.set("2.67", defaultPillUri);
      aeroLensRuntime.currentPillBucket = "2.67";
      assignFeImageDataUri("aero-lens-map-pill", defaultPillUri);
      assignFeImageDataUri("aero-lens-map-row", buildCapsuleRefractionMap(420, 96, 0.2, 0.06));
      assignFeImageDataUri("aero-lens-map-ring", buildCircularRingRefractionMap(256, 0.6, 0.98));
      syncFilterMapBox("aero-lens-map-pill", $("mode-sliding-pill"), 96, 26);
      syncFilterMapBox("aero-lens-map-row", $("sidebar-nav-indicator"), 220, 36);
      const ringImg = document.getElementById("aero-lens-map-ring");
      if (ringImg) {
        ringImg.setAttribute("width", "176");
        ringImg.setAttribute("height", "176");
      }
    } catch {
      // Fallback safely if canvas is restricted
    }

    aeroLensRuntime.svgBackdropSupported = detectSvgBackdropSupport();
    document.documentElement.classList.toggle("aero-svg-refract-ok", aeroLensRuntime.svgBackdropSupported);
    setAeroFilterScales("pill", 0);
    setAeroFilterScales("row", 0);
    setAeroFilterScales("ring", 0);
  }

  function setAeroFilterScales(groupKey, intensity) {
    const cfg = AERO_LENS_FILTER_GROUPS[groupKey];
    if (!cfg) return;
    const clamped = Math.max(0, Math.min(1.35, Number(intensity) || 0));
    aeroLensRuntime.filterState[groupKey].v = clamped;
    const [rId, gId, bId] = cfg.ids;
    const rEl = document.getElementById(rId);
    const gEl = document.getElementById(gId);
    const bEl = document.getElementById(bId);
    const rVal = clamped <= 0.001 ? "0" : (cfg.peak.r * clamped).toFixed(3);
    const gVal = clamped <= 0.001 ? "0" : (cfg.peak.g * clamped).toFixed(3);
    const bVal = clamped <= 0.001 ? "0" : (cfg.peak.b * clamped).toFixed(3);
    if (rEl) rEl.setAttribute("scale", rVal);
    if (gEl) gEl.setAttribute("scale", gVal);
    if (bEl) bEl.setAttribute("scale", bVal);
  }

  function tweenAeroFilterScales(groupKey, targetIntensity, duration = 0.14, ease = "power2.out") {
    const cfg = AERO_LENS_FILTER_GROUPS[groupKey];
    if (!cfg) return;
    if (aeroLensRuntime.filterTweens[groupKey]) {
      aeroLensRuntime.filterTweens[groupKey].kill();
      aeroLensRuntime.filterTweens[groupKey] = null;
    }
    const clamped = Math.max(0, Math.min(1.35, Number(targetIntensity) || 0));
    if (!hasMotion() || duration <= 0.01) {
      setAeroFilterScales(groupKey, clamped);
      return;
    }
    const gsap = window.gsap;
    const [rId, gId, bId] = cfg.ids;
    const rEl = document.getElementById(rId);
    const gEl = document.getElementById(gId);
    const bEl = document.getElementById(bId);
    const tl = gsap.timeline({
      onComplete: () => {
        aeroLensRuntime.filterState[groupKey].v = clamped;
        if (clamped <= 0.001) {
          setAeroFilterScales(groupKey, 0);
        }
        if (aeroLensRuntime.filterTweens[groupKey] === tl) {
          aeroLensRuntime.filterTweens[groupKey] = null;
        }
      },
    });
    const rTarget = clamped <= 0.001 ? 0 : Number((cfg.peak.r * clamped).toFixed(3));
    const gTarget = clamped <= 0.001 ? 0 : Number((cfg.peak.g * clamped).toFixed(3));
    const bTarget = clamped <= 0.001 ? 0 : Number((cfg.peak.b * clamped).toFixed(3));
    if (rEl) tl.to(rEl, { attr: { scale: rTarget }, duration, ease }, 0);
    if (gEl) tl.to(gEl, { attr: { scale: gTarget }, duration, ease }, 0);
    if (bEl) tl.to(bEl, { attr: { scale: bTarget }, duration, ease }, 0);
    tl.to(aeroLensRuntime.filterState[groupKey], { v: clamped, duration, ease }, 0);
    aeroLensRuntime.filterTweens[groupKey] = tl;
  }

  const AERO_SOFTBODY_DT = 1 / 120;

  function clampAeroNum(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function cancelSoftbodyAnim(el) {
    if (!el) return;
    const rafId = aeroLensRuntime.softbodyRaf.get(el);
    if (rafId) {
      cancelAnimationFrame(rafId);
      aeroLensRuntime.softbodyRaf.delete(el);
    }
    const prevTl = aeroLensRuntime.indicatorTimelines.get(el);
    if (prevTl) {
      prevTl.kill();
      aeroLensRuntime.indicatorTimelines.delete(el);
    }
  }

  function isAeroIndicatorBusy(el) {
    return Boolean(
      aeroLensRuntime.activeDragSession ||
        (el && (aeroLensRuntime.softbodyRaf.has(el) || aeroLensRuntime.indicatorTimelines.has(el)))
    );
  }

  function getOrInitSoftbodyState(el, axis, fallbackPos = 0, fallbackSize = 80) {
    let sb = aeroLensRuntime.softbodyState.get(el);
    if (!sb) {
      const readProp = (prop, fb) => {
        if (typeof window.gsap !== "undefined") {
          const val = Number(window.gsap.getProperty(el, prop));
          if (Number.isFinite(val)) return val;
        }
        return fb;
      };
      sb = {
        pos: readProp(axis === "x" ? "x" : "y", fallbackPos),
        vPos: 0,
        size: (axis === "x" ? el.offsetWidth : el.offsetHeight) || fallbackSize,
        vSize: 0,
        sx: 1,
        vsx: 0,
        sy: 1,
        vsy: 0,
        skew: 0,
        vSkew: 0,
        axis,
      };
      aeroLensRuntime.softbodyState.set(el, sb);
    } else {
      sb.axis = axis;
    }
    return sb;
  }

  function applySoftbodyTransform(el, axis, sb) {
    if (!el || !sb) return;
    if (typeof window.gsap !== "undefined") {
      if (axis === "x") {
        window.gsap.set(el, {
          x: Number(sb.pos.toFixed(2)),
          width: Number(sb.size.toFixed(2)),
          scaleX: Number(sb.sx.toFixed(4)),
          scaleY: Number(sb.sy.toFixed(4)),
          skewX: Number(sb.skew.toFixed(2)),
          skewY: 0,
        });
      } else {
        window.gsap.set(el, {
          y: Number(sb.pos.toFixed(2)),
          height: Number(sb.size.toFixed(2)),
          scaleX: Number(sb.sx.toFixed(4)),
          scaleY: Number(sb.sy.toFixed(4)),
          skewX: 0,
          skewY: Number(sb.skew.toFixed(2)),
        });
      }
    } else if (axis === "x") {
      el.style.width = `${sb.size.toFixed(2)}px`;
      el.style.transform = `translate3d(${sb.pos.toFixed(2)}px, 0, 0) skewX(${sb.skew.toFixed(2)}deg) scale(${sb.sx.toFixed(4)}, ${sb.sy.toFixed(4)})`;
    } else {
      el.style.height = `${sb.size.toFixed(2)}px`;
      el.style.transform = `translate3d(0, ${sb.pos.toFixed(2)}px, 0) skewY(${sb.skew.toFixed(2)}deg) scale(${sb.sx.toFixed(4)}, ${sb.sy.toFixed(4)})`;
    }
  }

  function stepSoftbodyLens(sb, target, frameDt, { mode = "settle", axis = "x" } = {}) {
    const isX = axis === "x";
    const clampedDt = clampAeroNum(frameDt, 0.001, 0.045);
    const steps = Math.max(1, Math.ceil(clampedDt / AERO_SOFTBODY_DT));
    const dt = clampedDt / steps;

    // Coupled spring-mass parameters:
    // Position has responsive inertial follow; scale & shear are underdamped (zeta ~ 0.30)
    // for authentic gelatinous softbody jiggle cycles.
    const kPos = mode === "drag" ? 450 : (isX ? 315 : 330);
    const cPos = mode === "drag" ? 30 : (isX ? 22.5 : 27);
    const kSize = 280;
    const cSize = 24;
    const kScale = isX ? 410 : 370;
    const cScale = isX ? 13.8 : 16.5;
    const kSkew = isX ? 340 : 320;
    const cSkew = isX ? 13.0 : 16.5;

    const wallPush = clampAeroNum(target.wallPush || 0, -1, 1);
    const wallAbs = Math.abs(wallPush);

    for (let i = 0; i < steps; i++) {
      const prevVPos = sb.vPos;
      const aPos = (target.pos - sb.pos) * kPos - sb.vPos * cPos;
      sb.vPos += aPos * dt;
      sb.pos += sb.vPos * dt;

      const aSize = (target.size - sb.size) * kSize - sb.vSize * cSize;
      sb.vSize += aSize * dt;
      sb.size = Math.max(16, sb.size + sb.vSize * dt);

      const instAcc = (sb.vPos - prevVPos) / dt;
      const speed = Math.abs(sb.vPos);

      let desiredSx;
      let desiredSy;
      let desiredSkew;

      if (isX) {
        const velStretch = clampAeroNum(speed * 0.00024, 0, 0.24);
        // Accelerating elongates along X; sudden braking/landing squashes X and bulges Y
        const inertialDeform = Math.tanh((sb.vPos * instAcc) / 850000) * 0.13;
        desiredSx = clampAeroNum(
          target.sx + velStretch + inertialDeform - wallAbs * 0.14,
          0.78,
          1.42
        );
        const areaRatio = Math.max(0.74, desiredSx / Math.max(0.78, target.sx));
        desiredSy = clampAeroNum(
          target.sy / Math.sqrt(areaRatio) + wallAbs * 0.16,
          0.76,
          1.76
        );
        desiredSkew = clampAeroNum(
          -sb.vPos * 0.0115 - instAcc * 0.00046 + wallPush * 6.5,
          -12.5,
          12.5
        );
      } else {
        const velStretch = clampAeroNum(speed * 0.00014, 0, 0.12);
        const inertialDeform = Math.tanh((sb.vPos * instAcc) / 900000) * 0.06;
        desiredSy = clampAeroNum(target.sy + velStretch + inertialDeform, 0.88, 1.24);
        const areaRatio = Math.max(0.84, desiredSy / Math.max(0.85, target.sy));
        desiredSx = clampAeroNum(target.sx / Math.sqrt(areaRatio), 0.92, 1.08);
        desiredSkew = clampAeroNum(-sb.vPos * 0.0032 - instAcc * 0.00012, -3.2, 3.2);
      }

      sb.vsx += ((desiredSx - sb.sx) * kScale - sb.vsx * cScale) * dt;
      sb.sx = clampAeroNum(sb.sx + sb.vsx * dt, 0.74, 1.48);

      sb.vsy += ((desiredSy - sb.sy) * kScale - sb.vsy * cScale) * dt;
      sb.sy = clampAeroNum(sb.sy + sb.vsy * dt, 0.74, 1.82);

      sb.vSkew += ((desiredSkew - sb.skew) * kSkew - sb.vSkew * cSkew) * dt;
      sb.skew = clampAeroNum(sb.skew + sb.vSkew * dt, -14, 14);
    }
  }

  function isSoftbodySettled(sb, targetPos, targetSize) {
    return (
      Math.abs(sb.pos - targetPos) < 0.35 &&
      Math.abs(sb.vPos) < 2.2 &&
      Math.abs(sb.size - targetSize) < 0.35 &&
      Math.abs(sb.vSize) < 2.2 &&
      Math.abs(sb.sx - 1) < 0.0045 &&
      Math.abs(sb.vsx) < 0.035 &&
      Math.abs(sb.sy - 1) < 0.0045 &&
      Math.abs(sb.vsy) < 0.035 &&
      Math.abs(sb.skew) < 0.16 &&
      Math.abs(sb.vSkew) < 0.85
    );
  }

  function startSoftbodySettle(indicatorEl, axis, targetPos, targetSize, { filterGroup = "pill", initialRefract = 0.95 } = {}) {
    if (!indicatorEl) return;
    cancelSoftbodyAnim(indicatorEl);
    if (typeof window.gsap !== "undefined") {
      window.gsap.killTweensOf(indicatorEl, "x,y,width,height,scaleX,scaleY,scale,skewX,skewY");
    }
    if (aeroLensRuntime.filterTweens[filterGroup]) {
      aeroLensRuntime.filterTweens[filterGroup].kill();
      aeroLensRuntime.filterTweens[filterGroup] = null;
    }

    const sb = getOrInitSoftbodyState(indicatorEl, axis, targetPos, targetSize);
    indicatorEl.classList.add("is-lens-active", "is-lens-moving");

    const tStart = performance.now();
    let lastNow = tStart;

    const tick = (now) => {
      const frameDt = Math.max(0.001, (now - lastNow) / 1000);
      lastNow = now;
      const elapsed = now - tStart;

      stepSoftbodyLens(
        sb,
        { pos: targetPos, size: targetSize, sx: 1, sy: 1, wallPush: 0 },
        frameDt,
        { mode: "settle", axis }
      );
      applySoftbodyTransform(indicatorEl, axis, sb);
      if (axis === "x") {
        syncPillCapsuleMapAspect(indicatorEl);
      } else {
        syncFilterMapBox("aero-lens-map-row", indicatorEl, 220, 36);
      }

      if (!aeroLensRuntime.activeDragSession) {
        const baseFade = Math.max(0, 1 - elapsed / 340) * initialRefract;
        const deformEnergy =
          Math.abs(sb.sx - 1) * 1.9 +
          Math.abs(sb.sy - 1) * 1.25 +
          Math.abs(sb.skew) * 0.044;
        setAeroFilterScales(filterGroup, clampAeroNum(baseFade + deformEnergy * 0.42, 0, 1.28));
      }

      if (elapsed < 1180 && !isSoftbodySettled(sb, targetPos, targetSize)) {
        aeroLensRuntime.softbodyRaf.set(indicatorEl, requestAnimationFrame(tick));
      } else {
        aeroLensRuntime.softbodyRaf.delete(indicatorEl);
        sb.pos = targetPos;
        sb.vPos = 0;
        sb.size = targetSize;
        sb.vSize = 0;
        sb.sx = 1;
        sb.vsx = 0;
        sb.sy = 1;
        sb.vsy = 0;
        sb.skew = 0;
        sb.vSkew = 0;
        applySoftbodyTransform(indicatorEl, axis, sb);
        if (!aeroLensRuntime.activeDragSession) {
          indicatorEl.classList.remove("is-lens-moving", "is-lens-active");
          setAeroFilterScales(filterGroup, 0);
        }
        if (axis === "x") {
          syncPillCapsuleMapAspect(indicatorEl);
        } else {
          syncFilterMapBox("aero-lens-map-row", indicatorEl, 220, 36);
        }
      }
    };

    aeroLensRuntime.softbodyRaf.set(indicatorEl, requestAnimationFrame(tick));
  }

  function animateSoftbodyTap(indicatorEl, axis, targetPos, targetSize, { opacity } = {}) {
    if (!isAeroTheme() || !hasMotion() || !indicatorEl) return false;
    initAeroOpticalFilters();
    cancelSoftbodyAnim(indicatorEl);
    if (typeof window.gsap !== "undefined") {
      window.gsap.killTweensOf(indicatorEl, "x,y,width,height,scaleX,scaleY,scale,skewX,skewY");
      if (typeof opacity === "number") {
        window.gsap.set(indicatorEl, { opacity });
      }
    }

    const isHorizontalPill = axis === "x";
    const isHistoryRow = indicatorEl.id === "history-active-indicator";
    const isSubtabPill = indicatorEl.id === "subtab-indicator";
    const isCompactViewport = window.matchMedia("(max-width: 760px)").matches;
    const filterGroup = isHorizontalPill ? "pill" : "row";

    if (aeroLensRuntime.filterTweens[filterGroup]) {
      aeroLensRuntime.filterTweens[filterGroup].kill();
      aeroLensRuntime.filterTweens[filterGroup] = null;
    }

    const sb = getOrInitSoftbodyState(indicatorEl, axis, targetPos, targetSize);
    const dir = targetPos >= sb.pos ? 1 : -1;
    const travelDist = Math.abs(targetPos - sb.pos);

    const basePillY = isSubtabPill ? 1.44 : (isCompactViewport ? 1.24 : 1.48);
    const inflateY = isHorizontalPill ? basePillY : (isHistoryRow ? 1.1 : 1.14);
    const inflateX = isHorizontalPill ? 1.09 : (isHistoryRow ? 1.015 : 1.03);

    // Launch softbody impulse: explosive stretch + liquid shear tilt + dome pop
    if (isHorizontalPill) {
      sb.vPos += dir * Math.min(265, 115 + travelDist * 0.92);
      sb.vsx += 2.6;
      sb.vsy += 3.5;
      sb.vSkew -= dir * 58;
    } else {
      sb.vPos += dir * Math.min(185, 80 + travelDist * 0.8);
      sb.vsy += 1.6;
      sb.vSkew -= dir * 16;
    }

    if (isHorizontalPill) {
      syncPillCapsuleMapAspect(indicatorEl);
    } else {
      syncFilterMapBox("aero-lens-map-row", indicatorEl, 220, 36);
    }

    indicatorEl.classList.add("is-lens-active", "is-lens-moving");

    const tStart = performance.now();
    let lastNow = tStart;
    let landed = false;
    let landTime = 0;

    const tick = (now) => {
      const frameDt = Math.max(0.001, (now - lastNow) / 1000);
      lastNow = now;
      const elapsed = now - tStart;
      const rem = Math.abs(targetPos - sb.pos);

      // Hold active protruding loupe during flight, then trigger landing squash & wobble on arrival
      if (!landed && elapsed >= 145 && (rem <= 18 || elapsed >= 245)) {
        landed = true;
        landTime = elapsed;
        if (isHorizontalPill) {
          sb.vsx -= 1.95;
          sb.vsy += 2.65;
          sb.vSkew += clampAeroNum(sb.vPos * 0.044, -48, 48);
        } else {
          sb.vsy -= 1.1;
          sb.vsx += 0.9;
        }
      }

      const tgtSx = landed ? 1 : inflateX;
      const tgtSy = landed ? 1 : inflateY;

      stepSoftbodyLens(
        sb,
        { pos: targetPos, size: targetSize, sx: tgtSx, sy: tgtSy, wallPush: 0 },
        frameDt,
        { mode: landed ? "settle" : "glide", axis }
      );
      applySoftbodyTransform(indicatorEl, axis, sb);

      if (isHorizontalPill) {
        syncPillCapsuleMapAspect(indicatorEl);
      } else {
        syncFilterMapBox("aero-lens-map-row", indicatorEl, 220, 36);
      }

      if (!aeroLensRuntime.activeDragSession) {
        const flightEnv = !landed
          ? Math.min(1.05, elapsed / 75)
          : Math.max(0, 1 - (elapsed - landTime) / 340);
        const deformEnergy =
          Math.abs(sb.sx - 1) * 1.9 +
          Math.abs(sb.sy - 1) * 1.25 +
          Math.abs(sb.skew) * 0.044;
        setAeroFilterScales(filterGroup, clampAeroNum(flightEnv * 0.96 + deformEnergy * 0.42, 0, 1.3));
      }

      if (elapsed < 1280 && (!landed || !isSoftbodySettled(sb, targetPos, targetSize))) {
        aeroLensRuntime.softbodyRaf.set(indicatorEl, requestAnimationFrame(tick));
      } else {
        aeroLensRuntime.softbodyRaf.delete(indicatorEl);
        sb.pos = targetPos;
        sb.vPos = 0;
        sb.size = targetSize;
        sb.vSize = 0;
        sb.sx = 1;
        sb.vsx = 0;
        sb.sy = 1;
        sb.vsy = 0;
        sb.skew = 0;
        sb.vSkew = 0;
        applySoftbodyTransform(indicatorEl, axis, sb);
        if (!aeroLensRuntime.activeDragSession) {
          indicatorEl.classList.remove("is-lens-moving", "is-lens-active");
          setAeroFilterScales(filterGroup, 0);
        }
        if (isHorizontalPill) {
          syncPillCapsuleMapAspect(indicatorEl);
        } else {
          syncFilterMapBox("aero-lens-map-row", indicatorEl, 220, 36);
        }
      }
    };

    aeroLensRuntime.softbodyRaf.set(indicatorEl, requestAnimationFrame(tick));
    return true;
  }

  function teardownAeroLensState() {
    if (aeroLensRuntime.activeDragSession && typeof aeroLensRuntime.activeDragSession.cancel === "function") {
      aeroLensRuntime.activeDragSession.cancel({ skipSettle: true });
    }
    aeroLensRuntime.activeDragSession = null;

    ["pill", "row", "ring"].forEach((key) => {
      if (aeroLensRuntime.filterTweens[key]) {
        aeroLensRuntime.filterTweens[key].kill();
        aeroLensRuntime.filterTweens[key] = null;
      }
      setAeroFilterScales(key, 0);
    });

    document
      .querySelectorAll(
        ".is-lens-active, .is-lens-moving, .mode-sliding-pill, .subtab-indicator, .sidebar-nav-indicator, .history-active-indicator"
      )
      .forEach((el) => {
        cancelSoftbodyAnim(el);
        el.classList.remove("is-lens-active", "is-lens-moving");
        const sb = aeroLensRuntime.softbodyState.get(el);
        if (sb) {
          sb.vPos = 0;
          sb.vSize = 0;
          sb.sx = 1;
          sb.vsx = 0;
          sb.sy = 1;
          sb.vsy = 0;
          sb.skew = 0;
          sb.vSkew = 0;
        }
        if (typeof window.gsap !== "undefined") {
          window.gsap.killTweensOf(el, "scaleX,scaleY,scale,skewX,skewY");
          window.gsap.set(el, { scaleX: 1, scaleY: 1, skewX: 0, skewY: 0 });
        }
      });

    document.querySelectorAll(".is-scrubbing").forEach((el) => el.classList.remove("is-scrubbing"));
    document.querySelectorAll(".is-lens-hovered").forEach((el) => el.classList.remove("is-lens-hovered"));
    document.querySelectorAll(".has-lens-glint").forEach((el) => el.classList.remove("has-lens-glint"));
    document.querySelectorAll(".aero-lens-sweep, .aero-lens-ripple, .aero-reveal-wave").forEach((el) => el.remove());
  }

  function triggerAeroLensSweep(targetEl, { duration = 0.5, pulse = true, delay = 0 } = {}) {
    if (!isAeroTheme() || !hasMotion() || !targetEl) return;
    const gsap = window.gsap;

    const existing = targetEl.querySelector(":scope > .aero-lens-sweep");
    if (existing) existing.remove();

    if (window.getComputedStyle(targetEl).position === "static") {
      targetEl.classList.add("aero-lens-host");
    }

    const sweep = document.createElement("div");
    sweep.className = "aero-lens-sweep";
    sweep.setAttribute("aria-hidden", "true");
    const band = document.createElement("div");
    band.className = "aero-lens-sweep-band";
    sweep.appendChild(band);
    targetEl.appendChild(sweep);

    const tl = gsap.timeline({
      delay,
      onComplete: () => {
        sweep.remove();
      },
    });

    tl.fromTo(
      band,
      { xPercent: -140, opacity: 0 },
      { xPercent: 340, opacity: 0.92, duration, ease: "power2.inOut" },
      0
    ).to(
      band,
      { opacity: 0, duration: Math.max(0.14, duration * 0.3), ease: "power2.out" },
      duration * 0.7
    );

    if (pulse) {
      tl.fromTo(
        targetEl,
        { scale: 0.997 },
        { scale: 1, duration: Math.min(0.32, duration * 0.65), ease: "power3.out", clearProps: "transform" },
        0
      );
    }
  }

  function bindAeroTrackDragScrub({ trackEl, indicatorEl, chipSelector, inflateY = 1.48, onCommit }) {
    if (!trackEl || !indicatorEl) return;
    if (trackEl.dataset.dragBound === "1") return;
    trackEl.dataset.dragBound = "1";

    let suppressClickUntil = 0;

    // Strict left-click & drag gating (applies across all themes)
    trackEl.addEventListener(
      "click",
      (ev) => {
        if (
          ev.button !== 0 ||
          performance.now() < suppressClickUntil ||
          Boolean(aeroLensRuntime.activeDragSession)
        ) {
          ev.preventDefault();
          ev.stopPropagation();
        }
      },
      true
    );

    trackEl.addEventListener("pointerdown", (ev) => {
      // Strictly require left mouse button (or primary touch)
      if (ev.pointerType === "mouse" && ev.button !== 0) return;
      suppressClickUntil = 0;

      const chips = Array.from(trackEl.querySelectorAll(chipSelector)).filter((c) => !c.disabled);
      if (chips.length < 2) return;
      const activeChip = chips.find((c) => c.classList.contains("is-active")) || chips[0];
      const startChip = ev.target && ev.target.closest ? ev.target.closest(chipSelector) : null;
      if (startChip && (startChip.disabled || !trackEl.contains(startChip))) return;

      const pointerId = ev.pointerId;
      const startClientX = ev.clientX;
      const startClientY = ev.clientY;

      // Determine whether the pointer actually grabbed the glass lens (active chip or protruding lens rim)
      const indRect = indicatorEl.getBoundingClientRect();
      const pointerInLensX = ev.clientX >= indRect.left && ev.clientX <= indRect.right;
      const pointerInLensY = ev.clientY >= indRect.top - 5 && ev.clientY <= indRect.bottom + 5;
      const isLensMoving = indicatorEl.classList.contains("is-lens-moving");

      const aeroActive = isAeroTheme() && hasMotion();
      let grabbedLens = false;
      if (aeroActive) {
        if (startChip) {
          grabbedLens =
            startChip === activeChip ||
            (isLensMoving && pointerInLensX && pointerInLensY);
        } else if (pointerInLensX && pointerInLensY) {
          grabbedLens = true;
        }
      }

      // Case 1: User pressed directly on a DIFFERENT language chip (NOT grabbing the lens)
      // Do NOT grab the lens and do NOT switch on pointerdown.
      // Only allow the language switch if left-click is cleanly released on that same chip without dragging away.
      if (!grabbedLens) {
        if (!startChip) return;
        let movedAway = false;
        const onChipMove = (moveEv) => {
          if (moveEv.pointerId !== pointerId) return;
          if (Math.hypot(moveEv.clientX - startClientX, moveEv.clientY - startClientY) > 6) {
            movedAway = true;
          }
        };
        const cleanupChipWatch = () => {
          window.removeEventListener("pointermove", onChipMove);
          window.removeEventListener("pointerup", onChipUp);
          window.removeEventListener("pointercancel", onChipCancel);
          window.removeEventListener("blur", onChipCancel);
        };
        const onChipUp = (endEv) => {
          if (endEv.pointerId !== pointerId) return;
          cleanupChipWatch();
          const isPrimaryRelease = endEv.pointerType !== "mouse" || endEv.button === 0;
          const releasedEl = document.elementFromPoint(endEv.clientX, endEv.clientY);
          const releasedChip =
            releasedEl && releasedEl.closest ? releasedEl.closest(chipSelector) : null;
          if (!isPrimaryRelease || movedAway || releasedChip !== startChip) {
            suppressClickUntil = performance.now() + 280;
          }
        };
        const onChipCancel = () => {
          cleanupChipWatch();
          suppressClickUntil = performance.now() + 280;
        };
        window.addEventListener("pointermove", onChipMove);
        window.addEventListener("pointerup", onChipUp);
        window.addEventListener("pointercancel", onChipCancel);
        window.addEventListener("blur", onChipCancel);
        return;
      }

      // Case 2: Left-click pressed ON the active Aero glass lens -> Grab & Softbody Jiggle Drag
      // Language switch is STRICTLY gated until left-click is released over a different chip.
      initAeroOpticalFilters();
      syncPillCapsuleMapAspect(indicatorEl);
      cancelSoftbodyAnim(indicatorEl);
      if (typeof window.gsap !== "undefined") {
        window.gsap.killTweensOf(indicatorEl, "x,width,scaleX,scaleY,scale,skewX,skewY");
      }
      if (aeroLensRuntime.filterTweens.pill) {
        aeroLensRuntime.filterTweens.pill.kill();
        aeroLensRuntime.filterTweens.pill = null;
      }

      const effectiveInflateY = window.matchMedia("(max-width: 760px)").matches
        ? Math.min(inflateY, 1.24)
        : inflateY;
      const minX = chips[0].offsetLeft;
      const lastChip = chips[chips.length - 1];
      const maxRight = lastChip.offsetLeft + lastChip.offsetWidth;

      const sb = getOrInitSoftbodyState(
        indicatorEl,
        "x",
        activeChip.offsetLeft,
        activeChip.offsetWidth
      );
      if (!Number.isFinite(sb.pos)) sb.pos = activeChip.offsetLeft;
      if (!Number.isFinite(sb.size) || sb.size <= 0) sb.size = activeChip.offsetWidth;

      const trackRectInit = trackEl.getBoundingClientRect();
      const pointerOffsetInPill = clampAeroNum(
        startClientX - trackRectInit.left - sb.pos,
        8,
        Math.max(12, sb.size - 8)
      );

      // Tactile grab squish-pop impulse
      sb.vsx -= 2.1;
      sb.vsy += 3.9;

      let isDragging = false;
      let hoveredChip = activeChip;
      let targetX = sb.pos;
      let targetW = activeChip.offsetWidth;
      let wallPush = 0;
      let finished = false;
      let captured = false;
      let dragRafId = 0;
      let lastFrameNow = performance.now();

      const setHovered = (chip) => {
        if (hoveredChip === chip) return;
        const prev = hoveredChip;
        chips.forEach((c) => c.classList.toggle("is-lens-hovered", c === chip));
        hoveredChip = chip;
        // Chip-boundary crossing jelly ripple impulse
        if (prev && chip) {
          const dir = chip.offsetLeft >= prev.offsetLeft ? 1 : -1;
          sb.vsx -= 1.65;
          sb.vsy += 2.35;
          sb.vSkew += dir * 64;
        }
      };

      const clearHovered = () => {
        chips.forEach((c) => c.classList.remove("is-lens-hovered"));
      };

      const findNearestChip = (centerX) => {
        let best = chips[0];
        let bestDist = Infinity;
        for (const c of chips) {
          const cx = c.offsetLeft + c.offsetWidth * 0.5;
          const d = Math.abs(centerX - cx);
          if (d < bestDist) {
            bestDist = d;
            best = c;
          }
        }
        return best;
      };

      const computeRubberBand = (rawX, w) => {
        const hi = Math.max(minX, maxRight - w);
        if (rawX < minX) {
          const over = minX - rawX;
          return {
            x: minX - Math.min(8, over * 0.3),
            push: -clampAeroNum(over / 28, 0, 1),
          };
        }
        if (rawX > hi) {
          const over = rawX - hi;
          return {
            x: hi + Math.min(8, over * 0.3),
            push: clampAeroNum(over / 28, 0, 1),
          };
        }
        return { x: rawX, push: 0 };
      };

      indicatorEl.classList.add("is-lens-active");

      const dragTick = (now) => {
        if (finished) return;
        const frameDt = Math.max(0.001, (now - lastFrameNow) / 1000);
        lastFrameNow = now;

        stepSoftbodyLens(
          sb,
          {
            pos: targetX,
            size: targetW,
            sx: 1.09,
            sy: effectiveInflateY,
            wallPush,
          },
          frameDt,
          { mode: "drag", axis: "x" }
        );
        applySoftbodyTransform(indicatorEl, "x", sb);
        syncPillCapsuleMapAspect(indicatorEl);

        const deformEnergy =
          Math.abs(sb.sx - 1.09) * 1.8 +
          Math.abs(sb.sy - effectiveInflateY) * 1.1 +
          Math.abs(sb.skew) * 0.045 +
          Math.min(0.45, Math.abs(sb.vPos) / 1100);
        setAeroFilterScales("pill", clampAeroNum(0.95 + deformEnergy * 0.36, 0.92, 1.32));

        dragRafId = requestAnimationFrame(dragTick);
        aeroLensRuntime.softbodyRaf.set(indicatorEl, dragRafId);
      };

      dragRafId = requestAnimationFrame(dragTick);
      aeroLensRuntime.softbodyRaf.set(indicatorEl, dragRafId);

      const onMove = (moveEv) => {
        if (finished || moveEv.pointerId !== pointerId) return;
        const dxTotal = moveEv.clientX - startClientX;
        if (!isDragging && Math.abs(dxTotal) > 3) {
          isDragging = true;
          trackEl.classList.add("is-scrubbing");
          indicatorEl.classList.add("is-lens-moving");
          setHovered(activeChip);
          try {
            trackEl.setPointerCapture(pointerId);
            captured = true;
          } catch {
            // Pointer capture optional
          }
        }
        if (!isDragging) return;

        const trackRect = trackEl.getBoundingClientRect();
        const pointerRelX = moveEv.clientX - trackRect.left;
        const rawProbe = computeRubberBand(pointerRelX - pointerOffsetInPill, sb.size);
        const nearest = findNearestChip(rawProbe.x + sb.size * 0.5);
        setHovered(nearest);

        targetW = nearest.offsetWidth;
        const scaledOffset = pointerOffsetInPill * (targetW / Math.max(1, sb.size));
        const clamped = computeRubberBand(pointerRelX - scaledOffset, targetW);
        targetX = clamped.x;
        wallPush = clamped.push;
      };

      const cleanupListeners = () => {
        if (dragRafId) {
          cancelAnimationFrame(dragRafId);
          dragRafId = 0;
        }
        aeroLensRuntime.softbodyRaf.delete(indicatorEl);
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onEnd);
        window.removeEventListener("pointercancel", onCancel);
        window.removeEventListener("blur", onCancel);
        window.removeEventListener("keydown", onKeyDown);
        trackEl.classList.remove("is-scrubbing");
        if (captured) {
          try {
            trackEl.releasePointerCapture(pointerId);
          } catch {
            // Already released
          }
          captured = false;
        }
      };

      const finishSoftbodyRelease = (snapChip, invokeCommit, { skipSettle = false } = {}) => {
        if (finished) return;
        finished = true;
        cleanupListeners();
        clearHovered();
        if (aeroLensRuntime.activeDragSession && aeroLensRuntime.activeDragSession.cancel === onCancel) {
          aeroLensRuntime.activeDragSession = null;
        }

        if (invokeCommit && snapChip) {
          onCommit(snapChip, { fromDrag: true });
        }

        const targetChip = snapChip || activeChip;
        if (skipSettle) {
          sb.pos = targetChip.offsetLeft;
          sb.vPos = 0;
          sb.size = targetChip.offsetWidth;
          sb.vSize = 0;
          sb.sx = 1;
          sb.vsx = 0;
          sb.sy = 1;
          sb.vsy = 0;
          sb.skew = 0;
          sb.vSkew = 0;
          applySoftbodyTransform(indicatorEl, "x", sb);
          indicatorEl.classList.remove("is-lens-moving", "is-lens-active");
          setAeroFilterScales("pill", 0);
          return;
        }

        // Release pop impulse + carry real drag velocity into damped landing wobble
        sb.vsx -= 1.45;
        sb.vsy += 2.15;
        sb.vSkew += clampAeroNum(sb.vPos * 0.048, -54, 54);
        startSoftbodySettle(indicatorEl, "x", targetChip.offsetLeft, targetChip.offsetWidth, {
          filterGroup: "pill",
          initialRefract: 0.96,
        });
      };

      const onEnd = (endEv) => {
        if (finished || endEv.pointerId !== pointerId) return;
        // Always suppress follow-up native click after interacting with the grabbed lens
        suppressClickUntil = performance.now() + 340;
        const isPrimaryRelease = endEv.pointerType !== "mouse" || endEv.button === 0;
        if (isPrimaryRelease && isDragging) {
          const targetChip = hoveredChip || activeChip;
          finishSoftbodyRelease(targetChip, targetChip !== activeChip);
        } else {
          // Released in-place on original lens or non-left release -> NO language switch
          finishSoftbodyRelease(activeChip, false);
        }
      };

      const onCancel = (opts = {}) => {
        suppressClickUntil = performance.now() + 300;
        finishSoftbodyRelease(activeChip, false, opts);
      };

      const onKeyDown = (keyEv) => {
        if (keyEv.key === "Escape") {
          onCancel();
        }
      };

      aeroLensRuntime.activeDragSession = { cancel: onCancel };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onEnd);
      window.addEventListener("pointercancel", onCancel);
      window.addEventListener("blur", onCancel);
      window.addEventListener("keydown", onKeyDown);
    });
  }

  function initAeroPillDragScrub() {
    bindAeroTrackDragScrub({
      trackEl: document.getElementById("mode-active-track"),
      indicatorEl: document.getElementById("mode-sliding-pill"),
      chipSelector: ".mode-chip.is-implemented",
      inflateY: 1.48,
      onCommit: (chip) => {
        if (chip && chip.dataset && chip.dataset.mode) {
          switchLanguageMode(chip.dataset.mode, { animatePill: false });
        }
      },
    });

    bindAeroTrackDragScrub({
      trackEl: document.getElementById("output-subtab-bar"),
      indicatorEl: document.getElementById("subtab-indicator"),
      chipSelector: ".subtab",
      inflateY: 1.44,
      onCommit: (chip) => {
        if (chip && chip.dataset && chip.dataset.outtab) {
          switchOutputTab(chip.dataset.outtab, { fromDrag: true });
        }
      },
    });
  }

  function initAeroPointerLensGlint() {
    const surfaceSelector = ".studio-header, .verlauf-card, .pane, .copilot-dock, .settings-modal-panel, .licenses-modal-panel";
    let activeSurface = null;
    let rafId = 0;
    let lastX = 0;
    let lastY = 0;
    let lastTarget = null;

    const clearGlint = () => {
      if (activeSurface) {
        activeSurface.classList.remove("has-lens-glint");
        activeSurface = null;
      }
    };

    const flush = () => {
      rafId = 0;
      if (!isAeroTheme()) {
        clearGlint();
        return;
      }
      const nextSurface = lastTarget && lastTarget.closest ? lastTarget.closest(surfaceSelector) : null;
      if (activeSurface && activeSurface !== nextSurface) {
        activeSurface.classList.remove("has-lens-glint");
      }
      activeSurface = nextSurface;
      if (!activeSurface) return;
      const rect = activeSurface.getBoundingClientRect();
      activeSurface.style.setProperty("--lens-x", `${(lastX - rect.left).toFixed(1)}px`);
      activeSurface.style.setProperty("--lens-y", `${(lastY - rect.top).toFixed(1)}px`);
      activeSurface.classList.add("has-lens-glint");
    };

    document.addEventListener(
      "pointermove",
      (ev) => {
        if (!isAeroTheme()) {
          if (activeSurface) clearGlint();
          return;
        }
        lastX = ev.clientX;
        lastY = ev.clientY;
        lastTarget = ev.target;
        if (!rafId) {
          rafId = requestAnimationFrame(flush);
        }
      },
      { passive: true }
    );

    document.addEventListener("pointerleave", clearGlint);
    window.addEventListener("blur", clearGlint);
  }

  // =========================================================================
  // Internationalization (I18N) — Default: English ("en"), Live Toggle: "de"
  // =========================================================================

  const I18N = {
    en: {
      "common.save": "Save",
      "common.on": "On",
      "common.off": "Off",
      "header.toggleSidebar": "Toggle sidebar",
      "header.modeSwitcherAria": "Target mode selector",
      "header.plannedModesAria": "Planned target modes",
      "header.openSettings": "Open settings",
      "header.settings": "Settings",
      "mode.plannedBadge": "Planned",
      "mode.plannedTitle": "{name} — Planned (not implemented)",
      "mode.pythonTab": "Python Code",
      "mode.javascriptTab": "JavaScript Code",
      "mode.javaTab": "Java Code",
      "mode.exportBtn": "Export {ext}",
      "mode.exportTitle": "Export {name} code as {ext}",
      "mode.downloadBtn": "Download {ext}",
      "mode.docsHeading": "Command Reference ({name} Mode)",
      "mode.exampleTarget": "{name} Output",
      "mode.switchedToast": "Target mode: {name} ({count} commands loaded)",
      "sidebar.aria": "History and studio navigation",
      "history.title": "HISTORY",
      "history.newBtn": "+ New",
      "history.newTitle": "Start a new blank chat and .QC workspace",
      "history.newChatTitle": "New Chat",
      "history.newChatToast": "New chat created.",
      "history.saveBtn": "+ Save",
      "history.saveTitle": "Save current .QC code as a snapshot in history",
      "history.clearBtn": "Clear",
      "history.clearTitle": "Remove all history entries",
      "history.listAria": "Saved chats and code sessions",
      "history.empty": "No chats yet. Click “+ New” or start typing in the editor.",
      "history.justNow": "Just now",
      "history.untitled": "Untitled Draft",
      "history.loadTitle": "Switch to chat: {title}",
      "history.deleteAria": "Delete chat",
      "history.deleteTitle": "Delete chat",
      "history.nothingToSave": "No source code available to save in history.",
      "history.savedToast": "Saved to history: “{title}”",
      "history.saveFailed": "Failed to save history: {err}",
      "history.loadedToast": "Switched to chat: “{title}”",
      "history.deletedToast": "Chat deleted.",
      "history.deleteFailed": "Failed to delete chat: {err}",
      "history.alreadyEmpty": "History is already empty.",
      "history.clearedToast": "All chats cleared.",
      "history.clearFailed": "Failed to clear history: {err}",
      "history.msgSingular": "{n} msg",
      "history.msgPlural": "{n} msgs",
      "nav.aria": "Primary navigation",
      "nav.workspace": "Workspace",
      "nav.ai": "AI Mode",
      "nav.aiSub": "Assistant",
      "nav.docs": "Documentation",
      "nav.docsSub": "Commands (N, A–M)",
      "nav.newDraft": "New Draft",
      "nav.newDraftSub": "New blank chat",
      "nav.newDraftTitle": "Start a new empty chat and .QC draft",
      "nav.newDraftToast": "New chat created.",
      "nav.flipSplit": "Flip Split",
      "nav.flipSplitTitle": "Switch split layout between Top/Bottom and Left/Right",
      "split.verticalShort": "Top / Bottom",
      "split.horizontalShort": "Left / Right",
      "split.verticalOption": "Vertical: .QC top / Target bottom",
      "split.horizontalOption": "Horizontal: .QC left / Target right",
      "split.verticalToast": "Split layout: .QC top / Target bottom",
      "split.horizontalToast": "Split layout: .QC left / Target right",
      "split.resetToast": "Split view reset to 50 / 50.",
      "split.resizerAria": "Split divider between .QC editor and target output — drag to resize, double-click for 50/50",
      "split.resizerTitle": "Drag to resize · Double-click for 50/50",
      "memory.footerTitle": "Persistent storage for history, draft, and settings",
      "memory.autoSaved": "Auto-saved",
      "memory.ready": "Persistent ready",
      "memory.saving": "Saving…",
      "memory.syncing": "Syncing",
      "memory.saved": "Saved",
      "memory.savedAt": "At {ts}",
      "memory.persistentActive": "Persistent active",
      "memory.offlineLocal": "Offline (local)",
      "memory.browserStorage": "Browser storage",
      "memory.changes": "Changes…",
      "memory.autoSaveActive": "Auto-save active",
      "memory.historySaved": "Saved in history",
      "memory.now": "Now",
      "memory.historyCleared": "History cleared",
      "memory.aiTurnSaved": "AI turn saved",
      "memory.loadedAt": "Updated {ts}",
      "memory.persistentLoaded": "Persistent loaded",
      "workspace.loadExampleAria": "Load example program",
      "workspace.loadExampleTitle": "Load a sample program into the editor",
      "workspace.loadExampleDefault": "Load example…",
      "workspace.exampleLoaded": "Loaded example “{title}”.",
      "workspace.validate": "Validate",
      "workspace.validateTitle": "Validate source code (lexer, parser, validator)",
      "workspace.transpile": "Transpile",
      "workspace.transpileTitle": "Deterministically transpile to {name} (Ctrl+Enter)",
      "workspace.runSandbox": "Run in Sandbox",
      "workspace.runSandboxTitle": "Run valid {name} code inside the isolated sandbox",
      "workspace.runSandboxDisabled": "Sandbox not available for {name}",
      "workspace.runPanelTitle": "Run in the {name} sandbox",
      "export.filename": "Filename",
      "export.overwriteProtect": "Overwrite protection active",
      "export.saveServer": "Save to server",
      "export.invalidFilename": "Please enter a valid filename.",
      "export.exported": "Exported: {path} ({bytes} bytes, UTF-8)",
      "export.exportedToast": "{name} file ({ext}) exported successfully.",
      "export.failed": "Export failed.",
      "export.failedDetail": "Export failed: {err}",
      "export.downloadAborted": "Download aborted: source code contains errors.",
      "export.downloadStarted": "Browser download started: {filename}",
      "editor.aria": "Qodely-Cheap source code editor",
      "editor.placeholder": '# Enter Qodely-Cheap (.QC) code, e.g.:\nF1(N"Hello World")',
      "editor.cursor": "Line {line}, Col {col}",
      "editor.lineSingular": "{n} line",
      "editor.linePlural": "{n} lines",
      "editor.autoState": "Live transpile: {state}",
      "editor.shortcuts": "Ctrl+Space Suggestions · Ctrl+Enter Transpile",
      "ac.aria": "Command suggestions",
      "ac.select": "↑↓ Select",
      "ac.insert": "Enter / Tab Insert",
      "ac.close": "Esc Close",
      "output.tabsAria": "Output views",
      "output.tabSandbox": "Sandbox Output",
      "output.tabDiagnostics": "Diagnostics",
      "output.copy": "Copy",
      "output.copyTitle": "Copy generated {name} code to clipboard",
      "output.copyEmpty": "No valid {name} code available to copy.",
      "output.copiedToast": "{name} code copied to clipboard.",
      "output.clipboardUnavailable": "Clipboard unavailable.",
      "output.emptyTitle": "No {name} code generated yet",
      "output.emptyDesc": "Write Qodely-Cheap code in the .QC editor or load an example and click “Transpile”.",
      "comp.aria": "Live compression comparison",
      "comp.compactTitle": "Live character comparison between Qodely-Cheap and target language",
      "comp.vs": "vs",
      "comp.same": "0.0% same",
      "comp.shorter": "-{pct}% shorter",
      "comp.longer": "+{pct}% longer",
      "comp.charsShort": "ch",
      "comp.linesShort": "L",
      "status.ready": "Ready",
      "status.validJs": "ES2022 valid",
      "status.validJava": "Java 17+ valid",
      "status.validPy": "AST valid",
      "status.validWithWarn": "{prefix} · {n} warning(s)",
      "status.errorCount": "{n} error(s)",
      "status.error": "Error",
      "status.syntaxValid": "Syntax & semantics valid",
      "status.validatePassed": "Validation ({name}) passed — no errors found.",
      "status.validateFailed": "Validation failed: {err}",
      "status.transpileFailed": "Transpilation failed: {err}",
      "status.sandboxRunning": "Sandbox running…",
      "status.transpileError": "Transpile error",
      "status.sandboxBlocked": "Sandbox blocked",
      "status.timeout": "Timeout",
      "status.runOk": "Execution OK",
      "status.runtimeError": "Runtime error",
      "sandbox.jsNotice": "<strong>JavaScript mode notice:</strong> The isolated execution sandbox is currently unavailable for this mode.",
      "sandbox.javaNotice": "<strong>Java mode notice:</strong> The isolated execution sandbox is currently unavailable for this mode.",
      "sandbox.stdinLabel": "Standard input (stdin, optional)",
      "sandbox.stdinPlaceholder": "Optional standard input (stdin) lines for {name}…",
      "sandbox.allowFiles": "Allow file access inside isolated sandbox directory",
      "sandbox.runBtn": "Run",
      "sandbox.emptyTitle": "Isolated {name} sandbox ready",
      "sandbox.emptyDesc": "Click “Run in Sandbox” to execute valid {name} code with security checks, resource limits, and timeout.",
      "sandbox.securityTriggered": "Security policy triggered",
      "sandbox.onlyPython": "Sandbox is not available for the selected mode.",
      "sandbox.abortedErrors": "Execution aborted: Qodely-Cheap source code contains errors.",
      "sandbox.pillBlocked": "Security block",
      "sandbox.pillTimeout": "Timeout",
      "sandbox.pillOk": "Succeeded",
      "sandbox.pillRuntimeErr": "Runtime error",
      "sandbox.exitCode": "Exit code: {code}",
      "sandbox.exitCodeEmpty": "Exit code: —",
      "sandbox.duration": "Duration: {ms} ms",
      "sandbox.durationEmpty": "Duration: —",
      "sandbox.blockedFallback": "Execution blocked by security policy.",
      "sandbox.noStdout": "(no standard output)",
      "sandbox.noStderr": "(no error output)",
      "sandbox.errToast": "Sandbox error: {err}",
      "diag.emptyTitle": "No errors or warnings",
      "diag.emptyDesc": "The current source code has no lexer, parser, validator, or transpiler diagnostics.",
      "diag.viewLink": "View diagnostics →",
      "diag.sevError": "ERROR",
      "diag.sevWarning": "WARNING",
      "diag.hintPrefix": "Hint:",
      "diag.jumpTitle": "Click to jump to Line {line}, Col {col}",
      "diag.pos": "Line {line}, Col {col}",
      "diag.summary": "{count} error(s) found (first at Line {line}, Col {col})",
      "ai.sidebarAria": "AI Mode connection settings",
      "ai.pipelineTitle": "AI Mode Pipeline",
      "ai.pipelineDesc": "The AI generates only <strong>Qodely-Cheap source code (.QC)</strong> for Python, JavaScript, or Java. It then passes through the exact same deterministic parser, validator, and transpiler pipeline as Human Mode.",
      "ai.pipelineAria": "Deterministic processing pipeline",
      "ai.stepTask": "Task",
      "ai.stepAi": "AI",
      "ai.stepTarget": "Target",
      "ai.providerModelHeading": "Provider & Model",
      "ai.provider": "Provider",
      "ai.providerLoading": "Active provider: loading…",
      "ai.model": "Model",
      "ai.modelPlaceholder": "e.g. {model}",
      "ai.modelPlaceholderDefault": "e.g. qwen2.5-coder:7b",
      "ai.modelNamePlaceholder": "Model name",
      "ai.baseUrl": "Base URL",
      "ai.noBaseUrl": "No Base URL required",
      "ai.savedKeyLabel": "API Key (saved locally on this device)",
      "ai.savedKeyLabelOptional": "API Key (optional · saved locally on this device)",
      "ai.savedKeyLabelEnv": "API Key (saved locally · or env {env})",
      "ai.savedKeyPlaceholder": "Paste API key to save locally for this provider…",
      "ai.savedKeyPlaceholderOptional": "No API key required (optional)",
      "ai.savedLocallyBadge": "Saved locally: {masked}",
      "ai.removeSavedKey": "Remove saved key",
      "ai.helpNoKey": "No API key required (optional). If entered and saved, stored locally in a restricted 0600 vault.",
      "ai.helpSavedVault": "Saved locally in this device’s 0600 vault — stays active after restart. Enter a new key to replace it.",
      "ai.helpEnvConfigured": "Detected via environment variable ({env}) — or paste a key above to save it locally.",
      "ai.helpRecommendedEnv": "Paste a key above and click Save to store locally, or set environment variable {env}.",
      "ai.testConnection": "Test connection",
      "ai.testingConnection": "Testing connection…",
      "ai.testOk": "Connection succeeded.",
      "ai.testFail": "Connection failed.",
      "ai.testError": "Connection test failed: {err}",
      "ai.configSaved": "AI configuration saved locally — stays active across restarts.",
      "ai.configSavedWithKey": "AI configuration & API key saved locally ({masked}).",
      "ai.configKeyCleared": "Saved API key removed for {provider}.",
      "ai.configFailed": "Configuration failed: {err}",
      "ai.quickPrompts": "Quick Prompts",
      "ai.presetHello": "Print Hello World",
      "ai.presetHelloPrompt": "Print 'Hello from AI Mode' to the console.",
      "ai.presetAdd": "Add two numbers",
      "ai.presetAddPrompt": "Add two numbers 15 and 27 and print the result.",
      "ai.presetLoop": "Loop from 1 to 5",
      "ai.presetLoopPrompt": "Use a loop to print the numbers from 1 to 5.",
      "ai.presetFunc": "Define & call a function",
      "ai.presetFuncPrompt": "Define a function add(a, b), call it with 4 and 6, and print the result.",
      "ai.dockAria": "AI Copilot",
      "ai.copilotTitle": "AI Copilot",
      "ai.resizerAria": "Resize divider between Workspace and AI Copilot — drag to resize, double-click to reset",
      "ai.resizerTitle": "Drag to resize · Double-click to reset",
      "ai.resizerResetToast": "Copilot panel width reset.",
      "ai.toggleConfigAria": "Toggle AI model and API key settings",
      "ai.toggleConfigTitle": "Model, Base URL & API key",
      "ai.clearBtnShort": "Clear",
      "ai.closeAria": "Close AI Copilot and return to Workspace",
      "ai.closeTitle": "Close AI Copilot",
      "ai.historyAria": "AI Copilot conversation",
      "ai.assistantHeading": "AI Copilot",
      "ai.targetBadge": "{name}",
      "ai.activeProviderSummary": "{provider} · {model}",
      "ai.defaultModelLabel": "Default",
      "ai.statusError": "AI status: {err}",
      "ai.clearHistory": "Clear conversation memory",
      "ai.clearedToast": "AI conversation memory cleared.",
      "ai.clearFailed": "Failed to clear AI memory: {err}",
      "ai.emptyTitle": "Ask AI Copilot",
      "ai.emptyDesc": "Describe a task or edit for the .QC editor on the left. Generated code is validated deterministically and can be applied in one click.",
      "ai.followupAria": "Quick follow-up instructions",
      "ai.followupError": "+ Error handling",
      "ai.followupErrorPrompt": "Add clean error handling (try/except or try/catch) for the code.",
      "ai.followupShorter": "Make shorter",
      "ai.followupShorterPrompt": "Make the Qodely-Cheap code even more compact and concise.",
      "ai.followupFunction": "Extract function",
      "ai.followupFunctionPrompt": "Extract the core logic cleanly into a reusable function.",
      "ai.followupJs": "Convert to JS",
      "ai.followupJsPrompt": "Convert the program to JavaScript mode (ES2022).",
      "ai.followupJava": "Convert to Java",
      "ai.followupJavaPrompt": "Convert the program to Java mode (Java 17+).",
      "ai.includeCode": "Include <code>.QC</code>",
      "ai.useMemory": "Use memory",
      "ai.allowQuestions": "Ask clarifying questions",
      "ai.promptAria": "Task description for AI Copilot",
      "ai.promptPlaceholder": "Ask Copilot to write or edit .QC… (Enter to send)",
      "ai.composerHint": "Enter to send · {name}",
      "ai.generateBtn": "Send",
      "ai.generatingBtn": "Thinking…",
      "ai.userLabel": "You",
      "ai.copilotName": "Copilot",
      "ai.repairBadge": "Auto-Repair ({n}x)",
      "ai.repairTitle": "Automatic self-correction after validation check",
      "ai.statusBlocked": "Blocked",
      "ai.statusValid": "Valid",
      "ai.statusErr": "Error",
      "ai.statusClarify": "Clarification",
      "ai.clarifyIntro": "Before generating code, please clarify:",
      "ai.clarifyInputPlaceholder": "Type your answer or pick an option above…",
      "ai.clarifySubmitBtn": "Submit Answers & Generate",
      "ai.clarifySkipBtn": "Skip & Generate Now",
      "ai.clarifyAnswered": "Answers submitted",
      "ai.clarifySkipped": "Skipped — generating directly",
      "ai.clarifyAnswersHeader": "Clarification answers for:",
      "ai.generatedQcLabel": "Qodely-Cheap",
      "ai.noQcGenerated": "(no .QC code generated)",
      "ai.deterministicTargetLabel": "{name} preview",
      "ai.noTargetGenerated": "(no {name} output due to validation error)",
      "ai.checkedVia": "Deterministically verified via the {name} pipeline",
      "ai.adoptBtn": "Apply to .QC",
      "ai.copyTargetBtn": "Copy {ext}",
      "ai.adoptedToast": "Applied .QC code to editor and transpiled to {name}.",
      "ai.copiedTargetToast": "{name} code copied.",
      "docs.searchAria": "Search commands",
      "docs.searchPlaceholder": "Search by ID (F1), name (print), description…",
      "docs.filterAria": "Filter command classes",
      "docs.metaLine": "{name} Registry v{version} · {count} commands (Classes N and A–M) · Single Source of Truth",
      "docs.allPill": "All ({n})",
      "docs.allPillTitle": "Show all command classes",
      "docs.classNTitle": "Class N — {title}",
      "docs.classNValid": "Valid:",
      "docs.classNForbidden": "Forbidden:",
      "docs.classNNumbers": "Numbers directly:",
      "docs.overviewTitle": "Syntax Quick Overview ({name} Mode · v{version})",
      "docs.overviewDesc": "All {count} commands in classes A–M plus special class N come directly from the central {name} command registry.",
      "docs.ruleCommands": "Commands:",
      "docs.ruleStrings": "Names/Text + Interpolation:",
      "docs.ruleBlocks": "Blocks:",
      "docs.ruleBools": "Booleans/None:",
      "docs.ruleComments": "Comments:",
      "docs.classHeading": "Class {id} — {title} ({count} commands)",
      "docs.countSingular": "{n} command",
      "docs.countPlural": "{n} commands",
      "docs.noMatchesTitle": "No matching commands found",
      "docs.noMatchesDesc": "Adjust your search query or class filter.",
      "docs.roleStatement": "Statement",
      "docs.roleExpression": "Expression",
      "docs.roleBoth": "Statement & Expression",
      "docs.requiresBlock": "Requires block { ... }",
      "docs.chainAfter": "Chain after: {list}",
      "docs.onlyInside": "Only inside: {list}",
      "docs.autoImport": "Auto-Import: {list}",
      "docs.paramName": "Parameter",
      "docs.paramType": "Type",
      "docs.paramRequired": "Required",
      "docs.paramDesc": "Description",
      "docs.variadic": "Variadic",
      "docs.required": "Required",
      "docs.optional": "Optional",
      "docs.noParams": "No parameters.",
      "docs.qcExample": "Qodely-Cheap Example",
      "docs.loadExampleBtn": "Load example into editor",
      "docs.exampleLoadedToast": "Loaded example for {id} ({name}).",
      "settings.title": "Settings",
      "settings.subtitle": "Language, themes, AI connection, editor layout, persistent memory & system info",
      "settings.closeAria": "Close settings",
      "settings.closeTitle": "Close (Esc)",
      "settings.languageHeading": "Language",
      "settings.languageDesc": "Switch the Studio interface language immediately — saved persistently across restarts.",
      "settings.languageLabel": "Interface language",
      "settings.languageToast": "Language switched to English.",
      "settings.themesHeading": "Themes",
      "settings.themesDesc": "Crisp, high-contrast studio color schemes — stored permanently in persistent memory.",
      "settings.themesAria": "Choose color theme",
      "settings.aiHeading": "AI Connection & Saved API Key",
      "settings.aiDesc": "Provider, model, base URL, and per-provider API keys are saved locally on this device (0600 vault) and stay active after restarts.",
      "settings.aiModel": "Model name",
      "settings.aiKeyEnv": "API Key environment variable",
      "settings.aiTimeout": "Timeout (seconds)",
      "settings.aiTemperature": "Temperature (0.0 – 2.0)",
      "settings.editorHeading": "Editor & Layout",
      "settings.editorDesc": "Font size, indentation, split orientation, and UTF-8 export options.",
      "settings.splitLayout": "Split orientation",
      "settings.fontSize": "Editor font size",
      "settings.tabSize": "Tab size (indentation)",
      "settings.spaces2": "2 spaces",
      "settings.spaces4": "4 spaces",
      "settings.autoTranspile": "Enable auto-transpile while typing",
      "settings.autoTranspileHelp": "Automatically transpiles Qodely-Cheap after a brief typing pause.",
      "settings.defaultFilename": "Default export filename",
      "settings.defaultProtect": "Overwrite protection enabled by default",
      "settings.defaultProtectHelp": "Protects existing .py/.js/.java files from accidental overwrites.",
      "settings.memoryHeading": "Persistent Memory & System Info",
      "settings.memoryDesc": "Locally stored code snapshots, AI conversation memory, and active language modes.",
      "settings.clearHistory": "Clear history",
      "settings.clearAi": "Clear AI memory",
      "settings.mcpHeading": "MCP Server Integration",
      "settings.mcpDesc": "Connect external MCP clients (Claude Desktop, Cursor, VS Code, Antigravity) to deterministic Qodely-Cheap transpilation & Python/JS/Java sandboxes.",
      "mcp.protocol": "Protocol & Status",
      "mcp.protocolDefault": "2024-11-05 · Ready",
      "mcp.capabilities": "Capabilities",
      "mcp.capabilitiesDefault": "5 Tools · 4 Resources · 1 Prompt",
      "mcp.capabilitiesVal": "{tools} Tools · {resources} Resources · {prompts} Prompt",
      "mcp.httpEndpoint": "Studio HTTP Endpoint",
      "mcp.stdioCmd": "CLI Stdio Command",
      "mcp.copyConfig": "Copy MCP Config JSON",
      "mcp.copiedToast": "MCP client configuration copied to clipboard.",
      "mcp.statusReady": "Ready",
      "theme.darkDesc": "Dark · Solid studio surfaces",
      "theme.slateDesc": "Deep slate · Arctic cyan",
      "theme.lightDesc": "Warm light · Crisp paper",
      "theme.aeroLightDesc": "Light Liquid Glass · Aqua & meadow",
      "theme.aeroDarkDesc": "Dark Liquid Glass · Aurora lagoon",
      "theme.secretBadge": "Secret",
      "theme.toast": "Theme: {name}",
      "theme.secretUnlocked": "Secret unlocked: Frutiger Aero Light & Dark are now available in Settings!",
      "theme.secretAeroLight": "Secret Theme: Frutiger Aero Light active",
      "theme.secretAeroDark": "Secret Theme: Frutiger Aero Dark active",
      "info.savedHistory": "Saved history snapshots",
      "info.aiTurns": "AI memory turns",
      "info.appVersion": "Qodely-Cheap / Studio Version",
      "info.registryVersion": "Documentation & Registry Version",
      "info.commandCountLabel": "Implemented commands ({name})",
      "info.commandCountVal": "{count} (Classes A–M + N)",
      "info.activeMode": "Active target mode",
      "table.mode": "Language Mode",
      "table.ext": "Extension",
      "table.status": "Status",
      "table.desc": "Description",
      "table.plannedStatus": "Planned (not implemented)",
      "provider.mock": "Mock Offline (deterministic)",
      "provider.ollama": "Ollama Local (no API key)",
      "provider.groq": "Groq Cloud (Llama / Qwen)",
      "provider.freellm": "FreeLLM (free, no key)",
      "provider.openrouter": "OpenRouter (multi-model)",
      "provider.gemini": "Google Gemini (OpenAI-compatible)",
      "provider.deepseek": "DeepSeek API",
      "provider.mistral": "Mistral / Codestral",
      "provider.api": "Custom OpenAI-compatible API",
      "licenses.navBtn": "Licenses",
      "licenses.navAria": "Open Licenses and Legal Policies",
      "licenses.navTitle": "View proprietary license, EULA, privacy, AI security, NDA & third-party notices",
      "licenses.rightsBadge": "All Rights Reserved",
      "licenses.title": "Licenses & Policies",
      "licenses.subtitleBadge": "Closed-Source · All Rights Reserved",
      "licenses.copyBtn": "Copy",
      "licenses.copyTitle": "Copy current policy document to clipboard",
      "licenses.copiedToast": "Copied “{title}” to clipboard.",
      "licenses.copyEmpty": "No legal document loaded to copy.",
      "licenses.closeAria": "Close licenses and policies",
      "licenses.closeTitle": "Close (Esc)",
      "licenses.tabsAria": "Legal policy documents",
      "licenses.loading": "Loading legal documents…",
      "licenses.loadFailed": "Failed to load legal documents: {err}",
      "licenses.retryBtn": "Retry",
      "licenses.emptyDoc": "Document content is empty.",
      "licenses.tab.license": "License",
      "licenses.tab.eula": "EULA",
      "licenses.tab.privacy": "Privacy",
      "licenses.tab.ai_security": "AI & Security",
      "licenses.tab.nda": "NDA & IP",
      "licenses.tab.third_party": "Third-Party",
      "assist.helpBtn": "Help",
      "assist.helpToggleTitle": "Toggle quick syntax help & command finder (F1 or Ctrl+/)",
      "assist.barAria": "Coding help and suggestions",
      "assist.drawerAria": "Quick command help",
      "assist.searchPlaceholder": "Search by goal or ID (e.g. print, loop, if, class, list, F1)…",
      "assist.classFilterAria": "Filter by command class",
      "assist.closeHelpAria": "Close quick help",
      "assist.closeHelpTitle": "Close (Esc)",
      "assist.rulesAria": "Core syntax rules",
      "assist.ruleN": "<code>N\"text\"</code> for text/names — never numbers",
      "assist.ruleNum": "Numbers directly: <code>42</code>, <code>3.14</code>",
      "assist.ruleInterp": "Interpolation: <code>N\"Hi {name}\"</code>",
      "assist.ruleBlock": "Blocks: <code>C1(x &gt; 0) { ... }</code>",
      "assist.insertExample": "Insert example",
      "assist.openDocs": "Docs",
      "assist.insertBtn": "+ Insert",
      "assist.allClasses": "All",
      "assist.noMatches": "No commands match “{q}”. Try print, loop, if, class, list, or a letter A–M.",
      "assist.labelStart": "Start coding:",
      "assist.labelNext": "Next step:",
      "assist.labelInClass": "Inside class:",
      "assist.labelInLoop": "Inside loop:",
      "assist.labelInFunc": "Inside function:",
      "assist.labelSuggest": "Suggestions:",
      "assist.ruleNoNNumber": "Number directly — no N\"...\"",
      "assist.ruleIdent": "Name directly or N\"...\"",
      "assist.ruleType": "Java type (int, String, …)",
      "assist.insertedToast": "Inserted {label}.",
      "assist.exampleInserted": "Inserted example for {id}.",
      "ac.symbolVar": "Local variable",
      "ac.symbolFn": "Local function",
      "ac.symbolCls": "Local class",
      "ac.examplePrefix": "Ex:",
      "quickfix.applyPrefix": "Quick Fix:",
      "quickfix.unwrapNumber": "Convert N\"{val}\" → {val}",
      "quickfix.addCloseBrace": "Add missing }",
      "quickfix.addCloseParen": "Add missing )",
      "quickfix.addBlock": "Add { ... } block",
      "quickfix.replaceKeyword": "Use {cmd} instead of “{kw}”",
      "quickfix.addNPrefix": "Add N prefix → N\"{val}\"",
      "quickfix.assignToB1": "Convert assignment → {cmd}({name}, …)",
      "quickfix.suggestCmd": "Did you mean {cmd} ({name})?",
      "quickfix.appliedToast": "Applied Quick Fix: {label}",
    },
    de: {
      "common.save": "Speichern",
      "common.on": "An",
      "common.off": "Aus",
      "header.toggleSidebar": "Seitenleiste umschalten",
      "header.modeSwitcherAria": "Zielmodus-Auswahl",
      "header.plannedModesAria": "Geplante Zielmodi",
      "header.openSettings": "Einstellungen öffnen",
      "header.settings": "Einstellungen",
      "mode.plannedBadge": "Geplant",
      "mode.plannedTitle": "{name} — Geplant (nicht implementiert)",
      "mode.pythonTab": "Python-Code",
      "mode.javascriptTab": "JavaScript-Code",
      "mode.javaTab": "Java-Code",
      "mode.exportBtn": "{ext} exportieren",
      "mode.exportTitle": "{name}-Code als {ext} exportieren",
      "mode.downloadBtn": "Als {ext} herunterladen",
      "mode.docsHeading": "Befehlsreferenz ({name}-Modus)",
      "mode.exampleTarget": "{name}-Übersetzung",
      "mode.switchedToast": "Zielmodus: {name} ({count} Befehle geladen)",
      "sidebar.aria": "Verlauf und Studio-Navigation",
      "history.title": "VERLAUF",
      "history.newBtn": "+ Neu",
      "history.newTitle": "Neuen leeren Chat & .QC-Arbeitsbereich starten",
      "history.newChatTitle": "Neuer Chat",
      "history.newChatToast": "Neuer Chat erstellt.",
      "history.saveBtn": "+ Speichern",
      "history.saveTitle": "Aktuellen .QC-Code als Schnappschuss im Verlauf speichern",
      "history.clearBtn": "Leeren",
      "history.clearTitle": "Alle Verlaufseinträge entfernen",
      "history.listAria": "Gespeicherte Chats und Code-Sitzungen",
      "history.empty": "Noch keine Chats vorhanden. Klicke „+ Neu“ oder tippe im Editor.",
      "history.justNow": "Gerade eben",
      "history.untitled": "Leerer Entwurf",
      "history.loadTitle": "Zu Chat wechseln: {title}",
      "history.deleteAria": "Chat löschen",
      "history.deleteTitle": "Chat löschen",
      "history.nothingToSave": "Kein Quelltext zum Speichern im Verlauf vorhanden.",
      "history.savedToast": "Im Verlauf gespeichert: „{title}“",
      "history.saveFailed": "Verlauf speichern fehlgeschlagen: {err}",
      "history.loadedToast": "Gewechselt zu Chat: „{title}“",
      "history.deletedToast": "Chat gelöscht.",
      "history.deleteFailed": "Löschen fehlgeschlagen: {err}",
      "history.alreadyEmpty": "Der Verlauf ist bereits leer.",
      "history.clearedToast": "Alle Chats geleert.",
      "history.clearFailed": "Leeren fehlgeschlagen: {err}",
      "history.msgSingular": "{n} Nachr.",
      "history.msgPlural": "{n} Nachr.",
      "nav.aria": "Hauptnavigation",
      "nav.workspace": "Arbeitsbereich",
      "nav.ai": "KI-Modus",
      "nav.aiSub": "Assistent",
      "nav.docs": "Dokumentation",
      "nav.docsSub": "Befehle (N, A–M)",
      "nav.newDraft": "Neuer Entwurf",
      "nav.newDraftSub": "Neuer leerer Chat",
      "nav.newDraftTitle": "Neuen leeren Chat & .QC-Entwurf starten",
      "nav.newDraftToast": "Neuer Chat erstellt.",
      "nav.flipSplit": "Teilung drehen",
      "nav.flipSplitTitle": "Aufteilung zwischen Oben/Unten und Links/Rechts umschalten",
      "split.verticalShort": "Oben / Unten",
      "split.horizontalShort": "Links / Rechts",
      "split.verticalOption": "Vertikal: .QC oben / Zielcode unten",
      "split.horizontalOption": "Horizontal: .QC links / Zielcode rechts",
      "split.verticalToast": "Geteilte Ansicht: .QC oben / Zielcode unten",
      "split.horizontalToast": "Geteilte Ansicht: .QC links / Zielcode rechts",
      "split.resetToast": "Geteilte Ansicht auf 50 / 50 zurückgesetzt.",
      "split.resizerAria": "Trennbalken zwischen .QC-Editor und Zielcode — ziehen zum Skalieren, Doppelklick für 50/50",
      "split.resizerTitle": "Ziehen zum Skalieren · Doppelklick für 50/50",
      "memory.footerTitle": "Dauerhafter Speicher für Verlauf, Entwurf und Einstellungen",
      "memory.autoSaved": "Automatisch gespeichert",
      "memory.ready": "Dauerhaft bereit",
      "memory.saving": "Speichere…",
      "memory.syncing": "Synchronisiere",
      "memory.saved": "Gespeichert",
      "memory.savedAt": "Um {ts}",
      "memory.persistentActive": "Dauerhaft aktiv",
      "memory.offlineLocal": "Offline (lokal)",
      "memory.browserStorage": "Browser-Speicher",
      "memory.changes": "Änderungen…",
      "memory.autoSaveActive": "Autom. Speichern aktiv",
      "memory.historySaved": "Im Verlauf gesichert",
      "memory.now": "Jetzt",
      "memory.historyCleared": "Verlauf geleert",
      "memory.aiTurnSaved": "KI-Antwort gespeichert",
      "memory.loadedAt": "Stand {ts}",
      "memory.persistentLoaded": "Dauerhaft geladen",
      "workspace.loadExampleAria": "Beispielprogramm laden",
      "workspace.loadExampleTitle": "Fertiges Beispielprogramm in den Editor laden",
      "workspace.loadExampleDefault": "Beispiel laden…",
      "workspace.exampleLoaded": "Beispiel „{title}“ geladen.",
      "workspace.validate": "Prüfen",
      "workspace.validateTitle": "Quellcode prüfen (Lexer, Parser, Validator)",
      "workspace.transpile": "Übersetzen",
      "workspace.transpileTitle": "Deterministisch in {name} übersetzen (Strg+Enter)",
      "workspace.runSandbox": "In Sandbox ausführen",
      "workspace.runSandboxTitle": "Gültigen {name}-Code isoliert in der Sandbox ausführen",
      "workspace.runSandboxDisabled": "Sandbox für {name} nicht verfügbar",
      "workspace.runPanelTitle": "In der {name}-Sandbox ausführen",
      "export.filename": "Dateiname",
      "export.overwriteProtect": "Überschreibschutz aktiv",
      "export.saveServer": "Auf Server speichern",
      "export.invalidFilename": "Bitte einen gültigen Dateinamen angeben.",
      "export.exported": "Exportiert: {path} ({bytes} Bytes, UTF-8)",
      "export.exportedToast": "{name}-Datei ({ext}) erfolgreich exportiert.",
      "export.failed": "Export fehlgeschlagen.",
      "export.failedDetail": "Export fehlgeschlagen: {err}",
      "export.downloadAborted": "Download abgebrochen: Quelltext enthält Fehler.",
      "export.downloadStarted": "Browser-Download gestartet: {filename}",
      "editor.aria": "Qodely-Cheap Quelltext-Editor",
      "editor.placeholder": '# Qodely-Cheap (.QC) Code eingeben, z. B.:\nF1(N"Hallo Welt")',
      "editor.cursor": "Zeile {line}, Spalte {col}",
      "editor.lineSingular": "{n} Zeile",
      "editor.linePlural": "{n} Zeilen",
      "editor.autoState": "Live-Übersetzung: {state}",
      "editor.shortcuts": "Strg+Leertaste Vorschläge · Strg+Enter Übersetzen",
      "ac.aria": "Befehlsvorschläge",
      "ac.select": "↑↓ Auswählen",
      "ac.insert": "Eingabe / Tab Einfügen",
      "ac.close": "Esc Schließen",
      "output.tabsAria": "Ausgabeansichten",
      "output.tabSandbox": "Sandbox-Ausgabe",
      "output.tabDiagnostics": "Diagnosen",
      "output.copy": "Kopieren",
      "output.copyTitle": "Generierten {name}-Code in die Zwischenablage kopieren",
      "output.copyEmpty": "Kein gültiger {name}-Code zum Kopieren vorhanden.",
      "output.copiedToast": "{name}-Code in die Zwischenablage kopiert.",
      "output.clipboardUnavailable": "Zwischenablage nicht verfügbar.",
      "output.emptyTitle": "Noch kein {name}-Code generiert",
      "output.emptyDesc": "Schreibe Qodely-Cheap-Code im .QC-Editor oder lade ein Beispiel und klicke auf „Übersetzen“.",
      "comp.aria": "Live-Kompressionsvergleich",
      "comp.compactTitle": "Live-Zeichenvergleich zwischen Qodely-Cheap und Zielsprache",
      "comp.vs": "ggü.",
      "comp.same": "0.0 % gleich",
      "comp.shorter": "-{pct} % kürzer",
      "comp.longer": "+{pct} % länger",
      "comp.charsShort": "Zch",
      "comp.linesShort": "Z",
      "status.ready": "Bereit",
      "status.validJs": "ES2022 gültig",
      "status.validJava": "Java 17+ gültig",
      "status.validPy": "AST gültig",
      "status.validWithWarn": "{prefix} · {n} Warnung(en)",
      "status.errorCount": "{n} Fehler",
      "status.error": "Fehler",
      "status.syntaxValid": "Syntax & Semantik gültig",
      "status.validatePassed": "Prüfung ({name}) bestanden — keine Fehler gefunden.",
      "status.validateFailed": "Prüfung fehlgeschlagen: {err}",
      "status.transpileFailed": "Übersetzung fehlgeschlagen: {err}",
      "status.sandboxRunning": "Sandbox läuft…",
      "status.transpileError": "Übersetzungsfehler",
      "status.sandboxBlocked": "Sandbox blockiert",
      "status.timeout": "Zeitüberschreitung",
      "status.runOk": "Ausführung OK",
      "status.runtimeError": "Laufzeitfehler",
      "sandbox.jsNotice": "<strong>Hinweis zum JavaScript-Modus:</strong> Die isolierte Ausführungs-Sandbox steht derzeit nicht zur Verfügung. Wechsle in der Kopfzeile auf einen unterstützten Modus.",
      "sandbox.javaNotice": "<strong>Hinweis zum Java-Modus:</strong> Die isolierte Ausführungs-Sandbox steht derzeit nicht zur Verfügung. Wechsle in der Kopfzeile auf einen unterstützten Modus.",
      "sandbox.stdinLabel": "Standardeingabe (stdin, optional)",
      "sandbox.stdinPlaceholder": "Optionale Standardeingabe-Zeilen (stdin) für {name}…",
      "sandbox.allowFiles": "Dateizugriff im isolierten Sandbox-Verzeichnis erlauben",
      "sandbox.runBtn": "Ausführen",
      "sandbox.emptyTitle": "Isolierte {name}-Sandbox bereit",
      "sandbox.emptyDesc": "Klicke auf „In Sandbox ausführen“, um gültigen {name}-Code mit Sicherheitsprüfung, Ressourcenlimits und Timeout zu starten.",
      "sandbox.securityTriggered": "Sicherheitsrichtlinie ausgelöst",
      "sandbox.onlyPython": "Sandbox ist für den gewählten Modus nicht verfügbar.",
      "sandbox.abortedErrors": "Ausführung abgebrochen: Qodely-Cheap-Quellcode enthält Fehler.",
      "sandbox.pillBlocked": "Sicherheitsblock",
      "sandbox.pillTimeout": "Zeitüberschreitung",
      "sandbox.pillOk": "Erfolgreich",
      "sandbox.pillRuntimeErr": "Laufzeitfehler",
      "sandbox.exitCode": "Exit-Code: {code}",
      "sandbox.exitCodeEmpty": "Exit-Code: —",
      "sandbox.duration": "Dauer: {ms} ms",
      "sandbox.durationEmpty": "Dauer: —",
      "sandbox.blockedFallback": "Ausführung durch Sicherheitsrichtlinie blockiert.",
      "sandbox.noStdout": "(keine Standardausgabe)",
      "sandbox.noStderr": "(keine Fehlerausgabe)",
      "sandbox.errToast": "Sandbox-Fehler: {err}",
      "diag.emptyTitle": "Keine Fehler oder Warnungen",
      "diag.emptyDesc": "Der aktuelle Quelltext weist keine Lexer-, Parser-, Validator- oder Transpiler-Meldungen auf.",
      "diag.viewLink": "Diagnosen anzeigen →",
      "diag.sevError": "FEHLER",
      "diag.sevWarning": "WARNUNG",
      "diag.hintPrefix": "Hinweis:",
      "diag.jumpTitle": "Klicken zum Springen zu Zeile {line}, Spalte {col}",
      "diag.pos": "Zeile {line}, Spalte {col}",
      "diag.summary": "{count} Fehler gefunden (erster in Zeile {line}, Spalte {col})",
      "ai.sidebarAria": "KI-Modus Verbindungskonfiguration",
      "ai.pipelineTitle": "KI-Modus-Pipeline",
      "ai.pipelineDesc": "Die KI erzeugt ausschließlich <strong>Qodely-Cheap-Quelltext (.QC)</strong> für Python, JavaScript oder Java. Dieser durchläuft anschließend exakt dieselbe deterministische Parser-, Validator- und Transpiler-Pipeline wie im Human-Modus.",
      "ai.pipelineAria": "Deterministische Verarbeitungskette",
      "ai.stepTask": "Aufgabe",
      "ai.stepAi": "KI",
      "ai.stepTarget": "Zielcode",
      "ai.providerModelHeading": "Anbieter & Modell",
      "ai.provider": "Anbieter",
      "ai.providerLoading": "Aktiver Anbieter: lädt…",
      "ai.model": "Modell",
      "ai.modelPlaceholder": "z. B. {model}",
      "ai.modelPlaceholderDefault": "z. B. qwen2.5-coder:7b",
      "ai.modelNamePlaceholder": "Modellname",
      "ai.baseUrl": "Basis-URL",
      "ai.noBaseUrl": "Keine Basis-URL erforderlich",
      "ai.savedKeyLabel": "API-Schlüssel (lokal auf diesem Gerät gespeichert)",
      "ai.savedKeyLabelOptional": "API-Schlüssel (optional · lokal gespeichert)",
      "ai.savedKeyLabelEnv": "API-Schlüssel (lokal gespeichert · oder Umgebungsvariable {env})",
      "ai.savedKeyPlaceholder": "API-Schlüssel eingeben, um ihn lokal zu speichern…",
      "ai.savedKeyPlaceholderOptional": "Kein API-Schlüssel erforderlich (optional)",
      "ai.savedLocallyBadge": "Lokal gespeichert: {masked}",
      "ai.removeSavedKey": "Gespeicherten Schlüssel entfernen",
      "ai.helpNoKey": "Kein API-Schlüssel erforderlich (optional). Bei Speicherung lokal im 0600-Tresor gesichert.",
      "ai.helpSavedVault": "Lokal im 0600-Tresor dieses Geräts gespeichert — bleibt nach Neustart aktiv. Neuen Schlüssel eingeben zum Ersetzen.",
      "ai.helpEnvConfigured": "Über Umgebungsvariable ({env}) erkannt — oder Schlüssel oben eingeben, um ihn lokal zu speichern.",
      "ai.helpRecommendedEnv": "Schlüssel oben eingeben & speichern für lokalen Tresor, oder Umgebungsvariable {env} setzen.",
      "ai.testConnection": "Verbindung testen",
      "ai.testingConnection": "Verbindung wird geprüft…",
      "ai.testOk": "Verbindung erfolgreich.",
      "ai.testFail": "Verbindung fehlgeschlagen.",
      "ai.testError": "Verbindungstest fehlgeschlagen: {err}",
      "ai.configSaved": "KI-Konfiguration lokal gespeichert — bleibt nach Neustart aktiv.",
      "ai.configSavedWithKey": "KI-Konfiguration & API-Schlüssel lokal gespeichert ({masked}).",
      "ai.configKeyCleared": "Gespeicherter API-Schlüssel für {provider} entfernt.",
      "ai.configFailed": "Konfiguration fehlgeschlagen: {err}",
      "ai.quickPrompts": "Schnellaufgaben",
      "ai.presetHello": "Hallo Welt ausgeben",
      "ai.presetHelloPrompt": "Gib 'Hallo aus dem KI-Modus' auf der Konsole aus.",
      "ai.presetAdd": "Zwei Zahlen addieren",
      "ai.presetAddPrompt": "Addiere zwei Zahlen 15 und 27 und gib das Ergebnis aus.",
      "ai.presetLoop": "Schleife von 1 bis 5",
      "ai.presetLoopPrompt": "Gib mit einer Schleife die Zahlen von 1 bis 5 aus.",
      "ai.presetFunc": "Funktion definieren & aufrufen",
      "ai.presetFuncPrompt": "Definiere eine Funktion addiere(a, b), rufe sie mit 4 und 6 auf und gib das Ergebnis aus.",
      "ai.dockAria": "KI-Copilot",
      "ai.copilotTitle": "KI-Copilot",
      "ai.resizerAria": "Trennbalken zwischen Arbeitsbereich und KI-Copilot — ziehen zum Skalieren, Doppelklick zum Zurücksetzen",
      "ai.resizerTitle": "Ziehen zum Skalieren · Doppelklick zum Zurücksetzen",
      "ai.resizerResetToast": "Copilot-Breite zurückgesetzt.",
      "ai.toggleConfigAria": "KI-Modell- und API-Schlüssel-Einstellungen umschalten",
      "ai.toggleConfigTitle": "Modell, Basis-URL & API-Schlüssel",
      "ai.clearBtnShort": "Leeren",
      "ai.closeAria": "KI-Copilot schließen und zum Arbeitsbereich zurückkehren",
      "ai.closeTitle": "KI-Copilot schließen",
      "ai.historyAria": "KI-Copilot-Verlauf",
      "ai.assistantHeading": "KI-Copilot",
      "ai.targetBadge": "{name}",
      "ai.activeProviderSummary": "{provider} · {model}",
      "ai.defaultModelLabel": "Standard",
      "ai.statusError": "KI-Status: {err}",
      "ai.clearHistory": "Gesprächsgedächtnis leeren",
      "ai.clearedToast": "KI-Gesprächsgedächtnis geleert.",
      "ai.clearFailed": "KI-Gedächtnis leeren fehlgeschlagen: {err}",
      "ai.emptyTitle": "KI-Copilot fragen",
      "ai.emptyDesc": "Beschreibe eine Aufgabe oder Änderung für den .QC-Editor links. Der Code wird deterministisch geprüft und per 1 Klick übernommen.",
      "ai.followupAria": "Schnelle Folge-Anweisungen",
      "ai.followupError": "+ Fehlerbehandlung",
      "ai.followupErrorPrompt": "Ergänze eine saubere Fehlerbehandlung (try/except bzw. try/catch) für den Code.",
      "ai.followupShorter": "Kürzer machen",
      "ai.followupShorterPrompt": "Schreibe den Code noch kompakter und kürzer in Qodely-Cheap.",
      "ai.followupFunction": "Funktion extrahieren",
      "ai.followupFunctionPrompt": "Lagere die Kernlogik sauber in eine wiederverwendbare Funktion aus.",
      "ai.followupJs": "Nach JS umwandeln",
      "ai.followupJsPrompt": "Stelle das Programm auf den JavaScript-Modus (ES2022) um.",
      "ai.followupJava": "Nach Java umwandeln",
      "ai.followupJavaPrompt": "Stelle das Programm auf den Java-Modus (Java 17+) um.",
      "ai.includeCode": "<code>.QC</code> einbeziehen",
      "ai.useMemory": "Gedächtnis nutzen",
      "ai.allowQuestions": "Rückfragen erlauben",
      "ai.promptAria": "Aufgabenbeschreibung für den KI-Copilot",
      "ai.promptPlaceholder": "Copilot nach .QC-Code fragen… (Eingabe zum Senden)",
      "ai.composerHint": "Eingabe zum Senden · {name}",
      "ai.generateBtn": "Senden",
      "ai.generatingBtn": "Denkt…",
      "ai.userLabel": "Du",
      "ai.copilotName": "Copilot",
      "ai.repairBadge": "Auto-Korrektur ({n}x)",
      "ai.repairTitle": "Automatische Selbstkorrektur nach Validierungsprüfung",
      "ai.statusBlocked": "Blockiert",
      "ai.statusValid": "Gültig",
      "ai.statusErr": "Fehler",
      "ai.statusClarify": "Rückfragen",
      "ai.clarifyIntro": "Vor der Code-Erzeugung noch kurz klären:",
      "ai.clarifyInputPlaceholder": "Antwort eingeben oder Option oben wählen…",
      "ai.clarifySubmitBtn": "Antworten senden & erzeugen",
      "ai.clarifySkipBtn": "Überspringen & direkt erzeugen",
      "ai.clarifyAnswered": "Antworten übermittelt",
      "ai.clarifySkipped": "Übersprungen — direkte Erzeugung",
      "ai.clarifyAnswersHeader": "Antworten zu den Rückfragen für:",
      "ai.generatedQcLabel": "Qodely-Cheap",
      "ai.noQcGenerated": "(kein .QC-Code erzeugt)",
      "ai.deterministicTargetLabel": "{name}-Vorschau",
      "ai.noTargetGenerated": "(keine {name}-Ausgabe wegen Validierungsfehler)",
      "ai.checkedVia": "Deterministisch geprüft über die {name}-Pipeline",
      "ai.adoptBtn": "In .QC übernehmen",
      "ai.copyTargetBtn": "{ext} kopieren",
      "ai.adoptedToast": ".QC-Code in den Editor übernommen und nach {name} übersetzt.",
      "ai.copiedTargetToast": "{name}-Code kopiert.",
      "docs.searchAria": "Befehle durchsuchen",
      "docs.searchPlaceholder": "Suche nach ID (F1), Name (ausgeben), Beschreibung…",
      "docs.filterAria": "Befehlsklassen filtern",
      "docs.metaLine": "{name}-Register v{version} · {count} Befehle (Klassen N und A–M) · Zentrale Befehlsquelle",
      "docs.allPill": "Alle ({n})",
      "docs.allPillTitle": "Alle Befehlsklassen anzeigen",
      "docs.classNTitle": "Klasse N — {title}",
      "docs.classNValid": "Gültig:",
      "docs.classNForbidden": "Verboten:",
      "docs.classNNumbers": "Zahlen direkt:",
      "docs.overviewTitle": "Syntax-Kurzübersicht ({name}-Modus · v{version})",
      "docs.overviewDesc": "Alle {count} Befehle der Klassen A–M sowie Sonderklasse N stammen direkt aus dem zentralen {name}-Befehlsregister.",
      "docs.ruleCommands": "Befehle:",
      "docs.ruleStrings": "Namen/Text + Interpolation:",
      "docs.ruleBlocks": "Blöcke:",
      "docs.ruleBools": "Wahrheitswerte/None:",
      "docs.ruleComments": "Kommentare:",
      "docs.classHeading": "Klasse {id} — {title} ({count} Befehle)",
      "docs.countSingular": "{n} Befehl",
      "docs.countPlural": "{n} Befehle",
      "docs.noMatchesTitle": "Keine passenden Befehle gefunden",
      "docs.noMatchesDesc": "Passe den Suchbegriff oder den Klassenfilter an.",
      "docs.roleStatement": "Anweisung",
      "docs.roleExpression": "Ausdruck",
      "docs.roleBoth": "Anweisung & Ausdruck",
      "docs.requiresBlock": "Erfordert Block { ... }",
      "docs.chainAfter": "Kette nach: {list}",
      "docs.onlyInside": "Nur innerhalb: {list}",
      "docs.autoImport": "Auto-Import: {list}",
      "docs.paramName": "Parameter",
      "docs.paramType": "Typ",
      "docs.paramRequired": "Pflicht",
      "docs.paramDesc": "Beschreibung",
      "docs.variadic": "Variadisch",
      "docs.required": "Pflicht",
      "docs.optional": "Optional",
      "docs.noParams": "Keine Parameter.",
      "docs.qcExample": "Qodely-Cheap Beispiel",
      "docs.loadExampleBtn": "Beispiel in Editor laden",
      "docs.exampleLoadedToast": "Beispiel für {id} ({name}) geladen.",
      "settings.title": "Einstellungen",
      "settings.subtitle": "Sprache, Farbschemata, KI-Verbindung, Editor-Layout, Dauerhafter Speicher & Systemstatus",
      "settings.closeAria": "Einstellungen schließen",
      "settings.closeTitle": "Schließen (Esc)",
      "settings.languageHeading": "Sprache",
      "settings.languageDesc": "Schaltet die Studio-Oberfläche sofort live um — dauerhaft über Neustarts gespeichert.",
      "settings.languageLabel": "Oberflächensprache",
      "settings.languageToast": "Sprache auf Deutsch umgestellt.",
      "settings.themesHeading": "Farbschemata",
      "settings.themesDesc": "Klare, kontraststarke Studio-Farbschemata — dauerhaft gespeichert.",
      "settings.themesAria": "Farbschema auswählen",
      "settings.aiHeading": "KI-Verbindung & gespeicherter API-Schlüssel",
      "settings.aiDesc": "Anbieter, Modell, Basis-URL und API-Schlüssel pro Anbieter werden lokal auf diesem Gerät (0600-Tresor) gespeichert und bleiben nach Neustarts aktiv.",
      "settings.aiModel": "Modellname",
      "settings.aiKeyEnv": "API-Schlüssel Umgebungsvariable",
      "settings.aiTimeout": "Timeout (Sekunden)",
      "settings.aiTemperature": "Temperatur (0.0 – 2.0)",
      "settings.editorHeading": "Editor & Layout",
      "settings.editorDesc": "Schriftgröße, Einrückung, Teilungs-Ausrichtung und UTF-8-Exportoptionen.",
      "settings.splitLayout": "Teilungs-Ausrichtung",
      "settings.fontSize": "Editor-Schriftgröße",
      "settings.tabSize": "Tab-Größe (Einrückung)",
      "settings.spaces2": "2 Leerzeichen",
      "settings.spaces4": "4 Leerzeichen",
      "settings.autoTranspile": "Autom. Übersetzung bei Eingabe aktivieren",
      "settings.autoTranspileHelp": "Übersetzt Qodely-Cheap nach kurzer Tipp-Pause automatisch.",
      "settings.defaultFilename": "Export-Standarddateiname",
      "settings.defaultProtect": "Überschreibschutz standardmäßig aktiv",
      "settings.defaultProtectHelp": "Schützt bestehende .py/.js/.java-Dateien vor Überschreiben.",
      "settings.memoryHeading": "Dauerhafter Speicher & Systeminfo",
      "settings.memoryDesc": "Lokal gespeicherte Code-Stände, KI-Gesprächsgedächtnis und aktive Sprachmodi.",
      "settings.clearHistory": "Verlauf leeren",
      "settings.clearAi": "KI-Gedächtnis leeren",
      "settings.mcpHeading": "MCP-Server-Integration",
      "settings.mcpDesc": "Verbinde externe MCP-Clients (Claude Desktop, Cursor, VS Code, Antigravity) mit der deterministischen Qodely-Cheap-Transpilierung & Python-/JS-/Java-Sandbox.",
      "mcp.protocol": "Protokoll & Status",
      "mcp.protocolDefault": "2024-11-05 · Bereit",
      "mcp.capabilities": "Fähigkeiten",
      "mcp.capabilitiesDefault": "5 Werkzeuge · 4 Ressourcen · 1 Prompt",
      "mcp.capabilitiesVal": "{tools} Werkzeuge · {resources} Ressourcen · {prompts} Prompt",
      "mcp.httpEndpoint": "Studio-HTTP-Endpunkt",
      "mcp.stdioCmd": "CLI-Stdio-Befehl",
      "mcp.copyConfig": "MCP-Konfig (JSON) kopieren",
      "mcp.copiedToast": "MCP-Client-Konfiguration in die Zwischenablage kopiert.",
      "mcp.statusReady": "Bereit",
      "theme.darkDesc": "Dunkel · Solide Studio-Flächen",
      "theme.slateDesc": "Tiefsee-Schiefer · Arktisches Cyan",
      "theme.lightDesc": "Warmes Hell · Scharfes Papier",
      "theme.aeroLightDesc": "Helles Glas-Design · Aqua & Wiese",
      "theme.aeroDarkDesc": "Dunkles Glas-Design · Aurora-Lagune",
      "theme.secretBadge": "Geheim",
      "theme.toast": "Design: {name}",
      "theme.secretUnlocked": "Geheimes Design freigeschaltet: Frutiger Aero Light & Dark jetzt in den Einstellungen verfügbar!",
      "theme.secretAeroLight": "Geheimes Design: Frutiger Aero Light aktiv",
      "theme.secretAeroDark": "Geheimes Design: Frutiger Aero Dark aktiv",
      "info.savedHistory": "Gespeicherte Verlaufseinträge",
      "info.aiTurns": "KI-Schritte im Gedächtnis",
      "info.appVersion": "Qodely-Cheap / Studio Version",
      "info.registryVersion": "Dokumentations- & Register-Version",
      "info.commandCountLabel": "Implementierte Befehle ({name})",
      "info.commandCountVal": "{count} (Klassen A–M + N)",
      "info.activeMode": "Aktiver Zielmodus",
      "table.mode": "Sprachmodus",
      "table.ext": "Endung",
      "table.status": "Status",
      "table.desc": "Beschreibung",
      "table.plannedStatus": "Geplant (nicht implementiert)",
      "provider.mock": "Mock Offline (deterministisch)",
      "provider.ollama": "Ollama Lokal (ohne API-Schlüssel)",
      "provider.groq": "Groq Cloud (Llama / Qwen)",
      "provider.freellm": "FreeLLM (kostenlos, ohne Schlüssel)",
      "provider.openrouter": "OpenRouter (Multi-Modell)",
      "provider.gemini": "Google Gemini (OpenAI-kompatibel)",
      "provider.deepseek": "DeepSeek API",
      "provider.mistral": "Mistral / Codestral",
      "provider.api": "Eigene OpenAI-kompatible API",
      "licenses.navBtn": "Lizenzen",
      "licenses.navAria": "Lizenzen und rechtliche Richtlinien öffnen",
      "licenses.navTitle": "Proprietäre Lizenz, EULA, Datenschutz, KI-Sicherheit, NDA & Drittanbieter-Lizenzen anzeigen",
      "licenses.rightsBadge": "Alle Rechte vorb.",
      "licenses.title": "Lizenzen & Richtlinien",
      "licenses.subtitleBadge": "Proprietär · Alle Rechte vorbehalten",
      "licenses.copyBtn": "Kopieren",
      "licenses.copyTitle": "Aktuelles Richtliniendokument in die Zwischenablage kopieren",
      "licenses.copiedToast": "„{title}“ in die Zwischenablage kopiert.",
      "licenses.copyEmpty": "Kein Dokument zum Kopieren geladen.",
      "licenses.closeAria": "Lizenzen und Richtlinien schließen",
      "licenses.closeTitle": "Schließen (Esc)",
      "licenses.tabsAria": "Rechtliche Dokumente",
      "licenses.loading": "Lade rechtliche Dokumente…",
      "licenses.loadFailed": "Fehler beim Laden der Dokumente: {err}",
      "licenses.retryBtn": "Erneut versuchen",
      "licenses.emptyDoc": "Dokumentinhalt ist leer.",
      "licenses.tab.license": "Lizenz",
      "licenses.tab.eula": "EULA",
      "licenses.tab.privacy": "Datenschutz",
      "licenses.tab.ai_security": "KI & Sicherheit",
      "licenses.tab.nda": "NDA & IP",
      "licenses.tab.third_party": "Drittanbieter",
      "assist.helpBtn": "Hilfe",
      "assist.helpToggleTitle": "Schnellhilfe & Befehlsfinder umschalten (F1 oder Strg+/)",
      "assist.barAria": "Programmierhilfe und Vorschläge",
      "assist.drawerAria": "Schnelle Befehlshilfe",
      "assist.searchPlaceholder": "Nach Ziel oder ID suchen (z. B. ausgeben, schleife, wenn, klasse, F1)…",
      "assist.classFilterAria": "Nach Befehlsklasse filtern",
      "assist.closeHelpAria": "Schnellhilfe schließen",
      "assist.closeHelpTitle": "Schließen (Esc)",
      "assist.rulesAria": "Wichtige Syntaxregeln",
      "assist.ruleN": "<code>N\"text\"</code> für Text/Namen — niemals für Zahlen",
      "assist.ruleNum": "Zahlen direkt: <code>42</code>, <code>3.14</code>",
      "assist.ruleInterp": "Interpolation: <code>N\"Hallo {name}\"</code>",
      "assist.ruleBlock": "Blöcke: <code>C1(x &gt; 0) { ... }</code>",
      "assist.insertExample": "Beispiel einfügen",
      "assist.openDocs": "Doku",
      "assist.insertBtn": "+ Einfügen",
      "assist.allClasses": "Alle",
      "assist.noMatches": "Keine Befehle für „{q}“. Versuche ausgeben, schleife, wenn, klasse oder A–M.",
      "assist.labelStart": "Starte mit:",
      "assist.labelNext": "Nächster Schritt:",
      "assist.labelInClass": "In Klasse:",
      "assist.labelInLoop": "In Schleife:",
      "assist.labelInFunc": "In Funktion:",
      "assist.labelSuggest": "Vorschläge:",
      "assist.ruleNoNNumber": "Zahl direkt — kein N\"...\"",
      "assist.ruleIdent": "Name direkt oder N\"...\"",
      "assist.ruleType": "Java-Typ (int, String, …)",
      "assist.insertedToast": "{label} eingefügt.",
      "assist.exampleInserted": "Beispiel für {id} eingefügt.",
      "ac.symbolVar": "Lokale Variable",
      "ac.symbolFn": "Lokale Funktion",
      "ac.symbolCls": "Lokale Klasse",
      "ac.examplePrefix": "Bsp:",
      "quickfix.applyPrefix": "Schnellkorrektur:",
      "quickfix.unwrapNumber": "N\"{val}\" → {val} umwandeln",
      "quickfix.addCloseBrace": "Fehlende } ergänzen",
      "quickfix.addCloseParen": "Fehlende ) ergänzen",
      "quickfix.addBlock": "{ ... }-Block ergänzen",
      "quickfix.replaceKeyword": "{cmd} statt „{kw}“ verwenden",
      "quickfix.addNPrefix": "N-Präfix ergänzen → N\"{val}\"",
      "quickfix.assignToB1": "Zuweisung umwandeln → {cmd}({name}, …)",
      "quickfix.suggestCmd": "Meintest du {cmd} ({name})?",
      "quickfix.appliedToast": "Korrektur angewendet: {label}",
    },
  };

  function getLang() {
    return state.prefs.language === "de" ? "de" : "en";
  }

  function t(key, vars = {}) {
    const lang = getLang();
    const table = I18N[lang] || I18N.en;
    let str = table[key] ?? I18N.en[key] ?? key;
    for (const [k, v] of Object.entries(vars)) {
      str = str.replaceAll(`{${k}}`, String(v));
    }
    return str;
  }

  // =========================================================================
  // Configuration, Themes & Target Modes
  // =========================================================================

  const PREFS_KEY = "qodely_studio_prefs_v2";
  const STANDARD_THEMES = ["dark", "slate", "light"];
  const SECRET_THEMES = ["aero-light", "aero-dark"];

  const THEME_META = {
    dark: { full: "Obsidian Brass" },
    slate: { full: "Nordic Slate" },
    light: { full: "Atelier Paper" },
    "aero-light": { full: "Frutiger Aero Light" },
    "aero-dark": { full: "Frutiger Aero Dark" },
  };

  const FALLBACK_AI_PROVIDERS = [
    {
      id: "mock",
      label: "Mock Offline (deterministic)",
      shortLabel: "Mock Offline",
      default_model: "mock-deterministic",
      default_base_url: "",
      default_api_key_env: "QODELY_AI_API_KEY",
      requires_api_key: false,
    },
    {
      id: "ollama",
      label: "Ollama Local (no API key)",
      shortLabel: "Ollama Local",
      default_model: "qwen2.5-coder:7b",
      default_base_url: "http://localhost:11434",
      default_api_key_env: "QODELY_AI_API_KEY",
      requires_api_key: false,
    },
    {
      id: "groq",
      label: "Groq Cloud (Llama / Qwen)",
      shortLabel: "Groq Cloud",
      default_model: "llama-3.3-70b-versatile",
      default_base_url: "https://api.groq.com/openai/v1",
      default_api_key_env: "GROQ_API_KEY",
      requires_api_key: true,
    },
    {
      id: "freellm",
      label: "FreeLLM (free, no key)",
      shortLabel: "FreeLLM",
      default_model: "openai",
      default_base_url: "https://text.pollinations.ai/openai",
      default_api_key_env: "FREELM_API_KEY",
      requires_api_key: false,
    },
    {
      id: "openrouter",
      label: "OpenRouter (multi-model)",
      shortLabel: "OpenRouter",
      default_model: "qwen/qwen-2.5-coder-32b-instruct:free",
      default_base_url: "https://openrouter.ai/api/v1",
      default_api_key_env: "OPENROUTER_API_KEY",
      requires_api_key: true,
    },
    {
      id: "gemini",
      label: "Google Gemini (OpenAI-compatible)",
      shortLabel: "Google Gemini",
      default_model: "gemini-2.5-flash",
      default_base_url: "https://generativelanguage.googleapis.com/v1beta/openai",
      default_api_key_env: "GEMINI_API_KEY",
      requires_api_key: true,
    },
    {
      id: "deepseek",
      label: "DeepSeek API",
      shortLabel: "DeepSeek API",
      default_model: "deepseek-coder",
      default_base_url: "https://api.deepseek.com/v1",
      default_api_key_env: "DEEPSEEK_API_KEY",
      requires_api_key: true,
    },
    {
      id: "mistral",
      label: "Mistral / Codestral",
      shortLabel: "Mistral / Codestral",
      default_model: "codestral-latest",
      default_base_url: "https://api.mistral.ai/v1",
      default_api_key_env: "MISTRAL_API_KEY",
      requires_api_key: true,
    },
    {
      id: "api",
      label: "Custom OpenAI-compatible API",
      shortLabel: "Custom OpenAI API",
      default_model: "gpt-4o-mini",
      default_base_url: "https://api.openai.com/v1",
      default_api_key_env: "QODELY_AI_API_KEY",
      requires_api_key: true,
    },
  ];

  const MODE_BASE = {
    python: {
      id: "python",
      name: "Python",
      short: "Py",
      ext: ".py",
      extUpper: ".PY",
      defaultFile: "program.py",
      mime: "text/x-python;charset=utf-8",
      sandboxSupported: true,
      templatePrefix: "Python",
    },
    javascript: {
      id: "javascript",
      name: "JavaScript",
      short: "JS",
      ext: ".js",
      extUpper: ".JS",
      defaultFile: "program.js",
      mime: "text/javascript;charset=utf-8",
      sandboxSupported: true,
      templatePrefix: "JS",
    },
    java: {
      id: "java",
      name: "Java",
      short: "Java",
      ext: ".java",
      extUpper: ".JAVA",
      defaultFile: "Main.java",
      mime: "text/x-java-source;charset=utf-8",
      sandboxSupported: true,
      templatePrefix: "Java",
    },
  };

  const DEFAULT_PREFS = {
    language: "en",
    theme: "dark",
    previousTheme: "dark",
    aeroUnlocked: false,
    fontSize: 14,
    tabSize: 4,
    autoTranspile: true,
    splitLayout: "vertical",
    splitRatio: 52,
    copilotWidth: 400,
    defaultFilename: "program.py",
    defaultProtect: true,
  };

  const state = {
    activeView: "workspace",
    activeOutputTab: "python",
    activeMode: "python",
    settingsOpen: false,
    licensesOpen: false,
    legalDocsLoaded: false,
    legalDocsLoading: false,
    legalLicenseType: "",
    legalDocs: [],
    activeLegalDocId: "license",
    aiConfigDrawerOpen: false,
    copilotAnimSeq: 0,
    modes: [],
    examples: [],
    registry: null,
    allCommands: [],
    lastPythonCode: null,
    lastDiagnostics: [],
    lastTranspileOk: false,
    lastLoadedExampleSource: null,
    lastTranspilePill: { key: "status.ready", vars: {}, kind: "idle" },
    lastMemoryStatus: { status: "saved", labelKey: "memory.autoSaved", timeKey: "memory.ready", timeVars: {} },
    lastSandboxResult: null,
    activeHistoryId: null,
    activeChatPromise: null,
    activeChatDirty: false,
    historySwitchSeq: 0,
    memoryHistory: [],
    modeSwitchSeq: 0,
    langReloadSeq: 0,
    exportDrawerOpen: false,
    aiProviders: FALLBACK_AI_PROVIDERS.map((p) => ({ ...p })),
    aiProvidersMap: Object.fromEntries(FALLBACK_AI_PROVIDERS.map((p) => [p.id, { ...p }])),
    savedKeysByProvider: {},
    aiConfig: null,
    aiHistory: [],
    sessionApiKey: "",
    docsClass: "ALL",
    docsQuery: "",
    codingHelpOpen: false,
    codingHelpClass: "ALL",
    codingHelpQuery: "",
    activeAssistCommand: null,
    lastQuickFixes: [],
    autocomplete: {
      open: false,
      items: [],
      selectedIndex: 0,
      startOffset: 0,
      endOffset: 0,
    },
    compAnim: {
      qChars: 0,
      tChars: 0,
      pct: 0,
    },
    brandClicks: 0,
    brandClickTimer: null,
    prefs: { ...DEFAULT_PREFS },
    autoTranspileTimer: null,
    draftSaveTimer: null,
    chatSaveTimer: null,
    prefsSyncTimer: null,
    docsSearchTimer: null,
    toastTimer: null,
  };

  // =========================================================================
  // DOM References
  // =========================================================================

  const $ = (id) => document.getElementById(id);

  const dom = {
    shell: document.querySelector(".studio-shell"),
    header: document.querySelector(".studio-header"),
    btnToggleSidebar: $("btn-toggle-sidebar"),
    sidebar: $("studio-sidebar"),
    sidebarBackdrop: $("sidebar-backdrop"),
    brandLogo: $("brand-logo"),
    brandMarkWrap: document.querySelector(".brand-mark-wrap"),
    brandMark: document.querySelector(".brand-mark"),
    headerVersion: $("header-version"),
    modeSwitcher: $("mode-switcher"),
    btnOpenSettings: $("btn-open-settings"),
    gearIcon: document.querySelector("#btn-open-settings .gear-icon"),

    // Sidebar HISTORY & Navigation
    verlaufCard: document.querySelector(".verlauf-card"),
    verlaufCount: $("verlauf-count"),
    btnNewChat: $("btn-new-chat"),
    btnHistoryClear: $("btn-history-clear"),
    historyList: $("history-list"),
    historyActiveIndicator: $("history-active-indicator"),
    historyEmpty: $("history-empty"),
    primaryNav: $("primary-nav"),
    sidebarNavIndicator: $("sidebar-nav-indicator"),
    navTabs: Array.from(document.querySelectorAll(".nav-tab")),
    navWorkspaceSub: $("nav-workspace-sub"),
    btnNewDraft: $("btn-new-draft"),
    btnToggleSplit: $("btn-toggle-split"),
    splitOrientationLabel: $("split-orientation-label"),
    memoryStatusDot: $("memory-status-dot"),
    memoryStatusLabel: $("memory-status-label"),
    memoryStatusTime: $("memory-status-time"),

    workspaceCopilotStage: $("workspace-copilot-stage"),
    views: {
      workspace: $("view-workspace"),
      ai: $("view-ai"),
      docs: $("view-docs"),
    },

    // Workspace Layout & Resizers
    workspaceGrid: $("workspace-grid"),
    workspaceResizer: $("workspace-resizer"),
    paneEditor: $("pane-editor"),
    paneOutput: $("pane-output"),
    copilotResizer: $("copilot-resizer"),
    editorExtBadge: $("editor-ext-badge"),
    outputExtBadge: $("output-ext-badge"),

    // Workspace Editor
    exampleSelect: $("example-select"),
    btnValidate: $("btn-validate"),
    btnTranspile: $("btn-transpile"),
    btnRun: $("btn-run"),
    btnToggleExport: $("btn-toggle-export"),
    exportDrawer: $("export-drawer"),
    exportFilename: $("export-filename"),
    exportProtect: $("export-protect"),
    btnExportServer: $("btn-export-server"),
    btnExportDownload: $("btn-export-download"),
    exportFeedback: $("export-feedback"),

    editorStage: $("editor-stage"),
    editorGutter: $("editor-gutter"),
    editorHighlight: $("editor-highlight"),
    editorHighlightCode: $("editor-highlight-code"),
    editorInput: $("editor-input"),
    editorCursor: $("editor-cursor"),
    editorLines: $("editor-lines"),
    editorAutoState: $("editor-auto-state"),
    editorCompressionCompact: $("editor-compression-compact"),

    acPopup: $("autocomplete-popup"),
    acList: $("autocomplete-list"),
    acDetail: $("autocomplete-detail"),

    // Coding Assist & Quick Help Drawer
    btnToggleCodingHelp: $("btn-toggle-coding-help"),
    codingAssistBar: $("coding-assist-bar"),
    codingAssistContent: $("coding-assist-content"),
    btnAssistExample: $("btn-assist-example"),
    btnAssistDocs: $("btn-assist-docs"),
    codingHelpDrawer: $("coding-help-drawer"),
    codingHelpSearch: $("coding-help-search"),
    codingHelpClasses: $("coding-help-classes"),
    codingHelpList: $("coding-help-list"),
    btnCloseCodingHelp: $("btn-close-coding-help"),
    btnErrorQuickfix: $("btn-error-quickfix"),

    // Workspace Output
    outputSubtabBar: $("output-subtab-bar"),
    subtabIndicator: $("subtab-indicator"),
    outTabPython: $("out-tab-python"),
    outputTabs: Array.from(document.querySelectorAll(".subtab")),
    outputPanels: {
      python: $("panel-python"),
      sandbox: $("panel-sandbox"),
      diagnostics: $("panel-diagnostics"),
    },
    transpileStatusPill: $("transpile-status-pill"),
    btnCopyPython: $("btn-copy-python"),

    // Compression Meter
    compressionBar: $("compression-bar"),
    compressionQodely: $("compression-qodely"),
    compressionTarget: $("compression-target"),
    compressionBarFill: $("compression-bar-fill"),
    compressionDelta: $("compression-delta"),

    outputEmptyTitle: $("output-empty-title"),
    outputEmptyDesc: $("output-empty-desc"),
    pythonEmptyState: $("python-empty-state"),
    pythonCodeWrap: $("python-code-wrap"),
    pythonGutter: $("python-gutter"),
    pythonOutputCode: $("python-output-code"),

    sandboxModeNotice: $("sandbox-mode-notice"),
    sandboxStdin: $("sandbox-stdin"),
    sandboxAllowFiles: $("sandbox-allow-files"),
    btnRunPanel: $("btn-run-panel"),
    sandboxEmptyState: $("sandbox-empty-state"),
    sandboxEmptyTitle: $("sandbox-empty-title"),
    sandboxEmptyDesc: $("sandbox-empty-desc"),
    sandboxResultWrap: $("sandbox-result-wrap"),
    sandboxStatusPill: $("sandbox-status-pill"),
    sandboxExitCode: $("sandbox-exit-code"),
    sandboxDuration: $("sandbox-duration"),
    sandboxSecurityAlert: $("sandbox-security-alert"),
    sandboxFindingsList: $("sandbox-findings-list"),
    sandboxStdout: $("sandbox-stdout"),
    sandboxStderr: $("sandbox-stderr"),

    diagCountBadge: $("diag-count-badge"),
    diagnosticsEmpty: $("diagnostics-empty"),
    diagnosticsList: $("diagnostics-list"),
    workspaceErrorBar: $("workspace-error-bar"),
    errorBarSummary: $("error-bar-summary"),
    btnOpenDiagnostics: $("btn-open-diagnostics"),

    // AI Mode (Docked Copilot)
    btnAiToggleConfig: $("btn-ai-toggle-config"),
    aiConfigDrawer: $("ai-config-drawer"),
    btnAiClose: $("btn-ai-close"),
    aiQuickConfigForm: $("ai-quick-config-form"),
    aiProvider: $("ai-provider"),
    aiModel: $("ai-model"),
    aiBaseUrl: $("ai-base-url"),
    aiSessionKey: $("ai-session-key"),
    aiSessionKeyLabel: $("ai-session-key-label"),
    aiSessionKeyHelp: $("ai-session-key-help"),
    aiSidebarSavedKeyBar: $("ai-sidebar-saved-key-bar"),
    aiSidebarSavedKeyBadge: $("ai-sidebar-saved-key-badge"),
    btnAiClearSavedKey: $("btn-ai-clear-saved-key"),
    btnAiTestSidebar: $("btn-ai-test-sidebar"),
    aiSidebarStatus: $("ai-sidebar-status"),
    aiTargetModeBadge: $("ai-target-mode-badge"),
    aiActiveProviderSummary: $("ai-active-provider-summary"),
    btnAiClearHistory: $("btn-ai-clear-history"),
    aiHistory: $("ai-history"),
    aiEmptyState: $("ai-empty-state"),
    aiFollowupChips: $("ai-followup-chips"),
    aiIncludeCurrentCode: $("ai-include-current-code"),
    aiUseMemory: $("ai-use-memory"),
    aiAllowQuestions: $("ai-allow-questions"),
    aiComposerHint: $("ai-composer-hint"),
    aiPromptForm: $("ai-prompt-form"),
    aiPromptInput: $("ai-prompt-input"),
    btnAiGenerate: $("btn-ai-generate"),
    presetButtons: Array.from(document.querySelectorAll(".preset-btn")),

    // Docs
    docsPageHeading: $("docs-page-heading"),
    docsMetaLine: $("docs-meta-line"),
    docsSearch: $("docs-search"),
    docsResultCount: $("docs-result-count"),
    docsClassFilters: $("docs-class-filters"),
    docsClassOverview: $("docs-class-overview"),
    docsList: $("docs-list"),

    // Settings Modal / Drawer
    settingsModal: $("settings-modal"),
    settingsModalBackdrop: $("settings-modal-backdrop"),
    settingsModalPanel: $("settings-modal-panel"),
    btnCloseSettings: $("btn-close-settings"),
    setLanguage: $("set-language"),
    themeCardsGrid: $("theme-cards-grid"),
    themeCardAeroLight: $("theme-card-aero-light"),
    themeCardAeroDark: $("theme-card-aero-dark"),

    settingsAiForm: $("settings-ai-form"),
    setAiProvider: $("set-ai-provider"),
    setAiModel: $("set-ai-model"),
    setAiBaseUrl: $("set-ai-base-url"),
    setAiKeyEnv: $("set-ai-key-env"),
    setAiTimeout: $("set-ai-timeout"),
    setAiTemperature: $("set-ai-temperature"),
    setAiApiKey: $("set-ai-api-key"),
    setAiApiKeyLabel: $("set-ai-api-key-label"),
    setAiSavedKeyBar: $("set-ai-saved-key-bar"),
    setAiSavedKeyBadge: $("set-ai-saved-key-badge"),
    btnClearSavedKey: $("btn-clear-saved-key"),
    setAiKeyStatus: $("set-ai-key-status"),
    btnSettingsAiTest: $("btn-settings-ai-test"),
    settingsAiFeedback: $("settings-ai-feedback"),

    setSplitLayout: $("set-split-layout"),
    setFontSize: $("set-font-size"),
    setFontSizeVal: $("set-font-size-val"),
    setTabSize: $("set-tab-size"),
    setAutoTranspile: $("set-auto-transpile"),
    setDefaultFilename: $("set-default-filename"),
    setDefaultProtect: $("set-default-protect"),

    memStatHistory: $("mem-stat-history"),
    memStatAi: $("mem-stat-ai"),
    btnSettingsClearHistory: $("btn-settings-clear-history"),
    btnSettingsClearAi: $("btn-settings-clear-ai"),

    infoAppVersion: $("info-app-version"),
    infoRegistryVersion: $("info-registry-version"),
    infoCommandCountLabel: $("info-command-count-label"),
    infoCommandCount: $("info-command-count"),
    infoActiveMode: $("info-active-mode"),
    infoModesTbody: $("info-modes-tbody"),

    // MCP Server Settings
    mcpInfoProtocol: $("mcp-info-protocol"),
    mcpInfoCapabilities: $("mcp-info-capabilities"),
    mcpInfoHttp: $("mcp-info-http"),
    mcpInfoStdio: $("mcp-info-stdio"),
    mcpConfigPreview: $("mcp-config-preview"),
    btnCopyMcpConfig: $("btn-copy-mcp-config"),

    // Licenses & Legal Policies Modal / Drawer
    btnOpenLicenses: $("btn-open-licenses"),
    licensesModal: $("licenses-modal"),
    licensesModalBackdrop: $("licenses-modal-backdrop"),
    licensesModalPanel: $("licenses-modal-panel"),
    licensesSubtitleBadge: $("licenses-subtitle-badge"),
    btnCopyLicenseDoc: $("btn-copy-license-doc"),
    btnCloseLicenses: $("btn-close-licenses"),
    licensesTabs: $("licenses-tabs"),
    licensesDocTitle: $("licenses-doc-title"),
    licensesDocFilename: $("licenses-doc-filename"),
    licensesDocBody: $("licenses-doc-body"),

    toast: $("studio-toast"),
  };

  // =========================================================================
  // Helpers (Mode, Language, API, HTML Escaping, Timestamps, Toast)
  // =========================================================================

  function normalizeModeId(modeId) {
    const m = String(modeId || "").trim().toLowerCase();
    if (m === "javascript" || m === "js") return "javascript";
    if (m === "java") return "java";
    return "python";
  }

  function getModeMeta(modeId = state.activeMode) {
    const norm = normalizeModeId(modeId);
    const base = MODE_BASE[norm] || MODE_BASE.python;
    const tabKey =
      base.id === "javascript"
        ? "mode.javascriptTab"
        : base.id === "java"
          ? "mode.javaTab"
          : "mode.pythonTab";
    return {
      ...base,
      tabLabel: t(tabKey),
      exportBtn: t("mode.exportBtn", { ext: base.ext }),
      downloadBtn: t("mode.downloadBtn", { ext: base.ext }),
      docsHeading: t("mode.docsHeading", { name: base.name }),
      exampleTargetLabel: t("mode.exampleTarget", { name: base.name }),
    };
  }

  function normalizeLanguage(lang) {
    return String(lang || "en").trim().toLowerCase() === "de" ? "de" : "en";
  }

  function normalizeThemeName(name) {
    if (name === "aero") return "aero-light";
    if (THEME_META[name]) return name;
    return "dark";
  }

  function extractTargetCode(result, modeId = state.activeMode) {
    if (!result || !result.ok) return null;
    if (typeof result.output_code === "string") return result.output_code;
    const norm = normalizeModeId(modeId);
    if (norm === "java" && typeof result.java_code === "string") return result.java_code;
    if (norm === "javascript" && typeof result.js_code === "string") return result.js_code;
    if (typeof result.python_code === "string") return result.python_code;
    if (typeof result.js_code === "string") return result.js_code;
    if (typeof result.java_code === "string") return result.java_code;
    return null;
  }

  function getCommandClass(cmd) {
    return cmd.command_class || cmd.class || "";
  }

  function commandRequiresBlock(cmd) {
    return Boolean(cmd.requires_block || cmd.has_block);
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatTimestamp(isoString) {
    if (!isoString) return "";
    const d = new Date(isoString);
    if (Number.isNaN(d.getTime())) return "";
    const now = new Date();
    const sameDay =
      d.getFullYear() === now.getFullYear() &&
      d.getMonth() === now.getMonth() &&
      d.getDate() === now.getDate();
    const hh = String(d.getHours()).padStart(2, "0");
    const mm = String(d.getMinutes()).padStart(2, "0");
    if (sameDay) return `${hh}:${mm}`;
    const dd = String(d.getDate()).padStart(2, "0");
    const mo = String(d.getMonth() + 1).padStart(2, "0");
    return getLang() === "de" ? `${dd}.${mo}. ${hh}:${mm}` : `${mo}/${dd} ${hh}:${mm}`;
  }

  function deriveSnapshotTitle(source) {
    const lines = String(source || "")
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    if (!lines.length) return t("history.untitled");
    const first = lines[0];
    if (first.startsWith("#")) {
      const cleaned = first.replace(/^#+\s*/, "").trim();
      if (cleaned) return cleaned.slice(0, 46);
    }
    return first.slice(0, 42);
  }

  async function apiRequest(url, options = {}) {
    const fetchOpts = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const response = await fetch(url, fetchOpts);
    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }
    if (!response.ok) {
      const detail =
        (data && (data.detail || data.error || data.message)) ||
        `HTTP ${response.status} ${response.statusText}`;
      const err = new Error(detail);
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function showToast(message) {
    clearTimeout(state.toastTimer);
    dom.toast.textContent = message;
    dom.toast.hidden = false;

    if (hasMotion()) {
      window.gsap.killTweensOf(dom.toast);
      window.gsap.fromTo(
        dom.toast,
        { opacity: 0, y: 16, scale: 0.96 },
        { opacity: 1, y: 0, scale: 1, duration: 0.28, ease: "back.out(1.4)" }
      );
    }

    state.toastTimer = setTimeout(() => {
      if (hasMotion()) {
        window.gsap.to(dom.toast, {
          opacity: 0,
          y: 10,
          duration: 0.2,
          ease: "power2.in",
          onComplete: () => {
            dom.toast.hidden = true;
            window.gsap.set(dom.toast, { clearProps: "all" });
          },
        });
      } else {
        dom.toast.hidden = true;
      }
    }, 2800);
  }

  function setInlineFeedback(el, message, kind = "neutral") {
    if (!el) return;
    if (!message) {
      el.hidden = true;
      el.textContent = "";
      el.className = "inline-feedback";
      return;
    }
    el.textContent = message;
    el.className = `inline-feedback ${kind === "ok" ? "is-ok" : kind === "err" ? "is-err" : ""}`.trim();
    el.hidden = false;
    if (hasMotion()) {
      window.gsap.fromTo(
        el,
        { opacity: 0, y: -4 },
        { opacity: 1, y: 0, duration: 0.2, ease: "power2.out", clearProps: "transform,opacity" }
      );
    }
  }

  // =========================================================================
  // Live Language Switching (English <-> Deutsch)
  // =========================================================================

  function applyStaticI18n() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      el.innerHTML = t(el.dataset.i18nHtml);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder));
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.setAttribute("title", t(el.dataset.i18nTitle));
    });
    document.querySelectorAll("[data-i18n-aria-label]").forEach((el) => {
      el.setAttribute("aria-label", t(el.dataset.i18nAriaLabel));
    });
    document.querySelectorAll("[data-i18n-prompt]").forEach((el) => {
      el.dataset.prompt = t(el.dataset.i18nPrompt);
    });
    document.querySelectorAll("[data-i18n-followup]").forEach((el) => {
      el.dataset.followup = t(el.dataset.i18nFollowup);
    });
  }

  async function reloadLocalizedBackendData() {
    const seq = ++state.langReloadSeq;
    const langParam = encodeURIComponent(getLang());
    const modeParam = encodeURIComponent(state.activeMode);

    const [modes, docs, examplesPayload] = await Promise.all([
      apiRequest(`/api/modes?lang=${langParam}`).catch(() => null),
      apiRequest(`/api/docs/commands?mode=${modeParam}&lang=${langParam}`).catch(() => null),
      apiRequest(`/api/examples?mode=${modeParam}&lang=${langParam}`).catch(() => null),
    ]);

    if (seq !== state.langReloadSeq) return;

    if (modes) {
      renderModes(modes);
      syncModeUi({ syncIndicators: false });
    }
    if (docs) {
      applyRegistryDocs(docs, { animate: false });
    }
    if (examplesPayload && Array.isArray(examplesPayload.examples)) {
      renderExamplesDropdown(examplesPayload.examples);
    }
    if (state.legalDocsLoaded) {
      loadLegalDocuments(true);
    }
    loadMcpInfo();
  }

  function applyLanguage(lang, { persist = false, notify = false, reloadBackend = false } = {}) {
    const normalized = normalizeLanguage(lang);
    state.prefs.language = normalized;
    document.documentElement.lang = normalized;

    if (dom.setLanguage) {
      dom.setLanguage.value = normalized;
    }

    applyStaticI18n();

    // Update all dynamic UI components immediately
    applySplitLayout(state.prefs.splitLayout);
    if (dom.editorAutoState) {
      dom.editorAutoState.textContent = t("editor.autoState", {
        state: state.prefs.autoTranspile ? t("common.on") : t("common.off"),
      });
    }
    syncModeUi();
    if (state.modes.length > 0) {
      renderModes({ modes: state.modes, active_mode: state.activeMode });
    }
    if (state.examples.length > 0) {
      renderExamplesDropdown(state.examples);
    } else if (dom.exampleSelect && dom.exampleSelect.options.length > 0) {
      dom.exampleSelect.options[0].textContent = t("workspace.loadExampleDefault");
    }

    renderHistoryList();
    renderGutter();
    renderDiagnostics(state.lastDiagnostics);
    updateCompressionMeter(dom.editorInput ? dom.editorInput.value : "", state.lastPythonCode, { animate: false });
    renderTranspilePillFromState({ animate: false });
    renderMemoryIndicatorFromState();
    if (state.lastSandboxResult) {
      renderSandboxResult(state.lastSandboxResult);
    }

    renderAiProviderOptions();
    if (state.aiConfig) {
      syncAiConfigToForms(state.aiConfig);
    } else {
      updateAiProviderKeyHelp((dom.setAiProvider && dom.setAiProvider.value) || "mock", null);
    }
    renderAiHistory();

    if (state.registry) {
      applyRegistryDocs(state.registry, { animate: false });
    }
    if (state.legalDocs.length > 0) {
      renderLegalTabs();
      renderActiveLegalDocument();
    }

    if (persist) {
      schedulePrefsSync(true);
    }
    if (notify) {
      showToast(t("settings.languageToast"));
    }

    if (typeof updateCodingAssist === "function") {
      updateCodingAssist();
    }
    if (state.codingHelpOpen && typeof renderCodingHelpClasses === "function") {
      renderCodingHelpClasses();
      renderCodingHelpList();
    }
    if (state.lastDiagnostics.length && typeof renderDiagnostics === "function") {
      renderDiagnostics(state.lastDiagnostics);
    }

    if (reloadBackend) {
      reloadLocalizedBackendData();
    }

    requestAnimationFrame(() => syncAllSlidingIndicators(true));
  }

  // =========================================================================
  // Persistent Memory Status & Sync (/api/memory*)
  // =========================================================================

  function renderMemoryIndicatorFromState() {
    const s = state.lastMemoryStatus;
    if (dom.memoryStatusDot) {
      dom.memoryStatusDot.className = `memory-status-dot is-${s.status}`;
    }
    if (dom.memoryStatusLabel && s.labelKey) {
      dom.memoryStatusLabel.textContent = t(s.labelKey);
    }
    if (dom.memoryStatusTime && s.timeKey) {
      dom.memoryStatusTime.textContent = s.rawTime !== undefined ? s.rawTime : t(s.timeKey, s.timeVars || {});
    }
  }

  function setMemoryIndicator(status, labelKey, timeKey, timeVars = {}, rawTime = undefined) {
    state.lastMemoryStatus = { status, labelKey, timeKey, timeVars, rawTime };
    renderMemoryIndicatorFromState();
  }

  function updateMemoryStats() {
    if (dom.verlaufCount) dom.verlaufCount.textContent = String(state.memoryHistory.length);
    if (dom.memStatHistory) dom.memStatHistory.textContent = String(state.memoryHistory.length);
    if (dom.memStatAi) dom.memStatAi.textContent = String(state.aiHistory.length);
  }

  function buildServerPrefsPayload() {
    return {
      language: state.prefs.language,
      theme: state.prefs.theme,
      aero_unlocked: Boolean(state.prefs.aeroUnlocked),
      font_size: Number(state.prefs.fontSize),
      tab_size: Number(state.prefs.tabSize),
      auto_transpile: Boolean(state.prefs.autoTranspile),
      split_layout: state.prefs.splitLayout,
      split_ratio: Math.round(state.prefs.splitRatio),
      active_mode: state.activeMode,
      default_filename: state.prefs.defaultFilename,
      default_protect: Boolean(state.prefs.defaultProtect),
    };
  }

  async function persistStateToServer({ includePrefs = false, includeDraft = false } = {}) {
    const body = {};
    if (includePrefs) {
      body.preferences = buildServerPrefsPayload();
    }
    if (includeDraft) {
      body.workspace_draft = {
        mode: state.activeMode,
        source: dom.editorInput ? dom.editorInput.value : "",
        title: deriveSnapshotTitle(dom.editorInput ? dom.editorInput.value : ""),
      };
    }
    if (!body.preferences && !body.workspace_draft) return;

    setMemoryIndicator("saving", "memory.saving", "memory.syncing");
    try {
      const data = await apiRequest("/api/memory/state", {
        method: "POST",
        body: JSON.stringify(body),
      });
      const ts = formatTimestamp(data && data.updated_at) || formatTimestamp(new Date().toISOString());
      if (ts) {
        setMemoryIndicator("saved", "memory.saved", "memory.savedAt", { ts });
      } else {
        setMemoryIndicator("saved", "memory.saved", "memory.persistentActive");
      }
    } catch {
      setMemoryIndicator("error", "memory.offlineLocal", "memory.browserStorage");
    }
  }

  function schedulePrefsSync(immediate = false) {
    saveLocalPrefs();
    clearTimeout(state.prefsSyncTimer);
    if (immediate) {
      persistStateToServer({ includePrefs: true });
      return;
    }
    state.prefsSyncTimer = setTimeout(() => {
      persistStateToServer({ includePrefs: true });
    }, 320);
  }

  function scheduleDraftSave() {
    scheduleChatAutoSave({ delay: 550 });
  }

  // =========================================================================
  // HISTORY (Auto-Saved Chats, + New, Sliding Highlight & Clear Delete)
  // =========================================================================

  function isDefaultChatTitle(title) {
    const clean = String(title || "").trim().toLowerCase();
    return (
      !clean ||
      clean === "new chat" ||
      clean === "neuer chat" ||
      clean === "untitled draft" ||
      clean === "leerer entwurf"
    );
  }

  function deriveChatTitle(source, aiEntries = state.aiHistory) {
    const cleanSrc = String(source || "").trim();
    if (cleanSrc) {
      return deriveSnapshotTitle(cleanSrc);
    }
    if (Array.isArray(aiEntries) && aiEntries.length > 0) {
      const firstPrompt = String(aiEntries[0].prompt || "").trim();
      if (firstPrompt) return firstPrompt.slice(0, 44);
    }
    return t("history.newChatTitle");
  }

  function serializeAiHistoryForChat(aiEntries = state.aiHistory) {
    if (!Array.isArray(aiEntries)) return [];
    return aiEntries.map((entry) => {
      const res = entry.result || {};
      const entryMode = normalizeModeId(res.mode || entry.mode || state.activeMode);
      const outputCode = extractAiEntryTargetCode(res, entryMode);
      return {
        prompt: entry.prompt || "",
        mode: entryMode,
        created_at: entry.created_at || new Date().toISOString(),
        ok: Boolean(res.ok),
        provider: res.provider || "ai",
        model: res.model || "",
        qodely_code: res.qodely_code || "",
        output_code: outputCode || "",
        attempts: Number(res.attempts) || 1,
        repaired: Boolean(res.repaired),
        error: res.error || null,
        security_blocked: Boolean(res.security_blocked),
        diagnostics: Array.isArray(res.diagnostics) ? res.diagnostics : [],
        kind: res.needs_clarification ? "clarification" : "generation",
        needs_clarification: Boolean(res.needs_clarification),
        questions: Array.isArray(res.questions) ? res.questions : [],
        clarification_status: entry.clarificationStatus || null,
      };
    });
  }

  function deserializeChatMessages(chat) {
    const raw = (chat && Array.isArray(chat.messages) ? chat.messages : []) || [];
    return raw.map((item) => {
      if (item && item.result && typeof item.result === "object") {
        return {
          prompt: item.prompt || "",
          mode: normalizeModeId(item.mode || item.result.mode),
          created_at: item.created_at || "",
          result: item.result,
        };
      }
      return mapStoredAiTurnToEntry(item || {});
    });
  }

  function positionHistoryActiveIndicator({ immediate = false, duration = 0.32 } = {}) {
    const list = dom.historyList;
    const indicator = dom.historyActiveIndicator;
    if (!list || !indicator) return;

    const activeEl = list.querySelector(".history-item.is-active");
    if (!activeEl) {
      cancelSoftbodyAnim(indicator);
      list.classList.remove("has-js-indicator");
      indicator.dataset.positioned = "0";
      indicator.hidden = true;
      if (typeof window.gsap !== "undefined") {
        window.gsap.killTweensOf(indicator);
        window.gsap.set(indicator, { opacity: 0, height: 0, scaleX: 1, scaleY: 1, skewX: 0, skewY: 0 });
      } else {
        indicator.style.opacity = "0";
        indicator.style.height = "0px";
      }
      return;
    }

    if (immediate && isAeroIndicatorBusy(indicator)) {
      return;
    }

    indicator.hidden = false;
    const y = activeEl.offsetTop;
    const height = activeEl.offsetHeight;
    if (height <= 0) return;

    const alreadyPositioned = indicator.dataset.positioned === "1";
    const snapNow = immediate || !alreadyPositioned;
    indicator.dataset.positioned = "1";
    list.classList.add("has-js-indicator");

    if (!snapNow && hasMotion()) {
      if (isAeroTheme()) {
        animateSoftbodyTap(indicator, "y", y, height, { opacity: 1 });
      } else {
        cancelSoftbodyAnim(indicator);
        window.gsap.killTweensOf(indicator, "y,height,opacity");
        window.gsap.to(indicator, {
          y,
          height,
          opacity: 1,
          duration,
          ease: "power3.out",
          overwrite: "auto",
        });
      }
    } else {
      cancelSoftbodyAnim(indicator);
      const sb = getOrInitSoftbodyState(indicator, "y", y, height);
      sb.pos = y;
      sb.vPos = 0;
      sb.size = height;
      sb.vSize = 0;
      sb.sx = 1;
      sb.vsx = 0;
      sb.sy = 1;
      sb.vsy = 0;
      sb.skew = 0;
      sb.vSkew = 0;
      if (typeof window.gsap !== "undefined") {
        window.gsap.killTweensOf(indicator);
        window.gsap.set(indicator, { y, height, opacity: 1, scaleX: 1, scaleY: 1, skewX: 0, skewY: 0 });
      } else {
        indicator.style.transform = `translate3d(0, ${y}px, 0)`;
        indicator.style.height = `${height}px`;
        indicator.style.opacity = "1";
      }
    }
  }

  function buildHistoryItemMarkup(entry) {
    const modeId = normalizeModeId(entry.mode);
    const badgeText = modeId === "javascript" ? ".js" : modeId === "java" ? ".java" : ".py";
    const badgeClass = modeId === "javascript" ? "is-js" : modeId === "java" ? "is-java" : "is-py";
    const isActive = Boolean(state.activeHistoryId && state.activeHistoryId === entry.id);
    const timeStr = formatTimestamp(entry.updated_at || entry.created_at) || t("history.justNow");
    const msgCount = Array.isArray(entry.messages) ? entry.messages.length : 0;
    const originTag =
      entry.origin === "ai" || msgCount > 0
        ? `<span class="history-origin-tag">${msgCount > 0 ? escapeHtml(msgCount === 1 ? t("history.msgSingular", { n: 1 }) : t("history.msgPlural", { n: msgCount })) : "AI"}</span>`
        : "";
    const entryTitle = entry.title || t("history.newChatTitle");

    return `
      <div class="history-item ${isActive ? "is-active" : ""}" role="listitem" data-history-id="${escapeHtml(entry.id)}">
        <button type="button" class="history-item-load" data-history-load="${escapeHtml(entry.id)}" title="${escapeHtml(t("history.loadTitle", { title: entryTitle }))}">
          <span class="history-item-top">
            <span class="history-active-dot" aria-hidden="true"></span>
            <span class="history-item-title">${escapeHtml(entryTitle)}</span>
            <span class="history-lang-badge ${badgeClass}">${badgeText}</span>
          </span>
          <span class="history-item-meta">
            <span class="tabular-num">${escapeHtml(timeStr)}</span>
            ${originTag}
          </span>
        </button>
        <button type="button" class="history-item-delete" data-history-delete="${escapeHtml(entry.id)}" aria-label="${escapeHtml(t("history.deleteAria"))}" title="${escapeHtml(t("history.deleteTitle"))}">
          <svg width="13.5" height="13.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="3 6 5 6 21 6" />
            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
            <path d="M10 11v6" />
            <path d="M14 11v6" />
            <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
          </svg>
        </button>
      </div>
    `;
  }

  function renderHistoryList({ animateFirst = false, animateAll = false, immediateIndicator = true } = {}) {
    updateMemoryStats();
    if (!dom.historyList) return;

    // Preserve #history-active-indicator and #history-empty so GSAP glides smoothly
    Array.from(dom.historyList.querySelectorAll(".history-item")).forEach((node) => node.remove());

    if (!state.memoryHistory.length) {
      if (dom.historyEmpty) {
        dom.historyEmpty.textContent = t("history.empty");
        dom.historyEmpty.hidden = false;
      }
      positionHistoryActiveIndicator({ immediate: true });
      return;
    }

    if (dom.historyEmpty) {
      dom.historyEmpty.hidden = true;
    }

    const html = state.memoryHistory.map(buildHistoryItemMarkup).join("");
    dom.historyList.insertAdjacentHTML("beforeend", html);

    positionHistoryActiveIndicator({ immediate: immediateIndicator });

    if (!hasMotion()) return;

    const items = Array.from(dom.historyList.querySelectorAll(".history-item"));
    if (animateAll && items.length) {
      window.gsap.fromTo(
        items.slice(0, 18),
        { opacity: 0, x: -12 },
        {
          opacity: 1,
          x: 0,
          duration: 0.3,
          stagger: 0.035,
          ease: "power3.out",
          clearProps: "transform,opacity",
          onComplete: () => positionHistoryActiveIndicator({ immediate: true }),
        }
      );
    } else if (animateFirst && items.length) {
      const firstItem = items[0];
      window.gsap.fromTo(
        firstItem,
        { opacity: 0, x: -16, y: -6, scale: 0.97 },
        {
          opacity: 1,
          x: 0,
          y: 0,
          scale: 1,
          duration: 0.34,
          ease: "back.out(1.35)",
          clearProps: "transform,opacity",
          onComplete: () => positionHistoryActiveIndicator({ immediate: true }),
        }
      );
    }
  }

  async function createNewChat({
    switchToWorkspace = false,
    focusTarget = "auto",
    initialSource = "",
    initialMode = state.activeMode,
    silent = false,
  } = {}) {
    if (state.activeChatDirty && state.activeHistoryId) {
      await autoSaveActiveChat({ immediate: true });
    }
    clearTimeout(state.chatSaveTimer);
    clearTimeout(state.draftSaveTimer);
    state.activeChatDirty = false;

    const mode = normalizeModeId(initialMode);
    const defaultTitle = t("history.newChatTitle");

    let createdChat = null;
    try {
      const res = await apiRequest("/api/memory/chats", {
        method: "POST",
        body: JSON.stringify({
          title: defaultTitle,
          mode,
          source: initialSource,
          output_code: "",
          origin: "human",
        }),
      });
      if (res && res.ok) {
        createdChat = res.chat || null;
        if (Array.isArray(res.history)) {
          state.memoryHistory = res.history;
        } else if (createdChat) {
          state.memoryHistory.unshift(createdChat);
        }
        state.activeHistoryId = res.active_chat_id || (createdChat && createdChat.id) || null;
      }
    } catch {
      const fallbackId = `chat_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      createdChat = {
        id: fallbackId,
        title: defaultTitle,
        mode,
        source: initialSource,
        output_code: "",
        origin: "human",
        messages: [],
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };
      state.memoryHistory.unshift(createdChat);
      state.activeHistoryId = fallbackId;
    }

    state.lastLoadedExampleSource = null;
    state.aiHistory = [];
    if (dom.editorInput) {
      dom.editorInput.value = initialSource;
      dom.editorInput.setSelectionRange(0, 0);
      dom.editorInput.scrollTop = 0;
    }
    renderDiagnostics([]);
    renderPythonOutput(null, state.activeMode);
    setTranspilePill("status.ready", "idle");
    syncEditorOverlay();
    renderAiHistory();

    renderHistoryList({ animateFirst: true, immediateIndicator: false });
    if (dom.verlaufCard) {
      triggerAeroLensSweep(dom.verlaufCard, { duration: 0.48, pulse: false });
    }
    if (dom.historyList) {
      dom.historyList.scrollTop = 0;
    }

    if (switchToWorkspace || state.activeView === "docs") {
      switchView("workspace");
    }

    if (focusTarget === "ai" || (focusTarget === "auto" && state.activeView === "ai")) {
      if (dom.aiPromptInput) dom.aiPromptInput.focus();
    } else if (focusTarget !== "none" && dom.editorInput) {
      dom.editorInput.focus();
    }

    const ts = formatTimestamp(new Date().toISOString());
    setMemoryIndicator("saved", "memory.autoSaved", ts ? "memory.savedAt" : "memory.now", { ts });
    if (!silent) {
      showToast(t("history.newChatToast"));
    }
    closeMobileSidebar();
    return createdChat;
  }

  async function ensureActiveChat({ title = "", source = null, mode = null, origin = "human" } = {}) {
    if (
      state.activeHistoryId &&
      state.memoryHistory.some((item) => item.id === state.activeHistoryId)
    ) {
      return state.activeHistoryId;
    }
    if (state.activeChatPromise) {
      return state.activeChatPromise;
    }

    const src = source !== null ? source : (dom.editorInput ? dom.editorInput.value : "");
    const resolvedMode = normalizeModeId(mode || state.activeMode);
    const resolvedTitle = (title || deriveChatTitle(src, state.aiHistory)).trim();

    state.activeChatPromise = (async () => {
      try {
        const res = await apiRequest("/api/memory/chats", {
          method: "POST",
          body: JSON.stringify({
            title: resolvedTitle,
            mode: resolvedMode,
            source: src,
            output_code: state.lastPythonCode || "",
            origin,
          }),
        });
        if (res && res.ok) {
          if (Array.isArray(res.history)) {
            state.memoryHistory = res.history;
          } else if (res.chat) {
            state.memoryHistory.unshift(res.chat);
          }
          state.activeHistoryId = res.active_chat_id || (res.chat && res.chat.id) || null;
          renderHistoryList({ animateFirst: true, immediateIndicator: false });
          return state.activeHistoryId;
        }
      } catch {
        const fallbackId = `chat_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
        state.memoryHistory.unshift({
          id: fallbackId,
          title: resolvedTitle,
          mode: resolvedMode,
          source: src,
          output_code: state.lastPythonCode || "",
          origin,
          messages: serializeAiHistoryForChat(state.aiHistory),
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
        state.activeHistoryId = fallbackId;
        renderHistoryList({ animateFirst: true, immediateIndicator: false });
        return fallbackId;
      } finally {
        state.activeChatPromise = null;
      }
      return state.activeHistoryId;
    })();

    return state.activeChatPromise;
  }

  function scheduleChatAutoSave({ delay = 550, origin = null } = {}) {
    state.activeChatDirty = true;
    setMemoryIndicator("saving", "memory.changes", "memory.autoSaveActive");
    clearTimeout(state.chatSaveTimer);
    state.chatSaveTimer = setTimeout(() => {
      autoSaveActiveChat({ immediate: true, origin });
    }, delay);
  }

  async function autoSaveActiveChat({
    immediate = false,
    origin = null,
    forceOutputCode = undefined,
    includeMessages = true,
  } = {}) {
    if (!immediate) {
      scheduleChatAutoSave({ origin });
      return null;
    }

    clearTimeout(state.chatSaveTimer);
    const src = dom.editorInput ? dom.editorInput.value : "";
    const hasContent = Boolean(src.trim()) || state.aiHistory.length > 0;
    if (!state.activeHistoryId && !hasContent) {
      return null;
    }

    const chatId = await ensureActiveChat({
      source: src,
      mode: state.activeMode,
      origin: origin || (state.aiHistory.length > 0 ? "ai" : "human"),
    });
    if (!chatId) return null;

    const existing = state.memoryHistory.find((c) => c.id === chatId);
    const existingTitle = existing ? existing.title : "";
    const resolvedTitle = isDefaultChatTitle(existingTitle)
      ? deriveChatTitle(src, state.aiHistory)
      : existingTitle;
    const outputCode = forceOutputCode !== undefined ? forceOutputCode : (state.lastPythonCode || "");
    const resolvedOrigin = origin || (existing && existing.origin) || (state.aiHistory.length > 0 ? "ai" : "human");
    const messages = includeMessages ? serializeAiHistoryForChat(state.aiHistory) : undefined;

    state.activeChatDirty = false;
    setMemoryIndicator("saving", "memory.saving", "memory.syncing");

    const payload = {
      title: resolvedTitle,
      mode: state.activeMode,
      source: src,
      output_code: outputCode,
      origin: resolvedOrigin,
      select: true,
    };
    if (messages !== undefined) {
      payload.messages = messages;
    }

    try {
      const res = await apiRequest(`/api/memory/chats/${encodeURIComponent(chatId)}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      if (res && res.ok) {
        if (Array.isArray(res.history)) {
          state.memoryHistory = res.history;
        } else if (res.chat) {
          const idx = state.memoryHistory.findIndex((c) => c.id === res.chat.id);
          if (idx >= 0) state.memoryHistory[idx] = res.chat;
          else state.memoryHistory.unshift(res.chat);
        }
        if (res.active_chat_id && (!state.activeHistoryId || state.activeHistoryId === chatId)) {
          state.activeHistoryId = res.active_chat_id;
        }
        renderHistoryList({ immediateIndicator: true });
        const ts =
          formatTimestamp((res.chat && (res.chat.updated_at || res.chat.created_at)) || new Date().toISOString());
        setMemoryIndicator("saved", "memory.autoSaved", ts ? "memory.savedAt" : "memory.persistentActive", { ts });
        return res.chat || null;
      }
    } catch {
      // Local fallback update so UI remains responsive offline
      if (existing) {
        existing.title = resolvedTitle;
        existing.mode = state.activeMode;
        existing.source = src;
        existing.output_code = outputCode;
        if (messages !== undefined) existing.messages = messages;
        existing.updated_at = new Date().toISOString();
        renderHistoryList({ immediateIndicator: true });
      }
      setMemoryIndicator("error", "memory.offlineLocal", "memory.browserStorage");
    }
    return null;
  }

  async function loadHistoryEntry(entryId, { silent = false } = {}) {
    const entry = state.memoryHistory.find((e) => e.id === entryId);
    if (!entry) return;

    // Flush unsaved edits on previous chat before switching
    if (state.activeChatDirty && state.activeHistoryId && state.activeHistoryId !== entryId) {
      await autoSaveActiveChat({ immediate: true });
    }
    clearTimeout(state.chatSaveTimer);
    clearTimeout(state.draftSaveTimer);
    state.activeChatDirty = false;

    const seq = ++state.historySwitchSeq;
    state.activeHistoryId = entry.id;

    // Immediately highlight and glide #history-active-indicator smoothly
    if (dom.historyList) {
      dom.historyList.querySelectorAll(".history-item").forEach((el) => {
        el.classList.toggle("is-active", el.dataset.historyId === entry.id);
      });
      positionHistoryActiveIndicator({ immediate: false, duration: 0.34 });
      const activeEl = dom.historyList.querySelector(".history-item.is-active");
      if (dom.verlaufCard) triggerAeroLensSweep(dom.verlaufCard, { duration: 0.46, pulse: false });
      if (activeEl) triggerAeroLensSweep(activeEl, { duration: 0.42, pulse: false });
    }

    let freshChat = entry;
    try {
      const selRes = await apiRequest(`/api/memory/chats/${encodeURIComponent(entry.id)}/select`, {
        method: "POST",
      });
      if (seq !== state.historySwitchSeq) return;
      if (selRes && selRes.ok && selRes.chat) {
        freshChat = selRes.chat;
        const idx = state.memoryHistory.findIndex((item) => item.id === freshChat.id);
        if (idx >= 0) state.memoryHistory[idx] = freshChat;
      }
    } catch {
      // Proceed smoothly with cached entry if select endpoint is unavailable
    }

    if (seq !== state.historySwitchSeq) return;

    const targetMode = normalizeModeId(freshChat.mode);
    if (state.activeMode !== targetMode) {
      await switchLanguageMode(targetMode, { animatePill: true, preserveEditor: true, skipAutoSave: true });
    }

    if (seq !== state.historySwitchSeq) return;

    // Restore chat-scoped AI conversation into Copilot dock
    state.aiHistory = deserializeChatMessages(freshChat);
    renderAiHistory();

    // Restore .QC source and output
    const src = freshChat.source || "";
    if (src.trim()) {
      loadCodeIntoEditor(src, {
        switchToWorkspace: state.activeView === "docs",
        label: silent ? "" : t("history.loadedToast", { title: freshChat.title || t("history.newChatTitle") }),
        isExample: false,
        saveDraft: false,
      });
    } else {
      dom.editorInput.value = "";
      dom.editorInput.setSelectionRange(0, 0);
      dom.editorInput.scrollTop = 0;
      state.lastLoadedExampleSource = null;
      renderDiagnostics([]);
      renderPythonOutput(freshChat.output_code ? freshChat.output_code : null, targetMode);
      setTranspilePill("status.ready", "idle");
      syncEditorOverlay();
      if (state.activeView === "docs") {
        switchView("workspace");
      }
      if (!silent) {
        showToast(t("history.loadedToast", { title: freshChat.title || t("history.newChatTitle") }));
      }
    }

    closeMobileSidebar();
  }

  async function deleteHistoryEntry(entryId) {
    const itemEl = dom.historyList
      ? dom.historyList.querySelector(`.history-item[data-history-id="${CSS.escape(entryId)}"]`)
      : null;

    const wasActive = state.activeHistoryId === entryId;
    if (wasActive) {
      clearTimeout(state.chatSaveTimer);
      state.activeChatDirty = false;
    }

    try {
      let res = null;
      try {
        res = await apiRequest(`/api/memory/chats/${encodeURIComponent(entryId)}`, {
          method: "DELETE",
        });
      } catch (err) {
        if (err && (err.status === 404 || err.status === 405)) {
          res = await apiRequest(`/api/memory/history/${encodeURIComponent(entryId)}`, {
            method: "DELETE",
          });
        } else {
          throw err;
        }
      }

      const nextHistory =
        res && Array.isArray(res.history)
          ? res.history
          : state.memoryHistory.filter((e) => e.id !== entryId);
      const nextActiveId =
        res && res.active_chat_id !== undefined
          ? res.active_chat_id
          : wasActive
            ? (nextHistory[0] ? nextHistory[0].id : null)
            : state.activeHistoryId;

      const finishDelete = async () => {
        state.memoryHistory = nextHistory;
        if (!state.memoryHistory.length) {
          state.activeHistoryId = null;
          renderHistoryList({ immediateIndicator: true });
          await createNewChat({ silent: true, focusTarget: "none" });
        } else if (wasActive && nextActiveId) {
          state.activeHistoryId = nextActiveId;
          renderHistoryList({ immediateIndicator: false });
          await loadHistoryEntry(nextActiveId, { silent: true });
        } else {
          state.activeHistoryId = nextActiveId;
          renderHistoryList({ immediateIndicator: false });
        }
      };

      if (itemEl && hasMotion()) {
        itemEl.style.overflow = "hidden";
        window.gsap.to(itemEl, {
          height: 0,
          opacity: 0,
          x: -18,
          marginTop: 0,
          marginBottom: 0,
          paddingTop: 0,
          paddingBottom: 0,
          borderWidth: 0,
          duration: 0.24,
          ease: "power2.in",
          onComplete: () => {
            finishDelete();
          },
        });
      } else {
        await finishDelete();
      }
      showToast(t("history.deletedToast"));
    } catch (err) {
      showToast(t("history.deleteFailed", { err: err.message }));
    }
  }

  async function clearAllHistory() {
    if (!state.memoryHistory.length) {
      showToast(t("history.alreadyEmpty"));
      return;
    }
    clearTimeout(state.chatSaveTimer);
    state.activeChatDirty = false;
    try {
      await apiRequest("/api/memory/history", { method: "DELETE" });
      state.memoryHistory = [];
      state.activeHistoryId = null;
      state.aiHistory = [];
      if (dom.editorInput) dom.editorInput.value = "";
      renderDiagnostics([]);
      renderPythonOutput(null, state.activeMode);
      setTranspilePill("status.ready", "idle");
      syncEditorOverlay();
      renderAiHistory();
      renderHistoryList({ immediateIndicator: true });
      const ts = formatTimestamp(new Date().toISOString());
      setMemoryIndicator("saved", "memory.historyCleared", "memory.savedAt", { ts });
      showToast(t("history.clearedToast"));
    } catch (err) {
      showToast(t("history.clearFailed", { err: err.message }));
    }
  }

  async function clearAiMemory() {
    try {
      await apiRequest("/api/memory/ai", { method: "DELETE" });
      state.aiHistory = [];
      renderAiHistory();
      updateMemoryStats();
      if (state.activeHistoryId) {
        autoSaveActiveChat({ immediate: true, includeMessages: true });
      }
      showToast(t("ai.clearedToast"));
    } catch (err) {
      showToast(t("ai.clearFailed", { err: err.message }));
    }
  }

  // =========================================================================
  // Preferences, Themes & Secret Frutiger Aero Light/Dark (5x Logo Click)
  // =========================================================================

  function getAllowedThemes() {
    return state.prefs.aeroUnlocked
      ? [...STANDARD_THEMES, ...SECRET_THEMES]
      : [...STANDARD_THEMES];
  }

  function loadLocalPrefs() {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        state.prefs = { ...DEFAULT_PREFS, ...parsed };
      }
    } catch {
      state.prefs = { ...DEFAULT_PREFS };
    }
    normalizePrefsInPlace();
  }

  function normalizePrefsInPlace() {
    state.prefs.language = normalizeLanguage(state.prefs.language);
    state.prefs.theme = normalizeThemeName(state.prefs.theme);
    state.prefs.aeroUnlocked = Boolean(
      state.prefs.aeroUnlocked || SECRET_THEMES.includes(state.prefs.theme)
    );
    if (!STANDARD_THEMES.includes(state.prefs.previousTheme)) {
      state.prefs.previousTheme = "dark";
    }
    const allowed = getAllowedThemes();
    if (!allowed.includes(state.prefs.theme)) {
      state.prefs.theme = "dark";
    }
    if (STANDARD_THEMES.includes(state.prefs.theme)) {
      state.prefs.previousTheme = state.prefs.theme;
    }
    const ratio = Number(state.prefs.splitRatio);
    state.prefs.splitRatio = Number.isFinite(ratio) ? Math.min(70, Math.max(30, ratio)) : 52;
    state.prefs.splitLayout = state.prefs.splitLayout === "horizontal" ? "horizontal" : "vertical";
    const copilotW = Number(state.prefs.copilotWidth);
    state.prefs.copilotWidth = Number.isFinite(copilotW) ? Math.min(640, Math.max(320, Math.round(copilotW))) : 400;
    const fontSize = Number(state.prefs.fontSize);
    state.prefs.fontSize = Number.isFinite(fontSize) ? Math.min(20, Math.max(12, fontSize)) : 14;
    state.prefs.tabSize = Number(state.prefs.tabSize) === 2 ? 2 : 4;
  }

  function saveLocalPrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(state.prefs));
    } catch {
      // Storage may be unavailable
    }
  }

  function syncSecretThemeCardsVisibility() {
    const unlocked = Boolean(state.prefs.aeroUnlocked);
    if (dom.themeCardAeroLight) dom.themeCardAeroLight.hidden = !unlocked;
    if (dom.themeCardAeroDark) dom.themeCardAeroDark.hidden = !unlocked;
  }

  function applyTheme(themeName) {
    syncSecretThemeCardsVisibility();
    const normalized = normalizeThemeName(themeName);
    const allowed = getAllowedThemes();
    const validTheme = allowed.includes(normalized) ? normalized : "dark";
    state.prefs.theme = validTheme;
    if (STANDARD_THEMES.includes(validTheme)) {
      state.prefs.previousTheme = validTheme;
    }

    document.documentElement.setAttribute("data-theme", validTheme);

    if (isAeroTheme()) {
      initAeroOpticalFilters();
    } else {
      teardownAeroLensState();
    }

    if (dom.themeCardsGrid) {
      dom.themeCardsGrid.querySelectorAll(".theme-card").forEach((card) => {
        const isCurrent = card.dataset.themeChoice === validTheme;
        card.classList.toggle("is-active", isCurrent);
        card.setAttribute("aria-pressed", String(isCurrent));
      });
    }

    requestAnimationFrame(() => syncAllSlidingIndicators(true));
  }

  function playAeroRevealAnimation() {
    if (!hasMotion() || !isAeroTheme()) return;
    initAeroOpticalFilters();
    const gsap = window.gsap;

    // Radial expanding circular convex SDF glass-lens shockwave originating from #brand-logo
    const ripple = document.createElement("div");
    ripple.className = "aero-lens-ripple";
    ripple.setAttribute("aria-hidden", "true");
    const brandRect = dom.brandLogo ? dom.brandLogo.getBoundingClientRect() : null;
    const originX = brandRect ? brandRect.left + brandRect.width / 2 : 76;
    const originY = brandRect ? brandRect.top + brandRect.height / 2 : 26;
    ripple.style.left = `${originX}px`;
    ripple.style.top = `${originY}px`;
    document.body.appendChild(ripple);

    const maxDist = Math.hypot(
      Math.max(originX, window.innerWidth - originX),
      Math.max(originY, window.innerHeight - originY)
    );
    const targetScale = Math.max(8, (maxDist * 2.2) / 150);

    // Luminous crystal reveal shimmer sweeping across the studio (exclusive to Aero themes)
    const wave = document.createElement("div");
    wave.className = "aero-reveal-wave";
    document.body.appendChild(wave);

    setAeroFilterScales("ring", 1.0);
    tweenAeroFilterScales("ring", 0, 0.84, "power2.out");

    const tl = gsap.timeline({
      defaults: { ease: "power3.out" },
      onComplete: () => {
        wave.remove();
        ripple.remove();
        setAeroFilterScales("ring", 0);
      },
    });

    tl.fromTo(
      ripple,
      { scale: 0.14, opacity: 0.96 },
      { scale: targetScale, opacity: 0, duration: 0.86, ease: "power2.out" },
      0
    );

    tl.fromTo(
      wave,
      { xPercent: -110, opacity: 0.95 },
      { xPercent: 120, opacity: 0, duration: 0.72, ease: "power2.inOut" },
      0.04
    );

    if (dom.brandMarkWrap) {
      tl.fromTo(
        dom.brandMarkWrap,
        { scale: 1.24, rotation: -16 },
        { scale: 1, rotation: 0, duration: 0.62, ease: "elastic.out(1.2, 0.42)", clearProps: "transform" },
        0
      );
    }

    if (dom.header) {
      tl.fromTo(
        dom.header,
        { opacity: 0.72, y: -8 },
        { opacity: 1, y: 0, duration: 0.38, clearProps: "transform,opacity" },
        0.04
      );
    }

    if (dom.sidebar) {
      tl.fromTo(
        dom.sidebar,
        { opacity: 0.74, x: -12 },
        { opacity: 1, x: 0, duration: 0.4, clearProps: "transform,opacity" },
        0.07
      );
    }

    const waveTargets = document.querySelectorAll(".verlauf-card, #view-workspace .pane");
    if (waveTargets.length) {
      tl.fromTo(
        waveTargets,
        { opacity: 0.76, y: 12, scale: 0.985 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          duration: 0.44,
          stagger: 0.065,
          ease: "back.out(1.25)",
          clearProps: "transform,opacity",
        },
        0.1
      );
    }
  }

  function handleBrandSecretClick() {
    clearTimeout(state.brandClickTimer);
    state.brandClicks += 1;

    if (state.brandClicks < 5) {
      if (hasMotion() && dom.brandMarkWrap) {
        const tilt = state.brandClicks % 2 === 1 ? -8 : 8;
        const boost = 1.14 + state.brandClicks * 0.015;
        window.gsap.killTweensOf(dom.brandMarkWrap);
        window.gsap.fromTo(
          dom.brandMarkWrap,
          { scale: boost, rotation: tilt },
          {
            scale: 1,
            rotation: 0,
            duration: 0.52,
            ease: "elastic.out(1.15, 0.42)",
            clearProps: "transform",
          }
        );
      }
      state.brandClickTimer = setTimeout(() => {
        state.brandClicks = 0;
      }, 2500);
      return;
    }

    // 5th click: unlock Frutiger Aero Light & Dark and cycle elegantly
    state.brandClicks = 0;
    const firstUnlock = !state.prefs.aeroUnlocked;
    state.prefs.aeroUnlocked = true;
    syncSecretThemeCardsVisibility();

    let nextTheme;
    if (state.prefs.theme === "aero-light") {
      nextTheme = "aero-dark";
    } else if (state.prefs.theme === "aero-dark") {
      nextTheme = STANDARD_THEMES.includes(state.prefs.previousTheme)
        ? state.prefs.previousTheme
        : "dark";
    } else {
      state.prefs.previousTheme = STANDARD_THEMES.includes(state.prefs.theme)
        ? state.prefs.theme
        : "dark";
      nextTheme = "aero-light";
    }

    applyTheme(nextTheme);
    schedulePrefsSync(true);

    if (nextTheme === "aero-light") {
      showToast(firstUnlock ? t("theme.secretUnlocked") : t("theme.secretAeroLight"));
      playAeroRevealAnimation();
    } else if (nextTheme === "aero-dark") {
      showToast(t("theme.secretAeroDark"));
      playAeroRevealAnimation();
    } else {
      showToast(t("theme.toast", { name: THEME_META[nextTheme].full }));
    }

    requestAnimationFrame(() => syncAllSlidingIndicators(true));
  }

  function applySplitLayout(layout) {
    const valid = layout === "horizontal" ? "horizontal" : "vertical";
    state.prefs.splitLayout = valid;
    if (dom.workspaceGrid) {
      dom.workspaceGrid.classList.toggle("is-vertical", valid === "vertical");
      dom.workspaceGrid.classList.toggle("is-horizontal", valid === "horizontal");
    }
    if (dom.workspaceResizer) {
      dom.workspaceResizer.setAttribute(
        "aria-orientation",
        valid === "vertical" ? "horizontal" : "vertical"
      );
    }
    if (dom.splitOrientationLabel) {
      dom.splitOrientationLabel.textContent =
        valid === "vertical" ? t("split.verticalShort") : t("split.horizontalShort");
    }
    if (dom.setSplitLayout) {
      dom.setSplitLayout.value = valid;
    }
  }

  function applySplitRatio(ratio) {
    const clamped = Math.min(70, Math.max(30, ratio));
    state.prefs.splitRatio = clamped;
    if (dom.workspaceGrid) {
      dom.workspaceGrid.style.setProperty("--split-ratio", `${clamped.toFixed(2)}%`);
    }
    if (dom.workspaceResizer) {
      dom.workspaceResizer.setAttribute("aria-valuenow", String(Math.round(clamped)));
    }
  }

  function getEffectiveCopilotWidth(requested = state.prefs.copilotWidth) {
    const stageWidth = dom.workspaceCopilotStage ? dom.workspaceCopilotStage.clientWidth : window.innerWidth;
    const maxAllowed = stageWidth > 680 ? Math.min(640, stageWidth - 340) : 420;
    const minAllowed = Math.min(320, maxAllowed);
    return Math.round(Math.min(maxAllowed, Math.max(minAllowed, requested || 400)));
  }

  function applyCopilotWidth(widthPx) {
    const clamped = getEffectiveCopilotWidth(widthPx);
    state.prefs.copilotWidth = clamped;
    if (dom.workspaceCopilotStage) {
      dom.workspaceCopilotStage.style.setProperty("--copilot-width", `${clamped}px`);
    }
    if (dom.copilotResizer) {
      dom.copilotResizer.setAttribute("aria-valuenow", String(clamped));
    }
  }

  function applyPrefs() {
    const p = state.prefs;
    applyTheme(p.theme);
    applySplitLayout(p.splitLayout);
    applySplitRatio(p.splitRatio);
    applyCopilotWidth(p.copilotWidth);

    document.documentElement.style.setProperty("--editor-font-size", `${p.fontSize}px`);
    document.documentElement.style.setProperty("--editor-tab-size", String(p.tabSize));

    if (dom.setLanguage) dom.setLanguage.value = p.language;
    if (dom.setFontSize) dom.setFontSize.value = String(p.fontSize);
    if (dom.setFontSizeVal) dom.setFontSizeVal.textContent = `${p.fontSize}px`;
    if (dom.setTabSize) dom.setTabSize.value = String(p.tabSize);
    if (dom.setAutoTranspile) dom.setAutoTranspile.checked = Boolean(p.autoTranspile);
    if (dom.setDefaultFilename) dom.setDefaultFilename.value = p.defaultFilename;
    if (dom.setDefaultProtect) dom.setDefaultProtect.checked = Boolean(p.defaultProtect);

    if (dom.editorAutoState) {
      dom.editorAutoState.textContent = t("editor.autoState", {
        state: p.autoTranspile ? t("common.on") : t("common.off"),
      });
    }

    if (dom.exportFilename && !dom.exportFilename.dataset.userEdited) {
      dom.exportFilename.value = computeFilenameForMode(p.defaultFilename, state.activeMode);
    }
    if (dom.exportProtect) {
      dom.exportProtect.checked = Boolean(p.defaultProtect);
    }
  }

  function computeFilenameForMode(baseName, modeId) {
    const meta = getModeMeta(modeId);
    const clean = (baseName || "").trim();
    if (!clean) return meta.defaultFile;
    if (meta.id === "java" && /^program\.(py|js|java)$/i.test(clean)) {
      return meta.defaultFile;
    }
    if (/\.(py|js|java)$/i.test(clean)) {
      return clean.replace(/\.(py|js|java)$/i, meta.ext);
    }
    return `${clean}${meta.ext}`;
  }

  // =========================================================================
  // Settings Modal / Slide-Over Drawer (Gear Button)
  // =========================================================================

  function animateGearIcon(angle, { bounce = false } = {}) {
    if (!hasMotion() || !dom.gearIcon) return;
    window.gsap.killTweensOf(dom.gearIcon);
    window.gsap.to(dom.gearIcon, {
      rotation: angle,
      scale: bounce ? 1.08 : 1,
      duration: bounce ? 0.48 : 0.36,
      ease: bounce ? "back.out(1.6)" : "power3.out",
      onComplete: bounce
        ? () => {
            window.gsap.to(dom.gearIcon, { scale: 1, duration: 0.18, ease: "power2.out" });
          }
        : undefined,
    });
  }

  function initGearMotion() {
    if (!dom.btnOpenSettings || !dom.gearIcon) return;
    if (!hasMotion()) return;

    dom.btnOpenSettings.classList.add("has-js-motion");

    dom.btnOpenSettings.addEventListener("pointerenter", () => {
      if (!state.settingsOpen) {
        animateGearIcon(90, { bounce: true });
      }
    });

    dom.btnOpenSettings.addEventListener("pointerleave", () => {
      if (!state.settingsOpen) {
        animateGearIcon(0);
      }
    });
  }

  async function loadMcpInfo() {
    if (!dom.mcpConfigPreview) return;
    try {
      const info = await apiRequest("/api/mcp/info");
      if (!info) return;
      if (dom.mcpInfoProtocol) {
        dom.mcpInfoProtocol.textContent = `${info.protocol_version || "2024-11-05"} · ${t("mcp.statusReady")}`;
      }
      if (dom.mcpInfoCapabilities) {
        const tc = Array.isArray(info.tools) ? info.tools.length : 5;
        const rc = Array.isArray(info.resources) ? info.resources.length : 4;
        const pc = Array.isArray(info.prompts) ? info.prompts.length : 1;
        dom.mcpInfoCapabilities.textContent = t("mcp.capabilitiesVal", { tools: tc, resources: rc, prompts: pc });
      }
      if (dom.mcpInfoHttp) {
        dom.mcpInfoHttp.textContent = info.http_endpoint || "/api/mcp";
      }
      if (dom.mcpInfoStdio) {
        dom.mcpInfoStdio.textContent = info.stdio_command || "qodely-cheap mcp";
      }
      if (info.client_config) {
        dom.mcpConfigPreview.textContent = JSON.stringify(info.client_config, null, 2);
      }
    } catch {
      // Behalte statische Standardanzeige bei
    }
  }

  function openSettingsModal() {
    if (!dom.settingsModal || state.settingsOpen) return;
    if (state.licensesOpen) closeLicensesModal();
    state.settingsOpen = true;
    updateMemoryStats();
    loadMcpInfo();
    syncSecretThemeCardsVisibility();
    applyTheme(state.prefs.theme);

    dom.settingsModal.hidden = false;
    if (dom.btnOpenSettings) dom.btnOpenSettings.classList.add("is-open");
    animateGearIcon(90, { bounce: true });

    if (hasMotion()) {
      const sectionsAndCards = Array.from(
        dom.settingsModalPanel.querySelectorAll(".settings-section, .theme-card:not([hidden])")
      );
      window.gsap.killTweensOf([dom.settingsModalBackdrop, dom.settingsModalPanel, ...sectionsAndCards]);

      const tl = window.gsap.timeline();
      tl.fromTo(
        dom.settingsModalBackdrop,
        { opacity: 0 },
        { opacity: 1, duration: 0.24, ease: "power2.out" },
        0
      );
      tl.fromTo(
        dom.settingsModalPanel,
        { x: 56, opacity: 0 },
        {
          x: 0,
          opacity: 1,
          duration: 0.36,
          ease: "power3.out",
          clearProps: "transform,opacity",
        },
        0
      );
      if (sectionsAndCards.length) {
        tl.fromTo(
          sectionsAndCards,
          { opacity: 0, y: 12 },
          {
            opacity: 1,
            y: 0,
            duration: 0.32,
            stagger: 0.045,
            ease: "power3.out",
            clearProps: "transform,opacity",
          },
          0.08
        );
      }
      triggerAeroLensSweep(dom.settingsModalPanel, { duration: 0.64, pulse: false, delay: 0.05 });
    }
    if (dom.btnCloseSettings) dom.btnCloseSettings.focus();
  }

  function closeSettingsModal() {
    if (!dom.settingsModal || !state.settingsOpen) return;
    state.settingsOpen = false;
    if (dom.btnOpenSettings) dom.btnOpenSettings.classList.remove("is-open");
    animateGearIcon(0);

    if (hasMotion()) {
      window.gsap.killTweensOf([dom.settingsModalBackdrop, dom.settingsModalPanel]);
      window.gsap.to(dom.settingsModalBackdrop, {
        opacity: 0,
        duration: 0.2,
        ease: "power2.in",
      });
      window.gsap.to(dom.settingsModalPanel, {
        x: 44,
        opacity: 0,
        duration: 0.24,
        ease: "power2.in",
        onComplete: () => {
          dom.settingsModal.hidden = true;
          window.gsap.set([dom.settingsModalBackdrop, dom.settingsModalPanel], { clearProps: "all" });
        },
      });
    } else {
      dom.settingsModal.hidden = true;
    }
  }

  // =========================================================================
  // Licenses & Legal Policies Modal (/api/legal/documents)
  // =========================================================================

  function formatInlineLegalMarkdown(escapedText) {
    return escapedText
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
  }

  function renderSafeLegalMarkdown(rawContent, filename) {
    const text = String(rawContent || "").replace(/\r\n/g, "\n");
    if (!text.trim()) {
      return `<div class="licenses-loading">${escapeHtml(t("licenses.emptyDoc"))}</div>`;
    }

    // Plain LICENSE file without markdown headings renders cleanest as formatted monospace prose
    if (filename && !filename.toLowerCase().endsWith(".md")) {
      return `<pre class="legal-plain-pre">${escapeHtml(text)}</pre>`;
    }

    const lines = text.split("\n");
    const out = ['<div class="legal-doc-prose">'];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      if (!trimmed) {
        i += 1;
        continue;
      }

      // Fenced code blocks
      if (trimmed.startsWith("```")) {
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        out.push(`<pre class="legal-code-block">${escapeHtml(codeLines.join("\n"))}</pre>`);
        continue;
      }

      // Horizontal rules
      if (/^---+$/.test(trimmed) || /^\*\*\*+$/.test(trimmed)) {
        out.push("<hr />");
        i += 1;
        continue;
      }

      // Headings
      const hMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
      if (hMatch) {
        const level = hMatch[1].length;
        const body = formatInlineLegalMarkdown(escapeHtml(hMatch[2]));
        out.push(`<h${level}>${body}</h${level}>`);
        i += 1;
        continue;
      }

      // Blockquotes
      if (trimmed.startsWith(">")) {
        const qLines = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          qLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        const qHtml = qLines
          .map((ql) => formatInlineLegalMarkdown(escapeHtml(ql)))
          .join("<br />");
        out.push(`<blockquote>${qHtml}</blockquote>`);
        continue;
      }

      // Markdown tables
      if (
        trimmed.startsWith("|") &&
        i + 1 < lines.length &&
        /^\|?[\s:|-]+\|[\s:|-]*$/.test(lines[i + 1].trim())
      ) {
        const parseRow = (rowStr) =>
          rowStr
            .trim()
            .replace(/^\|/, "")
            .replace(/\|$/, "")
            .split("|")
            .map((cell) => formatInlineLegalMarkdown(escapeHtml(cell.trim())));

        const headers = parseRow(line);
        i += 2; // skip header & separator row
        const bodyRows = [];
        while (i < lines.length && lines[i].trim().startsWith("|")) {
          bodyRows.push(parseRow(lines[i]));
          i += 1;
        }
        const thead = `<thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>`;
        const tbody = `<tbody>${bodyRows
          .map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`)
          .join("")}</tbody>`;
        out.push(`<div class="legal-table-wrap"><table class="studio-table">${thead}${tbody}</table></div>`);
        continue;
      }

      // Unordered lists
      if (/^[-*]\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          const itemText = lines[i].trim().replace(/^[-*]\s+/, "");
          items.push(`<li>${formatInlineLegalMarkdown(escapeHtml(itemText))}</li>`);
          i += 1;
        }
        out.push(`<ul>${items.join("")}</ul>`);
        continue;
      }

      // Ordered lists
      if (/^\d+\.\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          const itemText = lines[i].trim().replace(/^\d+\.\s+/, "");
          items.push(`<li>${formatInlineLegalMarkdown(escapeHtml(itemText))}</li>`);
          i += 1;
        }
        out.push(`<ol>${items.join("")}</ol>`);
        continue;
      }

      // Regular paragraph
      const pLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !lines[i].trim().startsWith("#") &&
        !lines[i].trim().startsWith(">") &&
        !lines[i].trim().startsWith("```") &&
        !/^---+$/.test(lines[i].trim()) &&
        !/^[-*]\s+/.test(lines[i].trim()) &&
        !/^\d+\.\s+/.test(lines[i].trim()) &&
        !(lines[i].trim().startsWith("|") && i + 1 < lines.length && /^\|?[\s:|-]+\|[\s:|-]*$/.test(lines[i + 1].trim()))
      ) {
        pLines.push(formatInlineLegalMarkdown(escapeHtml(lines[i].trim())));
        i += 1;
      }
      out.push(`<p>${pLines.join("<br />")}</p>`);
    }

    out.push("</div>");
    return out.join("");
  }

  function getLegalDocTitle(doc) {
    if (!doc) return "";
    if (getLang() === "de" && doc.title_de) return doc.title_de;
    return doc.title || doc.id || "";
  }

  function getLegalTabLabel(doc) {
    if (!doc) return "";
    const key = `licenses.tab.${doc.id}`;
    const langTable = I18N[getLang()] || I18N.en;
    if (langTable[key]) return langTable[key];
    return getLegalDocTitle(doc);
  }

  function getActiveLegalDoc() {
    if (!state.legalDocs.length) return null;
    return state.legalDocs.find((d) => d.id === state.activeLegalDocId) || state.legalDocs[0];
  }

  function renderLegalTabs() {
    if (!dom.licensesTabs) return;
    const active = getActiveLegalDoc();
    dom.licensesTabs.innerHTML = state.legalDocs
      .map((doc) => {
        const isActive = active && doc.id === active.id;
        return `<button type="button" class="licenses-tab${isActive ? " is-active" : ""}" role="tab" aria-selected="${isActive ? "true" : "false"}" data-legal-doc-id="${escapeHtml(doc.id)}" title="${escapeHtml(getLegalDocTitle(doc))}">${escapeHtml(getLegalTabLabel(doc))}</button>`;
      })
      .join("");
  }

  function renderActiveLegalDocument() {
    const doc = getActiveLegalDoc();
    if (!doc) return;
    state.activeLegalDocId = doc.id;

    if (dom.licensesDocTitle) {
      dom.licensesDocTitle.textContent = getLegalDocTitle(doc);
    }
    if (dom.licensesDocFilename) {
      dom.licensesDocFilename.textContent = doc.filename || doc.id;
    }
    if (dom.licensesDocBody) {
      dom.licensesDocBody.innerHTML = renderSafeLegalMarkdown(doc.content, doc.filename);
      dom.licensesDocBody.scrollTop = 0;
    }
  }

  function selectLegalDocument(docId) {
    if (!docId || !state.legalDocs.some((d) => d.id === docId)) return;
    state.activeLegalDocId = docId;
    renderLegalTabs();
    renderActiveLegalDocument();
  }

  async function loadLegalDocuments(force = false) {
    if (state.legalDocsLoading) return;
    if (state.legalDocsLoaded && !force && state.legalDocs.length > 0) {
      renderLegalTabs();
      renderActiveLegalDocument();
      return;
    }

    state.legalDocsLoading = true;
    if (dom.licensesDocBody) {
      dom.licensesDocBody.innerHTML = `<div class="licenses-loading">${escapeHtml(t("licenses.loading"))}</div>`;
    }

    try {
      const payload = await apiRequest(`/api/legal/documents?lang=${encodeURIComponent(getLang())}`);
      const docs = payload && Array.isArray(payload.documents) ? payload.documents : [];
      state.legalDocs = docs;
      state.legalLicenseType = (payload && payload.license_type) || "";
      state.legalDocsLoaded = docs.length > 0;

      if (docs.length > 0 && !docs.some((d) => d.id === state.activeLegalDocId)) {
        state.activeLegalDocId = docs[0].id;
      }

      renderLegalTabs();
      renderActiveLegalDocument();
    } catch (err) {
      if (dom.licensesDocBody) {
        const msg = t("licenses.loadFailed", { err: err.message || String(err) });
        dom.licensesDocBody.innerHTML = `<div class="licenses-error-box"><span>${escapeHtml(msg)}</span><button type="button" class="btn btn-secondary btn-sm" data-legal-retry="1">${escapeHtml(t("licenses.retryBtn"))}</button></div>`;
      }
    } finally {
      state.legalDocsLoading = false;
    }
  }

  async function copyActiveLegalDocument() {
    const doc = getActiveLegalDoc();
    if (!doc || !doc.content) {
      showToast(t("licenses.copyEmpty"));
      return;
    }
    try {
      await navigator.clipboard.writeText(doc.content);
      showToast(t("licenses.copiedToast", { title: getLegalDocTitle(doc) }));
    } catch {
      showToast(t("output.clipboardUnavailable"));
    }
  }

  function openLicensesModal() {
    if (!dom.licensesModal || state.licensesOpen) return;
    if (state.settingsOpen) closeSettingsModal();
    state.licensesOpen = true;

    dom.licensesModal.hidden = false;
    if (dom.btnOpenLicenses) dom.btnOpenLicenses.classList.add("is-open");

    if (hasMotion()) {
      window.gsap.killTweensOf([dom.licensesModalBackdrop, dom.licensesModalPanel]);
      const tl = window.gsap.timeline();
      tl.fromTo(
        dom.licensesModalBackdrop,
        { opacity: 0 },
        { opacity: 1, duration: 0.24, ease: "power2.out" },
        0
      );
      tl.fromTo(
        dom.licensesModalPanel,
        { x: 56, opacity: 0 },
        {
          x: 0,
          opacity: 1,
          duration: 0.36,
          ease: "power3.out",
          clearProps: "transform,opacity",
        },
        0
      );
      triggerAeroLensSweep(dom.licensesModalPanel, { duration: 0.64, pulse: false, delay: 0.05 });
    }

    loadLegalDocuments(false);
    if (dom.btnCloseLicenses) dom.btnCloseLicenses.focus();
  }

  function closeLicensesModal() {
    if (!dom.licensesModal || !state.licensesOpen) return;
    state.licensesOpen = false;
    if (dom.btnOpenLicenses) dom.btnOpenLicenses.classList.remove("is-open");

    if (hasMotion()) {
      window.gsap.killTweensOf([dom.licensesModalBackdrop, dom.licensesModalPanel]);
      window.gsap.to(dom.licensesModalBackdrop, {
        opacity: 0,
        duration: 0.2,
        ease: "power2.in",
      });
      window.gsap.to(dom.licensesModalPanel, {
        x: 44,
        opacity: 0,
        duration: 0.24,
        ease: "power2.in",
        onComplete: () => {
          dom.licensesModal.hidden = true;
          window.gsap.set([dom.licensesModalBackdrop, dom.licensesModalPanel], { clearProps: "all" });
        },
      });
    } else {
      dom.licensesModal.hidden = true;
    }
  }

  // =========================================================================
  // Sidebar Collapse / Mobile Drawer
  // =========================================================================

  function isMobileViewport() {
    return window.matchMedia("(max-width: 1020px)").matches;
  }

  function closeMobileSidebar() {
    if (!dom.shell) return;
    dom.shell.classList.remove("is-sidebar-open-mobile");
    if (dom.sidebarBackdrop) dom.sidebarBackdrop.hidden = true;
    if (dom.btnToggleSidebar && isMobileViewport()) {
      dom.btnToggleSidebar.setAttribute("aria-expanded", "false");
    }
  }

  function toggleSidebar() {
    if (!dom.shell) return;
    if (isMobileViewport()) {
      const open = !dom.shell.classList.contains("is-sidebar-open-mobile");
      dom.shell.classList.toggle("is-sidebar-open-mobile", open);
      if (dom.sidebarBackdrop) dom.sidebarBackdrop.hidden = !open;
      if (dom.btnToggleSidebar) dom.btnToggleSidebar.setAttribute("aria-expanded", String(open));
      if (open) requestAnimationFrame(() => syncAllSlidingIndicators(true));
    } else {
      const collapsed = dom.shell.classList.toggle("is-sidebar-collapsed");
      if (dom.btnToggleSidebar) dom.btnToggleSidebar.setAttribute("aria-expanded", String(!collapsed));
      setTimeout(() => syncAllSlidingIndicators(true), 250);
    }
  }

  // =========================================================================
  // Sliding Indicators, Intro Cascade & Tactile Micro-Interactions
  // =========================================================================

  function positionSlidingIndicator(container, indicatorEl, activeEl, { immediate = false, insetX = 0, duration = 0.3, ease = "back.out(1.2)" } = {}) {
    if (!container || !indicatorEl || !activeEl) return;
    const x = activeEl.offsetLeft + insetX;
    const width = Math.max(0, activeEl.offsetWidth - insetX * 2);
    if (width <= 0) return;

    const alreadyPositioned = indicatorEl.dataset.positioned === "1";
    const snapNow = immediate || !alreadyPositioned;
    indicatorEl.dataset.positioned = "1";

    container.classList.add("has-js-indicator");
    if (!snapNow && hasMotion()) {
      if (isAeroTheme()) {
        animateSoftbodyTap(indicatorEl, "x", x, width);
      } else {
        cancelSoftbodyAnim(indicatorEl);
        window.gsap.killTweensOf(indicatorEl, "x,width");
        window.gsap.to(indicatorEl, {
          x,
          width,
          duration,
          ease,
          overwrite: "auto",
        });
      }
    } else {
      cancelSoftbodyAnim(indicatorEl);
      const sb = getOrInitSoftbodyState(indicatorEl, "x", x, width);
      sb.pos = x;
      sb.vPos = 0;
      sb.size = width;
      sb.vSize = 0;
      sb.sx = 1;
      sb.vsx = 0;
      sb.sy = 1;
      sb.vsy = 0;
      sb.skew = 0;
      sb.vSkew = 0;
      if (typeof window.gsap !== "undefined") {
        window.gsap.killTweensOf(indicatorEl, "x,width,scaleX,scaleY,scale,skewX,skewY");
        window.gsap.set(indicatorEl, { x, width, scaleX: 1, scaleY: 1, skewX: 0, skewY: 0 });
      } else {
        indicatorEl.style.transform = `translate3d(${x}px, 0, 0)`;
        indicatorEl.style.width = `${width}px`;
      }
    }
  }

  function positionVerticalNavIndicator(container, indicatorEl, activeEl, { immediate = false, duration = 0.34 } = {}) {
    if (!container || !indicatorEl || !activeEl) return;
    const y = activeEl.offsetTop;
    const height = activeEl.offsetHeight;
    if (height <= 0) return;

    const alreadyPositioned = indicatorEl.dataset.positioned === "1";
    const snapNow = immediate || !alreadyPositioned;
    indicatorEl.dataset.positioned = "1";

    container.classList.add("has-js-indicator");
    if (!snapNow && hasMotion()) {
      if (isAeroTheme()) {
        animateSoftbodyTap(indicatorEl, "y", y, height);
      } else {
        cancelSoftbodyAnim(indicatorEl);
        window.gsap.killTweensOf(indicatorEl, "y,height");
        window.gsap.to(indicatorEl, {
          y,
          height,
          duration,
          ease: "power3.out",
          overwrite: "auto",
        });
      }
    } else {
      cancelSoftbodyAnim(indicatorEl);
      const sb = getOrInitSoftbodyState(indicatorEl, "y", y, height);
      sb.pos = y;
      sb.vPos = 0;
      sb.size = height;
      sb.vSize = 0;
      sb.sx = 1;
      sb.vsx = 0;
      sb.sy = 1;
      sb.vsy = 0;
      sb.skew = 0;
      sb.vSkew = 0;
      if (typeof window.gsap !== "undefined") {
        window.gsap.killTweensOf(indicatorEl);
        window.gsap.set(indicatorEl, { y, height, scaleX: 1, scaleY: 1, skewX: 0, skewY: 0 });
      } else {
        indicatorEl.style.transform = `translate3d(0, ${y}px, 0)`;
        indicatorEl.style.height = `${height}px`;
      }
    }
  }

  function syncWorkspaceIndicators(immediate = true) {
    const modeTrack = $("mode-active-track");
    const modePill = $("mode-sliding-pill");
    const activeModeChip = modeTrack ? modeTrack.querySelector(".mode-chip.is-active") : null;
    const modeBusy = isAeroIndicatorBusy(modePill);
    if (!immediate || !modeBusy) {
      positionSlidingIndicator(modeTrack, modePill, activeModeChip, {
        immediate,
        insetX: 0,
        duration: 0.32,
        ease: "back.out(1.2)",
      });
    }

    const activeSubtab = dom.outputTabs.find((tab) => tab.classList.contains("is-active"));
    const subtabBusy = isAeroIndicatorBusy(dom.subtabIndicator);
    if (!immediate || !subtabBusy) {
      positionSlidingIndicator(dom.outputSubtabBar, dom.subtabIndicator, activeSubtab, {
        immediate,
        insetX: isAeroTheme() ? 0 : 6,
        duration: 0.3,
        ease: "back.out(1.2)",
      });
    }
  }

  function syncAllSlidingIndicators(immediate = true, { skipNav = false } = {}) {
    syncWorkspaceIndicators(immediate);
    positionHistoryActiveIndicator({ immediate });

    if (!skipNav && (!immediate || !isAeroIndicatorBusy(dom.sidebarNavIndicator))) {
      const activeNavTab = dom.navTabs.find((tab) => tab.classList.contains("is-active"));
      positionVerticalNavIndicator(dom.primaryNav, dom.sidebarNavIndicator, activeNavTab, {
        immediate,
        duration: 0.34,
      });
    }
  }

  function runIntroChoreography() {
    if (!hasMotion()) return;
    const gsap = window.gsap;
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

    if (dom.sidebar) {
      tl.fromTo(
        dom.sidebar,
        { opacity: 0, x: -18 },
        { opacity: 1, x: 0, duration: 0.44, clearProps: "transform,opacity" },
        0
      );
    }
    if (dom.header) {
      tl.fromTo(
        dom.header,
        { opacity: 0, y: -12 },
        { opacity: 1, y: 0, duration: 0.38, clearProps: "transform,opacity" },
        0.04
      );
    }
    const panes = document.querySelectorAll("#view-workspace .pane");
    if (panes.length) {
      tl.fromTo(
        panes,
        { opacity: 0, y: 14 },
        { opacity: 1, y: 0, duration: 0.46, stagger: 0.09, clearProps: "transform,opacity" },
        0.1
      );
    }
  }

  function playOutputCardPulse() {
    if (!hasMotion() || !dom.paneOutput) return;
    const target = dom.paneOutput;
    window.gsap.killTweensOf(target, "opacity,y");
    window.gsap.fromTo(
      target,
      { opacity: 0.92, y: 2 },
      { opacity: 1, y: 0, duration: 0.24, ease: "power3.out", clearProps: "transform,opacity" }
    );
  }

  function initButtonMicroInteractions() {
    const selector = ".btn, .mode-chip.is-implemented, .settings-gear-btn, .preset-btn, .followup-chip, .class-pill";
    let pressedEl = null;

    const releasePressed = () => {
      if (!pressedEl) return;
      const target = pressedEl;
      pressedEl = null;
      if (hasMotion()) {
        window.gsap.to(target, {
          scale: 1,
          duration: 0.2,
          ease: "back.out(1.6)",
          overwrite: "auto",
          clearProps: "transform",
        });
      }
    };

    document.addEventListener("pointerdown", (ev) => {
      if (!hasMotion()) return;
      const target = ev.target.closest(selector);
      if (!target || target.disabled) return;
      if (isAeroTheme() && target.classList.contains("mode-chip")) return;
      pressedEl = target;
      window.gsap.to(target, {
        scale: 0.96,
        duration: 0.08,
        ease: "power2.out",
        overwrite: "auto",
      });
    });

    document.addEventListener("pointerup", releasePressed);
    document.addEventListener("pointercancel", releasePressed);
  }

  // =========================================================================
  // Single-Pass Syntax Highlighter (Qodely-Cheap + {expr}, Python, JavaScript)
  // =========================================================================

  function isEscaped(str, index) {
    let slashes = 0;
    for (let k = index - 1; k >= 0 && str[k] === "\\"; k -= 1) {
      slashes += 1;
    }
    return slashes % 2 === 1;
  }

  function highlightNStringBody(rawQuotesText) {
    if (!rawQuotesText || rawQuotesText[0] !== '"') {
      return `<span class="tok-nstr">${escapeHtml(rawQuotesText)}</span>`;
    }

    let out = '<span class="tok-nstr">&quot;</span>';
    const len = rawQuotesText.length;
    const hasClosing = len > 1 && rawQuotesText[len - 1] === '"' && !isEscaped(rawQuotesText, len - 1);
    const bodyEnd = hasClosing ? len - 1 : len;

    let i = 1;
    let litStart = 1;

    const flushLit = (endIdx) => {
      if (endIdx > litStart) {
        out += `<span class="tok-nstr">${escapeHtml(rawQuotesText.slice(litStart, endIdx))}</span>`;
      }
    };

    while (i < bodyEnd) {
      const ch = rawQuotesText[i];
      if (ch === "\\" && i + 1 < bodyEnd) {
        i += 2;
        continue;
      }
      if (ch === "{" && rawQuotesText[i + 1] !== "{") {
        let depth = 1;
        let j = i + 1;
        let inInnerStr = false;
        while (j < bodyEnd && depth > 0) {
          const c = rawQuotesText[j];
          if (c === "\\" && j + 1 < bodyEnd) {
            j += 2;
            continue;
          }
          if (!inInnerStr && c === "'") {
            inInnerStr = true;
            j += 1;
            continue;
          }
          if (inInnerStr && c === "'") {
            inInnerStr = false;
            j += 1;
            continue;
          }
          if (!inInnerStr) {
            if (c === "{") depth += 1;
            else if (c === "}") depth -= 1;
          }
          j += 1;
        }
        if (depth === 0) {
          flushLit(i);
          const innerExpr = rawQuotesText.slice(i + 1, j - 1);
          out += `<span class="tok-interp-wrap"><span class="tok-interp-brace">{</span>${highlightQodely(innerExpr, false)}<span class="tok-interp-brace">}</span></span>`;
          i = j;
          litStart = j;
          continue;
        }
      }
      i += 1;
    }

    flushLit(bodyEnd);
    if (hasClosing) {
      out += '<span class="tok-nstr">&quot;</span>';
    }
    return out;
  }

  function highlightQodely(source = "", padTrailing = true) {
    const text = typeof source === "string" ? source : String(source || "");
    let out = "";
    let i = 0;
    const len = text.length;

    while (i < len) {
      const ch = text[i];

      if (ch === "#") {
        let end = text.indexOf("\n", i);
        if (end === -1) end = len;
        out += `<span class="tok-comment">${escapeHtml(text.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if ((ch === "N" || ch === "n") && i + 1 < len && text[i + 1] === '"') {
        let j = i + 2;
        while (j < len) {
          if (text[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (text[j] === '"') {
            j += 1;
            break;
          }
          if (text[j] === "\n") break;
          j += 1;
        }
        const literalText = text.slice(i + 1, j);
        out += `<span class="tok-npre">${ch}</span>${highlightNStringBody(literalText)}`;
        i = j;
        continue;
      }

      if (ch === "{" || ch === "}") {
        out += `<span class="tok-brace">${ch}</span>`;
        i += 1;
        continue;
      }

      const prev = i > 0 ? text[i - 1] : "";
      const isNegNum =
        ch === "-" && i + 1 < len && /[0-9]/.test(text[i + 1]) && !/[a-zA-Z0-9_)]/.test(prev);
      if (isNegNum || /[0-9]/.test(ch)) {
        let j = ch === "-" ? i + 1 : i;
        while (j < len && /[0-9]/.test(text[j])) j += 1;
        if (j < len && text[j] === "." && j + 1 < len && /[0-9]/.test(text[j + 1])) {
          j += 1;
          while (j < len && /[0-9]/.test(text[j])) j += 1;
        }
        out += `<span class="tok-num">${escapeHtml(text.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[a-zA-Z_]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[a-zA-Z0-9_]/.test(text[j])) j += 1;
        const word = text.slice(i, j);
        const afterDot = prev === ".";
        if (!afterDot && /^[A-Ma-m][1-9][0-9]*$/.test(word)) {
          out += `<span class="tok-cmd">${escapeHtml(word)}</span>`;
        } else if (word === "True" || word === "False" || word === "None") {
          out += `<span class="tok-bool">${word}</span>`;
        } else {
          out += `<span class="tok-ident">${escapeHtml(word)}</span>`;
        }
        i = j;
        continue;
      }

      if ("+-*/%<>=!;".includes(ch)) {
        let j = i + 1;
        if (j < len && "=*".includes(text[j]) && (ch === "*" || ch === "=" || ch === "!" || ch === "<" || ch === ">")) {
          j += 1;
        }
        out += `<span class="tok-op">${escapeHtml(text.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      out += escapeHtml(ch);
      i += 1;
    }

    if (padTrailing && (text.endsWith("\n") || text.length === 0)) {
      out += " ";
    }
    return out;
  }

  const PY_KEYWORDS = new Set([
    "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del", "elif",
    "else", "except", "finally", "for", "from", "global", "if", "import", "in",
    "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
    "while", "with", "yield",
  ]);
  const PY_BOOLS = new Set(["True", "False", "None"]);
  const PY_BUILTINS = new Set([
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "format", "getattr", "hasattr", "id", "input", "int", "isinstance", "len",
    "list", "map", "max", "min", "open", "print", "range", "repr", "reversed",
    "round", "set", "setattr", "sorted", "str", "sum", "super", "tuple", "type", "zip",
    "ValueError", "TypeError", "KeyError", "IndexError", "RuntimeError", "Exception",
  ]);

  function highlightPython(code) {
    let out = "";
    let i = 0;
    const len = code.length;

    while (i < len) {
      const ch = code[i];

      if (ch === "#") {
        let end = code.indexOf("\n", i);
        if (end === -1) end = len;
        out += `<span class="tok-comment">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if ((ch === "f" || ch === "F") && i + 1 < len && (code[i + 1] === '"' || code[i + 1] === "'")) {
        const quote = code[i + 1];
        let j = i + 2;
        while (j < len) {
          if (code[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (code[j] === quote) {
            j += 1;
            break;
          }
          if (code[j] === "\n") break;
          j += 1;
        }
        out += `<span class="tok-npre">${ch}</span><span class="tok-nstr">${escapeHtml(code.slice(i + 1, j))}</span>`;
        i = j;
        continue;
      }

      if (ch === '"' || ch === "'") {
        const quote = ch;
        let j = i + 1;
        while (j < len) {
          if (code[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (code[j] === quote) {
            j += 1;
            break;
          }
          if (code[j] === "\n") break;
          j += 1;
        }
        out += `<span class="tok-nstr">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[0-9]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[0-9._]/.test(code[j])) j += 1;
        out += `<span class="tok-num">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[a-zA-Z_]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[a-zA-Z0-9_]/.test(code[j])) j += 1;
        const word = code.slice(i, j);
        if (PY_KEYWORDS.has(word)) {
          out += `<span class="tok-kw">${word}</span>`;
        } else if (PY_BOOLS.has(word)) {
          out += `<span class="tok-bool">${word}</span>`;
        } else if (PY_BUILTINS.has(word)) {
          out += `<span class="tok-builtin">${word}</span>`;
        } else {
          out += escapeHtml(word);
        }
        i = j;
        continue;
      }

      out += escapeHtml(ch);
      i += 1;
    }

    return out;
  }

  const JS_KEYWORDS = new Set([
    "async", "await", "break", "case", "catch", "class", "const", "continue",
    "default", "delete", "do", "else", "export", "extends", "finally", "for",
    "from", "function", "if", "import", "in", "instanceof", "let", "new",
    "of", "return", "static", "super", "switch", "this", "throw", "try",
    "typeof", "var", "void", "while", "yield", "constructor",
  ]);
  const JS_BOOLS = new Set(["true", "false", "null", "undefined", "NaN", "Infinity"]);
  const JS_BUILTINS = new Set([
    "Array", "Boolean", "Date", "Error", "JSON", "Map", "Math", "Number",
    "Object", "Promise", "RegExp", "Set", "String", "Symbol", "console",
    "parseFloat", "parseInt", "setTimeout", "clearTimeout",
  ]);

  function highlightJsTemplateLiteral(rawTemplate) {
    let out = '<span class="tok-nstr">`</span>';
    const len = rawTemplate.length;
    const hasClose = len > 1 && rawTemplate[len - 1] === "`" && !isEscaped(rawTemplate, len - 1);
    const bodyEnd = hasClose ? len - 1 : len;
    let i = 1;
    let litStart = 1;

    const flushLit = (endIdx) => {
      if (endIdx > litStart) {
        out += `<span class="tok-nstr">${escapeHtml(rawTemplate.slice(litStart, endIdx))}</span>`;
      }
    };

    while (i < bodyEnd) {
      if (rawTemplate[i] === "\\" && i + 1 < bodyEnd) {
        i += 2;
        continue;
      }
      if (rawTemplate[i] === "$" && rawTemplate[i + 1] === "{") {
        let depth = 1;
        let j = i + 2;
        while (j < bodyEnd && depth > 0) {
          if (rawTemplate[j] === "\\" && j + 1 < bodyEnd) {
            j += 2;
            continue;
          }
          if (rawTemplate[j] === "{") depth += 1;
          else if (rawTemplate[j] === "}") depth -= 1;
          j += 1;
        }
        if (depth === 0) {
          flushLit(i);
          const expr = rawTemplate.slice(i + 2, j - 1);
          out += `<span class="tok-interp-wrap"><span class="tok-interp-brace">\${</span>${highlightJavaScript(expr)}<span class="tok-interp-brace">}</span></span>`;
          i = j;
          litStart = j;
          continue;
        }
      }
      i += 1;
    }

    flushLit(bodyEnd);
    if (hasClose) out += '<span class="tok-nstr">`</span>';
    return out;
  }

  function highlightJavaScript(code) {
    let out = "";
    let i = 0;
    const len = code.length;

    while (i < len) {
      const ch = code[i];

      if (ch === "/" && code[i + 1] === "/") {
        let end = code.indexOf("\n", i);
        if (end === -1) end = len;
        out += `<span class="tok-comment">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if (ch === "/" && code[i + 1] === "*") {
        let end = code.indexOf("*/", i + 2);
        end = end === -1 ? len : end + 2;
        out += `<span class="tok-comment">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if (ch === "`") {
        let j = i + 1;
        while (j < len) {
          if (code[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (code[j] === "`") {
            j += 1;
            break;
          }
          j += 1;
        }
        out += highlightJsTemplateLiteral(code.slice(i, j));
        i = j;
        continue;
      }

      if (ch === '"' || ch === "'") {
        const quote = ch;
        let j = i + 1;
        while (j < len) {
          if (code[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (code[j] === quote) {
            j += 1;
            break;
          }
          if (code[j] === "\n") break;
          j += 1;
        }
        out += `<span class="tok-nstr">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[0-9]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[0-9._]/.test(code[j])) j += 1;
        out += `<span class="tok-num">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[a-zA-Z_$]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[a-zA-Z0-9_$]/.test(code[j])) j += 1;
        const word = code.slice(i, j);
        if (JS_KEYWORDS.has(word)) {
          out += `<span class="tok-kw">${word}</span>`;
        } else if (JS_BOOLS.has(word)) {
          out += `<span class="tok-bool">${word}</span>`;
        } else if (JS_BUILTINS.has(word)) {
          out += `<span class="tok-builtin">${word}</span>`;
        } else {
          out += escapeHtml(word);
        }
        i = j;
        continue;
      }

      out += escapeHtml(ch);
      i += 1;
    }

    return out;
  }

  const JAVA_KEYWORDS = new Set([
    "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char",
    "class", "const", "continue", "default", "do", "double", "else", "enum",
    "extends", "final", "finally", "float", "for", "goto", "if", "implements",
    "import", "instanceof", "int", "interface", "long", "native", "new", "package",
    "private", "protected", "public", "record", "return", "sealed", "short", "static",
    "strictfp", "super", "switch", "synchronized", "this", "throw", "throws",
    "transient", "try", "var", "void", "volatile", "while", "yield", "permits",
  ]);
  const JAVA_BOOLS = new Set(["true", "false", "null"]);
  const JAVA_TYPES = new Set([
    "String", "Object", "Integer", "Double", "Long", "Float", "Boolean", "Character",
    "Byte", "Short", "Number", "Void", "List", "ArrayList", "LinkedList", "Map",
    "HashMap", "LinkedHashMap", "Set", "HashSet", "LinkedHashSet", "Collection",
    "Collections", "Arrays", "Optional", "Stream", "Collectors", "Exception",
    "RuntimeException", "IllegalArgumentException", "IOException", "Throwable",
    "System", "Math", "Files", "Path", "Paths", "Objects", "LocalDate", "LocalTime",
    "LocalDateTime", "Instant", "Duration", "Period", "UUID", "Scanner", "Pattern",
    "Matcher", "StringBuilder", "StringBuffer", "BigInteger", "BigDecimal",
    "Comparable", "Comparator", "Iterable", "Iterator", "Runnable", "Thread",
  ]);

  function highlightJava(code) {
    let out = "";
    let i = 0;
    const len = code.length;

    while (i < len) {
      const ch = code[i];

      if (ch === "/" && code[i + 1] === "/") {
        let end = code.indexOf("\n", i);
        if (end === -1) end = len;
        out += `<span class="tok-comment">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if (ch === "/" && code[i + 1] === "*") {
        let end = code.indexOf("*/", i + 2);
        end = end === -1 ? len : end + 2;
        out += `<span class="tok-comment">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      // Java text block """..."""
      if (ch === '"' && code[i + 1] === '"' && code[i + 2] === '"') {
        let end = code.indexOf('"""', i + 3);
        end = end === -1 ? len : end + 3;
        out += `<span class="tok-nstr">${escapeHtml(code.slice(i, end))}</span>`;
        i = end;
        continue;
      }

      if (ch === '"' || ch === "'") {
        const quote = ch;
        let j = i + 1;
        while (j < len) {
          if (code[j] === "\\" && j + 1 < len) {
            j += 2;
            continue;
          }
          if (code[j] === quote) {
            j += 1;
            break;
          }
          if (code[j] === "\n") break;
          j += 1;
        }
        out += `<span class="tok-nstr">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      // Annotations (@Override, etc.)
      if (ch === "@" && i + 1 < len && /[a-zA-Z_]/.test(code[i + 1])) {
        let j = i + 2;
        while (j < len && /[a-zA-Z0-9_.]/.test(code[j])) j += 1;
        out += `<span class="tok-npre">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[0-9]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[0-9a-fA-FxXbB._lLfFdD]/.test(code[j])) j += 1;
        out += `<span class="tok-num">${escapeHtml(code.slice(i, j))}</span>`;
        i = j;
        continue;
      }

      if (/[a-zA-Z_$]/.test(ch)) {
        let j = i + 1;
        while (j < len && /[a-zA-Z0-9_$]/.test(code[j])) j += 1;
        const word = code.slice(i, j);
        if (JAVA_KEYWORDS.has(word)) {
          out += `<span class="tok-kw">${word}</span>`;
        } else if (JAVA_BOOLS.has(word)) {
          out += `<span class="tok-bool">${word}</span>`;
        } else if (JAVA_TYPES.has(word)) {
          out += `<span class="tok-builtin">${word}</span>`;
        } else {
          out += escapeHtml(word);
        }
        i = j;
        continue;
      }

      out += escapeHtml(ch);
      i += 1;
    }

    return out;
  }

  function highlightTargetCode(code, modeId = state.activeMode) {
    const norm = normalizeModeId(modeId);
    if (norm === "javascript") return highlightJavaScript(code);
    if (norm === "java") return highlightJava(code);
    return highlightPython(code);
  }

  // =========================================================================
  // Live Compression Meter
  // =========================================================================

  function formatDeltaText(pct) {
    if (Math.abs(pct) < 0.05) return t("comp.same");
    const absStr = Math.abs(pct).toFixed(1);
    return pct < 0 ? t("comp.shorter", { pct: absStr }) : t("comp.longer", { pct: absStr });
  }

  function formatCompactDelta(pct) {
    if (Math.abs(pct) < 0.05) return "0.0%";
    const absStr = Math.abs(pct).toFixed(1);
    return pct < 0 ? `-${absStr}%` : `+${absStr}%`;
  }

  function updateCompressionMeter(source, targetCode, { animate = true } = {}) {
    const modeMeta = getModeMeta();
    const qClean = (source || "").trim();
    const tClean = (targetCode || "").trim();
    const qChars = qClean.length;
    const qLines = qClean ? qClean.split("\n").length : 0;
    const tChars = tClean.length;
    const tLines = tClean ? tClean.split("\n").length : 0;
    const chUnit = t("comp.charsShort");
    const lnUnit = t("comp.linesShort");

    if (!targetCode || tChars === 0) {
      dom.compressionQodely.textContent = qChars > 0 ? `Qodely: ${qChars} ${chUnit} · ${qLines} ${lnUnit}` : "Qodely: —";
      dom.compressionTarget.textContent = `${modeMeta.name}: —`;
      dom.compressionDelta.textContent = "—";
      dom.compressionDelta.className = "compression-delta is-neutral tabular-num";
      dom.compressionBarFill.className = "compression-bar-fill is-neutral";
      if (animate && hasMotion()) {
        window.gsap.to(dom.compressionBarFill, { width: "0%", duration: 0.28, ease: "power2.out", overwrite: "auto" });
      } else {
        dom.compressionBarFill.style.width = "0%";
      }
      dom.editorCompressionCompact.hidden = true;
      return;
    }

    const pct = ((qChars - tChars) / tChars) * 100;
    const stateClass = pct < -0.05 ? "is-shorter" : pct > 0.05 ? "is-longer" : "is-neutral";
    const barWidth =
      qChars <= tChars
        ? Math.max(8, Math.min(100, (qChars / tChars) * 100))
        : 100;

    dom.compressionDelta.className = `compression-delta ${stateClass} tabular-num`;
    dom.compressionBarFill.className = `compression-bar-fill ${stateClass}`;
    dom.editorCompressionCompact.className = `compression-compact ${stateClass} tabular-num`;
    dom.editorCompressionCompact.hidden = false;

    const renderFrame = (curQ, curT, curPct) => {
      const rq = Math.round(curQ);
      const rt = Math.round(curT);
      dom.compressionQodely.textContent = `Qodely: ${rq} ${chUnit} · ${qLines} ${lnUnit}`;
      dom.compressionTarget.textContent = `${modeMeta.name}: ${rt} ${chUnit} · ${tLines} ${lnUnit}`;
      dom.compressionDelta.textContent = formatDeltaText(curPct);
      dom.editorCompressionCompact.textContent = `Qodely ${rq} ${t("comp.vs")} ${modeMeta.short} ${rt} (${formatCompactDelta(curPct)})`;
    };

    if (animate && hasMotion()) {
      window.gsap.to(state.compAnim, {
        qChars,
        tChars,
        pct,
        duration: 0.42,
        ease: "power3.out",
        overwrite: "auto",
        onUpdate: () => renderFrame(state.compAnim.qChars, state.compAnim.tChars, state.compAnim.pct),
        onComplete: () => renderFrame(qChars, tChars, pct),
      });
      window.gsap.to(dom.compressionBarFill, {
        width: `${barWidth.toFixed(1)}%`,
        duration: 0.44,
        ease: "power3.out",
        overwrite: "auto",
      });
    } else {
      state.compAnim.qChars = qChars;
      state.compAnim.tChars = tChars;
      state.compAnim.pct = pct;
      renderFrame(qChars, tChars, pct);
      dom.compressionBarFill.style.width = `${barWidth.toFixed(1)}%`;
    }
  }

  // =========================================================================
  // Navigation, View Transitions & Output Subtabs
  // =========================================================================

  function animateDocCardsStagger() {
    if (!hasMotion()) return;
    const cards = Array.from(dom.docsList.querySelectorAll(".doc-card")).slice(0, 24);
    if (!cards.length) return;
    window.gsap.killTweensOf(cards);
    window.gsap.fromTo(
      cards,
      { opacity: 0, y: 12 },
      {
        opacity: 1,
        y: 0,
        duration: 0.28,
        stagger: 0.025,
        ease: "power3.out",
        clearProps: "transform,opacity",
      }
    );
  }

  function isCompactCopilotViewport() {
    return window.matchMedia("(max-width: 920px)").matches;
  }

  function playEditorApplyPulse() {
    if (!hasMotion() || !dom.paneEditor) return;
    window.gsap.killTweensOf(dom.paneEditor, "opacity,y");
    window.gsap.fromTo(
      dom.paneEditor,
      { opacity: 0.88, y: 2 },
      { opacity: 1, y: 0, duration: 0.26, ease: "power3.out", clearProps: "transform,opacity" }
    );
  }

  function switchView(viewName) {
    if (!dom.views[viewName]) return;
    const prevView = state.activeView;
    const changed = prevView !== viewName;
    state.activeView = viewName;

    // 1. Update sidebar highlight & animate #sidebar-nav-indicator smoothly
    let activeNavEl = null;
    dom.navTabs.forEach((tab) => {
      const active = tab.dataset.view === viewName;
      tab.classList.toggle("is-active", active);
      if (active) {
        tab.setAttribute("aria-current", "page");
        activeNavEl = tab;
      } else {
        tab.removeAttribute("aria-current");
      }
    });

    positionVerticalNavIndicator(dom.primaryNav, dom.sidebarNavIndicator, activeNavEl, {
      immediate: !changed,
      duration: 0.34,
    });

    const animSeq = ++state.copilotAnimSeq;
    const aiDock = dom.views.ai;
    const wsView = dom.views.workspace;
    const docsView = dom.views.docs;

    if (hasMotion()) {
      window.gsap.killTweensOf([aiDock, wsView, docsView]);
    }

    // 2. View Layout: VS Code Copilot Split (Workspace + Docked AI Chat) vs Workspace vs Docs
    if (viewName === "ai") {
      docsView.hidden = true;
      docsView.classList.remove("is-active");
      if (dom.workspaceCopilotStage) dom.workspaceCopilotStage.hidden = false;
      wsView.hidden = false;
      wsView.classList.add("is-active");

      const compact = isCompactCopilotViewport();
      if (dom.copilotResizer) dom.copilotResizer.hidden = compact;
      aiDock.hidden = false;
      aiDock.classList.add("is-active");
      applyCopilotWidth(state.prefs.copilotWidth);

      if (changed && hasMotion()) {
        if (compact) {
          window.gsap.fromTo(
            aiDock,
            { xPercent: 100, opacity: 0.2 },
            {
              xPercent: 0,
              opacity: 1,
              duration: 0.32,
              ease: "power3.out",
              onComplete: () => {
                if (animSeq !== state.copilotAnimSeq) return;
                window.gsap.set(aiDock, { clearProps: "transform,opacity" });
              },
            }
          );
        } else {
          const targetW = getEffectiveCopilotWidth(state.prefs.copilotWidth);
          window.gsap.fromTo(
            aiDock,
            { width: 0, x: 24, opacity: 0 },
            {
              width: targetW,
              x: 0,
              opacity: 1,
              duration: 0.34,
              ease: "power3.out",
              onUpdate: () => {
                syncWorkspaceIndicators(true);
              },
              onComplete: () => {
                if (animSeq !== state.copilotAnimSeq) return;
                window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
                syncWorkspaceIndicators(true);
              },
            }
          );
        }
        triggerAeroLensSweep(aiDock, { duration: 0.58, pulse: false, delay: 0.06 });
      } else {
        if (typeof window.gsap !== "undefined") {
          window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
        }
        requestAnimationFrame(() => syncWorkspaceIndicators(true));
      }

      syncEditorOverlay();
      if (dom.aiHistory) {
        requestAnimationFrame(() => {
          dom.aiHistory.scrollTop = dom.aiHistory.scrollHeight;
        });
      }
      if (changed && dom.aiPromptInput) {
        setTimeout(() => {
          if (state.activeView === "ai" && dom.aiPromptInput) {
            dom.aiPromptInput.focus();
          }
        }, 120);
      }
    } else if (viewName === "workspace") {
      docsView.hidden = true;
      docsView.classList.remove("is-active");
      if (dom.workspaceCopilotStage) dom.workspaceCopilotStage.hidden = false;
      wsView.hidden = false;
      wsView.classList.add("is-active");

      if (prevView === "ai" && !aiDock.hidden && hasMotion()) {
        const compact = isCompactCopilotViewport();
        if (compact) {
          window.gsap.to(aiDock, {
            xPercent: 100,
            opacity: 0,
            duration: 0.24,
            ease: "power2.in",
            onComplete: () => {
              if (animSeq !== state.copilotAnimSeq) return;
              aiDock.hidden = true;
              aiDock.classList.remove("is-active");
              if (dom.copilotResizer) dom.copilotResizer.hidden = true;
              window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
              syncWorkspaceIndicators(true);
            },
          });
        } else {
          window.gsap.to(aiDock, {
            width: 0,
            x: 20,
            opacity: 0,
            duration: 0.26,
            ease: "power2.inOut",
            onUpdate: () => {
              syncWorkspaceIndicators(true);
            },
            onComplete: () => {
              if (animSeq !== state.copilotAnimSeq) return;
              aiDock.hidden = true;
              aiDock.classList.remove("is-active");
              if (dom.copilotResizer) dom.copilotResizer.hidden = true;
              window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
              syncWorkspaceIndicators(true);
            },
          });
        }
      } else {
        aiDock.hidden = true;
        aiDock.classList.remove("is-active");
        if (dom.copilotResizer) dom.copilotResizer.hidden = true;
        if (typeof window.gsap !== "undefined") {
          window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
        }
        if (changed && prevView === "docs" && hasMotion()) {
          window.gsap.fromTo(
            wsView,
            { opacity: 0, y: 10 },
            { opacity: 1, y: 0, duration: 0.26, ease: "power3.out", clearProps: "transform,opacity" }
          );
          triggerAeroLensSweep(wsView, { duration: 0.52, pulse: false });
        }
        requestAnimationFrame(() => syncWorkspaceIndicators(true));
      }

      syncEditorOverlay();
    } else if (viewName === "docs") {
      aiDock.hidden = true;
      aiDock.classList.remove("is-active");
      if (dom.copilotResizer) dom.copilotResizer.hidden = true;
      if (typeof window.gsap !== "undefined") {
        window.gsap.set(aiDock, { clearProps: "width,transform,opacity" });
      }
      wsView.hidden = true;
      wsView.classList.remove("is-active");
      if (dom.workspaceCopilotStage) dom.workspaceCopilotStage.hidden = true;

      docsView.hidden = false;
      docsView.classList.add("is-active");

      if (changed && hasMotion()) {
        window.gsap.fromTo(
          docsView,
          { opacity: 0, y: 12 },
          { opacity: 1, y: 0, duration: 0.28, ease: "power3.out", clearProps: "transform,opacity" }
        );
        triggerAeroLensSweep(docsView, { duration: 0.54, pulse: false });
        animateDocCardsStagger();
      }
    }

    closeMobileSidebar();
  }

  function switchOutputTab(tabName, { fromDrag = false } = {}) {
    if (!dom.outputPanels[tabName]) return;
    const changed = state.activeOutputTab !== tabName;
    state.activeOutputTab = tabName;

    let activeSubtabEl = null;
    dom.outputTabs.forEach((tab) => {
      const active = tab.dataset.outtab === tabName;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
      if (active) activeSubtabEl = tab;
    });

    if (!fromDrag) {
      positionSlidingIndicator(dom.outputSubtabBar, dom.subtabIndicator, activeSubtabEl, {
        immediate: !changed,
        insetX: isAeroTheme() ? 0 : 6,
        duration: 0.3,
        ease: "back.out(1.2)",
      });
    }

    Object.entries(dom.outputPanels).forEach(([key, panel]) => {
      panel.classList.toggle("is-active", key === tabName);
    });

    const activePanel = dom.outputPanels[tabName];
    if (changed && hasMotion() && activePanel) {
      window.gsap.killTweensOf(activePanel);
      window.gsap.fromTo(
        activePanel,
        { opacity: 0, y: 8 },
        { opacity: 1, y: 0, duration: 0.22, ease: "power3.out", clearProps: "transform,opacity" }
      );
    }
  }

  // =========================================================================
  // Export Drawer
  // =========================================================================

  function toggleExportDrawer(forceState) {
    const open = typeof forceState === "boolean" ? forceState : !state.exportDrawerOpen;
    state.exportDrawerOpen = open;
    dom.btnToggleExport.setAttribute("aria-expanded", String(open));

    if (!hasMotion()) {
      dom.exportDrawer.hidden = !open;
      if (open) dom.exportFilename.focus();
      return;
    }

    const drawer = dom.exportDrawer;
    window.gsap.killTweensOf(drawer);

    if (open) {
      drawer.hidden = false;
      const targetHeight = drawer.scrollHeight;
      window.gsap.fromTo(
        drawer,
        { height: 0, opacity: 0 },
        {
          height: targetHeight,
          opacity: 1,
          duration: 0.28,
          ease: "power3.out",
          onComplete: () => {
            window.gsap.set(drawer, { clearProps: "height,opacity" });
            dom.exportFilename.focus();
          },
        }
      );
    } else {
      window.gsap.to(drawer, {
        height: 0,
        opacity: 0,
        duration: 0.2,
        ease: "power2.in",
        onComplete: () => {
          drawer.hidden = true;
          window.gsap.set(drawer, { clearProps: "height,opacity" });
        },
      });
    }
  }

  // =========================================================================
  // Draggable Split-Pane Resizer (Vertical Top/Bottom & Horizontal Left/Right)
  // =========================================================================

  function initSplitResizer() {
    const resizer = dom.workspaceResizer;
    const grid = dom.workspaceGrid;
    if (!resizer || !grid) return;

    let dragging = false;

    const isVerticalNow = () => {
      if (window.matchMedia("(max-width: 760px)").matches) return true;
      return state.prefs.splitLayout !== "horizontal";
    };

    const updateFromPointer = (ev) => {
      const rect = grid.getBoundingClientRect();
      if (isVerticalNow()) {
        if (rect.height <= 0) return;
        const pct = ((ev.clientY - rect.top) / rect.height) * 100;
        applySplitRatio(pct);
      } else {
        if (rect.width <= 0) return;
        const pct = ((ev.clientX - rect.left) / rect.width) * 100;
        applySplitRatio(pct);
      }
      syncAllSlidingIndicators(true);
    };

    const resetToHalf = () => {
      const animObj = { ratio: state.prefs.splitRatio };
      if (hasMotion()) {
        window.gsap.to(animObj, {
          ratio: 50,
          duration: 0.36,
          ease: "power3.out",
          onUpdate: () => {
            applySplitRatio(animObj.ratio);
            syncAllSlidingIndicators(true);
          },
          onComplete: () => {
            schedulePrefsSync();
            syncAllSlidingIndicators(true);
          },
        });
      } else {
        applySplitRatio(50);
        schedulePrefsSync();
        syncAllSlidingIndicators(true);
      }
      showToast(t("split.resetToast"));
    };

    resizer.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 && ev.pointerType === "mouse") return;
      dragging = true;
      resizer.classList.add("is-dragging");
      document.body.classList.add(isVerticalNow() ? "is-resizing-row" : "is-resizing-col");
      try {
        resizer.setPointerCapture(ev.pointerId);
      } catch {
        // Fallback without pointer capture
      }
      ev.preventDefault();
    });

    resizer.addEventListener("pointermove", (ev) => {
      if (!dragging) return;
      updateFromPointer(ev);
    });

    const endDrag = (ev) => {
      if (!dragging) return;
      dragging = false;
      resizer.classList.remove("is-dragging");
      document.body.classList.remove("is-resizing-row", "is-resizing-col");
      try {
        resizer.releasePointerCapture(ev.pointerId);
      } catch {
        // Ignore
      }
      schedulePrefsSync();
      syncAllSlidingIndicators(true);
    };

    resizer.addEventListener("pointerup", endDrag);
    resizer.addEventListener("pointercancel", endDrag);
    resizer.addEventListener("dblclick", resetToHalf);

    resizer.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") {
        ev.preventDefault();
        applySplitRatio(state.prefs.splitRatio - 2);
        schedulePrefsSync();
        syncWorkspaceIndicators(true);
      } else if (ev.key === "ArrowDown" || ev.key === "ArrowRight") {
        ev.preventDefault();
        applySplitRatio(state.prefs.splitRatio + 2);
        schedulePrefsSync();
        syncWorkspaceIndicators(true);
      } else if (ev.key === "Enter" || ev.key === " " || ev.key === "Home") {
        ev.preventDefault();
        resetToHalf();
      }
    });
  }

  // =========================================================================
  // Draggable Copilot Dock Resizer (#copilot-resizer)
  // =========================================================================

  function initCopilotResizer() {
    const resizer = dom.copilotResizer;
    const stage = dom.workspaceCopilotStage;
    if (!resizer || !stage) return;

    let dragging = false;

    const updateFromPointer = (ev) => {
      const rect = stage.getBoundingClientRect();
      if (rect.width <= 0) return;
      const desiredWidth = rect.right - ev.clientX;
      applyCopilotWidth(desiredWidth);
      syncWorkspaceIndicators(true);
    };

    const resetWidth = () => {
      const animObj = { w: state.prefs.copilotWidth };
      if (hasMotion()) {
        window.gsap.to(animObj, {
          w: 400,
          duration: 0.34,
          ease: "power3.out",
          onUpdate: () => {
            applyCopilotWidth(animObj.w);
            syncWorkspaceIndicators(true);
          },
          onComplete: () => {
            saveLocalPrefs();
            syncWorkspaceIndicators(true);
          },
        });
      } else {
        applyCopilotWidth(400);
        saveLocalPrefs();
        syncWorkspaceIndicators(true);
      }
      showToast(t("ai.resizerResetToast"));
    };

    resizer.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 && ev.pointerType === "mouse") return;
      dragging = true;
      resizer.classList.add("is-dragging");
      document.body.classList.add("is-resizing-col");
      try {
        resizer.setPointerCapture(ev.pointerId);
      } catch {
        // Ignore
      }
      ev.preventDefault();
    });

    resizer.addEventListener("pointermove", (ev) => {
      if (!dragging) return;
      updateFromPointer(ev);
    });

    const endDrag = (ev) => {
      if (!dragging) return;
      dragging = false;
      resizer.classList.remove("is-dragging");
      document.body.classList.remove("is-resizing-col");
      try {
        resizer.releasePointerCapture(ev.pointerId);
      } catch {
        // Ignore
      }
      saveLocalPrefs();
      syncWorkspaceIndicators(true);
    };

    resizer.addEventListener("pointerup", endDrag);
    resizer.addEventListener("pointercancel", endDrag);
    resizer.addEventListener("dblclick", resetWidth);

    resizer.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        applyCopilotWidth(state.prefs.copilotWidth + 20);
        saveLocalPrefs();
        syncWorkspaceIndicators(true);
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        applyCopilotWidth(state.prefs.copilotWidth - 20);
        saveLocalPrefs();
        syncWorkspaceIndicators(true);
      } else if (ev.key === "Enter" || ev.key === " " || ev.key === "Home") {
        ev.preventDefault();
        resetWidth();
      }
    });
  }

  function toggleAiConfigDrawer(forceState) {
    if (!dom.aiConfigDrawer || !dom.btnAiToggleConfig) return;
    const open = typeof forceState === "boolean" ? forceState : !state.aiConfigDrawerOpen;
    state.aiConfigDrawerOpen = open;
    dom.btnAiToggleConfig.setAttribute("aria-expanded", String(open));
    dom.btnAiToggleConfig.classList.toggle("is-active", open);

    const drawer = dom.aiConfigDrawer;
    if (!hasMotion()) {
      drawer.hidden = !open;
      return;
    }

    window.gsap.killTweensOf(drawer);
    if (open) {
      drawer.hidden = false;
      const targetHeight = drawer.scrollHeight;
      window.gsap.fromTo(
        drawer,
        { height: 0, opacity: 0 },
        {
          height: targetHeight,
          opacity: 1,
          duration: 0.26,
          ease: "power3.out",
          onComplete: () => {
            window.gsap.set(drawer, { clearProps: "height,opacity" });
          },
        }
      );
    } else {
      window.gsap.to(drawer, {
        height: 0,
        opacity: 0,
        duration: 0.2,
        ease: "power2.in",
        onComplete: () => {
          drawer.hidden = true;
          window.gsap.set(drawer, { clearProps: "height,opacity" });
        },
      });
    }
  }

  // =========================================================================
  // Human Mode Editor: Highlighting, Gutter, Cursor, Scroll, Autocomplete
  // =========================================================================

  function getCursorLineCol() {
    const text = dom.editorInput.value;
    const pos = dom.editorInput.selectionStart || 0;
    const before = text.slice(0, pos);
    const lines = before.split("\n");
    return {
      line: lines.length,
      col: lines[lines.length - 1].length + 1,
    };
  }

  function renderGutter() {
    const text = dom.editorInput.value;
    const lineCount = Math.max(1, text.split("\n").length);
    const { line: activeLine, col: activeCol } = getCursorLineCol();

    const lineSeverity = new Map();
    for (const diag of state.lastDiagnostics) {
      const prev = lineSeverity.get(diag.line);
      if (diag.severity === "error" || !prev) {
        lineSeverity.set(diag.line, diag.severity);
      }
    }

    let html = "";
    for (let ln = 1; ln <= lineCount; ln += 1) {
      const classes = ["gutter-line"];
      if (ln === activeLine) classes.push("is-active");
      const sev = lineSeverity.get(ln);
      if (sev === "error") classes.push("has-error");
      else if (sev === "warning") classes.push("has-warning");
      html += `<div class="${classes.join(" ")}">${ln}</div>`;
    }

    dom.editorGutter.innerHTML = html;
    dom.editorGutter.scrollTop = dom.editorInput.scrollTop;
    dom.editorCursor.textContent = t("editor.cursor", { line: activeLine, col: activeCol });
    dom.editorLines.textContent =
      lineCount === 1 ? t("editor.lineSingular", { n: 1 }) : t("editor.linePlural", { n: lineCount });
  }

  function syncEditorOverlay() {
    dom.editorHighlightCode.innerHTML = highlightQodely(dom.editorInput.value);
    dom.editorHighlight.scrollTop = dom.editorInput.scrollTop;
    dom.editorHighlight.scrollLeft = dom.editorInput.scrollLeft;
    renderGutter();
    if (typeof updateCodingAssist === "function") {
      updateCodingAssist();
    }
  }

  function jumpToPosition(line, column, length = 1) {
    const text = dom.editorInput.value;
    const lines = text.split("\n");
    const safeLine = Math.max(1, Math.min(line, lines.length));
    let offset = 0;
    for (let i = 0; i < safeLine - 1; i += 1) {
      offset += lines[i].length + 1;
    }
    const lineLen = lines[safeLine - 1].length;
    const colOffset = Math.max(0, Math.min((column || 1) - 1, lineLen));
    const start = offset + colOffset;
    const end = Math.min(offset + lineLen, start + Math.max(1, length || 1));

    dom.editorInput.focus();
    dom.editorInput.setSelectionRange(start, end);

    const lineHeightPx = state.prefs.fontSize * 1.65;
    const targetTop = Math.max(0, (safeLine - 4) * lineHeightPx);
    dom.editorInput.scrollTop = targetTop;
    syncEditorOverlay();
  }

  function isInsideStringOrComment(text, pos) {
    const lineStart = text.lastIndexOf("\n", pos - 1) + 1;
    const slice = text.slice(lineStart, pos);
    let inStr = false;
    for (let i = 0; i < slice.length; i += 1) {
      const ch = slice[i];
      if (!inStr && ch === "#") return true;
      if (!inStr && (ch === "N" || ch === "n") && slice[i + 1] === '"') {
        inStr = true;
        i += 1;
        continue;
      }
      if (inStr) {
        if (ch === "\\" && i + 1 < slice.length) {
          i += 1;
          continue;
        }
        if (ch === '"') inStr = false;
      }
    }
    return inStr;
  }

  function computeCaretCoords(textarea, position) {
    const style = window.getComputedStyle(textarea);
    const mirror = document.createElement("div");
    mirror.style.position = "absolute";
    mirror.style.visibility = "hidden";
    mirror.style.whiteSpace = "pre";
    mirror.style.fontFamily = style.fontFamily;
    mirror.style.fontSize = style.fontSize;
    mirror.style.lineHeight = style.lineHeight;
    mirror.style.padding = style.padding;
    mirror.style.tabSize = style.tabSize;
    mirror.style.letterSpacing = style.letterSpacing;

    const beforeText = textarea.value.slice(0, position);
    mirror.textContent = beforeText;
    const marker = document.createElement("span");
    marker.textContent = "|";
    mirror.appendChild(marker);

    dom.editorStage.appendChild(mirror);
    const top = marker.offsetTop - textarea.scrollTop + parseFloat(style.lineHeight || "22");
    const left = marker.offsetLeft - textarea.scrollLeft;
    dom.editorStage.removeChild(mirror);

    return { top, left };
  }

  // =========================================================================
  // Bilingual Intent Keywords, Local Symbol Extraction & Coding Assist Engine
  // =========================================================================

  const INTENT_ALIASES = {
    // Output / Print
    print: ["F1", "F2", "F3"],
    println: ["F1", "F2"],
    log: ["F1", "F2"],
    console: ["F1", "F2"],
    druck: ["F1", "F2"],
    drucken: ["F1", "F2"],
    ausgabe: ["F1", "F2"],
    ausgeben: ["F1", "F2"],
    output: ["F1", "F2"],
    write: ["F1", "H2"],
    input: ["F2", "F5"],
    eingabe: ["F2", "F5"],
    format: ["F3", "F5"],
    // Variables / Assignment
    var: ["B1", "B2"],
    let: ["B1", "B2"],
    const: ["B2", "B1"],
    assign: ["B1"],
    variable: ["B1", "B2"],
    zuweisen: ["B1"],
    set: ["B1", "G3"],
    add: ["B2", "B3", "K1", "G4"],
    // Conditionals
    if: ["C1", "C4"],
    wenn: ["C1", "C4"],
    bedingung: ["C1", "C2", "C3"],
    elif: ["C2"],
    elseif: ["C2"],
    sonstwenn: ["C2"],
    else: ["C3"],
    sonst: ["C3"],
    ternary: ["C4"],
    switch: ["C5"],
    case: ["C6"],
    // Loops
    for: ["D1", "D2", "D3"],
    while: ["D2", "D3"],
    loop: ["D1", "D2"],
    schleife: ["D1", "D2"],
    solange: ["D2", "D3"],
    range: ["D3", "D1"],
    break: ["D4", "D5"],
    abbrechen: ["D4", "D5"],
    continue: ["D5", "D6"],
    weiter: ["D5", "D6"],
    // Functions / Methods
    def: ["E1", "E2"],
    func: ["E1", "E2"],
    function: ["E1", "E2", "E5"],
    funktion: ["E1", "E2"],
    method: ["E1", "E5"],
    methode: ["E1", "E5"],
    return: ["E2"],
    zurueck: ["E2"],
    rueckgabe: ["E2"],
    call: ["E3", "E5"],
    aufruf: ["E3", "E5"],
    lambda: ["E4", "E5", "E6"],
    arrow: ["E4"],
    async: ["E5", "E6"],
    await: ["E6"],
    // Collections / Data
    list: ["G1", "G4", "G8", "G9"],
    liste: ["G1", "G4", "G8", "G9"],
    array: ["G1", "G8", "G9"],
    dict: ["G2", "G14", "G15"],
    map: ["G2", "G9", "E7"],
    objekt: ["G2", "M2"],
    object: ["G2", "M2"],
    len: ["G8", "G6", "G7"],
    length: ["G8", "G6", "G7"],
    laenge: ["G8", "G6", "G7"],
    size: ["G8", "G6"],
    sort: ["G13", "G10"],
    sortieren: ["G13", "G10"],
    filter: ["E8", "G10"],
    // Files & I/O
    file: ["H1", "H2", "H3", "H5"],
    datei: ["H1", "H2", "H3", "H5"],
    read: ["H1", "H4"],
    lesen: ["H1", "H4"],
    schreiben: ["H2", "H3"],
    // Error handling
    try: ["I1"],
    versuch: ["I1"],
    except: ["I2"],
    catch: ["I2"],
    fang: ["I2"],
    fehler: ["I1", "I2", "I4", "I5"],
    error: ["I1", "I2", "I4", "I5"],
    finally: ["I3", "I4"],
    throw: ["I4", "I5"],
    raise: ["I5", "I4"],
    // Imports / Modules
    import: ["J1", "J2", "A2"],
    modul: ["J1", "J2"],
    json: ["J5", "J6", "J3", "J4"],
    // Math & Strings
    math: ["K1", "K2", "K3", "K4"],
    mathe: ["K1", "K2", "K3", "K4"],
    round: ["K2", "K10"],
    runden: ["K2", "K10"],
    sqrt: ["K5", "K4"],
    random: ["K8", "K9"],
    zufall: ["K8", "K9"],
    string: ["B10", "B11", "F3", "B12"],
    text: ["B10", "B11", "F3"],
    upper: ["B10"],
    lower: ["B11"],
    split: ["B12", "B13"],
    // OOP / Classes
    class: ["M1", "M2"],
    klasse: ["M1", "M2"],
    new: ["M2"],
    neu: ["M2"],
    instanz: ["M2"],
    super: ["M6", "M3"],
    // Time / System
    sleep: ["A1"],
    warten: ["A1"],
    exit: ["A3"],
    assert: ["A4"],
    date: ["L1", "L3"],
    datum: ["L1", "L3"],
    time: ["L2", "L3", "L4"],
    zeit: ["L2", "L3", "L4"],
  };

  function getCommandTargetTemplate(cmd) {
    if (!cmd) return "";
    const raw = cmd.python_template || cmd.js_template || cmd.java_output || "";
    return String(raw).split("\n")[0].trim();
  }

  function getCommandExampleQodely(cmd) {
    if (!cmd || !Array.isArray(cmd.examples) || !cmd.examples.length) return "";
    const first = cmd.examples[0];
    if (typeof first === "string") return first.trim();
    if (first && typeof first.qodely === "string") return first.qodely.trim();
    return "";
  }

  function getCommandClassLetter(cmd) {
    if (!cmd) return "";
    return String(cmd.command_class || cmd.class || (cmd.id ? cmd.id[0] : "")).toUpperCase();
  }

  function findCommandById(cmdId) {
    if (!cmdId || !state.allCommands.length) return null;
    const upper = String(cmdId).toUpperCase();
    return state.allCommands.find((c) => c.id === upper) || null;
  }

  function buildCommandSnippet(cmd, indent = "") {
    const pad = " ".repeat(state.prefs.tabSize);
    let snippet = cmd.id;
    let cursorDelta = snippet.length;
    const hasParams = Array.isArray(cmd.params) && cmd.params.length > 0;

    if (commandRequiresBlock(cmd)) {
      if (hasParams) {
        snippet = `${cmd.id}() {\n${indent}${pad}\n${indent}}`;
        cursorDelta = cmd.id.length + 1;
      } else {
        snippet = `${cmd.id} {\n${indent}${pad}\n${indent}}`;
        cursorDelta = cmd.id.length + 3 + indent.length + pad.length;
      }
    } else if (hasParams) {
      snippet = `${cmd.id}()`;
      cursorDelta = cmd.id.length + 1;
    }
    return { snippet, cursorDelta };
  }

  function insertTextAtCursor(snippet, cursorDelta = null, { toastLabel = "" } = {}) {
    if (!dom.editorInput) return;
    const text = dom.editorInput.value;
    const start = dom.editorInput.selectionStart || 0;
    const end = dom.editorInput.selectionEnd || start;
    const lineStart = text.lastIndexOf("\n", start - 1) + 1;
    const beforeOnLine = text.slice(lineStart, start);
    const indentMatch = beforeOnLine.match(/^[ \t]*/);
    const indent = indentMatch ? indentMatch[0] : "";

    let prefix = "";
    let finalSnippet = snippet;
    // If inserting a full statement/example on a non-empty line, place it on a new line
    if (beforeOnLine.trim().length > 0 && (snippet.includes("\n") || /^[A-Ma-m][1-9][0-9]*/.test(snippet))) {
      // Only add newline if we are not inside an open parenthesis (expression position)
      const activeCall = findActiveCallContext(text, start);
      if (!activeCall || activeCall.argIndex < 0) {
        prefix = `\n${indent}`;
      }
    }
    if (indent && finalSnippet.includes("\n")) {
      finalSnippet = finalSnippet
        .split("\n")
        .map((line, idx) => (idx === 0 ? line : `${indent}${line}`))
        .join("\n");
    }

    const updated = text.slice(0, start) + prefix + finalSnippet + text.slice(end);
    dom.editorInput.value = updated;
    const delta = cursorDelta !== null ? cursorDelta : finalSnippet.length;
    const newPos = start + prefix.length + delta;
    dom.editorInput.focus();
    dom.editorInput.setSelectionRange(newPos, newPos);

    closeAutocomplete();
    syncEditorOverlay();
    updateCodingAssist();
    scheduleAutoTranspile();
    scheduleDraftSave();

    if (toastLabel) {
      showToast(t("assist.insertedToast", { label: toastLabel }));
    }
  }

  function extractLocalSymbols(source) {
    if (!source) return [];
    const seen = new Map();
    const addSym = (name, kind) => {
      if (!name || name.length < 1 || /^[A-Ma-m][1-9][0-9]*$/.test(name) || name === "self" || name === "True" || name === "False" || name === "None") {
        return;
      }
      if (!seen.has(name)) {
        seen.set(name, { isSymbol: true, name, kind });
      }
    };

    const patterns = [
      { re: /\b[Bb][12]\(\s*(?:[Nn]")?([A-Za-z_][A-Za-z0-9_]*)"?\s*,/g, kind: "var" },
      { re: /\b[Dd]1\(\s*(?:[Nn]")?([A-Za-z_][A-Za-z0-9_]*)"?\s*,/g, kind: "var" },
      { re: /\b[Ii]2\(\s*(?:(?:[Nn]")?[A-Za-z_][A-Za-z0-9_.]*"?\s*,\s*)?(?:[Nn]")?([A-Za-z_][A-Za-z0-9_]*)"?\s*\)/g, kind: "var" },
      { re: /\b[Ee][15]\(\s*(?:[Nn]")?([A-Za-z_][A-Za-z0-9_]*)"?/g, kind: "fn" },
      { re: /\b[Mm]1\(\s*(?:[Nn]")?([A-Za-z_][A-Za-z0-9_]*)"?/g, kind: "cls" },
    ];
    for (const { re, kind } of patterns) {
      let m;
      while ((m = re.exec(source)) !== null) {
        addSym(m[1], kind);
      }
    }
    return Array.from(seen.values());
  }

  function scoreCommandMatch(cmd, rawQuery) {
    const q = rawQuery.trim();
    if (!q) return 1;
    const qUpper = q.toUpperCase();
    const qLower = q.toLowerCase();
    const id = cmd.id || "";
    const name = (cmd.name || "").toLowerCase();
    const desc = `${cmd.description || ""} ${cmd.summary || ""}`.toLowerCase();
    const tpl = getCommandTargetTemplate(cmd).toLowerCase();

    if (id === qUpper) return 1000;
    if (id.startsWith(qUpper)) return 850 - id.length;

    let score = 0;
    // Direct intent alias match (exact or prefix)
    for (const [alias, ids] of Object.entries(INTENT_ALIASES)) {
      if (alias === qLower || (qLower.length >= 2 && alias.startsWith(qLower))) {
        const idx = ids.indexOf(id);
        if (idx !== -1) {
          score = Math.max(score, (alias === qLower ? 760 : 640) - idx * 25);
        }
      }
    }

    if (name === qLower) score = Math.max(score, 720);
    else if (name.startsWith(qLower)) score = Math.max(score, 600);
    else if (name.includes(qLower)) score = Math.max(score, 460);

    if (tpl.includes(qLower)) score = Math.max(score, 340);
    if (desc.includes(qLower)) score = Math.max(score, 260);
    return score;
  }

  function findActiveCallContext(text, pos) {
    if (!text) return null;
    const stack = [];
    let inStr = false;
    let inComment = false;
    let i = 0;
    const limit = Math.min(pos, text.length);

    while (i < limit) {
      const ch = text[i];
      if (inComment) {
        if (ch === "\n") inComment = false;
        i += 1;
        continue;
      }
      if (inStr) {
        if (ch === "\\" && i + 1 < limit) {
          i += 2;
          continue;
        }
        if (ch === '"') inStr = false;
        i += 1;
        continue;
      }
      if (ch === "#") {
        inComment = true;
        i += 1;
        continue;
      }
      if ((ch === "N" || ch === "n") && text[i + 1] === '"') {
        inStr = true;
        i += 2;
        continue;
      }
      if (ch === "(") {
        // Look backwards for command ID immediately before '('
        let k = i - 1;
        while (k >= 0 && (text[k] === " " || text[k] === "\t")) k -= 1;
        let endId = k + 1;
        while (k >= 0 && /[A-Za-z0-9_]/.test(text[k])) k -= 1;
        const word = text.slice(k + 1, endId);
        const afterDot = k >= 0 && text[k] === ".";
        const isCmd = !afterDot && /^[A-Ma-m][1-9][0-9]*$/.test(word);
        stack.push({ commandId: isCmd ? word.toUpperCase() : null, argIndex: 0, openPos: i });
        i += 1;
        continue;
      }
      if (ch === "," && stack.length > 0) {
        stack[stack.length - 1].argIndex += 1;
        i += 1;
        continue;
      }
      if (ch === ")" && stack.length > 0) {
        stack.pop();
        i += 1;
        continue;
      }
      i += 1;
    }

    // Innermost active command call
    for (let s = stack.length - 1; s >= 0; s -= 1) {
      if (stack[s].commandId) {
        return stack[s];
      }
    }

    // Fallback: caret directly on/adjacent to a command ID token (not in string/comment)
    if (!inStr && !inComment) {
      let left = limit;
      while (left > 0 && /[A-Za-z0-9_]/.test(text[left - 1])) left -= 1;
      let right = limit;
      while (right < text.length && /[A-Za-z0-9_]/.test(text[right])) right += 1;
      const tok = text.slice(left, right);
      const afterDot = left > 0 && text[left - 1] === ".";
      if (!afterDot && /^[A-Ma-m][1-9][0-9]*$/.test(tok)) {
        return { commandId: tok.toUpperCase(), argIndex: -1, openPos: -1 };
      }
    }
    return null;
  }

  function detectEditorBlockContext(text, pos) {
    if (!text || !text.trim()) return "empty";
    const before = text.slice(0, Math.min(pos, text.length));
    const trimmedBefore = before.trimEnd();

    // Check enclosing open blocks { ... }
    const blockStack = [];
    let inStr = false;
    let inComment = false;
    let lastClosedCmd = null;
    for (let i = 0; i < before.length; i += 1) {
      const ch = before[i];
      if (inComment) {
        if (ch === "\n") inComment = false;
        continue;
      }
      if (inStr) {
        if (ch === "\\" && i + 1 < before.length) {
          i += 1;
          continue;
        }
        if (ch === '"') inStr = false;
        continue;
      }
      if (ch === "#") {
        inComment = true;
        continue;
      }
      if ((ch === "N" || ch === "n") && before[i + 1] === '"') {
        inStr = true;
        i += 1;
        continue;
      }
      if (ch === "{") {
        // Identify owning command on same line before '{'
        const lineStart = before.lastIndexOf("\n", i - 1) + 1;
        const header = before.slice(lineStart, i);
        const match = header.match(/\b([A-Ma-m][1-9][0-9]*)\b(?![^{]*\b[A-Ma-m][1-9][0-9]*\b)/);
        blockStack.push(match ? match[1].toUpperCase() : "BLOCK");
      } else if (ch === "}") {
        const popped = blockStack.pop();
        if (popped) lastClosedCmd = popped;
      }
    }

    // Immediately after closing a conditional or try block?
    if (trimmedBefore.endsWith("}")) {
      if (lastClosedCmd === "C1" || lastClosedCmd === "C2") return "after_if";
      if (lastClosedCmd === "I1" || lastClosedCmd === "I2") return "after_try";
    }

    const enclosing = blockStack.length ? blockStack[blockStack.length - 1] : null;
    if (enclosing === "M1") return "in_class";
    if (enclosing === "D1" || enclosing === "D2" || enclosing === "D3") return "in_loop";
    if (enclosing === "E1" || enclosing === "E5") return "in_func";
    return "general";
  }

  function getContextSuggestions(blockCtx, modeId) {
    const mode = normalizeModeId(modeId);
    const makeChip = (id, hintEn, hintDe, customSnippet = null, customDelta = null) => {
      const cmd = findCommandById(id);
      if (!cmd) return null;
      return {
        id: cmd.id,
        label: getLang() === "de" ? hintDe : hintEn,
        cmd,
        snippet: customSnippet,
        cursorDelta: customDelta,
      };
    };

    if (blockCtx === "after_if") {
      return {
        labelKey: "assist.labelNext",
        items: [
          makeChip("C2", "elif", "sonst wenn"),
          makeChip("C3", "else", "sonst"),
          makeChip("F1", "print", "ausgeben"),
          makeChip("B1", "variable", "Variable"),
        ].filter(Boolean),
      };
    }

    if (blockCtx === "after_try") {
      const items = [
        makeChip("I2", mode === "python" ? "except" : "catch", "Fehler fangen"),
        makeChip("I3", "finally", "immer (finally)"),
      ];
      if (mode === "python") {
        items.push(makeChip("I4", "else", "bei Erfolg"));
      }
      items.push(makeChip("F1", "print", "ausgeben"));
      return { labelKey: "assist.labelNext", items: items.filter(Boolean) };
    }

    if (blockCtx === "in_class") {
      const fieldCmd = mode === "java" ? "M5" : "M4";
      return {
        labelKey: "assist.labelInClass",
        items: [
          makeChip("E1", "method", "Methode"),
          makeChip(fieldCmd, "set field", "Feld setzen"),
          makeChip("E2", "return", "Rückgabe"),
          makeChip("F1", "print", "ausgeben"),
        ].filter(Boolean),
      };
    }

    if (blockCtx === "in_loop") {
      const breakId = mode === "java" ? "D5" : "D4";
      const contId = mode === "java" ? "D6" : "D5";
      return {
        labelKey: "assist.labelInLoop",
        items: [
          makeChip("C1", "if", "wenn"),
          makeChip("F1", "print", "ausgeben"),
          makeChip(breakId, "break", "abbrechen"),
          makeChip(contId, "continue", "weiter"),
        ].filter(Boolean),
      };
    }

    if (blockCtx === "in_func") {
      return {
        labelKey: "assist.labelInFunc",
        items: [
          makeChip("E2", "return", "Rückgabe"),
          makeChip("B1", "variable", "Variable"),
          makeChip("C1", "if", "wenn"),
          makeChip("D1", "loop", "Schleife"),
          makeChip("F1", "print", "ausgeben"),
        ].filter(Boolean),
      };
    }

    const labelKey = blockCtx === "empty" ? "assist.labelStart" : "assist.labelSuggest";
    return {
      labelKey,
      items: [
        makeChip("B1", "variable", "Variable", 'B1(x, 10)', 3),
        makeChip("F1", "print", "Ausgabe", 'F1(N"Hello")', 5),
        makeChip("C1", "if", "wenn"),
        makeChip("D1", "loop", "Schleife"),
        makeChip("E1", "function", "Funktion"),
        makeChip("M1", "class", "Klasse"),
        makeChip("G1", "list", "Liste"),
        makeChip("I1", "try", "try/catch"),
      ].filter(Boolean),
    };
  }

  function updateCodingAssist() {
    if (!dom.codingAssistContent || !dom.editorInput) return;
    if (!state.allCommands.length) return;

    const text = dom.editorInput.value;
    const pos = dom.editorInput.selectionStart || 0;
    const activeCall = findActiveCallContext(text, pos);
    const cmd = activeCall ? findCommandById(activeCall.commandId) : null;

    if (cmd) {
      state.activeAssistCommand = cmd;
      const params = Array.isArray(cmd.params) ? cmd.params : [];
      const argIdx = activeCall.argIndex;
      let activeParam = null;
      let activeParamIdx = -1;

      if (argIdx >= 0 && params.length > 0) {
        if (argIdx < params.length) {
          activeParam = params[argIdx];
          activeParamIdx = argIdx;
        } else if (params[params.length - 1].variadic) {
          activeParam = params[params.length - 1];
          activeParamIdx = params.length - 1;
        }
      }

      const paramsHtml = params
        .map((p, idx) => {
          const prefix = p.variadic ? "*" : "";
          const suffix = p.required === false ? "?" : "";
          const typeTag = p.param_type ? `: ${p.param_type}` : "";
          const cls = idx === activeParamIdx ? "assist-param is-active" : "assist-param";
          return `<span class="${cls}">${escapeHtml(`${prefix}${p.name}${suffix}${typeTag}`)}</span>`;
        })
        .join(", ");

      const blockMark = commandRequiresBlock(cmd) ? " { … }" : "";
      const sigHtml = `${escapeHtml(cmd.id)}(${paramsHtml})${blockMark}`;
      const descText = activeParam && activeParam.description
        ? `${activeParam.name}: ${activeParam.description}`
        : (cmd.summary || cmd.description || "");
      const targetTpl = getCommandTargetTemplate(cmd);

      let ruleHtml = "";
      if (activeParam) {
        if (activeParam.param_type === "number") {
          ruleHtml = `<span class="assist-sig-rule">${escapeHtml(t("assist.ruleNoNNumber"))}</span>`;
        } else if (activeParam.param_type === "identifier") {
          ruleHtml = `<span class="assist-sig-rule">${escapeHtml(t("assist.ruleIdent"))}</span>`;
        } else if (activeParam.param_type === "type_name") {
          ruleHtml = `<span class="assist-sig-rule">${escapeHtml(t("assist.ruleType"))}</span>`;
        }
      }

      dom.codingAssistContent.innerHTML = `
        <div class="assist-sig-wrap">
          <span class="assist-sig-badge">${escapeHtml(cmd.id)} · ${escapeHtml(cmd.name)}</span>
          <span class="assist-sig-code">${sigHtml}</span>
          ${ruleHtml}
          ${descText ? `<span class="assist-sig-desc" title="${escapeHtml(descText)}">${escapeHtml(descText)}</span>` : ""}
          ${targetTpl ? `<span class="assist-sig-target" title="${escapeHtml(targetTpl)}">→ ${escapeHtml(targetTpl)}</span>` : ""}
        </div>
      `;

      const hasEx = Boolean(getCommandExampleQodely(cmd));
      if (dom.btnAssistExample) dom.btnAssistExample.hidden = !hasEx;
      if (dom.btnAssistDocs) dom.btnAssistDocs.hidden = false;
      return;
    }

    // Outside a command call → show context-aware next-step suggestions
    state.activeAssistCommand = null;
    if (dom.btnAssistExample) dom.btnAssistExample.hidden = true;
    if (dom.btnAssistDocs) dom.btnAssistDocs.hidden = true;

    const blockCtx = detectEditorBlockContext(text, pos);
    const { labelKey, items } = getContextSuggestions(blockCtx, state.activeMode);
    const chipsHtml = items
      .map(
        (item, idx) => `
          <button type="button" class="assist-chip" data-assist-cmd="${escapeHtml(item.id)}" data-assist-idx="${idx}" title="${escapeHtml(item.cmd.signature || item.cmd.description || item.id)}">
            <span class="assist-chip-id">${escapeHtml(item.id)}</span>
            <span class="assist-chip-hint">${escapeHtml(item.label)}</span>
          </button>
        `
      )
      .join("");

    state._assistChipItems = items;
    dom.codingAssistContent.innerHTML = `
      <span class="assist-label">${escapeHtml(t(labelKey))}</span>
      ${chipsHtml}
    `;
  }

  function renderCodingHelpClasses() {
    if (!dom.codingHelpClasses) return;
    const classes = new Set();
    for (const cmd of state.allCommands) {
      const letter = getCommandClassLetter(cmd);
      if (letter) classes.add(letter);
    }
    const ordered = ["ALL", ...Array.from(classes).sort()];
    if (state.codingHelpClass !== "ALL" && !classes.has(state.codingHelpClass)) {
      state.codingHelpClass = "ALL";
    }
    dom.codingHelpClasses.innerHTML = ordered
      .map((cls) => {
        const label = cls === "ALL" ? t("assist.allClasses") : cls;
        const active = cls === state.codingHelpClass ? "is-active" : "";
        return `<button type="button" class="help-class-pill ${active}" data-help-class="${escapeHtml(cls)}">${escapeHtml(label)}</button>`;
      })
      .join("");
  }

  function renderCodingHelpList() {
    if (!dom.codingHelpList) return;
    const query = (state.codingHelpQuery || "").trim();
    let list = state.allCommands;

    if (state.codingHelpClass !== "ALL") {
      list = list.filter((c) => getCommandClassLetter(c) === state.codingHelpClass);
    }

    if (query) {
      list = list
        .map((c) => ({ cmd: c, score: scoreCommandMatch(c, query) }))
        .filter((x) => x.score > 0)
        .sort((a, b) => b.score - a.score)
        .map((x) => x.cmd);
    }

    const visible = list.slice(0, 36);
    if (!visible.length) {
      dom.codingHelpList.innerHTML = `<div class="help-empty-note">${escapeHtml(t("assist.noMatches", { q: query || state.codingHelpClass }))}</div>`;
      return;
    }

    dom.codingHelpList.innerHTML = visible
      .map((cmd) => {
        const tpl = getCommandTargetTemplate(cmd);
        const desc = cmd.summary || cmd.description || "";
        return `
          <button type="button" class="help-cmd-card" role="listitem" data-help-insert="${escapeHtml(cmd.id)}" title="${escapeHtml(desc)}">
            <div class="help-cmd-top">
              <span class="help-cmd-title">
                <span class="help-cmd-id">${escapeHtml(cmd.id)}</span>
                <span class="help-cmd-name">${escapeHtml(cmd.name)}</span>
              </span>
              <span class="help-cmd-insert">${escapeHtml(t("assist.insertBtn"))}</span>
            </div>
            <div class="help-cmd-sig">${escapeHtml(cmd.signature || cmd.id)}</div>
            <div class="help-cmd-desc">${escapeHtml(tpl ? `→ ${tpl}` : desc)}</div>
          </button>
        `;
      })
      .join("");
  }

  function toggleCodingHelpDrawer(forceState = null) {
    if (!dom.codingHelpDrawer) return;
    const nextOpen = forceState !== null ? Boolean(forceState) : !state.codingHelpOpen;
    state.codingHelpOpen = nextOpen;
    dom.codingHelpDrawer.hidden = !nextOpen;
    if (dom.btnToggleCodingHelp) {
      dom.btnToggleCodingHelp.setAttribute("aria-expanded", String(nextOpen));
      dom.btnToggleCodingHelp.classList.toggle("is-active", nextOpen);
    }
    if (nextOpen) {
      renderCodingHelpClasses();
      renderCodingHelpList();
      if (hasMotion()) {
        window.gsap.killTweensOf(dom.codingHelpDrawer);
        window.gsap.fromTo(
          dom.codingHelpDrawer,
          { opacity: 0, y: -6 },
          { opacity: 1, y: 0, duration: 0.22, ease: "power2.out", clearProps: "transform,opacity" }
        );
      }
      if (dom.codingHelpSearch) {
        dom.codingHelpSearch.focus();
        dom.codingHelpSearch.select();
      }
    }
  }

  // =========================================================================
  // Upgraded Autocomplete (Command IDs, EN/DE Intent Keywords & Local Symbols)
  // =========================================================================

  function closeAutocomplete() {
    state.autocomplete.open = false;
    state.autocomplete.items = [];
    if (hasMotion()) {
      window.gsap.killTweensOf(dom.acPopup);
    }
    dom.acPopup.hidden = true;
  }

  function renderAutocompleteDetail(item) {
    if (!dom.acDetail) return;
    if (!item || item.isSymbol) {
      dom.acDetail.hidden = true;
      dom.acDetail.innerHTML = "";
      return;
    }
    const tpl = getCommandTargetTemplate(item);
    const ex = getCommandExampleQodely(item);
    dom.acDetail.innerHTML = `
      <div class="ac-detail-top">
        <span class="ac-detail-sig">${escapeHtml(item.signature || item.id)}</span>
        ${tpl ? `<span class="ac-detail-target">→ ${escapeHtml(tpl)}</span>` : ""}
      </div>
      ${ex ? `<div class="ac-detail-example">${escapeHtml(t("ac.examplePrefix"))} ${escapeHtml(ex)}</div>` : ""}
    `;
    dom.acDetail.hidden = false;
  }

  function renderAutocompleteList() {
    const { items, selectedIndex } = state.autocomplete;
    dom.acList.innerHTML = items
      .map((item, idx) => {
        const selected = idx === selectedIndex ? "is-selected" : "";
        if (item.isSymbol) {
          const kindLabel = item.kind === "fn" ? "FN" : item.kind === "cls" ? "CLS" : "VAR";
          const descKey = item.kind === "fn" ? "ac.symbolFn" : item.kind === "cls" ? "ac.symbolCls" : "ac.symbolVar";
          return `
            <div class="ac-item ${selected}" role="option" aria-selected="${idx === selectedIndex}" data-ac-index="${idx}">
              <span class="ac-id is-symbol is-${escapeHtml(item.kind)}">${kindLabel}</span>
              <span class="ac-head">
                <span class="ac-name">${escapeHtml(item.name)}</span>
              </span>
              <span class="ac-desc">${escapeHtml(t(descKey))}</span>
            </div>
          `;
        }
        return `
          <div class="ac-item ${selected}" role="option" aria-selected="${idx === selectedIndex}" data-ac-index="${idx}">
            <span class="ac-id">${escapeHtml(item.id)}</span>
            <span class="ac-head">
              <span class="ac-name">${escapeHtml(item.name)}</span>
              <span class="ac-sig">${escapeHtml(item.signature || "")}</span>
            </span>
            <span class="ac-desc">${escapeHtml(item.summary || item.description || "")}</span>
          </div>
        `;
      })
      .join("");

    renderAutocompleteDetail(items[selectedIndex] || null);

    const selectedEl = dom.acList.querySelector(".ac-item.is-selected");
    if (selectedEl) {
      selectedEl.scrollIntoView({ block: "nearest" });
    }
  }

  function triggerAutocomplete(explicit = false) {
    if (!state.allCommands.length) return;
    const text = dom.editorInput.value;
    const pos = dom.editorInput.selectionStart || 0;
    if (pos !== dom.editorInput.selectionEnd) {
      closeAutocomplete();
      return;
    }
    if (isInsideStringOrComment(text, pos)) {
      closeAutocomplete();
      return;
    }

    let start = pos;
    while (start > 0 && /[A-Za-z0-9_]/.test(text[start - 1])) {
      start -= 1;
    }
    const token = text.slice(start, pos);

    const isCmdPrefix = /^[A-M][0-9]*$|^[a-m][1-9][0-9]*$/.test(token);
    const isWordPrefix = /^[a-zA-Z_][a-zA-Z0-9_]{1,}$/.test(token);

    if (!explicit && !isCmdPrefix && !isWordPrefix) {
      closeAutocomplete();
      return;
    }

    const qLower = token.toLowerCase();
    const activeCall = findActiveCallContext(text, pos);
    const insideCallArgs = Boolean(activeCall && activeCall.argIndex >= 0);

    let matches = [];
    if (!token) {
      // Explicit Ctrl+Space on empty token: show local symbols inside call args + top commands
      const localSyms = insideCallArgs ? extractLocalSymbols(text).slice(0, 6) : [];
      matches = [...localSyms, ...state.allCommands.slice(0, 24 - localSyms.length)];
    } else {
      const scoredCmds = [];
      for (const cmd of state.allCommands) {
        const score = scoreCommandMatch(cmd, token);
        if (score > 0 && (explicit || isCmdPrefix || score >= 460)) {
          scoredCmds.push({ item: cmd, score });
        }
      }

      const localSyms = extractLocalSymbols(text)
        .filter((s) => s.name.toLowerCase().startsWith(qLower) && s.name !== token)
        .map((s) => ({
          item: s,
          score: insideCallArgs ? 800 : 520,
        }));

      matches = [...scoredCmds, ...localSyms]
        .sort((a, b) => b.score - a.score)
        .slice(0, 24)
        .map((x) => x.item);
    }

    if (!matches.length) {
      closeAutocomplete();
      return;
    }

    const wasClosed = !state.autocomplete.open;
    state.autocomplete = {
      open: true,
      items: matches,
      selectedIndex: 0,
      startOffset: start,
      endOffset: pos,
    };

    renderAutocompleteList();
    dom.acPopup.hidden = false;

    const coords = computeCaretCoords(dom.editorInput, pos);
    const stageW = dom.editorStage.clientWidth;
    const stageH = dom.editorStage.clientHeight;
    const popupW = Math.min(440, stageW - 16);
    const popupH = dom.acPopup.offsetHeight || 260;

    const left = Math.max(8, Math.min(coords.left, stageW - popupW - 8));
    let top = coords.top + 4;
    if (top + popupH > stageH - 8) {
      top = Math.max(8, coords.top - popupH - 26);
    }

    dom.acPopup.style.left = `${left}px`;
    dom.acPopup.style.top = `${top}px`;

    if (wasClosed && hasMotion()) {
      window.gsap.killTweensOf(dom.acPopup);
      window.gsap.fromTo(
        dom.acPopup,
        { opacity: 0, scale: 0.95, y: -6 },
        { opacity: 1, scale: 1, y: 0, duration: 0.22, ease: "back.out(1.6)", clearProps: "transform,opacity" }
      );
    }
  }

  function applyAutocomplete(index) {
    const item = state.autocomplete.items[index];
    if (!item) return;

    const text = dom.editorInput.value;
    const { startOffset, endOffset } = state.autocomplete;

    let snippet = "";
    let cursorDelta = 0;
    if (item.isSymbol) {
      snippet = item.name;
      cursorDelta = snippet.length;
    } else {
      const lineStart = text.lastIndexOf("\n", startOffset - 1) + 1;
      const indentMatch = text.slice(lineStart, startOffset).match(/^[ \t]*/);
      const indent = indentMatch ? indentMatch[0] : "";
      ({ snippet, cursorDelta } = buildCommandSnippet(item, indent));
    }

    const updated = text.slice(0, startOffset) + snippet + text.slice(endOffset);
    dom.editorInput.value = updated;
    const newPos = startOffset + cursorDelta;
    dom.editorInput.focus();
    dom.editorInput.setSelectionRange(newPos, newPos);

    closeAutocomplete();
    syncEditorOverlay();
    updateCodingAssist();
    scheduleAutoTranspile();
    scheduleDraftSave();
  }

  // =========================================================================
  // Deterministic Diagnostic Quick-Fixes (Self-Programming Error Help)
  // =========================================================================

  function normalizeBareStringsToN(expr) {
    if (!expr) return "";
    let out = "";
    let i = 0;
    while (i < expr.length) {
      const ch = expr[i];
      if ((ch === "N" || ch === "n") && expr[i + 1] === '"') {
        let j = i + 2;
        while (j < expr.length) {
          if (expr[j] === "\\" && j + 1 < expr.length) { j += 2; continue; }
          if (expr[j] === '"') { j += 1; break; }
          j += 1;
        }
        out += expr.slice(i, j);
        i = j;
        continue;
      }
      if (ch === '"' || ch === "'") {
        const quote = ch;
        let j = i + 1;
        let body = "";
        while (j < expr.length) {
          if (expr[j] === "\\" && j + 1 < expr.length) {
            body += expr.slice(j, j + 2);
            j += 2;
            continue;
          }
          if (expr[j] === quote) {
            j += 1;
            break;
          }
          body += expr[j] === '"' ? '\\"' : expr[j];
          j += 1;
        }
        out += `N"${body}"`;
        i = j;
        continue;
      }
      out += ch;
      i += 1;
    }
    return out;
  }

  const RAW_KEYWORD_MAP = {
    print: { cmd: "F1", wrap: (rest) => (rest ? `F1(${normalizeBareStringsToN(rest)})` : "F1()") },
    console: { cmd: "F1", wrap: (rest) => {
      const m = rest.match(/^\.log\((.*)\);?$/);
      return m ? `F1(${normalizeBareStringsToN(m[1].trim())})` : "F1()";
    }},
    if: { cmd: "C1", wrap: (rest) => `C1(${normalizeBareStringsToN(rest) || "cond"}) {\n    \n}` },
    elif: { cmd: "C2", wrap: (rest) => `C2(${normalizeBareStringsToN(rest) || "cond"}) {\n    \n}` },
    else: { cmd: "C3", wrap: () => "C3 {\n    \n}" },
    for: { cmd: "D1", wrap: () => "D1(i, D3(5)) {\n    \n}" },
    while: { cmd: "D2", wrap: (rest) => `D2(${normalizeBareStringsToN(rest) || "cond"}) {\n    \n}` },
    def: { cmd: "E1", wrap: (rest) => {
      const m = rest.match(/^([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)/);
      if (m) {
        const params = m[2].split(",").map((s) => s.trim()).filter(Boolean);
        return `E1(${[m[1], ...params].join(", ")}) {\n    \n}`;
      }
      return "E1(name) {\n    \n}";
    }},
    function: { cmd: "E1", wrap: (rest) => {
      const m = rest.match(/^([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)/);
      if (m) {
        const params = m[2].split(",").map((s) => s.trim()).filter(Boolean);
        return `E1(${[m[1], ...params].join(", ")}) {\n    \n}`;
      }
      return "E1(name) {\n    \n}";
    }},
    return: { cmd: "E2", wrap: (rest) => (rest ? `E2(${normalizeBareStringsToN(rest)})` : "E2()") },
    class: { cmd: "M1", wrap: (rest) => {
      const m = rest.match(/^([A-Za-z_][A-Za-z0-9_]*)(?:\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)|\s+extends\s+([A-Za-z_][A-Za-z0-9_]*))?/);
      if (m) {
        const base = m[2] || m[3];
        return base ? `M1(${m[1]}, ${base}) {\n    \n}` : `M1(${m[1]}) {\n    \n}`;
      }
      return "M1(MyClass) {\n    \n}";
    }},
    try: { cmd: "I1", wrap: () => "I1 {\n    \n}" },
    except: { cmd: "I2", wrap: () => "I2(Exception, e) {\n    \n}" },
    catch: { cmd: "I2", wrap: () => "I2(e) {\n    \n}" },
    finally: { cmd: "I4", wrap: () => "I4 {\n    \n}" },
  };

  function getLineOffsets(source, lineNum) {
    const lines = source.split("\n");
    const safeIdx = Math.max(0, Math.min((lineNum || 1) - 1, lines.length - 1));
    let start = 0;
    for (let i = 0; i < safeIdx; i += 1) {
      start += lines[i].length + 1;
    }
    return { start, end: start + lines[safeIdx].length, lineText: lines[safeIdx] };
  }

  function computeQuickFixesForDiagnostic(diag, source, modeId) {
    if (!diag || !source) return [];
    const fixes = [];
    const { start: lineStart, end: lineEnd, lineText } = getLineOffsets(source, diag.line);
    const colStart = Math.max(0, (diag.column || 1) - 1);
    const sliceFromCol = lineText.slice(colStart);
    const trimmedLine = lineText.trim();
    const indentMatch = lineText.match(/^[ \t]*/);
    const indent = indentMatch ? indentMatch[0] : "";

    // 1. Raw assignment `x = expr` or `let/const/var x = expr` (triggers LEX010 on '=' or PAR001/LEX001)
    if (diag.code === "LEX010" || diag.code === "PAR001" || diag.code === "LEX001") {
      const assignMatch = trimmedLine.match(/^(?:(let|const|var)\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?);?$/);
      if (assignMatch && !/^[A-Ma-m][1-9][0-9]*$/.test(assignMatch[2])) {
        const declKw = (assignMatch[1] || "").toLowerCase();
        const varName = assignMatch[2];
        const rhs = normalizeBareStringsToN(assignMatch[3].trim());
        const targetCmd = declKw === "const" && normalizeModeId(modeId) !== "python" ? "B2" : "B1";
        if (findCommandById(targetCmd)) {
          fixes.push({
            label: t("quickfix.assignToB1", { cmd: targetCmd, name: varName }),
            replaceStart: lineStart,
            replaceEnd: lineEnd,
            replacement: `${indent}${targetCmd}(${varName}, ${rhs})`,
          });
        }
      }
    }

    // 2. Raw Python/JS/Java keyword typed at statement start (PAR001, LEX010 on ':', or LEX001 inside print("..."))
    if (diag.code === "PAR001" || diag.code === "LEX010" || diag.code === "LEX001") {
      const kwMatch = trimmedLine.match(/^([a-z]+)\b(.*)$/);
      if (kwMatch) {
        const kw = kwMatch[1].toLowerCase();
        const entry = RAW_KEYWORD_MAP[kw];
        if (entry) {
          let targetCmd = entry.cmd;
          if (kw === "finally" && normalizeModeId(modeId) !== "python") targetCmd = "I3";
          if (findCommandById(targetCmd)) {
            let restClean = kwMatch[2].trim().replace(/;$/, "").replace(/:$/, "").trim();
            if (kw === "print" || kw === "if" || kw === "elif" || kw === "while") {
              restClean = restClean.replace(/^\((.*)\)$/, "$1").trim();
            }
            const replaced = entry
              .wrap(restClean)
              .replace(/^I4\b/, targetCmd)
              .split("\n")
              .map((l) => `${indent}${l}`)
              .join("\n");
            fixes.push({
              label: t("quickfix.replaceKeyword", { cmd: targetCmd, kw }),
              replaceStart: lineStart,
              replaceEnd: lineEnd,
              replacement: replaced,
            });
          }
        }
      }
    }

    // 3. LEX001: Raw string literal "..." or '...' missing the mandatory N prefix
    if (diag.code === "LEX001") {
      const rawStr = sliceFromCol.match(/^"((?:\\.|[^"\\])*)"|^'((?:\\.|[^'\\])*)'/);
      if (rawStr) {
        const inner = (rawStr[1] !== undefined ? rawStr[1] : rawStr[2]).replace(/(?<!\\)"/g, '\\"');
        const preview = inner.length > 18 ? `${inner.slice(0, 18)}…` : inner;
        fixes.push({
          label: t("quickfix.addNPrefix", { val: preview }),
          replaceStart: lineStart + colStart,
          replaceEnd: lineStart + colStart + rawStr[0].length,
          replacement: `N"${inner}"`,
        });
      }
    }

    // 4. VAL004: N"123" / n"123" used where a direct number is required
    if (diag.code === "VAL004" || (diag.message || "").includes('N"..."')) {
      const numLitMatch = sliceFromCol.match(/^[Nn]"(-?[0-9]+(?:\.[0-9]+)?)"/);
      if (numLitMatch) {
        const val = numLitMatch[1];
        fixes.push({
          label: t("quickfix.unwrapNumber", { val }),
          replaceStart: lineStart + colStart,
          replaceEnd: lineStart + colStart + numLitMatch[0].length,
          replacement: val,
        });
      }
    }

    // 5. Missing closing '}' (PAR003) or ')' (PAR006)
    if (diag.code === "PAR003" || (diag.message || "").includes("'}'")) {
      fixes.push({
        label: t("quickfix.addCloseBrace"),
        replaceStart: source.length,
        replaceEnd: source.length,
        replacement: source.endsWith("\n") ? "}\n" : "\n}\n",
      });
    } else if (diag.code === "PAR006" || (diag.message || "").includes("')'")) {
      fixes.push({
        label: t("quickfix.addCloseParen"),
        replaceStart: lineEnd,
        replaceEnd: lineEnd,
        replacement: ")",
      });
    }

    // 6. Missing required code block { ... }
    if ((diag.code === "VAL003" || diag.code === "VAL005") && (diag.message || "").includes("{")) {
      const pad = " ".repeat(state.prefs.tabSize);
      fixes.push({
        label: t("quickfix.addBlock"),
        replaceStart: lineEnd,
        replaceEnd: lineEnd,
        replacement: ` {\n${indent}${pad}\n${indent}}`,
      });
    }

    // 7. Unknown command ID (VAL001): suggest valid commands in same class matching statement/expression role
    if (diag.code === "VAL001") {
      const idMatch = sliceFromCol.match(/^([A-Ma-m][1-9][0-9]*)/);
      if (idMatch) {
        const badId = idMatch[1];
        const clsLetter = badId[0].toUpperCase();
        const inExprPos = Boolean(findActiveCallContext(source, lineStart + colStart)?.argIndex >= 0);
        const sameClass = state.allCommands.filter((c) => getCommandClassLetter(c) === clsLetter);
        const roleMatched = sameClass.filter((c) => {
          const r = (c.role || "").toLowerCase();
          if (!r || r === "both") return true;
          return inExprPos ? r === "expression" : r === "statement";
        });
        const candidates = (roleMatched.length ? roleMatched : sameClass).slice(0, 3);
        for (const cand of candidates) {
          fixes.push({
            label: t("quickfix.suggestCmd", { cmd: cand.id, name: cand.name }),
            replaceStart: lineStart + colStart,
            replaceEnd: lineStart + colStart + badId.length,
            replacement: cand.id,
          });
        }
      }
    }

    return fixes;
  }

  function applyQuickFix(fix) {
    if (!fix || !dom.editorInput) return;
    const text = dom.editorInput.value;
    const start = Math.max(0, Math.min(fix.replaceStart, text.length));
    const end = Math.max(start, Math.min(fix.replaceEnd, text.length));
    const updated = text.slice(0, start) + fix.replacement + text.slice(end);
    dom.editorInput.value = updated;
    const caret = start + fix.replacement.length;
    dom.editorInput.focus();
    dom.editorInput.setSelectionRange(caret, caret);
    syncEditorOverlay();
    updateCodingAssist();
    scheduleDraftSave();
    showToast(t("quickfix.appliedToast", { label: fix.label }));
    transpileSource({ silent: true, switchToErrors: false });
  }

  // =========================================================================
  // Transpile, Validate, Sandbox & Export (Python, JavaScript & Java)
  // =========================================================================

  function renderDiagnostics(diagnostics) {
    state.lastDiagnostics = diagnostics || [];
    state.lastQuickFixes = [];
    const errors = state.lastDiagnostics.filter((d) => d.severity === "error");
    const warnings = state.lastDiagnostics.filter((d) => d.severity === "warning");

    dom.diagCountBadge.textContent = String(state.lastDiagnostics.length);
    if (errors.length > 0) {
      dom.diagCountBadge.className = "count-badge is-err tabular-num";
    } else if (warnings.length > 0) {
      dom.diagCountBadge.className = "count-badge is-warn tabular-num";
    } else {
      dom.diagCountBadge.className = "count-badge is-neutral tabular-num";
    }

    if (state.lastDiagnostics.length === 0) {
      dom.diagnosticsEmpty.hidden = false;
      dom.diagnosticsList.hidden = true;
      dom.diagnosticsList.innerHTML = "";
      dom.workspaceErrorBar.hidden = true;
      if (dom.btnErrorQuickfix) dom.btnErrorQuickfix.hidden = true;
    } else {
      dom.diagnosticsEmpty.hidden = true;
      dom.diagnosticsList.hidden = false;
      const src = dom.editorInput ? dom.editorInput.value : "";
      let firstFixIndex = -1;

      dom.diagnosticsList.innerHTML = state.lastDiagnostics
        .map((d, idx) => {
          const sevClass = d.severity === "error" ? "is-error" : "is-warning";
          const sevLabel = d.severity === "error" ? t("diag.sevError") : t("diag.sevWarning");
          const hintHtml = d.hint
            ? `<div class="diag-hint">${escapeHtml(t("diag.hintPrefix"))} ${escapeHtml(d.hint)}</div>`
            : "";
          const fixes = computeQuickFixesForDiagnostic(d, src, state.activeMode);
          let fixHtml = "";
          if (fixes.length) {
            const buttons = fixes
              .map((fix) => {
                const qfIdx = state.lastQuickFixes.length;
                state.lastQuickFixes.push(fix);
                if (firstFixIndex === -1 && d.severity === "error") firstFixIndex = qfIdx;
                return `<button type="button" class="diag-quickfix-btn" data-quickfix-index="${qfIdx}">${escapeHtml(t("quickfix.applyPrefix"))} ${escapeHtml(fix.label)}</button>`;
              })
              .join("");
            fixHtml = `<div class="diag-quickfix-row">${buttons}</div>`;
          }
          return `
            <li class="diag-item" data-diag-index="${idx}" tabindex="0" title="${escapeHtml(t("diag.jumpTitle", { line: d.line, col: d.column }))}">
              <div class="diag-head">
                <span class="diag-sev ${sevClass}">${sevLabel}</span>
                <span class="diag-code">${escapeHtml(d.code)}</span>
                <span class="diag-pos">${escapeHtml(t("diag.pos", { line: d.line, col: d.column }))}</span>
              </div>
              <div class="diag-msg">${escapeHtml(d.message)}</div>
              ${hintHtml}
              ${fixHtml}
            </li>
          `;
        })
        .join("");

      if (errors.length > 0) {
        dom.errorBarSummary.textContent = t("diag.summary", {
          count: errors.length,
          line: errors[0].line,
          col: errors[0].column,
        });
        if (dom.btnErrorQuickfix) {
          if (firstFixIndex !== -1) {
            const firstFix = state.lastQuickFixes[firstFixIndex];
            dom.btnErrorQuickfix.textContent = `${t("quickfix.applyPrefix")} ${firstFix.label}`;
            dom.btnErrorQuickfix.dataset.quickfixIndex = String(firstFixIndex);
            dom.btnErrorQuickfix.hidden = false;
          } else {
            dom.btnErrorQuickfix.hidden = true;
          }
        }
        dom.workspaceErrorBar.hidden = false;
      } else {
        dom.workspaceErrorBar.hidden = true;
        if (dom.btnErrorQuickfix) dom.btnErrorQuickfix.hidden = true;
      }
    }

    renderGutter();
  }

  function renderPythonOutput(targetCode, modeId = state.activeMode) {
    state.lastPythonCode = targetCode;
    updateCompressionMeter(dom.editorInput.value, targetCode);

    if (targetCode === null || targetCode === undefined) {
      dom.pythonCodeWrap.hidden = true;
      dom.pythonEmptyState.hidden = false;
      dom.pythonOutputCode.innerHTML = "";
      dom.pythonGutter.innerHTML = "";
      return;
    }

    dom.pythonEmptyState.hidden = true;
    dom.pythonCodeWrap.hidden = false;
    const lines = targetCode.split("\n");
    dom.pythonGutter.innerHTML = lines.map((_, idx) => `<div>${idx + 1}</div>`).join("");
    dom.pythonOutputCode.innerHTML = highlightTargetCode(targetCode, modeId);
  }

  function renderTranspilePillFromState({ animate = false } = {}) {
    const p = state.lastTranspilePill;
    let text;
    if (p.key === "status.validWithWarn") {
      const prefix = t(p.vars.prefixKey || "status.validPy");
      text = t("status.validWithWarn", { prefix, n: p.vars.n });
    } else {
      text = t(p.key, p.vars || {});
    }
    dom.transpileStatusPill.textContent = text;
    dom.transpileStatusPill.className = `status-pill is-${p.kind}`;
    if (animate && hasMotion()) {
      window.gsap.fromTo(
        dom.transpileStatusPill,
        { scale: 0.9 },
        { scale: 1, duration: 0.24, ease: "back.out(1.6)", overwrite: "auto", clearProps: "transform" }
      );
    }
  }

  function setTranspilePill(key, kind, vars = {}) {
    state.lastTranspilePill = { key, vars, kind };
    renderTranspilePillFromState({ animate: true });
  }

  async function transpileSource({ silent = false, switchToErrors = false, recordHistory = false } = {}) {
    const source = dom.editorInput.value;
    const modeId = state.activeMode;
    try {
      const result = await apiRequest("/api/transpile", {
        method: "POST",
        body: JSON.stringify({ source, mode: modeId }),
      });
      if (modeId !== state.activeMode) return null;

      state.lastTranspileOk = Boolean(result.ok);
      renderDiagnostics(result.diagnostics || []);
      const targetCode = extractTargetCode(result, modeId);
      renderPythonOutput(result.ok ? targetCode : null, modeId);

      if (result.ok) {
        const warnCount = (result.warnings || []).length;
        const prefixKey =
          modeId === "javascript"
            ? "status.validJs"
            : modeId === "java"
              ? "status.validJava"
              : "status.validPy";
        if (warnCount > 0) {
          setTranspilePill("status.validWithWarn", "warn", { prefixKey, n: warnCount });
        } else {
          setTranspilePill(prefixKey, "ok");
        }
        playOutputCardPulse();
        if (recordHistory && source.trim()) {
          autoSaveActiveChat({
            immediate: true,
            origin: "human",
            forceOutputCode: targetCode || "",
          });
        }
      } else {
        const errCount = (result.diagnostics || []).filter((d) => d.severity === "error").length;
        setTranspilePill("status.errorCount", "err", { n: errCount });
        if (switchToErrors) {
          switchOutputTab("diagnostics");
        }
      }
      return result;
    } catch (err) {
      state.lastTranspileOk = false;
      setTranspilePill("status.error", "err");
      if (!silent) showToast(t("status.transpileFailed", { err: err.message }));
      return null;
    }
  }

  async function validateSource() {
    const source = dom.editorInput.value;
    const modeId = state.activeMode;
    try {
      const result = await apiRequest("/api/validate", {
        method: "POST",
        body: JSON.stringify({ source, mode: modeId }),
      });
      if (modeId !== state.activeMode) return;
      renderDiagnostics(result.diagnostics || []);
      if (result.ok) {
        setTranspilePill("status.syntaxValid", "ok");
        showToast(t("status.validatePassed", { name: getModeMeta(modeId).name }));
      } else {
        const errCount = (result.diagnostics || []).filter((d) => d.severity === "error").length;
        setTranspilePill("status.errorCount", "err", { n: errCount });
        switchOutputTab("diagnostics");
      }
    } catch (err) {
      showToast(t("status.validateFailed", { err: err.message }));
    }
  }

  function renderSandboxResult(sb) {
    if (!sb) return;
    state.lastSandboxResult = sb;
    dom.sandboxEmptyState.hidden = true;
    dom.sandboxResultWrap.hidden = false;

    if (sb.blocked) {
      dom.sandboxStatusPill.textContent = t("sandbox.pillBlocked");
      dom.sandboxStatusPill.className = "status-pill is-err";
    } else if (sb.timed_out) {
      dom.sandboxStatusPill.textContent = t("sandbox.pillTimeout");
      dom.sandboxStatusPill.className = "status-pill is-warn";
    } else if (sb.ok) {
      dom.sandboxStatusPill.textContent = t("sandbox.pillOk");
      dom.sandboxStatusPill.className = "status-pill is-ok";
    } else {
      dom.sandboxStatusPill.textContent = t("sandbox.pillRuntimeErr");
      dom.sandboxStatusPill.className = "status-pill is-err";
    }

    dom.sandboxExitCode.textContent = t("sandbox.exitCode", { code: sb.exit_code });
    dom.sandboxDuration.textContent = t("sandbox.duration", { ms: sb.duration_ms });

    const findings = sb.findings || [];
    if (sb.blocked || findings.length > 0) {
      dom.sandboxSecurityAlert.hidden = false;
      dom.sandboxFindingsList.innerHTML = findings.length
        ? findings
            .map((f) => `<li><strong>[${escapeHtml(f.code)}]</strong> ${escapeHtml(f.message)}</li>`)
            .join("")
        : `<li>${escapeHtml(sb.stderr || t("sandbox.blockedFallback"))}</li>`;
    } else {
      dom.sandboxSecurityAlert.hidden = true;
      dom.sandboxFindingsList.innerHTML = "";
    }

    dom.sandboxStdout.textContent = sb.stdout || t("sandbox.noStdout");
    dom.sandboxStderr.textContent = sb.stderr || t("sandbox.noStderr");
  }

  async function runInSandbox() {
    if (!getModeMeta().sandboxSupported) {
      showToast(t("sandbox.onlyPython"));
      return;
    }

    const source = dom.editorInput.value;
    dom.btnRun.disabled = true;
    dom.btnRunPanel.disabled = true;
    setTranspilePill("status.sandboxRunning", "idle");

    try {
      const result = await apiRequest("/api/run", {
        method: "POST",
        body: JSON.stringify({
          source,
          stdin: dom.sandboxStdin.value || "",
          allow_file_ops: dom.sandboxAllowFiles.checked,
          mode: state.activeMode,
        }),
      });

      const tr = result.transpile;
      const runMode = result.mode || state.activeMode;
      renderDiagnostics((tr && tr.diagnostics) || []);
      const targetCode = tr && tr.ok ? extractTargetCode(tr, runMode) : null;
      renderPythonOutput(targetCode, runMode);

      if (!tr || !tr.ok || !result.sandbox) {
        setTranspilePill("status.transpileError", "err");
        switchOutputTab("diagnostics");
        showToast(t("sandbox.abortedErrors"));
        return;
      }

      const sb = result.sandbox;
      renderSandboxResult(sb);

      if (sb.blocked) {
        setTranspilePill("status.sandboxBlocked", "err");
      } else if (sb.timed_out) {
        setTranspilePill("status.timeout", "warn");
      } else if (sb.ok) {
        setTranspilePill("status.runOk", "ok");
      } else {
        setTranspilePill("status.runtimeError", "err");
      }

      switchOutputTab("sandbox");
    } catch (err) {
      setTranspilePill("status.error", "err");
      showToast(t("sandbox.errToast", { err: err.message }));
    } finally {
      const canRun = getModeMeta().sandboxSupported;
      dom.btnRun.disabled = !canRun;
      dom.btnRunPanel.disabled = !canRun;
    }
  }

  async function exportToServer() {
    const filename = dom.exportFilename.value.trim();
    if (!filename) {
      setInlineFeedback(dom.exportFeedback, t("export.invalidFilename"), "err");
      return;
    }

    const modeMeta = getModeMeta();
    const overwrite = !dom.exportProtect.checked;
    try {
      const result = await apiRequest("/api/export", {
        method: "POST",
        body: JSON.stringify({
          source: dom.editorInput.value,
          filename,
          overwrite,
          mode: state.activeMode,
        }),
      });

      if (result.transpile) {
        renderDiagnostics(result.transpile.diagnostics || []);
        renderPythonOutput(
          result.transpile.ok ? extractTargetCode(result.transpile, state.activeMode) : null,
          state.activeMode
        );
      }

      if (result.ok && result.export && result.export.ok) {
        setInlineFeedback(
          dom.exportFeedback,
          t("export.exported", { path: result.export.path, bytes: result.export.bytes_written }),
          "ok"
        );
        showToast(t("export.exportedToast", { name: modeMeta.name, ext: modeMeta.ext }));
      } else {
        const msg = (result.export && result.export.error) || t("export.failed");
        setInlineFeedback(dom.exportFeedback, msg, "err");
      }
    } catch (err) {
      setInlineFeedback(dom.exportFeedback, t("export.failedDetail", { err: err.message }), "err");
    }
  }

  async function downloadTargetFile() {
    const modeMeta = getModeMeta();
    const tr = await transpileSource({ silent: false, switchToErrors: true });
    const targetCode = extractTargetCode(tr, state.activeMode);
    if (!tr || !tr.ok || targetCode === null) {
      setInlineFeedback(dom.exportFeedback, t("export.downloadAborted"), "err");
      return;
    }

    let filename = (dom.exportFilename.value || modeMeta.defaultFile).trim();
    if (!filename.endsWith(modeMeta.ext)) {
      filename = filename.replace(/\.(py|js|java)$/i, "") + modeMeta.ext;
    }
    const content = targetCode.endsWith("\n") ? targetCode : `${targetCode}\n`;
    const blob = new Blob([content], { type: modeMeta.mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    setInlineFeedback(dom.exportFeedback, t("export.downloadStarted", { filename }), "ok");
  }

  function scheduleAutoTranspile() {
    if (!state.prefs.autoTranspile) return;
    clearTimeout(state.autoTranspileTimer);
    state.autoTranspileTimer = setTimeout(() => {
      transpileSource({ silent: true, switchToErrors: false });
    }, 260);
  }

  function loadCodeIntoEditor(code, { switchToWorkspace = true, label = "", isExample = false, saveDraft = false, recordHistory = false, origin = "human" } = {}) {
    dom.editorInput.value = code;
    dom.editorInput.setSelectionRange(0, 0);
    dom.editorInput.scrollTop = 0;
    state.lastLoadedExampleSource = isExample ? code.trim() : null;
    if (switchToWorkspace) {
      switchView("workspace");
      switchOutputTab("python");
    }
    syncEditorOverlay();
    transpileSource({ silent: false, switchToErrors: false, recordHistory: false }).then((res) => {
      if ((recordHistory || saveDraft) && code.trim()) {
        const outCode = res && res.ok ? extractTargetCode(res, state.activeMode) || "" : "";
        autoSaveActiveChat({
          immediate: true,
          origin,
          forceOutputCode: outCode,
        });
      }
    });
    if (label) showToast(label);
  }

  // =========================================================================
  // Target Language Mode Switcher (Python <-> JavaScript <-> Java)
  // =========================================================================

  function syncModeUi({ syncIndicators = true } = {}) {
    const meta = getModeMeta();

    if (dom.outputExtBadge) dom.outputExtBadge.textContent = meta.extUpper;
    if (dom.navWorkspaceSub) dom.navWorkspaceSub.textContent = `.QC → ${meta.extUpper}`;

    if (dom.outTabPython) dom.outTabPython.textContent = meta.tabLabel;
    if (dom.outputEmptyTitle) {
      dom.outputEmptyTitle.textContent = t("output.emptyTitle", { name: meta.name });
    }
    if (dom.outputEmptyDesc) {
      dom.outputEmptyDesc.textContent = t("output.emptyDesc");
    }

    dom.btnTranspile.title = t("workspace.transpileTitle", { name: meta.name });
    dom.btnToggleExport.textContent = meta.exportBtn;
    dom.btnToggleExport.title = t("mode.exportTitle", { name: meta.name, ext: meta.ext });
    dom.btnExportDownload.textContent = meta.downloadBtn;
    dom.btnCopyPython.title = t("output.copyTitle", { name: meta.name });
    dom.exportFilename.placeholder = meta.defaultFile;

    const curFile = dom.exportFilename.value.trim();
    if (!dom.exportFilename.dataset.userEdited || /\.(py|js|java)$/i.test(curFile)) {
      dom.exportFilename.value = computeFilenameForMode(
        curFile || state.prefs.defaultFilename || meta.defaultFile,
        state.activeMode
      );
    }

    // Sandbox controls & labels dynamically reflect active mode (Python, JavaScript, Java)
    const canRun = meta.sandboxSupported;
    dom.btnRun.disabled = !canRun;
    dom.btnRun.setAttribute("aria-disabled", String(!canRun));
    dom.btnRun.title = canRun
      ? t("workspace.runSandboxTitle", { name: meta.name })
      : t("workspace.runSandboxDisabled", { name: meta.name });

    dom.btnRunPanel.disabled = !canRun;
    dom.btnRunPanel.setAttribute("aria-disabled", String(!canRun));
    dom.btnRunPanel.title = canRun
      ? t("workspace.runPanelTitle", { name: meta.name })
      : t("workspace.runSandboxDisabled", { name: meta.name });

    if (dom.sandboxStdin) {
      dom.sandboxStdin.placeholder = t("sandbox.stdinPlaceholder", { name: meta.name });
    }
    if (dom.sandboxEmptyTitle) {
      dom.sandboxEmptyTitle.textContent = t("sandbox.emptyTitle", { name: meta.name });
    }
    if (dom.sandboxEmptyDesc) {
      dom.sandboxEmptyDesc.textContent = t("sandbox.emptyDesc", { name: meta.name });
    }

    if (dom.sandboxModeNotice) {
      dom.sandboxModeNotice.hidden = canRun;
      if (!canRun) {
        dom.sandboxModeNotice.innerHTML =
          meta.id === "java" ? t("sandbox.javaNotice") : t("sandbox.jsNotice");
      }
    }

    // AI Mode Target Badge & Composer Hint
    if (dom.aiTargetModeBadge) {
      dom.aiTargetModeBadge.textContent = t("ai.targetBadge", { name: meta.name, ext: meta.ext });
      const badgeTone =
        meta.id === "javascript" ? "is-warn" : meta.id === "java" ? "is-info" : "is-ok";
      dom.aiTargetModeBadge.className = `status-pill ${badgeTone}`;
    }
    if (dom.aiComposerHint) {
      dom.aiComposerHint.textContent = t("ai.composerHint", { name: meta.name });
    }

    // Docs & Info Labels
    if (dom.docsPageHeading) dom.docsPageHeading.textContent = meta.docsHeading;
    if (dom.infoActiveMode) dom.infoActiveMode.textContent = `${meta.name} (${meta.id})`;
    if (dom.infoCommandCountLabel) {
      dom.infoCommandCountLabel.textContent = t("info.commandCountLabel", { name: meta.name });
    }

    if (syncIndicators) {
      requestAnimationFrame(() => syncAllSlidingIndicators(true));
    }
  }

  async function switchLanguageMode(modeId, { animatePill = true, preserveEditor = false, skipAutoSave = false } = {}) {
    const modeObj = state.modes.find((m) => m.id === modeId);
    if (state.modes.length > 0 && (!modeObj || !modeObj.implemented)) return;
    if (state.activeMode === modeId) return;

    const seq = ++state.modeSwitchSeq;
    const prevEditorTrimmed = dom.editorInput.value.trim();
    const shouldLoadModeExample =
      !preserveEditor &&
      (!prevEditorTrimmed ||
        (state.lastLoadedExampleSource !== null && prevEditorTrimmed === state.lastLoadedExampleSource));

    state.activeMode = modeId;

    const track = $("mode-active-track");
    const pill = $("mode-sliding-pill");
    let activeChip = null;
    if (track) {
      track.querySelectorAll(".mode-chip.is-implemented").forEach((chip) => {
        const active = chip.dataset.mode === modeId;
        chip.classList.toggle("is-active", active);
        chip.setAttribute("aria-pressed", String(active));
        if (active) activeChip = chip;
      });
      if (animatePill) {
        positionSlidingIndicator(track, pill, activeChip, {
          immediate: false,
          insetX: 0,
          duration: 0.32,
          ease: "back.out(1.2)",
        });
      }
    }

    if (dom.paneOutput) {
      triggerAeroLensSweep(dom.paneOutput, { duration: 0.52, pulse: true });
    }

    closeAutocomplete();
    syncModeUi({ syncIndicators: false });
    schedulePrefsSync();

    const langParam = encodeURIComponent(getLang());
    const [docs, examplesPayload] = await Promise.all([
      apiRequest(`/api/docs/commands?mode=${encodeURIComponent(modeId)}&lang=${langParam}`).catch(() => null),
      apiRequest(`/api/examples?mode=${encodeURIComponent(modeId)}&lang=${langParam}`).catch(() => null),
    ]);

    if (seq !== state.modeSwitchSeq) return;

    if (docs) {
      applyRegistryDocs(docs);
    }

    if (examplesPayload && Array.isArray(examplesPayload.examples)) {
      renderExamplesDropdown(examplesPayload.examples);
      if (shouldLoadModeExample && examplesPayload.examples.length > 0) {
        loadCodeIntoEditor(examplesPayload.examples[0].source, {
          switchToWorkspace: false,
          isExample: true,
          saveDraft: !skipAutoSave && Boolean(state.activeHistoryId),
        });
      } else {
        await transpileSource({ silent: false, switchToErrors: false });
        if (!skipAutoSave && state.activeHistoryId) {
          scheduleChatAutoSave({ delay: 320 });
        }
      }
    } else {
      await transpileSource({ silent: false, switchToErrors: false });
      if (!skipAutoSave && state.activeHistoryId) {
        scheduleChatAutoSave({ delay: 320 });
      }
    }

    const meta = getModeMeta(modeId);
    const cmdCount = docs ? docs.total_commands : state.allCommands.length;
    showToast(t("mode.switchedToast", { name: meta.name, count: cmdCount }));
  }

  // =========================================================================
  // AI Mode (9 Providers, Local 0600 Saved API Key Vault, Python & JS, Memory)
  // =========================================================================

  function getProviderDisplayLabel(providerId, fallbackLabel = "") {
    const key = `provider.${providerId}`;
    const langTable = I18N[getLang()] || I18N.en;
    if (langTable[key]) return langTable[key];
    return fallbackLabel || providerId;
  }

  function getAiProviderMeta(providerId) {
    const key = String(providerId || "mock").trim().toLowerCase();
    return (
      state.aiProvidersMap[key] || {
        id: key,
        label: key,
        shortLabel: key,
        default_model: "",
        default_base_url: "",
        default_api_key_env: "QODELY_AI_API_KEY",
        requires_api_key: !["mock", "ollama", "freellm"].includes(key),
      }
    );
  }

  function normalizeAiProvidersPayload(payload) {
    let rawList = [];
    if (Array.isArray(payload)) {
      rawList = payload;
    } else if (payload && Array.isArray(payload.providers)) {
      rawList = payload.providers;
    } else if (payload && payload.providers && typeof payload.providers === "object") {
      rawList = Object.entries(payload.providers).map(([id, item]) => ({
        id,
        ...(item && typeof item === "object" ? item : {}),
      }));
    }
    if (!rawList.length) return null;

    const fallbackMap = Object.fromEntries(FALLBACK_AI_PROVIDERS.map((p) => [p.id, p]));
    const normalized = [];
    const seen = new Set();

    for (const item of rawList) {
      const id = String(item.id || item.provider || item.name || "").trim().toLowerCase();
      if (!id || seen.has(id)) continue;
      seen.add(id);
      const fb = fallbackMap[id] || {};
      const label = item.label || item.display_name || item.title || fb.label || id;
      const shortLabel = item.short_label || item.label || fb.shortLabel || label;
      const requiresApiKey =
        typeof item.requires_api_key === "boolean"
          ? item.requires_api_key
          : typeof fb.requires_api_key === "boolean"
            ? fb.requires_api_key
            : !["mock", "ollama", "freellm"].includes(id);

      if (item.has_saved_key && item.saved_key_masked) {
        state.savedKeysByProvider[id] = item.saved_key_masked;
      } else if (item.has_saved_key === false) {
        state.savedKeysByProvider[id] = null;
      }

      normalized.push({
        id,
        label,
        shortLabel,
        default_model: item.default_model ?? item.model ?? fb.default_model ?? "",
        default_base_url: item.default_base_url ?? item.base_url ?? fb.default_base_url ?? "",
        default_api_key_env: item.default_api_key_env ?? item.api_key_env ?? fb.default_api_key_env ?? "QODELY_AI_API_KEY",
        requires_api_key: requiresApiKey,
        description: item.description || fb.description || "",
      });
    }

    for (const fb of FALLBACK_AI_PROVIDERS) {
      if (!seen.has(fb.id)) {
        normalized.push({ ...fb });
      }
    }
    return normalized;
  }

  function renderAiProviderOptions() {
    const selects = [dom.aiProvider, dom.setAiProvider];
    for (const el of selects) {
      if (!el) continue;
      const prevValue = el.value;
      el.innerHTML = state.aiProviders
        .map((p) => {
          const text = getProviderDisplayLabel(p.id, p.label);
          const hasKey = Boolean(state.savedKeysByProvider[p.id]);
          const suffix = hasKey ? " ✓" : "";
          return `<option value="${escapeHtml(p.id)}">${escapeHtml(text + suffix)}</option>`;
        })
        .join("");
      if (prevValue && state.aiProvidersMap[prevValue]) {
        el.value = prevValue;
      }
    }
  }

  function getSavedMaskedKeyForProvider(providerId, cfg = state.aiConfig) {
    const id = String(providerId || "").trim().toLowerCase();
    if (cfg && cfg.provider === id) {
      if (cfg.saved_api_key_configured && cfg.saved_api_key_masked) {
        return cfg.saved_api_key_masked;
      }
      if (cfg.saved_api_key_configured === false) {
        return null;
      }
    }
    return state.savedKeysByProvider[id] || null;
  }

  function updateSavedKeyBadges(providerId, cfg = state.aiConfig) {
    const masked = getSavedMaskedKeyForProvider(providerId, cfg);
    const hasSaved = Boolean(masked);
    const badgeText = hasSaved ? t("ai.savedLocallyBadge", { masked }) : "";

    if (dom.setAiSavedKeyBar) dom.setAiSavedKeyBar.hidden = !hasSaved;
    if (dom.setAiSavedKeyBadge) dom.setAiSavedKeyBadge.textContent = badgeText;
    if (dom.btnClearSavedKey) dom.btnClearSavedKey.hidden = !hasSaved;

    if (dom.aiSidebarSavedKeyBar) dom.aiSidebarSavedKeyBar.hidden = !hasSaved;
    if (dom.aiSidebarSavedKeyBadge) dom.aiSidebarSavedKeyBadge.textContent = badgeText;
    if (dom.btnAiClearSavedKey) dom.btnAiClearSavedKey.hidden = !hasSaved;
  }

  function updateAiProviderKeyHelp(providerId, cfg = null) {
    const meta = getAiProviderMeta(providerId);
    const recommendedEnv = meta.default_api_key_env || "QODELY_AI_API_KEY";
    const activeEnv = (cfg && cfg.api_key_env) || (dom.setAiKeyEnv && dom.setAiKeyEnv.value.trim()) || recommendedEnv;
    const savedMasked = getSavedMaskedKeyForProvider(meta.id, cfg);

    updateSavedKeyBadges(meta.id, cfg);

    if (!meta.requires_api_key) {
      if (dom.aiSessionKeyLabel) dom.aiSessionKeyLabel.textContent = t("ai.savedKeyLabelOptional");
      if (dom.setAiApiKeyLabel) dom.setAiApiKeyLabel.textContent = t("ai.savedKeyLabelOptional");
      if (dom.aiSessionKey) dom.aiSessionKey.placeholder = t("ai.savedKeyPlaceholderOptional");
      if (dom.setAiApiKey) dom.setAiApiKey.placeholder = t("ai.savedKeyPlaceholderOptional");
      const helpMsg = savedMasked ? t("ai.helpSavedVault") : t("ai.helpNoKey");
      if (dom.aiSessionKeyHelp) dom.aiSessionKeyHelp.textContent = helpMsg;
      if (dom.setAiKeyStatus) dom.setAiKeyStatus.textContent = helpMsg;
      return;
    }

    if (dom.aiSessionKeyLabel) dom.aiSessionKeyLabel.textContent = t("ai.savedKeyLabelEnv", { env: recommendedEnv });
    if (dom.setAiApiKeyLabel) dom.setAiApiKeyLabel.textContent = t("ai.savedKeyLabel");
    if (dom.aiSessionKey) dom.aiSessionKey.placeholder = t("ai.savedKeyPlaceholder");
    if (dom.setAiApiKey) dom.setAiApiKey.placeholder = t("ai.savedKeyPlaceholder");

    let statusMsg;
    if (savedMasked) {
      statusMsg = t("ai.helpSavedVault");
    } else if (cfg && cfg.provider === meta.id && cfg.api_key_configured) {
      statusMsg = t("ai.helpEnvConfigured", { env: activeEnv });
    } else {
      statusMsg = t("ai.helpRecommendedEnv", { env: recommendedEnv });
    }
    if (dom.aiSessionKeyHelp) dom.aiSessionKeyHelp.textContent = statusMsg;
    if (dom.setAiKeyStatus) dom.setAiKeyStatus.textContent = statusMsg;
  }

  function applyProviderDefaultsToForms(providerId) {
    const meta = getAiProviderMeta(providerId);
    const id = meta.id;

    if (dom.aiProvider) dom.aiProvider.value = id;
    if (dom.setAiProvider) dom.setAiProvider.value = id;

    const modelPlaceholder = meta.default_model
      ? t("ai.modelPlaceholder", { model: meta.default_model })
      : t("ai.modelNamePlaceholder");

    if (dom.aiModel) {
      dom.aiModel.value = meta.default_model || "";
      dom.aiModel.placeholder = modelPlaceholder;
    }
    if (dom.setAiModel) {
      dom.setAiModel.value = meta.default_model || "";
      dom.setAiModel.placeholder = modelPlaceholder;
    }

    if (dom.aiBaseUrl) {
      dom.aiBaseUrl.value = meta.default_base_url || "";
      dom.aiBaseUrl.placeholder = meta.default_base_url || t("ai.noBaseUrl");
    }
    if (dom.setAiBaseUrl) {
      dom.setAiBaseUrl.value = meta.default_base_url || "";
      dom.setAiBaseUrl.placeholder = meta.default_base_url || t("ai.noBaseUrl");
    }

    if (dom.setAiKeyEnv) {
      dom.setAiKeyEnv.value = meta.default_api_key_env || "QODELY_AI_API_KEY";
      dom.setAiKeyEnv.placeholder = meta.default_api_key_env || "QODELY_AI_API_KEY";
    }

    updateAiProviderKeyHelp(id, state.aiConfig);
  }

  async function loadAiProviders() {
    try {
      const payload = await apiRequest("/api/ai/providers");
      const normalized = normalizeAiProvidersPayload(payload);
      if (normalized && normalized.length) {
        state.aiProviders = normalized;
        state.aiProvidersMap = Object.fromEntries(normalized.map((p) => [p.id, p]));
        renderAiProviderOptions();
      }
    } catch {
      renderAiProviderOptions();
    }
  }

  function syncAiConfigToForms(cfg) {
    if (!cfg) return;
    state.aiConfig = cfg;

    const provider = String(cfg.provider || "mock").trim().toLowerCase();
    const meta = getAiProviderMeta(provider);
    const model = cfg.model ?? meta.default_model ?? "";
    const baseUrl = cfg.base_url ?? meta.default_base_url ?? "";
    const keyEnv = cfg.api_key_env || meta.default_api_key_env || "QODELY_AI_API_KEY";
    const timeout = cfg.timeout_seconds ?? 30;
    const temperature = cfg.temperature ?? 0.1;

    if (cfg.saved_api_key_configured && cfg.saved_api_key_masked) {
      state.savedKeysByProvider[provider] = cfg.saved_api_key_masked;
    } else if (cfg.saved_api_key_configured === false) {
      state.savedKeysByProvider[provider] = null;
    }

    renderAiProviderOptions();

    if (dom.aiProvider) dom.aiProvider.value = provider;
    if (dom.aiModel) dom.aiModel.value = model;
    if (dom.aiBaseUrl) dom.aiBaseUrl.value = baseUrl;

    if (dom.setAiProvider) dom.setAiProvider.value = provider;
    if (dom.setAiModel) dom.setAiModel.value = model;
    if (dom.setAiBaseUrl) dom.setAiBaseUrl.value = baseUrl;
    if (dom.setAiKeyEnv) dom.setAiKeyEnv.value = keyEnv;
    if (dom.setAiTimeout) dom.setAiTimeout.value = String(timeout);
    if (dom.setAiTemperature) dom.setAiTemperature.value = String(temperature);

    updateAiProviderKeyHelp(provider, cfg);
    if (dom.aiActiveProviderSummary) {
      const providerDisplay = getProviderDisplayLabel(provider, meta.shortLabel || meta.label || provider);
      dom.aiActiveProviderSummary.textContent = t("ai.activeProviderSummary", {
        provider: providerDisplay,
        model: model || t("ai.defaultModelLabel"),
      });
    }
  }

  async function loadAiConfig() {
    try {
      const cfg = await apiRequest("/api/ai/config");
      syncAiConfigToForms(cfg);
    } catch (err) {
      if (dom.aiActiveProviderSummary) {
        dom.aiActiveProviderSummary.textContent = t("ai.statusError", { err: err.message });
      }
    }
  }

  async function updateAiConfig(payload, feedbackEl) {
    try {
      const updated = await apiRequest("/api/ai/config", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      // Clear sensitive password fields after saving or removing key
      if (dom.setAiApiKey) dom.setAiApiKey.value = "";
      if (dom.aiSessionKey) dom.aiSessionKey.value = "";
      state.sessionApiKey = "";

      syncAiConfigToForms(updated);

      if (payload.clear_saved_api_key) {
        const provLabel = getProviderDisplayLabel(updated.provider, updated.provider);
        setInlineFeedback(feedbackEl, t("ai.configKeyCleared", { provider: provLabel }), "ok");
        showToast(t("ai.configKeyCleared", { provider: provLabel }));
      } else if (payload.api_key && updated.saved_api_key_masked) {
        setInlineFeedback(
          feedbackEl,
          t("ai.configSavedWithKey", { masked: updated.saved_api_key_masked }),
          "ok"
        );
        showToast(t("ai.configSavedWithKey", { masked: updated.saved_api_key_masked }));
      } else {
        setInlineFeedback(feedbackEl, t("ai.configSaved"), "ok");
      }
    } catch (err) {
      setInlineFeedback(feedbackEl, t("ai.configFailed", { err: err.message }), "err");
    }
  }

  async function clearSavedApiKeyForProvider(providerId, feedbackEl) {
    const prov = String(providerId || (state.aiConfig && state.aiConfig.provider) || "mock").trim().toLowerCase();
    await updateAiConfig(
      {
        provider: prov,
        clear_saved_api_key: true,
      },
      feedbackEl
    );
  }

  async function testAiConnection(feedbackEl) {
    setInlineFeedback(feedbackEl, t("ai.testingConnection"), "neutral");
    const unsavedTypedKey =
      (dom.setAiApiKey && dom.setAiApiKey.value.trim()) ||
      (dom.aiSessionKey && dom.aiSessionKey.value.trim()) ||
      state.sessionApiKey ||
      "";
    try {
      const res = await apiRequest("/api/ai/test", {
        method: "POST",
        body: JSON.stringify({
          api_key_override: unsavedTypedKey || null,
        }),
      });
      const ok = Boolean(res.ok);
      const msg = res.message || (ok ? t("ai.testOk") : t("ai.testFail"));
      setInlineFeedback(feedbackEl, msg, ok ? "ok" : "err");
    } catch (err) {
      setInlineFeedback(feedbackEl, t("ai.testError", { err: err.message }), "err");
    }
  }

  function mapStoredAiTurnToEntry(turn) {
    const mode = normalizeModeId(turn.mode);
    const attempts = Number(turn.attempts) || 1;
    const isClarification = Boolean(turn.needs_clarification || turn.kind === "clarification");
    return {
      prompt: turn.prompt || "",
      mode,
      created_at: turn.created_at || "",
      clarificationStatus: turn.clarification_status || null,
      result: {
        ok: Boolean(turn.ok),
        mode,
        provider: turn.provider || "ai",
        model: turn.model || "",
        qodely_code: turn.qodely_code || "",
        output_code: turn.output_code || "",
        python_code: mode === "python" ? turn.output_code || "" : null,
        js_code: mode === "javascript" ? turn.output_code || "" : null,
        java_code: mode === "java" ? turn.output_code || "" : null,
        attempts,
        repaired: Boolean(turn.repaired) || (attempts > 1 && Boolean(turn.ok)),
        error: turn.error || null,
        security_blocked: Boolean(turn.security_blocked),
        diagnostics: Array.isArray(turn.diagnostics) ? turn.diagnostics : [],
        needs_clarification: isClarification,
        questions: Array.isArray(turn.questions) ? turn.questions : [],
      },
    };
  }

  function buildAiPipelineStepsHtml(res, qodelyCode, targetCode, ok, targetName) {
    const hasCode = Boolean(qodelyCode && qodelyCode.trim());
    const validatorOk = hasCode && !res.security_blocked && ok;
    const transpilerOk = Boolean(targetCode && targetCode.trim()) && ok;

    const steps = [
      { label: t("ai.stepTask"), state: "is-done" },
      { label: t("ai.stepAi"), state: res.error && !hasCode ? "is-err" : "is-done" },
      { label: ".QC", state: hasCode ? "is-done" : "is-err" },
      { label: "Validator", state: validatorOk ? "is-done" : hasCode ? "is-err" : "" },
      { label: targetName, state: transpilerOk ? "is-done" : validatorOk ? "is-err" : "" },
    ];

    return `
      <div class="ai-pipeline-steps" aria-label="${escapeHtml(t("ai.pipelineAria"))}">
        ${steps
          .map(
            (s, i) =>
              `<span class="ai-pipe-step ${s.state}">${escapeHtml(s.label)}</span>${
                i < steps.length - 1 ? '<span class="ai-pipe-sep" aria-hidden="true">→</span>' : ""
              }`
          )
          .join("")}
      </div>
    `;
  }

  function extractAiEntryTargetCode(res, entryMode) {
    const pipeline = res.pipeline_result || res.transpile || null;
    if (typeof res.output_code === "string" && res.output_code) return res.output_code;
    if (pipeline && typeof pipeline.output_code === "string" && pipeline.output_code) return pipeline.output_code;
    const norm = normalizeModeId(entryMode);
    if (norm === "java") {
      return (pipeline && pipeline.java_code) || res.java_code || (pipeline && pipeline.python_code) || res.python_code || "";
    }
    if (norm === "javascript") {
      return (pipeline && pipeline.js_code) || res.js_code || (pipeline && pipeline.python_code) || res.python_code || "";
    }
    return (pipeline && pipeline.python_code) || res.python_code || (pipeline && pipeline.js_code) || res.js_code || (pipeline && pipeline.java_code) || res.java_code || "";
  }

  function setAiSendButtonLoading(loading) {
    if (!dom.btnAiGenerate) return;
    dom.btnAiGenerate.disabled = Boolean(loading);
    const labelSpan = dom.btnAiGenerate.querySelector("span");
    const text = loading ? t("ai.generatingBtn") : t("ai.generateBtn");
    if (labelSpan) {
      labelSpan.textContent = text;
    } else {
      dom.btnAiGenerate.textContent = text;
    }
  }

  function renderClarificationMessage(entry, idx, res, modeMeta, langBadgeClass, providerLabel) {
    const questions = Array.isArray(res.questions) ? res.questions : [];
    const status = entry.clarificationStatus || null;
    const isResolved = status === "answered" || status === "skipped";
    const resolvedText =
      status === "answered"
        ? t("ai.clarifyAnswered")
        : status === "skipped"
          ? t("ai.clarifySkipped")
          : "";

    const itemsHtml = questions
      .map((rawQ, qIdx) => {
        const qText = typeof rawQ === "string" ? rawQ : String((rawQ && (rawQ.question || rawQ.text || rawQ.prompt)) || "");
        const options =
          rawQ && typeof rawQ === "object" && Array.isArray(rawQ.options)
            ? rawQ.options.map((opt) => String(opt))
            : [];
        const placeholder =
          (rawQ && typeof rawQ === "object" && rawQ.placeholder) || t("ai.clarifyInputPlaceholder");
        const chipsHtml = options.length
          ? `<div class="ai-clarify-chips" data-clarify-qidx="${qIdx}">
               ${options
                 .map(
                   (opt) =>
                     `<button type="button" class="ai-clarify-chip" data-ai-action="clarify-chip" data-ai-idx="${idx}" data-clarify-qidx="${qIdx}" data-clarify-val="${escapeHtml(opt)}" ${isResolved ? "disabled" : ""}>${escapeHtml(opt)}</button>`
                 )
                 .join("")}
             </div>`
          : "";

        return `
          <div class="ai-clarify-item" data-clarify-qidx="${qIdx}">
            <p class="ai-clarify-q"><span class="ai-clarify-q-num">${qIdx + 1}</span>${escapeHtml(qText)}</p>
            ${chipsHtml}
            <input
              type="text"
              class="ai-clarify-input"
              data-clarify-input="${qIdx}"
              data-clarify-question="${escapeHtml(qText)}"
              placeholder="${escapeHtml(placeholder)}"
              ${isResolved ? "disabled" : ""}
            />
          </div>
        `;
      })
      .join("");

    const actionsHtml = isResolved
      ? `<div class="ai-clarify-actions"><span class="ai-clarify-answered-badge">✓ ${escapeHtml(resolvedText)}</span></div>`
      : `<div class="ai-clarify-actions">
           <button type="button" class="btn btn-primary btn-sm" data-ai-action="clarify-submit" data-ai-idx="${idx}">
             ${escapeHtml(t("ai.clarifySubmitBtn"))}
           </button>
           <button type="button" class="btn btn-secondary btn-sm" data-ai-action="clarify-skip" data-ai-idx="${idx}">
             ${escapeHtml(t("ai.clarifySkipBtn"))}
           </button>
         </div>`;

    return `
      <article class="ai-entry ai-entry-clarify" data-ai-idx="${idx}">
        <div class="chat-msg-user">
          <div class="chat-user-bubble">
            <div class="chat-user-head">
              <span>${escapeHtml(t("ai.userLabel"))}</span>
              <span class="history-lang-badge ${langBadgeClass}">${escapeHtml(modeMeta.extUpper)}</span>
            </div>
            <p class="chat-user-text">${escapeHtml(entry.prompt)}</p>
          </div>
        </div>

        <div class="chat-msg-assistant">
          <div class="chat-assistant-head">
            <div class="chat-assistant-ident">
              <span class="chat-assistant-name">${escapeHtml(t("ai.copilotName"))}</span>
              <span class="chat-assistant-provider" title="${escapeHtml(providerLabel)}">${escapeHtml(providerLabel)}</span>
            </div>
            <div class="ai-entry-meta">
              <span class="status-pill is-info">${escapeHtml(t("ai.statusClarify"))}</span>
            </div>
          </div>

          <div class="ai-clarify-card" data-clarify-card="${idx}">
            <p class="ai-clarify-intro">${escapeHtml(t("ai.clarifyIntro"))}</p>
            <div class="ai-clarify-list">${itemsHtml}</div>
            ${actionsHtml}
          </div>
        </div>
      </article>
    `;
  }

  function renderAiHistory({ animateLatest = false } = {}) {
    updateMemoryStats();
    if (!dom.aiHistory) return;

    if (state.aiHistory.length === 0) {
      dom.aiHistory.innerHTML = "";
      if (dom.aiEmptyState) {
        dom.aiEmptyState.hidden = false;
        dom.aiHistory.appendChild(dom.aiEmptyState);
      }
      return;
    }

    if (dom.aiEmptyState) dom.aiEmptyState.hidden = true;
    dom.aiHistory.innerHTML = state.aiHistory
      .map((entry, idx) => {
        const res = entry.result || {};
        const pipeline = res.pipeline_result || res.transpile || null;
        const entryMode = normalizeModeId(res.mode || entry.mode || "python");
        const modeMeta = getModeMeta(entryMode);
        const langBadgeClass = entryMode === "javascript" ? "is-js" : entryMode === "java" ? "is-java" : "is-py";
        const providerLabel = [res.provider, res.model].filter(Boolean).join(" · ") || "AI";

        if (res.needs_clarification && Array.isArray(res.questions) && res.questions.length > 0) {
          return renderClarificationMessage(entry, idx, res, modeMeta, langBadgeClass, providerLabel);
        }

        const qodelyCode = res.qodely_code || (pipeline && pipeline.source) || "";
        const targetCode = extractAiEntryTargetCode(res, entryMode);
        const ok = Boolean(res.ok && (!pipeline || pipeline.ok));
        const diags = res.diagnostics || (pipeline && pipeline.diagnostics) || [];

        const attempts = Number(res.attempts) || (res.memory_turn && Number(res.memory_turn.attempts)) || 1;
        const repaired = Boolean(res.repaired) || (attempts > 1 && ok);
        const repairBadgeHtml = repaired
          ? `<span class="ai-repair-badge" title="${escapeHtml(t("ai.repairTitle"))}">${escapeHtml(t("ai.repairBadge", { n: attempts }))}</span>`
          : "";

        const diagsHtml =
          diags.length > 0 || res.error
            ? `<div class="ai-entry-diags">
                 ${res.error ? `<div>${escapeHtml(res.error)}</div>` : ""}
                 ${diags
                   .map(
                     (d) =>
                       `<div>[${escapeHtml(d.code || "ERR")}] ${escapeHtml(t("diag.pos", { line: d.line || 1, col: d.column || 1 }))}: ${escapeHtml(d.message)}</div>`
                   )
                   .join("")}
               </div>`
            : "";

        const statusLabel = res.security_blocked
          ? t("ai.statusBlocked")
          : ok
            ? t("ai.statusValid")
            : t("ai.statusErr");

        return `
          <article class="ai-entry" data-ai-idx="${idx}">
            <div class="chat-msg-user">
              <div class="chat-user-bubble">
                <div class="chat-user-head">
                  <span>${escapeHtml(t("ai.userLabel"))}</span>
                  <span class="history-lang-badge ${langBadgeClass}">${escapeHtml(modeMeta.extUpper)}</span>
                </div>
                <p class="chat-user-text">${escapeHtml(entry.prompt)}</p>
              </div>
            </div>

            <div class="chat-msg-assistant">
              <div class="chat-assistant-head">
                <div class="chat-assistant-ident">
                  <span class="chat-assistant-name">${escapeHtml(t("ai.copilotName"))}</span>
                  <span class="chat-assistant-provider" title="${escapeHtml(providerLabel)}">${escapeHtml(providerLabel)}</span>
                </div>
                <div class="ai-entry-meta">
                  ${repairBadgeHtml}
                  <span class="status-pill ${ok ? "is-ok" : "is-err"}">${escapeHtml(statusLabel)}</span>
                </div>
              </div>
              ${buildAiPipelineStepsHtml(res, qodelyCode, targetCode, ok, modeMeta.name)}
              ${diagsHtml}
              <div class="copilot-code-stack">
                <div class="copilot-code-card is-qc">
                  <div class="copilot-code-head">
                    <span class="copilot-code-title">
                      <span class="copilot-code-badge is-qc">.QC</span>
                      <span>${escapeHtml(t("ai.generatedQcLabel"))}</span>
                    </span>
                    <button type="button" class="btn btn-primary btn-sm copilot-apply-btn" data-ai-action="adopt" data-ai-idx="${idx}" ${qodelyCode ? "" : "disabled"}>
                      ${escapeHtml(t("ai.adoptBtn"))}
                    </button>
                  </div>
                  <pre class="ai-code-pre"><code>${qodelyCode ? highlightQodely(qodelyCode, false) : `<span class="tok-comment">${escapeHtml(t("ai.noQcGenerated"))}</span>`}</code></pre>
                </div>

                <div class="copilot-code-card is-target">
                  <div class="copilot-code-head">
                    <span class="copilot-code-title">
                      <span class="copilot-code-badge is-target">${escapeHtml(modeMeta.extUpper)}</span>
                      <span>${escapeHtml(t("ai.deterministicTargetLabel", { name: modeMeta.name }))}</span>
                    </span>
                    <button type="button" class="btn btn-secondary btn-sm copilot-copy-btn" data-ai-action="copy-target" data-ai-idx="${idx}" ${targetCode ? "" : "disabled"}>
                      ${escapeHtml(t("ai.copyTargetBtn", { ext: modeMeta.extUpper }))}
                    </button>
                  </div>
                  <pre class="ai-code-pre"><code>${targetCode ? highlightTargetCode(targetCode, entryMode) : `<span class="tok-comment">${escapeHtml(t("ai.noTargetGenerated", { name: modeMeta.name }))}</span>`}</code></pre>
                </div>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    dom.aiHistory.scrollTop = dom.aiHistory.scrollHeight;

    if (animateLatest && hasMotion()) {
      const latestCard = dom.aiHistory.lastElementChild;
      if (latestCard && latestCard.classList.contains("ai-entry")) {
        const pipeSteps = latestCard.querySelectorAll(".ai-pipe-step");
        const tl = window.gsap.timeline();
        tl.fromTo(
          latestCard,
          { opacity: 0, y: 12 },
          { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", clearProps: "transform,opacity" },
          0
        );
        if (pipeSteps.length) {
          tl.fromTo(
            pipeSteps,
            { opacity: 0, y: 5, scale: 0.94 },
            {
              opacity: 1,
              y: 0,
              scale: 1,
              duration: 0.22,
              stagger: 0.045,
              ease: "back.out(1.4)",
              clearProps: "transform,opacity",
            },
            0.06
          );
        }
      }
    }
  }

  async function submitAiPrompt(promptText, { allowQuestions = null } = {}) {
    const cleaned = promptText.trim();
    if (!cleaned) return;

    const targetMode = state.activeMode;
    const includeCode = Boolean(dom.aiIncludeCurrentCode && dom.aiIncludeCurrentCode.checked);
    const useMemory = dom.aiUseMemory ? Boolean(dom.aiUseMemory.checked) : true;
    const effectiveAllowQuestions =
      allowQuestions !== null
        ? Boolean(allowQuestions)
        : dom.aiAllowQuestions
          ? Boolean(dom.aiAllowQuestions.checked)
          : true;
    const currentCode = includeCode && dom.editorInput.value.trim() ? dom.editorInput.value : null;
    const unsavedTypedKey = (dom.aiSessionKey && dom.aiSessionKey.value.trim()) || state.sessionApiKey || "";

    setAiSendButtonLoading(true);
    const activeChatId = await ensureActiveChat({
      title: cleaned.slice(0, 44),
      mode: targetMode,
      origin: "ai",
    });

    try {
      const result = await apiRequest("/api/ai/generate", {
        method: "POST",
        body: JSON.stringify({
          prompt: cleaned,
          mode: targetMode,
          current_code: currentCode,
          use_memory: useMemory,
          allow_questions: effectiveAllowQuestions,
          ui_language: getLang(),
          chat_id: activeChatId || null,
          api_key_override: unsavedTypedKey || null,
        }),
      });
      state.aiHistory.push({ prompt: cleaned, mode: targetMode, created_at: new Date().toISOString(), result });
      dom.aiPromptInput.value = "";
      renderAiHistory({ animateLatest: true });
      await autoSaveActiveChat({ immediate: true, origin: "ai", includeMessages: true });
    } catch (err) {
      state.aiHistory.push({
        prompt: cleaned,
        mode: targetMode,
        created_at: new Date().toISOString(),
        result: {
          ok: false,
          mode: targetMode,
          provider: state.aiConfig ? state.aiConfig.provider : "ai",
          error: err.message,
          qodely_code: "",
          diagnostics: [],
        },
      });
      renderAiHistory({ animateLatest: true });
      await autoSaveActiveChat({ immediate: true, origin: "ai", includeMessages: true });
    } finally {
      setAiSendButtonLoading(false);
    }
  }

  // =========================================================================
  // Documentation (Single Source of Truth from /api/docs/commands?mode=<mode>)
  // =========================================================================

  function applyRegistryDocs(docs, { animate = null } = {}) {
    state.registry = docs;
    state.allCommands = docs.commands || [];

    const modeMeta = getModeMeta();
    if (dom.infoRegistryVersion) dom.infoRegistryVersion.textContent = `v${docs.version}`;
    if (dom.infoCommandCount) {
      dom.infoCommandCount.textContent = t("info.commandCountVal", { count: docs.total_commands });
    }
    if (dom.docsMetaLine) {
      dom.docsMetaLine.textContent = t("docs.metaLine", {
        name: modeMeta.name,
        version: docs.version,
        count: docs.total_commands,
      });
    }

    if (state.docsClass !== "ALL" && state.docsClass !== "N") {
      const classes = docs.classes || {};
      if (!classes[state.docsClass]) {
        state.docsClass = "ALL";
      }
    }

    const shouldAnimate = animate !== null ? animate : state.activeView === "docs";
    refreshDocsView({ animate: shouldAnimate });
    updateCodingAssist();
    if (state.codingHelpOpen) {
      renderCodingHelpClasses();
      renderCodingHelpList();
    }
  }

  function renderDocsClassFilters() {
    if (!state.registry) return;
    const classes = state.registry.classes || {};
    const order = ["ALL", "N", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M"];

    dom.docsClassFilters.innerHTML = order
      .map((cls) => {
        const active = state.docsClass === cls ? "is-active" : "";
        if (cls === "ALL") {
          return `<button type="button" class="class-pill ${active}" data-docs-class="ALL" title="${escapeHtml(t("docs.allPillTitle"))}">${escapeHtml(t("docs.allPill", { n: state.registry.total_commands }))}</button>`;
        }
        const meta = classes[cls];
        if (!meta) return "";
        const title = `${cls} — ${meta.title}`;
        const label = cls === "N" ? 'N ("Text")' : `${cls} (${meta.command_count})`;
        return `<button type="button" class="class-pill ${active}" data-docs-class="${cls}" title="${escapeHtml(title)}">${escapeHtml(label)}</button>`;
      })
      .join("");
  }

  function renderDocsBanner() {
    if (!state.registry) return;
    const classes = state.registry.classes || {};
    const rules = state.registry.syntax_rules || {};
    const modeMeta = getModeMeta();

    if (state.docsClass === "N") {
      const meta = classes.N;
      if (!meta) {
        dom.docsClassOverview.hidden = true;
        return;
      }
      dom.docsClassOverview.hidden = false;
      dom.docsClassOverview.innerHTML = `
        <h3 class="docs-banner-title">${escapeHtml(t("docs.classNTitle", { title: meta.title }))}</h3>
        <p class="docs-banner-desc">${escapeHtml(meta.description)}</p>
        <div class="syntax-rules-list">
          <span>${escapeHtml(t("docs.classNValid"))} <code>N"my_name"</code>, <code>N"Hello {name}"</code></span>
          <span>${escapeHtml(t("docs.classNForbidden"))} <code>N(10)</code>, <code>N1</code>, <code>"Text"</code>, <code>N"10"</code></span>
          <span>${escapeHtml(t("docs.classNNumbers"))} <code>42</code>, <code>3.14</code>, <code>-7</code></span>
        </div>
      `;
      return;
    }

    if (state.docsClass === "ALL") {
      dom.docsClassOverview.hidden = false;
      dom.docsClassOverview.innerHTML = `
        <h3 class="docs-banner-title">${escapeHtml(t("docs.overviewTitle", { name: modeMeta.name, version: state.registry.version }))}</h3>
        <p class="docs-banner-desc">${escapeHtml(t("docs.overviewDesc", { count: state.registry.total_commands, name: modeMeta.name }))}</p>
        <div class="syntax-rules-list">
          <span>${escapeHtml(t("docs.ruleCommands"))} <code>${escapeHtml(rules.command_pattern || "[A-Ma-m][1-9][0-9]*")}</code></span>
          <span>${escapeHtml(t("docs.ruleStrings"))} <code>N"Hello {name}"</code></span>
          <span>${escapeHtml(t("docs.ruleBlocks"))} <code>{ ... }</code></span>
          <span>${escapeHtml(t("docs.ruleBools"))} <code>True</code>, <code>False</code>, <code>None</code></span>
          <span>${escapeHtml(t("docs.ruleComments"))} <code># ...</code></span>
        </div>
      `;
      return;
    }

    const meta = classes[state.docsClass];
    if (meta) {
      dom.docsClassOverview.hidden = false;
      dom.docsClassOverview.innerHTML = `
        <h3 class="docs-banner-title">${escapeHtml(t("docs.classHeading", { id: meta.id, title: meta.title, count: meta.command_count }))}</h3>
        <p class="docs-banner-desc">${escapeHtml(meta.description)}</p>
      `;
    } else {
      dom.docsClassOverview.hidden = true;
    }
  }

  function renderDocsCommands(commands, { animate = false } = {}) {
    const modeMeta = getModeMeta();
    const roleMap = {
      statement: t("docs.roleStatement"),
      expression: t("docs.roleExpression"),
      both: t("docs.roleBoth"),
    };

    dom.docsResultCount.textContent =
      commands.length === 1
        ? t("docs.countSingular", { n: 1 })
        : t("docs.countPlural", { n: commands.length });

    if (commands.length === 0) {
      dom.docsList.innerHTML =
        state.docsClass === "N"
          ? ""
          : `<div class="empty-state"><p class="empty-title">${escapeHtml(t("docs.noMatchesTitle"))}</p><p class="empty-desc">${escapeHtml(t("docs.noMatchesDesc"))}</p></div>`;
      return;
    }

    dom.docsList.innerHTML = commands
      .map((cmd) => {
        const metaChips = [];
        if (commandRequiresBlock(cmd)) metaChips.push(t("docs.requiresBlock"));
        if (cmd.chain_after && cmd.chain_after.length) metaChips.push(t("docs.chainAfter", { list: cmd.chain_after.join(", ") }));
        if (cmd.require_inside && cmd.require_inside.length) metaChips.push(t("docs.onlyInside", { list: cmd.require_inside.join(", ") }));
        if (cmd.auto_imports && cmd.auto_imports.length) metaChips.push(t("docs.autoImport", { list: cmd.auto_imports.join(", ") }));
        const template =
          state.activeMode === "java"
            ? cmd.java_template || cmd.python_template || cmd.js_template
            : state.activeMode === "javascript"
              ? cmd.js_template || cmd.python_template || cmd.java_template
              : cmd.python_template || cmd.js_template || cmd.java_template;
        if (template) {
          metaChips.push(`${modeMeta.templatePrefix}: ${template.replace(/\n/g, " ; ")}`);
        }

        const paramsHtml =
          cmd.params && cmd.params.length > 0
            ? `
              <table class="studio-table">
                <thead>
                  <tr>
                    <th>${escapeHtml(t("docs.paramName"))}</th>
                    <th>${escapeHtml(t("docs.paramType"))}</th>
                    <th>${escapeHtml(t("docs.paramRequired"))}</th>
                    <th>${escapeHtml(t("docs.paramDesc"))}</th>
                  </tr>
                </thead>
                <tbody>
                  ${cmd.params
                    .map(
                      (p) => `
                    <tr>
                      <td><code>${escapeHtml(p.variadic ? `*${p.name}` : p.name)}</code></td>
                      <td><code>${escapeHtml(p.param_type)}</code></td>
                      <td>${escapeHtml(p.variadic ? t("docs.variadic") : p.required ? t("docs.required") : t("docs.optional"))}</td>
                      <td>${escapeHtml(p.description || "—")}</td>
                    </tr>
                  `
                    )
                    .join("")}
                </tbody>
              </table>
            `
            : `<p class="muted-copy-sm">${escapeHtml(t("docs.noParams"))}</p>`;

        const errorsHtml =
          cmd.error_conditions && cmd.error_conditions.length > 0
            ? `<ul class="doc-errors">${cmd.error_conditions.map((e) => `<li>${escapeHtml(e)}</li>`).join("")}</ul>`
            : "";

        const ex = cmd.examples && cmd.examples[0];
        const qodelyExampleCode =
          typeof ex === "string"
            ? ex
            : ex
              ? (ex.qodely ?? ex.qc ?? ex.source ?? "")
              : "";
        const targetExampleCode = ex && typeof ex === "object"
          ? state.activeMode === "java"
            ? (ex.java_output ?? ex.java ?? ex.output ?? ex.python ?? "")
            : state.activeMode === "javascript"
              ? (ex.javascript ?? ex.js_output ?? ex.output ?? ex.python ?? "")
              : (ex.python ?? ex.javascript ?? ex.java_output ?? ex.java ?? "")
          : "";
        const exampleHtml = ex
          ? `
            <div class="doc-example-box">
              <div class="doc-example-col">
                <div class="doc-example-head">
                  <span>${escapeHtml(t("docs.qcExample"))}</span>
                  <button type="button" class="btn btn-secondary btn-sm" data-doc-load-cmd="${escapeHtml(cmd.id)}">
                    ${escapeHtml(t("docs.loadExampleBtn"))}
                  </button>
                </div>
                <pre class="doc-example-pre"><code>${highlightQodely(qodelyExampleCode, false)}</code></pre>
              </div>
              <div class="doc-example-col">
                <div class="doc-example-head"><span>${escapeHtml(modeMeta.exampleTargetLabel)}</span></div>
                <pre class="doc-example-pre"><code>${highlightTargetCode(targetExampleCode, state.activeMode)}</code></pre>
              </div>
            </div>
          `
          : "";

        return `
          <article class="doc-card" id="doc-cmd-${escapeHtml(cmd.id)}">
            <div class="doc-card-head">
              <div class="doc-card-ident">
                <span class="doc-cmd-id">${escapeHtml(cmd.id)}</span>
                <span class="doc-cmd-name">${escapeHtml(cmd.name)}</span>
                <span class="doc-role-tag">${escapeHtml(roleMap[cmd.role] || cmd.role)}</span>
              </div>
              <code class="doc-signature">${escapeHtml(cmd.signature)}</code>
            </div>
            <p class="doc-description">${escapeHtml(cmd.description)}</p>
            ${
              metaChips.length
                ? `<div class="doc-tags-row">${metaChips.map((c) => `<span class="doc-meta-chip">${escapeHtml(c)}</span>`).join("")}</div>`
                : ""
            }
            ${paramsHtml}
            ${errorsHtml}
            ${exampleHtml}
          </article>
        `;
      })
      .join("");

    if (animate) {
      animateDocCardsStagger();
    }
  }

  function refreshDocsView({ animate = false } = {}) {
    renderDocsClassFilters();
    renderDocsBanner();

    let filtered = state.allCommands;
    if (state.docsClass && state.docsClass !== "ALL") {
      filtered = filtered.filter((cmd) => getCommandClass(cmd) === state.docsClass);
    }

    const needle = state.docsQuery.trim().toLowerCase();
    if (needle) {
      filtered = filtered.filter((cmd) => {
        const tpl = cmd.java_template || cmd.python_template || cmd.js_template || "";
        return (
          cmd.id.toLowerCase().includes(needle) ||
          cmd.name.toLowerCase().includes(needle) ||
          cmd.description.toLowerCase().includes(needle) ||
          (cmd.signature || "").toLowerCase().includes(needle) ||
          tpl.toLowerCase().includes(needle)
        );
      });
    }

    renderDocsCommands(filtered, { animate });
  }

  // =========================================================================
  // Initialization (Persistent Memory, Modes, Health, Docs, Examples, AI)
  // =========================================================================

  function renderModes(modesPayload) {
    const modes = (modesPayload && modesPayload.modes) || [];
    state.modes = modes;
    const defaultActive = (modesPayload && modesPayload.active_mode) || "python";
    if (!modes.some((m) => m.id === state.activeMode && m.implemented)) {
      state.activeMode = defaultActive;
    }

    const implementedModes = modes.filter((m) => m.implemented);
    const plannedModes = modes.filter((m) => !m.implemented);

    const activeHtml = implementedModes
      .map((m) => {
        const isActive = m.id === state.activeMode;
        return `
          <button
            type="button"
            class="mode-chip is-implemented ${isActive ? "is-active" : ""}"
            data-mode="${escapeHtml(m.id)}"
            aria-pressed="${String(isActive)}"
            title="${escapeHtml(m.name)} — ${escapeHtml(m.status_label)}"
          >
            <span class="mode-dot" aria-hidden="true"></span>
            <span>${escapeHtml(m.name)}</span>
          </button>
        `;
      })
      .join("");

    const plannedHtml = plannedModes
      .map(
        (m) => `
          <button
            type="button"
            class="mode-chip is-disabled"
            data-mode="${escapeHtml(m.id)}"
            disabled
            aria-disabled="true"
            title="${escapeHtml(t("mode.plannedTitle", { name: m.name }))}"
          >
            <span>${escapeHtml(m.name)}</span>
            <span class="mode-state">${escapeHtml(t("mode.plannedBadge"))}</span>
          </button>
        `
      )
      .join("");

    dom.modeSwitcher.innerHTML = `
      <div class="mode-active-track" id="mode-active-track">
        <span class="mode-sliding-pill" id="mode-sliding-pill" aria-hidden="true"></span>
        ${activeHtml}
      </div>
      ${plannedModes.length ? '<span class="mode-divider" aria-hidden="true"></span>' : ""}
      ${plannedModes.length ? `<div class="mode-planned-group" aria-label="${escapeHtml(t("header.plannedModesAria"))}">${plannedHtml}</div>` : ""}
    `;

    initAeroPillDragScrub();

    dom.infoModesTbody.innerHTML = modes
      .map((m) => {
        const statusText = m.implemented ? m.status_label : t("table.plannedStatus");
        const pill = m.implemented
          ? `<span class="status-pill is-ok">${escapeHtml(statusText)}</span>`
          : `<span class="status-pill is-idle">${escapeHtml(statusText)}</span>`;
        return `
          <tr>
            <td><strong>${escapeHtml(m.name)}</strong></td>
            <td><code>${escapeHtml(m.file_extension)}</code></td>
            <td>${pill}</td>
            <td>${escapeHtml(m.description)}</td>
          </tr>
        `;
      })
      .join("");

    requestAnimationFrame(() => syncAllSlidingIndicators(true));
  }

  function renderExamplesDropdown(examples) {
    state.examples = examples || [];
    dom.exampleSelect.innerHTML =
      `<option value="">${escapeHtml(t("workspace.loadExampleDefault"))}</option>` +
      state.examples
        .map(
          (ex) =>
            `<option value="${escapeHtml(ex.id)}">${escapeHtml(ex.title)} (${escapeHtml(ex.category)})</option>`
        )
        .join("");
  }

  function applyLoadedMemory(memory) {
    if (!memory || typeof memory !== "object") return { hasDraft: false };

    const sp = memory.preferences || {};
    if (typeof sp.language === "string" && sp.language) {
      state.prefs.language = normalizeLanguage(sp.language);
    }
    if (typeof sp.aero_unlocked === "boolean") {
      state.prefs.aeroUnlocked = sp.aero_unlocked;
    }
    if (typeof sp.theme === "string" && sp.theme) {
      state.prefs.theme = normalizeThemeName(sp.theme);
    }
    if (Number.isFinite(Number(sp.font_size))) {
      state.prefs.fontSize = Number(sp.font_size);
    }
    if (Number.isFinite(Number(sp.tab_size))) {
      state.prefs.tabSize = Number(sp.tab_size);
    }
    if (typeof sp.auto_transpile === "boolean") {
      state.prefs.autoTranspile = sp.auto_transpile;
    }
    if (sp.split_layout === "vertical" || sp.split_layout === "horizontal") {
      state.prefs.splitLayout = sp.split_layout;
    }
    if (Number.isFinite(Number(sp.split_ratio))) {
      state.prefs.splitRatio = Number(sp.split_ratio);
    }
    if (typeof sp.default_filename === "string" && sp.default_filename.trim()) {
      state.prefs.defaultFilename = sp.default_filename.trim();
    }
    if (typeof sp.default_protect === "boolean") {
      state.prefs.defaultProtect = sp.default_protect;
    }

    normalizePrefsInPlace();
    saveLocalPrefs();
    applyPrefs();
    applyLanguage(state.prefs.language, { persist: false, notify: false });

    // Restore chat history & active_chat_id with staggered entrance
    const draft = memory.workspace_draft || {};
    if (Array.isArray(memory.history)) {
      state.memoryHistory = memory.history;
    }

    const preferredActiveId = sp.active_chat_id || memory.active_chat_id || null;
    let activeChat =
      preferredActiveId
        ? state.memoryHistory.find((item) => item.id === preferredActiveId) || null
        : null;
    if (!activeChat && state.memoryHistory.length > 0) {
      activeChat = state.memoryHistory[0];
    }
    state.activeHistoryId = activeChat ? activeChat.id : null;

    // Restore active target mode from active chat or Persistent Memory
    const savedMode =
      (activeChat && activeChat.mode) ||
      (draft.source && draft.mode) ||
      sp.active_mode ||
      "python";
    if (savedMode === "python" || savedMode === "javascript" || savedMode === "java") {
      state.activeMode = savedMode;
    }

    renderHistoryList({ animateAll: true, immediateIndicator: true });

    // Restore AI conversation history (chat-scoped preferred, fallback to global ai_memory)
    if (activeChat && Array.isArray(activeChat.messages) && activeChat.messages.length > 0) {
      state.aiHistory = deserializeChatMessages(activeChat);
      renderAiHistory();
    } else if (Array.isArray(memory.ai_memory) && memory.ai_memory.length > 0) {
      state.aiHistory = memory.ai_memory.map(mapStoredAiTurnToEntry);
      renderAiHistory();
    } else {
      state.aiHistory = [];
      renderAiHistory();
    }

    const ts = formatTimestamp(memory.updated_at);
    if (ts) {
      setMemoryIndicator("saved", "memory.autoSaved", "memory.loadedAt", { ts });
    } else {
      setMemoryIndicator("saved", "memory.autoSaved", "memory.persistentLoaded");
    }

    if (activeChat && typeof activeChat.source === "string") {
      if (activeChat.source.trim().length > 0) {
        return { hasDraft: true, draftSource: activeChat.source };
      }
      return { hasDraft: false, isBlankActiveChat: true };
    }
    if (typeof draft.source === "string" && draft.source.trim().length > 0) {
      return { hasDraft: true, draftSource: draft.source };
    }
    return { hasDraft: false };
  }

  async function bootstrap() {
    loadLocalPrefs();
    applyPrefs();
    applyLanguage(state.prefs.language, { persist: false, notify: false });
    syncModeUi();
    runIntroChoreography();

    requestAnimationFrame(() => syncAllSlidingIndicators(true));
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => syncAllSlidingIndicators(true));
    }

    // 1. Load Health, Modes & Persistent Memory
    const initialLang = getLang();
    const [health, modesInitial, memory] = await Promise.all([
      apiRequest("/api/health").catch(() => null),
      apiRequest(`/api/modes?lang=${encodeURIComponent(initialLang)}`).catch(() => null),
      apiRequest("/api/memory").catch(() => null),
    ]);

    const memoryResult = applyLoadedMemory(memory);
    const resolvedLang = getLang();
    const modes =
      resolvedLang !== initialLang
        ? (await apiRequest(`/api/modes?lang=${encodeURIComponent(resolvedLang)}`).catch(() => modesInitial))
        : modesInitial;

    if (health) {
      dom.headerVersion.textContent = `v${health.version}`;
      dom.infoAppVersion.textContent = `v${health.version}`;
    }

    if (modes) {
      renderModes(modes);
      syncModeUi();
    }

    // 2. Load command registry & examples matching restored mode + language
    const langParam = encodeURIComponent(resolvedLang);
    const [docs, examplesPayload] = await Promise.all([
      apiRequest(`/api/docs/commands?mode=${encodeURIComponent(state.activeMode)}&lang=${langParam}`).catch(() => null),
      apiRequest(`/api/examples?mode=${encodeURIComponent(state.activeMode)}&lang=${langParam}`).catch(() => null),
    ]);

    if (docs) {
      applyRegistryDocs(docs);
    }

    if (examplesPayload && Array.isArray(examplesPayload.examples)) {
      renderExamplesDropdown(examplesPayload.examples);
    }

    if (memoryResult.hasDraft) {
      loadCodeIntoEditor(memoryResult.draftSource, {
        switchToWorkspace: false,
        isExample: false,
        saveDraft: false,
      });
    } else if (memoryResult.isBlankActiveChat) {
      dom.editorInput.value = "";
      renderDiagnostics([]);
      renderPythonOutput(null, state.activeMode);
      syncEditorOverlay();
    } else if (examplesPayload && Array.isArray(examplesPayload.examples) && examplesPayload.examples.length > 0) {
      loadCodeIntoEditor(examplesPayload.examples[0].source, {
        switchToWorkspace: false,
        isExample: true,
        saveDraft: false,
      });
    } else {
      syncEditorOverlay();
    }

    await loadAiProviders();
    await loadAiConfig();
    updateMemoryStats();
    requestAnimationFrame(() => syncAllSlidingIndicators(true));
  }

  // =========================================================================
  // Event Listeners
  // =========================================================================

  function bindEvents() {
    // Sidebar Toggle & Backdrop
    if (dom.btnToggleSidebar) {
      dom.btnToggleSidebar.addEventListener("click", toggleSidebar);
    }
    if (dom.sidebarBackdrop) {
      dom.sidebarBackdrop.addEventListener("click", closeMobileSidebar);
    }

    // Primary navigation in left sidebar
    dom.navTabs.forEach((tab) => {
      tab.addEventListener("click", () => switchView(tab.dataset.view));
    });

    // Sidebar quick actions: New Draft & Flip Split
    if (dom.btnNewDraft) {
      dom.btnNewDraft.addEventListener("click", () => {
        createNewChat({ switchToWorkspace: true, focusTarget: "editor" });
      });
    }

    if (dom.btnToggleSplit) {
      dom.btnToggleSplit.addEventListener("click", () => {
        const nextLayout = state.prefs.splitLayout === "vertical" ? "horizontal" : "vertical";
        applySplitLayout(nextLayout);
        schedulePrefsSync();
        requestAnimationFrame(() => syncAllSlidingIndicators(true));
        showToast(nextLayout === "vertical" ? t("split.verticalToast") : t("split.horizontalToast"));
      });
    }

    // HISTORY Panel Actions (+ New & Clear)
    if (dom.btnNewChat) {
      dom.btnNewChat.addEventListener("click", () => {
        createNewChat({ focusTarget: "auto" });
      });
    }

    if (dom.btnHistoryClear) {
      dom.btnHistoryClear.addEventListener("click", clearAllHistory);
    }

    if (dom.historyList) {
      dom.historyList.addEventListener("click", (ev) => {
        const delBtn = ev.target.closest("[data-history-delete]");
        if (delBtn) {
          ev.stopPropagation();
          deleteHistoryEntry(delBtn.dataset.historyDelete);
          return;
        }
        const loadBtn = ev.target.closest("[data-history-load]");
        if (loadBtn) {
          loadHistoryEntry(loadBtn.dataset.historyLoad);
        }
      });

      if (typeof ResizeObserver !== "undefined") {
        const historyResizeObs = new ResizeObserver(() => {
          positionHistoryActiveIndicator({ immediate: true });
        });
        historyResizeObs.observe(dom.historyList);
      }
    }

    // Target language mode switcher (Python <-> JavaScript <-> Java)
    dom.modeSwitcher.addEventListener("click", (ev) => {
      if (ev.button !== 0 || aeroLensRuntime.activeDragSession) return;
      const chip = ev.target.closest(".mode-chip.is-implemented");
      if (!chip || chip.disabled) return;
      switchLanguageMode(chip.dataset.mode, { animatePill: true });
    });

    // Secret Frutiger Aero trigger (5x click on brand logo)
    if (dom.brandLogo) {
      dom.brandLogo.addEventListener("click", handleBrandSecretClick);
    }

    // Gear button -> Settings Slide-Over Drawer
    if (dom.btnOpenSettings) {
      dom.btnOpenSettings.addEventListener("click", () => {
        if (state.settingsOpen) closeSettingsModal();
        else openSettingsModal();
      });
    }
    if (dom.btnCloseSettings) {
      dom.btnCloseSettings.addEventListener("click", closeSettingsModal);
    }
    if (dom.settingsModalBackdrop) {
      dom.settingsModalBackdrop.addEventListener("click", closeSettingsModal);
    }

    // Bottom-left Licenses button -> Licenses & Legal Policies Drawer
    if (dom.btnOpenLicenses) {
      dom.btnOpenLicenses.addEventListener("click", () => {
        if (state.licensesOpen) closeLicensesModal();
        else openLicensesModal();
      });
    }
    if (dom.btnCloseLicenses) {
      dom.btnCloseLicenses.addEventListener("click", closeLicensesModal);
    }
    if (dom.licensesModalBackdrop) {
      dom.licensesModalBackdrop.addEventListener("click", closeLicensesModal);
    }
    if (dom.btnCopyLicenseDoc) {
      dom.btnCopyLicenseDoc.addEventListener("click", copyActiveLegalDocument);
    }
    if (dom.licensesTabs) {
      dom.licensesTabs.addEventListener("click", (ev) => {
        const tab = ev.target.closest("[data-legal-doc-id]");
        if (!tab) return;
        selectLegalDocument(tab.dataset.legalDocId);
      });
    }
    if (dom.licensesDocBody) {
      dom.licensesDocBody.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-legal-retry]")) {
          loadLegalDocuments(true);
        }
      });
    }

    // Escape closes active modal drawer (Licenses, Settings, or Quick Help)
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        if (state.licensesOpen) {
          ev.preventDefault();
          closeLicensesModal();
        } else if (state.settingsOpen) {
          ev.preventDefault();
          closeSettingsModal();
        } else if (state.codingHelpOpen) {
          ev.preventDefault();
          toggleCodingHelpDrawer(false);
          if (dom.editorInput) dom.editorInput.focus();
        }
      }
    });

    // Interface language selector (#set-language)
    if (dom.setLanguage) {
      dom.setLanguage.addEventListener("change", () => {
        applyLanguage(dom.setLanguage.value, { persist: true, notify: true, reloadBackend: true });
      });
    }

    // Visual theme cards in Settings modal
    if (dom.themeCardsGrid) {
      dom.themeCardsGrid.addEventListener("click", (ev) => {
        const card = ev.target.closest(".theme-card");
        if (!card || card.hidden) return;
        const chosen = card.dataset.themeChoice;
        if (!chosen) return;
        applyTheme(chosen);
        schedulePrefsSync(true);
        const meta = THEME_META[state.prefs.theme] || THEME_META.dark;
        showToast(t("theme.toast", { name: meta.full }));
        if (SECRET_THEMES.includes(chosen)) {
          playAeroRevealAnimation();
        }
        requestAnimationFrame(() => syncAllSlidingIndicators(true));
      });
    }

    // Output subtabs
    dom.outputTabs.forEach((tab) => {
      tab.addEventListener("click", () => switchOutputTab(tab.dataset.outtab));
    });

    dom.btnOpenDiagnostics.addEventListener("click", () => switchOutputTab("diagnostics"));

    // Keep sliding indicators & copilot width synced on resize
    let resizeRaf = 0;
    window.addEventListener("resize", () => {
      cancelAnimationFrame(resizeRaf);
      resizeRaf = requestAnimationFrame(() => {
        if (!isMobileViewport()) {
          closeMobileSidebar();
        }
        if (state.activeView === "ai") {
          applyCopilotWidth(state.prefs.copilotWidth);
          if (dom.copilotResizer) {
            dom.copilotResizer.hidden = isCompactCopilotViewport();
          }
        }
        syncAllSlidingIndicators(true);
      });
    });

    // Example dropdown
    dom.exampleSelect.addEventListener("change", () => {
      const id = dom.exampleSelect.value;
      if (!id) return;
      const ex = state.examples.find((item) => item.id === id);
      if (ex) {
        loadCodeIntoEditor(ex.source, {
          switchToWorkspace: false,
          label: t("workspace.exampleLoaded", { title: ex.title }),
          isExample: true,
          saveDraft: true,
        });
      }
      dom.exampleSelect.value = "";
    });

    // Workspace actions
    dom.btnValidate.addEventListener("click", validateSource);
    dom.btnTranspile.addEventListener("click", () =>
      transpileSource({ silent: false, switchToErrors: true, recordHistory: true })
    );
    dom.btnRun.addEventListener("click", runInSandbox);
    dom.btnRunPanel.addEventListener("click", runInSandbox);
    dom.btnToggleExport.addEventListener("click", () => toggleExportDrawer());

    dom.exportFilename.addEventListener("input", () => {
      dom.exportFilename.dataset.userEdited = "1";
    });
    dom.btnExportServer.addEventListener("click", exportToServer);
    dom.btnExportDownload.addEventListener("click", downloadTargetFile);

    dom.btnCopyPython.addEventListener("click", async () => {
      const modeMeta = getModeMeta();
      if (!state.lastPythonCode) {
        showToast(t("output.copyEmpty", { name: modeMeta.name }));
        return;
      }
      try {
        await navigator.clipboard.writeText(state.lastPythonCode);
        showToast(t("output.copiedToast", { name: modeMeta.name }));
      } catch {
        showToast(t("output.clipboardUnavailable"));
      }
    });

    if (dom.btnCopyMcpConfig) {
      dom.btnCopyMcpConfig.addEventListener("click", async () => {
        const text = dom.mcpConfigPreview ? dom.mcpConfigPreview.textContent.trim() : "";
        if (!text) return;
        try {
          await navigator.clipboard.writeText(text);
          showToast(t("mcp.copiedToast"));
        } catch {
          showToast(t("output.clipboardUnavailable"));
        }
      });
    }

    // Editor: input, scroll, cursor, keyboard, autocomplete, coding assist & auto-save
    dom.editorInput.addEventListener("input", () => {
      syncEditorOverlay();
      triggerAutocomplete(false);
      updateCodingAssist();
      scheduleAutoTranspile();
      scheduleDraftSave();
    });

    dom.editorInput.addEventListener("scroll", () => {
      dom.editorHighlight.scrollTop = dom.editorInput.scrollTop;
      dom.editorHighlight.scrollLeft = dom.editorInput.scrollLeft;
      dom.editorGutter.scrollTop = dom.editorInput.scrollTop;
      if (state.autocomplete.open) closeAutocomplete();
    });

    dom.editorInput.addEventListener("click", () => {
      renderGutter();
      closeAutocomplete();
      updateCodingAssist();
    });

    dom.editorInput.addEventListener("keyup", (ev) => {
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown"].includes(ev.key)) {
        renderGutter();
        updateCodingAssist();
      }
    });

    dom.editorInput.addEventListener("keydown", (ev) => {
      if (state.autocomplete.open) {
        if (ev.key === "ArrowDown") {
          ev.preventDefault();
          state.autocomplete.selectedIndex =
            (state.autocomplete.selectedIndex + 1) % state.autocomplete.items.length;
          renderAutocompleteList();
          return;
        }
        if (ev.key === "ArrowUp") {
          ev.preventDefault();
          state.autocomplete.selectedIndex =
            (state.autocomplete.selectedIndex - 1 + state.autocomplete.items.length) %
            state.autocomplete.items.length;
          renderAutocompleteList();
          return;
        }
        if (ev.key === "Enter" || ev.key === "Tab") {
          ev.preventDefault();
          applyAutocomplete(state.autocomplete.selectedIndex);
          return;
        }
        if (ev.key === "Escape") {
          ev.preventDefault();
          closeAutocomplete();
          return;
        }
      }

      if (ev.key === "F1" || ((ev.ctrlKey || ev.metaKey) && ev.key === "/")) {
        ev.preventDefault();
        toggleCodingHelpDrawer();
        return;
      }

      if (ev.ctrlKey && ev.code === "Space") {
        ev.preventDefault();
        triggerAutocomplete(true);
        return;
      }

      if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
        ev.preventDefault();
        transpileSource({ silent: false, switchToErrors: true, recordHistory: true });
        return;
      }

      if (ev.key === "Tab" && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault();
        const start = dom.editorInput.selectionStart;
        const end = dom.editorInput.selectionEnd;
        const spaces = " ".repeat(state.prefs.tabSize);
        const val = dom.editorInput.value;
        dom.editorInput.value = val.slice(0, start) + spaces + val.slice(end);
        dom.editorInput.setSelectionRange(start + spaces.length, start + spaces.length);
        syncEditorOverlay();
        updateCodingAssist();
        scheduleAutoTranspile();
        scheduleDraftSave();
      }
    });

    // Coding Assist Bar & Quick Help Command Finder events
    if (dom.btnToggleCodingHelp) {
      dom.btnToggleCodingHelp.addEventListener("click", () => toggleCodingHelpDrawer());
    }
    if (dom.btnCloseCodingHelp) {
      dom.btnCloseCodingHelp.addEventListener("click", () => {
        toggleCodingHelpDrawer(false);
        if (dom.editorInput) dom.editorInput.focus();
      });
    }
    if (dom.codingHelpSearch) {
      dom.codingHelpSearch.addEventListener("input", () => {
        state.codingHelpQuery = dom.codingHelpSearch.value;
        renderCodingHelpList();
      });
    }
    if (dom.codingHelpClasses) {
      dom.codingHelpClasses.addEventListener("click", (ev) => {
        const pill = ev.target.closest("[data-help-class]");
        if (!pill) return;
        state.codingHelpClass = pill.dataset.helpClass || "ALL";
        renderCodingHelpClasses();
        renderCodingHelpList();
      });
    }
    if (dom.codingHelpList) {
      dom.codingHelpList.addEventListener("click", (ev) => {
        const card = ev.target.closest("[data-help-insert]");
        if (!card) return;
        const cmd = findCommandById(card.dataset.helpInsert);
        if (!cmd) return;
        const { snippet, cursorDelta } = buildCommandSnippet(cmd, "");
        insertTextAtCursor(snippet, cursorDelta, { toastLabel: `${cmd.id} (${cmd.name})` });
      });
    }
    if (dom.codingAssistContent) {
      dom.codingAssistContent.addEventListener("click", (ev) => {
        const chip = ev.target.closest("[data-assist-cmd]");
        if (!chip) return;
        const idx = Number(chip.dataset.assistIdx);
        const item = Array.isArray(state._assistChipItems) ? state._assistChipItems[idx] : null;
        const cmd = (item && item.cmd) || findCommandById(chip.dataset.assistCmd);
        if (!cmd) return;
        if (item && item.snippet) {
          insertTextAtCursor(item.snippet, item.cursorDelta, { toastLabel: `${cmd.id} (${cmd.name})` });
        } else {
          const { snippet, cursorDelta } = buildCommandSnippet(cmd, "");
          insertTextAtCursor(snippet, cursorDelta, { toastLabel: `${cmd.id} (${cmd.name})` });
        }
      });
    }
    if (dom.btnAssistExample) {
      dom.btnAssistExample.addEventListener("click", () => {
        const cmd = state.activeAssistCommand;
        if (!cmd) return;
        const ex = getCommandExampleQodely(cmd);
        if (!ex) return;
        insertTextAtCursor(ex, ex.length);
        showToast(t("assist.exampleInserted", { id: cmd.id }));
      });
    }
    if (dom.btnAssistDocs) {
      dom.btnAssistDocs.addEventListener("click", () => {
        const cmd = state.activeAssistCommand;
        if (!cmd) return;
        state.docsClass = "ALL";
        state.docsQuery = cmd.id;
        if (dom.docsSearch) dom.docsSearch.value = cmd.id;
        switchView("docs");
        refreshDocsView({ animate: true });
      });
    }
    if (dom.btnErrorQuickfix) {
      dom.btnErrorQuickfix.addEventListener("click", () => {
        const idx = Number(dom.btnErrorQuickfix.dataset.quickfixIndex);
        const fix = state.lastQuickFixes[idx];
        if (fix) applyQuickFix(fix);
      });
    }

    dom.acList.addEventListener("mousedown", (ev) => {
      const item = ev.target.closest(".ac-item");
      if (!item) return;
      ev.preventDefault();
      const idx = Number(item.dataset.acIndex);
      applyAutocomplete(idx);
    });

    document.addEventListener("mousedown", (ev) => {
      if (
        state.autocomplete.open &&
        !dom.acPopup.contains(ev.target) &&
        ev.target !== dom.editorInput
      ) {
        closeAutocomplete();
      }
    });

    // Clickable diagnostics + 1-click Quick-Fix buttons
    dom.diagnosticsList.addEventListener("click", (ev) => {
      const qfBtn = ev.target.closest(".diag-quickfix-btn");
      if (qfBtn) {
        ev.stopPropagation();
        const fix = state.lastQuickFixes[Number(qfBtn.dataset.quickfixIndex)];
        if (fix) applyQuickFix(fix);
        return;
      }
      const item = ev.target.closest(".diag-item");
      if (!item) return;
      const diag = state.lastDiagnostics[Number(item.dataset.diagIndex)];
      if (diag) jumpToPosition(diag.line, diag.column, diag.length);
    });

    dom.diagnosticsList.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      if (ev.target.closest(".diag-quickfix-btn")) return;
      const item = ev.target.closest(".diag-item");
      if (!item) return;
      ev.preventDefault();
      const diag = state.lastDiagnostics[Number(item.dataset.diagIndex)];
      if (diag) jumpToPosition(diag.line, diag.column, diag.length);
    });

    // AI Copilot dock header, config drawer & chat events
    if (dom.btnAiToggleConfig) {
      dom.btnAiToggleConfig.addEventListener("click", () => toggleAiConfigDrawer());
    }
    if (dom.btnAiClose) {
      dom.btnAiClose.addEventListener("click", () => switchView("workspace"));
    }

    dom.aiProvider.addEventListener("change", async () => {
      const selectedProv = dom.aiProvider.value;
      applyProviderDefaultsToForms(selectedProv);
      await updateAiConfig({ provider: selectedProv }, dom.aiSidebarStatus);
      const meta = getAiProviderMeta(selectedProv);
      const hasConfiguredKey = Boolean(
        state.aiConfig &&
          state.aiConfig.provider === selectedProv &&
          (state.aiConfig.saved_api_key_configured || state.aiConfig.api_key_configured)
      );
      if (meta.requires_api_key && !hasConfiguredKey && !state.aiConfigDrawerOpen) {
        toggleAiConfigDrawer(true);
      }
    });

    dom.aiSessionKey.addEventListener("input", () => {
      state.sessionApiKey = dom.aiSessionKey.value;
    });

    dom.aiQuickConfigForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const meta = getAiProviderMeta(dom.aiProvider.value);
      const typedKey = dom.aiSessionKey ? dom.aiSessionKey.value.trim() : "";
      const payload = {
        provider: dom.aiProvider.value,
        model: dom.aiModel.value.trim(),
        base_url: dom.aiBaseUrl.value.trim(),
        api_key_env: (dom.setAiKeyEnv && dom.setAiKeyEnv.value.trim()) || meta.default_api_key_env,
      };
      if (typedKey) {
        payload.api_key = typedKey;
      }
      updateAiConfig(payload, dom.aiSidebarStatus);
    });

    if (dom.btnAiClearSavedKey) {
      dom.btnAiClearSavedKey.addEventListener("click", () => {
        clearSavedApiKeyForProvider(dom.aiProvider.value, dom.aiSidebarStatus);
      });
    }

    dom.btnAiTestSidebar.addEventListener("click", () => testAiConnection(dom.aiSidebarStatus));

    dom.presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        dom.aiPromptInput.value = btn.dataset.prompt || "";
        dom.aiPromptInput.focus();
      });
    });

    // AI Copilot quick follow-up chips
    if (dom.aiFollowupChips) {
      dom.aiFollowupChips.addEventListener("click", async (ev) => {
        const chip = ev.target.closest("[data-followup]");
        if (!chip) return;
        const targetMode = chip.dataset.followupMode;
        if (targetMode && targetMode !== state.activeMode) {
          await switchLanguageMode(targetMode, { animatePill: true, preserveEditor: true });
        }
        if (dom.aiIncludeCurrentCode && dom.editorInput.value.trim()) {
          dom.aiIncludeCurrentCode.checked = true;
        }
        dom.aiPromptInput.value = chip.dataset.followup || "";
        dom.aiPromptInput.focus();
      });
    }

    dom.aiPromptForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      submitAiPrompt(dom.aiPromptInput.value);
    });

    dom.aiPromptInput.addEventListener("keydown", (ev) => {
      if (ev.isComposing) return;
      if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey || !ev.shiftKey)) {
        ev.preventDefault();
        submitAiPrompt(dom.aiPromptInput.value);
      }
    });

    dom.btnAiClearHistory.addEventListener("click", clearAiMemory);

    dom.aiHistory.addEventListener("click", async (ev) => {
      const btn = ev.target.closest("[data-ai-action]");
      if (!btn) return;
      const idx = Number(btn.dataset.aiIdx);
      const entry = state.aiHistory[idx];
      if (!entry || !entry.result) return;

      const action = btn.dataset.aiAction;
      if (action === "clarify-chip") {
        const card = btn.closest(".ai-clarify-card");
        const qIdx = btn.dataset.clarifyQidx;
        const val = btn.dataset.clarifyVal || "";
        if (card) {
          const wasSelected = btn.classList.contains("is-selected");
          card
            .querySelectorAll(`.ai-clarify-chip[data-clarify-qidx="${qIdx}"]`)
            .forEach((chip) => chip.classList.remove("is-selected"));
          const input = card.querySelector(`.ai-clarify-input[data-clarify-input="${qIdx}"]`);
          if (!wasSelected) {
            btn.classList.add("is-selected");
            if (input) input.value = val;
          } else if (input && input.value === val) {
            input.value = "";
          }
        }
        return;
      }

      if (action === "clarify-submit") {
        const card = btn.closest(".ai-clarify-card");
        const lines = [];
        if (card) {
          card.querySelectorAll(".ai-clarify-item").forEach((item, i) => {
            const input = item.querySelector(".ai-clarify-input");
            const selectedChip = item.querySelector(".ai-clarify-chip.is-selected");
            const qText = (input && input.dataset.clarifyQuestion) || `Q${i + 1}`;
            const ans =
              (input && input.value.trim()) ||
              (selectedChip && selectedChip.dataset.clarifyVal) ||
              "";
            if (ans) {
              lines.push(`${i + 1}. ${qText} -> ${ans}`);
            }
          });
        }
        entry.clarificationStatus = "answered";
        renderAiHistory();
        const combinedPrompt = lines.length
          ? `${entry.prompt}\n\n${t("ai.clarifyAnswersHeader")}\n${lines.join("\n")}`
          : entry.prompt;
        await submitAiPrompt(combinedPrompt, { allowQuestions: false });
        return;
      }

      if (action === "clarify-skip") {
        entry.clarificationStatus = "skipped";
        renderAiHistory();
        await submitAiPrompt(entry.prompt, { allowQuestions: false });
        return;
      }

      const res = entry.result;
      const entryMode = normalizeModeId(res.mode || entry.mode || "python");
      const modeMeta = getModeMeta(entryMode);
      const pipeline = res.pipeline_result || res.transpile || null;
      const qodelyCode = res.qodely_code || (pipeline && pipeline.source) || "";
      const targetCode = extractAiEntryTargetCode(res, entryMode);

      if (action === "adopt" && qodelyCode) {
        if (state.activeMode !== entryMode) {
          await switchLanguageMode(entryMode, { animatePill: true, preserveEditor: true });
        }
        const keepCopilotOpen = state.activeView === "ai";
        loadCodeIntoEditor(qodelyCode, {
          switchToWorkspace: !keepCopilotOpen,
          label: t("ai.adoptedToast", { name: modeMeta.name }),
          saveDraft: true,
          recordHistory: true,
          origin: "ai",
        });
        if (keepCopilotOpen) {
          switchOutputTab("python");
          playEditorApplyPulse();
        }
      } else if (action === "copy-target" && targetCode) {
        try {
          await navigator.clipboard.writeText(targetCode);
          showToast(t("ai.copiedTargetToast", { name: modeMeta.name }));
        } catch {
          showToast(t("output.clipboardUnavailable"));
        }
      }
    });

    // Documentation events
    dom.docsClassFilters.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-docs-class]");
      if (!btn) return;
      state.docsClass = btn.dataset.docsClass;
      refreshDocsView({ animate: true });
    });

    dom.docsSearch.addEventListener("input", () => {
      state.docsQuery = dom.docsSearch.value;
      clearTimeout(state.docsSearchTimer);
      state.docsSearchTimer = setTimeout(() => refreshDocsView({ animate: false }), 130);
    });

    dom.docsList.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-doc-load-cmd]");
      if (!btn) return;
      const cmdId = btn.dataset.docLoadCmd;
      const cmd = state.allCommands.find((c) => c.id === cmdId);
      if (cmd && cmd.examples && cmd.examples[0]) {
        loadCodeIntoEditor(cmd.examples[0].qodely, {
          switchToWorkspace: true,
          label: t("docs.exampleLoadedToast", { id: cmd.id, name: cmd.name }),
          saveDraft: true,
        });
      }
    });

    // Settings drawer AI & preferences events
    dom.setAiProvider.addEventListener("change", () => {
      applyProviderDefaultsToForms(dom.setAiProvider.value);
    });

    dom.settingsAiForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const typedKey = dom.setAiApiKey ? dom.setAiApiKey.value.trim() : "";
      const payload = {
        provider: dom.setAiProvider.value,
        model: dom.setAiModel.value.trim(),
        base_url: dom.setAiBaseUrl.value.trim(),
        api_key_env: dom.setAiKeyEnv.value.trim(),
        timeout_seconds: Number(dom.setAiTimeout.value) || 30,
        temperature: Number(dom.setAiTemperature.value) || 0.0,
      };
      if (typedKey) {
        payload.api_key = typedKey;
      }
      updateAiConfig(payload, dom.settingsAiFeedback);
    });

    if (dom.btnClearSavedKey) {
      dom.btnClearSavedKey.addEventListener("click", () => {
        clearSavedApiKeyForProvider(dom.setAiProvider.value, dom.settingsAiFeedback);
      });
    }

    dom.btnSettingsAiTest.addEventListener("click", () =>
      testAiConnection(dom.settingsAiFeedback)
    );

    if (dom.setSplitLayout) {
      dom.setSplitLayout.addEventListener("change", () => {
        applySplitLayout(dom.setSplitLayout.value);
        schedulePrefsSync();
        requestAnimationFrame(() => syncAllSlidingIndicators(true));
      });
    }

    dom.setFontSize.addEventListener("input", () => {
      state.prefs.fontSize = Number(dom.setFontSize.value);
      applyPrefs();
      renderGutter();
      schedulePrefsSync();
    });

    dom.setTabSize.addEventListener("change", () => {
      state.prefs.tabSize = Number(dom.setTabSize.value);
      applyPrefs();
      schedulePrefsSync();
    });

    dom.setAutoTranspile.addEventListener("change", () => {
      state.prefs.autoTranspile = dom.setAutoTranspile.checked;
      applyPrefs();
      schedulePrefsSync();
    });

    dom.setDefaultFilename.addEventListener("change", () => {
      state.prefs.defaultFilename = dom.setDefaultFilename.value.trim() || "program.py";
      delete dom.exportFilename.dataset.userEdited;
      applyPrefs();
      schedulePrefsSync();
    });

    dom.setDefaultProtect.addEventListener("change", () => {
      state.prefs.defaultProtect = dom.setDefaultProtect.checked;
      applyPrefs();
      schedulePrefsSync();
    });

    if (dom.btnSettingsClearHistory) {
      dom.btnSettingsClearHistory.addEventListener("click", clearAllHistory);
    }
    if (dom.btnSettingsClearAi) {
      dom.btnSettingsClearAi.addEventListener("click", clearAiMemory);
    }

    initSplitResizer();
    initCopilotResizer();
    initGearMotion();
    initButtonMicroInteractions();
    initAeroOpticalFilters();
    initAeroPillDragScrub();
    initAeroPointerLensGlint();
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    bootstrap();
  });
})();
