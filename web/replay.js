// Real Eclipse SUMO v0.5 Live Traffic Replay component for Av. Pereira Barreto & Corredor ABD.
// Zero dependencies, works over HTTPS (GitHub Pages) and local file:// via web/replay_data.js.
(function () {
  "use strict";

  const REPLAY_COPY = {
    pt: {
      title: "Replay real do trânsito · Av. Pereira Barreto",
      sub: "Física real Eclipse SUMO v0.5 · 9 semáforos · Corredor ABD · 07:19–07:27",
      peak: "PICO",
      pause: "Pausar",
      play: "Tocar",
      fullscreen: "Tela cheia ↗",
      backReport: "← Relatório completo",
      beforeTag: "Antes",
      beforeTitle: "Semáforos sem sincronia (Base · EXP-00)",
      afterTagGood: "Depois",
      afterTagWarn: "Armadilha",
      afterTitles: {
        "EXP-02": "1. Só Onda Verde · R$ 0 em obras (EXP-02)",
        "EXP-06": "2. Onda Verde + 10% Horários + Ônibus (EXP-06)",
        "EXP-01": "O que NÃO fazer: +15s avenida / −15s laterais (EXP-01)"
      },
      scenBtns: [
        { id: "EXP-02", label: "1. Onda Verde (R$ 0)" },
        { id: "EXP-06", label: "2. Onda + Horários (−52%)" },
        { id: "EXP-01", label: "Não fazer: Roubar lateral", warn: true }
      ],
      zoomLbl: "Foco:",
      zooms: [
        { id: "all", label: "Corredor todo (2,4 km)" },
        { id: "s5", label: "Av. Gilda (S5)" },
        { id: "s8", label: "Caminho do Pilar (S8)" },
        { id: "s1", label: "Centro / R. Airó (S1–S3)" }
      ],
      hud: {
        stopped: "Parados agora",
        cars: "carros",
        avgCar: "Carro",
        abd: "Trólebus",
        side: "Laterais",
        wait: "Espera acum.",
        boarding: "parada",
        vehMin: "veíc-min"
      },
      dirSouth: "◀ SÃO BERNARDO (SUL)",
      dirNorth: "SANTO ANDRÉ CENTRO (NORTE) ▶",
      dirSouthSm: "◀ SBC (SUL)",
      dirNorthSm: "CENTRO (NORTE) ▶",
      cycleEnd: "07:27 (3 ciclos completos)",
      legend: [
        { cls: "sw-red", label: "Parado / fila (<5 km/h)" },
        { cls: "sw-amb", label: "Lento (5–22 km/h)" },
        { cls: "sw-grn", label: "Fluindo (>22 km/h)" },
        { cls: "sw-bus", label: "Trólebus Corredor ABD" },
        { cls: "sw-sig", label: "Semáforos reais S1–S9" }
      ],
      foot: "Trajetórias reais SUMO (semente 42, 07:19–07:27). Ganho auditado na hora cheia (20 sementes): −24,6% (Onda Verde R$ 0) / −51,6% (Onda + Horários). Contagens aguardando DET (LAI 12001820269).",
      loading: "Carregando trajetórias reais do SUMO..."
    },
    en: {
      title: "Live Traffic Replay · Av. Pereira Barreto",
      sub: "Real Eclipse SUMO v0.5 physics · 9 signals · Corredor ABD · 07:19–07:27",
      peak: "PEAK",
      pause: "Pause",
      play: "Play",
      fullscreen: "Full screen ↗",
      backReport: "← Full report",
      beforeTag: "Before",
      beforeTitle: "Unsynced Traffic Lights (Baseline · EXP-00)",
      afterTagGood: "After",
      afterTagWarn: "Trap",
      afterTitles: {
        "EXP-02": "1. Green Wave Only · R$ 0 roadwork (EXP-02)",
        "EXP-06": "2. Green Wave + Stagger + Bus Priority (EXP-06)",
        "EXP-01": "What NOT to do: +15s main / −15s side streets (EXP-01)"
      },
      scenBtns: [
        { id: "EXP-02", label: "1. Green Wave (R$ 0)" },
        { id: "EXP-06", label: "2. Wave + Stagger (−52%)" },
        { id: "EXP-01", label: "Trap: Steal side green", warn: true }
      ],
      zoomLbl: "Zoom:",
      zooms: [
        { id: "all", label: "Full corridor (2.4 km)" },
        { id: "s5", label: "Av. Gilda (S5)" },
        { id: "s8", label: "Caminho do Pilar (S8)" },
        { id: "s1", label: "Centro / R. Airó (S1–S3)" }
      ],
      hud: {
        stopped: "Stopped now",
        cars: "cars",
        avgCar: "Car",
        abd: "Trolleybus",
        side: "Side Q",
        wait: "Wait wasted",
        boarding: "at stop",
        vehMin: "veh-min"
      },
      dirSouth: "◀ SÃO BERNARDO (SOUTH)",
      dirNorth: "SANTO ANDRÉ CENTRO (NORTH) ▶",
      dirSouthSm: "◀ SBC (SOUTH)",
      dirNorthSm: "CENTRO (NORTH) ▶",
      cycleEnd: "07:27 (3 full cycles)",
      legend: [
        { cls: "sw-red", label: "Stopped / jam (<5 km/h)" },
        { cls: "sw-amb", label: "Slow (5–22 km/h)" },
        { cls: "sw-grn", label: "Moving (>22 km/h)" },
        { cls: "sw-bus", label: "Corredor ABD Trolleybus" },
        { cls: "sw-sig", label: "Live signals S1–S9" }
      ],
      foot: "Real SUMO trajectories (seed 42, 07:19–07:27). Audited 1h gains (20 seeds): −24.6% (R$ 0 Green Wave) / −51.6% (Wave + Stagger). Car volumes pending DET e-SIC #12001820269.",
      loading: "Decoding real SUMO trajectories..."
    }
  };

  let cachedDataPromise = null;

  async function loadReplayData() {
    if (cachedDataPromise) return cachedDataPromise;
    cachedDataPromise = (async () => {
      const b64 = window.CORRIDOR_REPLAY_GZ_B64;
      if (!b64) throw new Error("Missing window.CORRIDOR_REPLAY_GZ_B64 (replay_data.js not loaded)");
      const binStr = atob(b64);
      const bytes = new Uint8Array(binStr.length);
      for (let i = 0; i < binStr.length; i++) bytes[i] = binStr.charCodeAt(i);
      const ds = new DecompressionStream("gzip");
      const stream = new Blob([bytes]).stream().pipeThrough(ds);
      const txt = await new Response(stream).text();
      const raw = JSON.parse(txt);

      const decoded = {};
      const bounds = raw.roads.bounds;
      const uSpan = bounds.uMax - bounds.uMin;
      const vSpan = bounds.vMax - bounds.vMin;
      for (const k of Object.keys(raw.scenarios)) {
        const sc = raw.scenarios[k];
        const colStr = atob(sc.colB64);
        const col = new Uint8Array(colStr.length);
        for (let i = 0; i < colStr.length; i++) col[i] = colStr.charCodeAt(i);
        const nRec = sc.nRec;
        const frames = [];
        let idx = 0;
        for (let f = 0; f < sc.counts.length; f++) {
          const cnt = sc.counts[f];
          const map = new Map();
          for (let i = 0; i < cnt; i++) {
            const id = col[idx] | (col[nRec + idx] << 8);
            const uq = col[2 * nRec + idx] | (col[3 * nRec + idx] << 8);
            const vq = col[4 * nRec + idx] | (col[5 * nRec + idx] << 8);
            const meta = col[6 * nRec + idx];
            idx++;
            map.set(id, {
              u: bounds.uMin + (uq / 65535) * uSpan,
              v: bounds.vMin + (vq / 65535) * vSpan,
              type: (meta >> 6) & 3,
              spd: meta & 63
            });
          }
          frames.push(map);
        }
        decoded[k] = { frames, tls: sc.tls, tel: sc.tel };
      }
      return { raw, decoded };
    })();
    return cachedDataPromise;
  }

  function injectStyles() {
    if (document.getElementById("crp-styles")) return;
    const st = document.createElement("style");
    st.id = "crp-styles";
    st.textContent = `
      .crp-deck {
        background: #0b1118;
        color: #e2e8f0;
        border: 1px solid #1e293b;
        border-radius: 14px;
        padding: 15px;
        display: flex;
        flex-direction: column;
        gap: 11px;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
        overflow: hidden;
      }
      .crp-deck.is-full {
        border-radius: 0;
        border: none;
        min-height: 100%;
        padding: 16px 20px 22px;
      }
      .crp-top {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }
      .crp-brand { display: flex; align-items: center; gap: 10px; }
      .crp-dot {
        width: 8px; height: 8px; border-radius: 50%;
        background: #10b981; box-shadow: 0 0 10px #10b981; flex-shrink: 0;
      }
      .crp-title { font-size: 14.5px; font-weight: 700; color: #f8fafc; letter-spacing: -0.01em; }
      .crp-sub {
        font-size: 11px; color: #94a3b8;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      }
      .crp-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
      .crp-clock {
        display: inline-flex; align-items: center; gap: 7px;
        background: #111927; border: 1px solid #1e293b; border-radius: 8px;
        padding: 5px 10px;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      }
      .crp-clock-lbl { font-size: 10px; color: #64748b; font-weight: 700; }
      .crp-clock-val { font-size: 13.5px; font-weight: 700; color: #38bdf8; min-width: 64px; }
      .crp-btn {
        background: #131d2c; color: #cbd5e1; border: 1px solid #263449;
        border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;
        cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
        transition: background 0.12s, border-color 0.12s, color 0.12s;
      }
      .crp-btn:hover { background: #1e293b; color: #ffffff; }
      .crp-btn.play { min-width: 68px; justify-content: center; background: #1d4ed8; border-color: #3b82f6; color: #fff; }
      .crp-btn.play:hover { background: #2563eb; }
      .crp-btn.active { background: #0d7a6f; border-color: #14b8a6; color: #ffffff; }
      .crp-btn.warn.active { background: #b93822; border-color: #ef4444; color: #ffffff; }
      .crp-seg {
        display: inline-flex; flex-wrap: wrap; background: #111927;
        border: 1px solid #1e293b; border-radius: 8px; padding: 2px; gap: 2px;
      }
      .crp-seg .crp-btn { border: none; background: transparent; padding: 4px 8px; font-size: 11.5px; }
      .crp-seg .crp-btn.active { background: #0d7a6f; color: #fff; }
      .crp-seg .crp-btn.warn.active { background: #b93822; color: #fff; }
      .crp-bar2 {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
      }
      .crp-zoom-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11.5px; color: #94a3b8; }
      .crp-scrub-row {
        display: flex; align-items: center; gap: 10px; font-size: 11px; color: #94a3b8;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      }
      .crp-scrub { flex: 1; accent-color: #14b8a6; height: 4px; cursor: pointer; }
      .crp-panel {
        background: #0e1621; border: 1px solid #1e293b; border-radius: 10px; overflow: hidden;
      }
      .crp-phead {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 8px; padding: 8px 12px; background: #111a27; border-bottom: 1px solid #1e293b;
      }
      .crp-plbl { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 12.5px; color: #f8fafc; }
      .crp-tag {
        font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 999px;
        letter-spacing: 0.04em; text-transform: uppercase; flex-shrink: 0;
      }
      .crp-tag.bad { background: rgba(239, 68, 68, 0.16); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.35); }
      .crp-tag.good { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
      .crp-tag.warn { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4); }
      .crp-hud {
        display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 11.5px;
      }
      .crp-m { color: #94a3b8; white-space: nowrap; }
      .crp-m b { color: #f8fafc; font-weight: 700; }
      .crp-m b.bad { color: #f87171; }
      .crp-m b.good { color: #34d399; }
      .crp-m b.cyan { color: #38bdf8; }
      .crp-m b.amb { color: #fbbf24; }
      .crp-cwrap { position: relative; width: 100%; height: 196px; background: #090e15; }
      .crp-deck.is-full .crp-cwrap { height: 245px; }
      .crp-cwrap canvas { display: block; width: 100%; height: 100%; }
      .crp-legend {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 8px; font-size: 11px; color: #94a3b8; padding-top: 2px;
      }
      .crp-litems { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
      .crp-lg { display: inline-flex; align-items: center; gap: 5px; }
      .crp-sw { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
      .crp-sw.sw-red { background: #ef4444; box-shadow: 0 0 6px #ef4444; }
      .crp-sw.sw-amb { background: #f59e0b; }
      .crp-sw.sw-grn { background: #10b981; }
      .crp-sw.sw-bus { width: 15px; height: 6px; border-radius: 3px; background: #38bdf8; box-shadow: 0 0 6px rgba(56, 189, 248, 0.8); }
      .crp-sw.sw-sig { background: #22c55e; border: 1px solid #fff; }
      .crp-foot { font-size: 10.5px; color: #64748b; line-height: 1.4; }
      .crp-loading {
        padding: 36px 16px; text-align: center; color: #94a3b8;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 12px;
      }
      @media (max-width: 640px) {
        .crp-deck { padding: 11px; gap: 9px; }
        .crp-cwrap { height: 162px; }
        .crp-hud { gap: 6px 10px; font-size: 11px; }
        .crp-title { font-size: 13.5px; }
        .crp-sub { font-size: 10px; }
      }
    `;
    document.head.appendChild(st);
  }

  function formatClock(simSec) {
    const offset = Math.max(0, Math.round(simSec - 900));
    const h = 7 + Math.floor(offset / 3600);
    const m = Math.floor((offset % 3600) / 60);
    const s = offset % 60;
    return String(h).padStart(2, "0") + ":" + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  }

  function getZoomBounds(raw, zoomId) {
    const full = raw.roads.bounds;
    if (zoomId === "all") return full;
    const byIdx = Object.fromEntries(raw.signals.map(s => [s.idx, s]));
    if (zoomId === "s5" && byIdx[5]) {
      return { uMin: byIdx[5].u - 420, uMax: byIdx[5].u + 420, vMin: byIdx[5].v - 180, vMax: byIdx[5].v + 180 };
    }
    if (zoomId === "s8" && byIdx[8]) {
      return { uMin: Math.max(full.uMin, byIdx[8].u - 360), uMax: byIdx[8].u + 480, vMin: byIdx[8].v - 180, vMax: byIdx[8].v + 180 };
    }
    if (zoomId === "s1" && byIdx[1] && byIdx[3]) {
      const midU = (byIdx[1].u + byIdx[3].u) / 2;
      const midV = (byIdx[1].v + byIdx[3].v) / 2;
      return { uMin: midU - 420, uMax: Math.min(full.uMax, midU + 420), vMin: midV - 180, vMax: midV + 180 };
    }
    return full;
  }

  window.mountCorridorReplay = function mountCorridorReplay(container, opts) {
    injectStyles();
    const options = opts || {};
    let lang = options.lang === "en" ? "en" : "pt";
    let activeAfter = options.initialAfter || "EXP-02";
    let zoomId = "all";
    let speedMult = 4;
    let playing = !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    let curFrame = 94.0; // 07:22:08 — vivid peak jams on Before vs smooth green wave on After!
    let dataObj = null;
    let rafId = null;

    container.innerHTML = `<div class="crp-deck ${options.fullscreen ? "is-full" : ""}"><div class="crp-loading">${REPLAY_COPY[lang].loading}</div></div>`;

    let baseCanvas = null;
    let baseKey = "";

    function worldToScreen(u, v, viewB, W, H) {
      const padX = 20, padTop = 22, padBot = 24;
      const sx = (W - padX * 2) / (viewB.uMax - viewB.uMin);
      const sy = (H - padTop - padBot) / (viewB.vMax - viewB.vMin);
      return [padX + (u - viewB.uMin) * sx, padTop + (viewB.vMax - v) * sy];
    }

    function buildBaseLayer(raw, viewB, W, H, dpr, T) {
      const oc = document.createElement("canvas");
      oc.width = Math.round(W * dpr);
      oc.height = Math.round(H * dpr);
      const ctx = oc.getContext("2d");
      ctx.scale(dpr, dpr);

      ctx.fillStyle = "#090e15";
      ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = "rgba(30, 41, 59, 0.34)";
      ctx.lineWidth = 1;
      for (let gx = 40; gx < W; gx += 80) {
        ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, H); ctx.stroke();
      }
      for (let gy = 36; gy < H; gy += 48) {
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W, gy); ctx.stroke();
      }

      const isZoomed = zoomId !== "all";
      function strokeLayer(lines, color, width) {
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.beginPath();
        for (const pts of lines) {
          for (let i = 0; i < pts.length; i++) {
            const [x, y] = worldToScreen(pts[i][0], pts[i][1], viewB, W, H);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          }
        }
        ctx.stroke();
      }

      strokeLayer(raw.roads.bg, "#141f2e", isZoomed ? 1.8 : 1.1);
      strokeLayer(raw.roads.cross, "#24364d", isZoomed ? 4.2 : 2.5);
      strokeLayer(raw.roads.main, "#324966", isZoomed ? 7.0 : 4.6);
      strokeLayer(raw.roads.abd, "rgba(56, 189, 248, 0.36)", isZoomed ? 3.5 : 2.3);

      // Corredor ABD station markers
      if (raw.stations && raw.stations.length) {
        ctx.font = "600 9.5px ui-monospace, SFMono-Regular, Menlo, monospace";
        for (const st of raw.stations) {
          if (st.u < viewB.uMin || st.u > viewB.uMax) continue;
          const [sx, sy] = worldToScreen(st.u, st.v, viewB, W, H);
          ctx.fillStyle = "rgba(56, 189, 248, 0.18)";
          ctx.strokeStyle = "rgba(56, 189, 248, 0.65)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.roundRect(sx - 10, sy + 7, 20, 6, 2);
          ctx.fill();
          ctx.stroke();
          if (isZoomed) {
            ctx.fillStyle = "#7dd3fc";
            const lbl = "ABD " + st.name;
            ctx.fillText(lbl, sx - ctx.measureText(lbl).width / 2, sy + 23);
          }
        }
      }

      const isCompact = W < 520;
      const dSouth = isCompact ? T.dirSouthSm : T.dirSouth;
      const dNorth = isCompact ? T.dirNorthSm : T.dirNorth;
      ctx.font = "600 10px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = "#64748b";
      ctx.fillText(dSouth, 12, 14);
      ctx.fillText(dNorth, W - ctx.measureText(dNorth).width - 12, 14);

      ctx.font = "600 10px -apple-system, BlinkMacSystemFont, sans-serif";
      const labeledIds = isZoomed
        ? new Set([1, 2, 3, 4, 5, 6, 7, 8, 9])
        : (isCompact ? new Set([9, 5, 1]) : new Set([9, 8, 6, 5, 3, 1]));
      for (const s of raw.signals) {
        if (!labeledIds.has(s.idx)) continue;
        if (s.u < viewB.uMin - 40 || s.u > viewB.uMax + 40) continue;
        const [sx] = worldToScreen(s.u, s.v, viewB, W, H);
        const clean = s.name
          .replace(/^S\d+\s*/, "")
          .replace("Av. Lauro Gomes", "Lauro Gomes")
          .replace("Airo", "Airó")
          .replace("Ibira", "Ibirá") || ("S" + s.idx);
        const label = isZoomed ? ("S" + s.idx + " " + clean) : clean;
        const tw = ctx.measureText(label).width;
        const lx = Math.max(8, Math.min(W - tw - 12, sx - tw / 2));
        const ly = H - 8;
        ctx.fillStyle = "rgba(9, 14, 21, 0.85)";
        ctx.fillRect(lx - 3, ly - 10, tw + 6, 13);
        ctx.fillStyle = "#94a3b8";
        ctx.fillText(label, lx, ly);
      }
      return oc;
    }

    function drawPanel(canvas, scDec, frameFloat) {
      if (!canvas || !dataObj) return;
      const { raw } = dataObj;
      const rect = canvas.getBoundingClientRect();
      const W = Math.max(280, Math.round(rect.width));
      const H = Math.max(140, Math.round(rect.height));
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const viewB = getZoomBounds(raw, zoomId);
      const isZoomed = zoomId !== "all";

      if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
        canvas.width = Math.round(W * dpr);
        canvas.height = Math.round(H * dpr);
      }
      const key = `${W}x${H}@${dpr}:${zoomId}:${lang}`;
      if (!baseCanvas || baseKey !== key) {
        baseCanvas = buildBaseLayer(raw, viewB, W, H, dpr, REPLAY_COPY[lang]);
        baseKey = key;
      }

      const ctx = canvas.getContext("2d");
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(baseCanvas, 0, 0);
      ctx.scale(dpr, dpr);

      const maxF = scDec.frames.length - 1;
      const f0 = Math.max(0, Math.min(maxF, Math.floor(frameFloat)));
      const f1 = Math.min(maxF, f0 + 1);
      const alpha = frameFloat - f0;

      // Traffic signals (main arterial beacon + subtle cross-street bar)
      const sigRow = scDec.tls[f0];
      for (let i = 0; i < raw.signals.length; i++) {
        const s = raw.signals[i];
        if (s.u < viewB.uMin - 40 || s.u > viewB.uMax + 40) continue;
        const [sx, sy] = worldToScreen(s.u, s.v, viewB, W, H);
        const packed = sigRow[i];
        const mainCode = (packed >> 2) & 3;
        const crossCode = packed & 3;
        const mCol = mainCode === 2 ? "#22c55e" : (mainCode === 1 ? "#facc15" : "#ef4444");
        const cCol = crossCode === 2 ? "rgba(34, 197, 94, 0.55)" : (crossCode === 1 ? "rgba(250, 204, 21, 0.55)" : "rgba(239, 68, 68, 0.45)");

        // Cross-street horizontal indicator when zoomed or on major cross streets
        if (isZoomed || s.idx === 5 || s.idx === 8 || s.idx === 1) {
          ctx.strokeStyle = cCol;
          ctx.lineWidth = isZoomed ? 3 : 2;
          ctx.beginPath();
          ctx.moveTo(sx - (isZoomed ? 14 : 9), sy + (isZoomed ? 18 : 13));
          ctx.lineTo(sx + (isZoomed ? 14 : 9), sy + (isZoomed ? 18 : 13));
          ctx.stroke();
        }

        // Main-arterial vertical gate bar
        ctx.strokeStyle = mainCode === 2 ? "rgba(34, 197, 94, 0.28)" : "rgba(239, 68, 68, 0.34)";
        ctx.lineWidth = isZoomed ? 2.8 : 2;
        ctx.beginPath();
        ctx.moveTo(sx, sy - (isZoomed ? 20 : 15));
        ctx.lineTo(sx, sy + (isZoomed ? 20 : 15));
        ctx.stroke();

        // Main beacon dot
        ctx.beginPath();
        ctx.arc(sx, sy - (isZoomed ? 23 : 18), isZoomed ? 5.2 : 4.2, 0, Math.PI * 2);
        ctx.fillStyle = mCol;
        ctx.shadowColor = mCol;
        ctx.shadowBlur = 8;
        ctx.fill();
        ctx.shadowBlur = 0;
        ctx.strokeStyle = "#0b1118";
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      const map0 = scDec.frames[f0];
      const map1 = scDec.frames[f1];

      // Pass 1: Red jam glow halo
      const haloR = isZoomed ? 11.5 : 7.8;
      for (const [id, v0] of map0.entries()) {
        if (v0.type === 1) continue;
        const v1 = map1.get(id);
        const u = v1 ? v0.u + (v1.u - v0.u) * alpha : v0.u;
        const v = v1 ? v0.v + (v1.v - v0.v) * alpha : v0.v;
        if (u < viewB.uMin - 20 || u > viewB.uMax + 20 || v < viewB.vMin - 20 || v > viewB.vMax + 20) continue;
        const spd = v1 ? v0.spd + (v1.spd - v0.spd) * alpha : v0.spd;
        if (spd < 5) {
          const [x, y] = worldToScreen(u, v, viewB, W, H);
          ctx.beginPath();
          ctx.arc(x, y, haloR, 0, Math.PI * 2);
          ctx.fillStyle = "rgba(239, 68, 68, 0.16)";
          ctx.fill();
        }
      }

      // Pass 2: Cars & cross-street vehicles
      const carR = isZoomed ? 3.8 : 2.4;
      const busR = isZoomed ? 5.0 : 3.5;
      for (const [id, v0] of map0.entries()) {
        if (v0.type === 1) continue;
        const v1 = map1.get(id);
        const u = v1 ? v0.u + (v1.u - v0.u) * alpha : v0.u;
        const v = v1 ? v0.v + (v1.v - v0.v) * alpha : v0.v;
        if (u < viewB.uMin - 20 || u > viewB.uMax + 20 || v < viewB.vMin - 20 || v > viewB.vMax + 20) continue;
        const spd = v1 ? v0.spd + (v1.spd - v0.spd) * alpha : v0.spd;
        const [x, y] = worldToScreen(u, v, viewB, W, H);

        let fill = "#10b981";
        if (spd < 5) fill = "#ef4444";
        else if (spd < 22) fill = "#f59e0b";

        ctx.beginPath();
        ctx.arc(x, y, v0.type === 2 ? busR : carR, 0, Math.PI * 2);
        ctx.fillStyle = fill;
        ctx.fill();
      }

      // Pass 3: Corredor ABD Trolleybuses (glowing cyan capsules on top)
      const bw = isZoomed ? 18 : 13;
      const bh = isZoomed ? 7.6 : 5.6;
      for (const [id, v0] of map0.entries()) {
        if (v0.type !== 1) continue;
        const v1 = map1.get(id);
        const u = v1 ? v0.u + (v1.u - v0.u) * alpha : v0.u;
        const v = v1 ? v0.v + (v1.v - v0.v) * alpha : v0.v;
        if (u < viewB.uMin - 30 || u > viewB.uMax + 30 || v < viewB.vMin - 30 || v > viewB.vMax + 30) continue;
        const [x, y] = worldToScreen(u, v, viewB, W, H);
        ctx.save();
        ctx.translate(x, y);
        ctx.fillStyle = "#38bdf8";
        ctx.shadowColor = "#38bdf8";
        ctx.shadowBlur = 7;
        ctx.beginPath();
        ctx.roundRect(-bw / 2, -bh / 2, bw, bh, 2.8);
        ctx.fill();
        ctx.shadowBlur = 0;
        ctx.strokeStyle = "#e0f2fe";
        ctx.lineWidth = 0.8;
        ctx.stroke();
        ctx.restore();
      }
    }

    function renderDOM() {
      if (!dataObj) return;
      const T = REPLAY_COPY[lang];
      const maxF = dataObj.decoded["EXP-00"].frames.length - 1;
      const isTrap = activeAfter === "EXP-01";
      const navLink = options.fullscreen
        ? `<a class="crp-btn" href="index.html?lang=${lang}">${T.backReport}</a>`
        : `<a class="crp-btn" href="replay.html?lang=${lang}" target="_blank" rel="noopener">${T.fullscreen}</a>`;

      container.innerHTML = `
        <div class="crp-deck ${options.fullscreen ? "is-full" : ""}">
          <div class="crp-top">
            <div class="crp-brand">
              <span class="crp-dot" data-el="dot"></span>
              <div>
                <div class="crp-title">${T.title}</div>
                <div class="crp-sub">${T.sub}</div>
              </div>
            </div>
            <div class="crp-controls">
              <div class="crp-clock">
                <span class="crp-clock-lbl">${T.peak}</span>
                <span class="crp-clock-val" data-el="clock">07:22:08</span>
              </div>
              <button class="crp-btn play" type="button" data-el="play">${playing ? T.pause : T.play}</button>
              <div class="crp-seg" data-el="speeds">
                ${[1, 4, 10, 20].map(s => `<button class="crp-btn ${speedMult === s ? "active" : ""}" data-spd="${s}" type="button">${s}×</button>`).join("")}
              </div>
              ${navLink}
            </div>
          </div>

          <div class="crp-bar2">
            <div class="crp-seg" data-el="scens">
              ${T.scenBtns.map(b => `<button class="crp-btn ${b.warn ? "warn" : ""} ${activeAfter === b.id ? "active" : ""}" data-scen="${b.id}" type="button">${b.label}</button>`).join("")}
            </div>
            <div class="crp-zoom-row">
              <span>${T.zoomLbl}</span>
              <div class="crp-seg" data-el="zooms">
                ${T.zooms.map(z => `<button class="crp-btn ${zoomId === z.id ? "active" : ""}" data-zoom="${z.id}" type="button">${z.label}</button>`).join("")}
              </div>
            </div>
          </div>

          <div class="crp-scrub-row">
            <span>07:19</span>
            <input class="crp-scrub" data-el="scrub" type="range" min="0" max="${maxF}" step="0.05" value="${curFrame.toFixed(2)}">
            <span>${T.cycleEnd}</span>
          </div>

          <div class="crp-panel">
            <div class="crp-phead">
              <div class="crp-plbl">
                <span class="crp-tag bad">${T.beforeTag}</span>
                <span>${T.beforeTitle}</span>
              </div>
              <div class="crp-hud">
                <span class="crp-m">${T.hud.stopped}: <b class="bad" data-el="bStop">—</b></span>
                <span class="crp-m">${T.hud.avgCar}: <b data-el="bSpd">—</b></span>
                <span class="crp-m">${T.hud.abd}: <b class="cyan" data-el="bAbd">—</b></span>
                <span class="crp-m">${T.hud.wait}: <b class="bad" data-el="bWait">—</b></span>
              </div>
            </div>
            <div class="crp-cwrap"><canvas data-el="cvBefore"></canvas></div>
          </div>

          <div class="crp-panel">
            <div class="crp-phead">
              <div class="crp-plbl">
                <span class="crp-tag ${isTrap ? "warn" : "good"}">${isTrap ? T.afterTagWarn : T.afterTagGood}</span>
                <span>${T.afterTitles[activeAfter]}</span>
              </div>
              <div class="crp-hud">
                <span class="crp-m">${T.hud.stopped}: <b data-el="aStop">—</b></span>
                <span class="crp-m">${T.hud.avgCar}: <b data-el="aSpd">—</b></span>
                <span class="crp-m">${T.hud.abd}: <b class="cyan" data-el="aAbd">—</b></span>
                <span class="crp-m">${T.hud.wait}: <b data-el="aWait">—</b></span>
              </div>
            </div>
            <div class="crp-cwrap"><canvas data-el="cvAfter"></canvas></div>
          </div>

          <div class="crp-legend">
            <div class="crp-litems">
              ${T.legend.map(l => `<span class="crp-lg"><span class="crp-sw ${l.cls}"></span>${l.label}</span>`).join("")}
            </div>
            <div class="crp-foot">${T.foot}</div>
          </div>
        </div>`;

      const q = (name) => container.querySelector(`[data-el="${name}"]`);
      q("play").addEventListener("click", () => {
        playing = !playing;
        q("play").textContent = playing ? T.pause : T.play;
        q("dot").style.background = playing ? "#10b981" : "#f59e0b";
      });
      q("speeds").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-spd]");
        if (!b) return;
        speedMult = Number(b.dataset.spd);
        q("speeds").querySelectorAll(".crp-btn").forEach(el => el.classList.remove("active"));
        b.classList.add("active");
      });
      q("scens").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-scen]");
        if (!b) return;
        activeAfter = b.dataset.scen;
        renderDOM();
        drawAll();
        if (typeof options.onScenarioChange === "function") options.onScenarioChange(activeAfter);
      });
      q("zooms").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-zoom]");
        if (!b) return;
        zoomId = b.dataset.zoom;
        baseCanvas = null;
        renderDOM();
        drawAll();
      });
      q("scrub").addEventListener("input", (e) => {
        curFrame = Number(e.target.value);
        drawAll();
      });
    }

    function updateHUD(frameFloat) {
      if (!dataObj) return;
      const T = REPLAY_COPY[lang];
      const q = (name) => container.querySelector(`[data-el="${name}"]`);
      const decB = dataObj.decoded["EXP-00"];
      const decA = dataObj.decoded[activeAfter];
      const f = Math.max(0, Math.min(decB.frames.length - 1, Math.round(frameFloat)));
      const simSec = dataObj.raw.winStartS + frameFloat * dataObj.raw.sampleDt;

      const elClock = q("clock");
      if (!elClock) return;
      elClock.textContent = formatClock(simSec);

      const b = decB.tel[f];
      const a = decA.tel[f];
      const fmtVal = (v) => lang === "pt" ? v.replace(".", ",") : v;

      q("bStop").textContent = `${b[0]} ${T.hud.cars}`;
      q("bSpd").textContent = `${fmtVal((b[2] / 10).toFixed(1))} km/h`;
      q("bAbd").textContent = b[3] > 0 ? `${fmtVal((b[3] / 10).toFixed(1))} km/h` : T.hud.boarding;
      q("bWait").textContent = `${fmtVal((b[5] / 10).toFixed(1))} ${T.hud.vehMin}`;

      const stopDiff = b[0] > 0 ? Math.round(((a[0] - b[0]) / b[0]) * 100) : 0;
      const waitDiff = b[5] > 0 ? Math.round(((a[5] - b[5]) / b[5]) * 100) : 0;

      const aStop = q("aStop");
      aStop.textContent = `${a[0]} ${T.hud.cars} (${stopDiff <= 0 ? "" : "+"}${stopDiff}%)`;
      aStop.className = stopDiff <= -5 ? "good" : (stopDiff >= 5 ? "bad" : "amb");

      const aSpd = q("aSpd");
      aSpd.textContent = `${fmtVal((a[2] / 10).toFixed(1))} km/h`;
      aSpd.className = a[2] >= b[2] + 5 ? "good" : (a[2] <= b[2] - 5 ? "bad" : "");

      q("aAbd").textContent = a[3] > 0 ? `${fmtVal((a[3] / 10).toFixed(1))} km/h` : T.hud.boarding;

      const aWait = q("aWait");
      aWait.textContent = `${fmtVal((a[5] / 10).toFixed(1))} (${waitDiff <= 0 ? "" : "+"}${waitDiff}%)`;
      aWait.className = waitDiff <= -3 ? "good" : (waitDiff >= 3 ? "bad" : "amb");
    }

    function drawAll() {
      if (!dataObj) return;
      const cvB = container.querySelector('[data-el="cvBefore"]');
      const cvA = container.querySelector('[data-el="cvAfter"]');
      if (!cvB || !cvA) return;
      drawPanel(cvB, dataObj.decoded["EXP-00"], curFrame);
      drawPanel(cvA, dataObj.decoded[activeAfter], curFrame);
      updateHUD(curFrame);
    }

    let lastTs = performance.now();
    function tick(now) {
      const dt = Math.min(0.08, (now - lastTs) / 1000);
      lastTs = now;
      if (dataObj && playing) {
        const maxF = dataObj.decoded["EXP-00"].frames.length - 1;
        curFrame += (dt * speedMult) / dataObj.raw.sampleDt;
        if (curFrame > maxF) curFrame = 0;
        const sc = container.querySelector('[data-el="scrub"]');
        if (sc) sc.value = curFrame.toFixed(2);
      }
      drawAll();
      rafId = requestAnimationFrame(tick);
    }

    loadReplayData().then((loaded) => {
      dataObj = loaded;
      renderDOM();
      drawAll();
      window.addEventListener("resize", () => { baseCanvas = null; drawAll(); });
      rafId = requestAnimationFrame(tick);
    }).catch((err) => {
      container.innerHTML = `<div class="crp-deck"><div class="crp-loading">Replay error: ${String(err)}</div></div>`;
    });

    return {
      setLang(nextLang) {
        lang = nextLang === "en" ? "en" : "pt";
        baseCanvas = null;
        if (dataObj) { renderDOM(); drawAll(); }
      },
      setAfter(expId) {
        if (expId === "EXP-02" || expId === "EXP-06" || expId === "EXP-01") {
          activeAfter = expId;
          if (dataObj) { renderDOM(); drawAll(); }
        }
      },
      destroy() {
        if (rafId) cancelAnimationFrame(rafId);
      }
    };
  };
})();
