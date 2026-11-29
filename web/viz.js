/* Syne Visualizer — moteur de rendu partagé (fond d'écran + tuiles du panneau) */
(function () {
  const TAU = Math.PI * 2;
  const STYLES = [
    { id: "halo", name: "Halo", round: true },
    { id: "ring", name: "Anneau", round: true },
    { id: "bars", name: "Barres" },
    { id: "mirror", name: "Miroir" },
    { id: "blocks", name: "Blocs" },
    { id: "wave", name: "Onde" },
    { id: "aurora", name: "Aurora" },
  ];

  /* ---------- données audio partagées ---------- */
  const audio = {
    target: new Array(64).fill(0), bands: new Array(64).fill(0),
    wave: new Array(128).fill(0), waveDisp: new Array(128).fill(0),
    live: false, playing: false, sens: 1, bass: 0,
  };
  let es = null;
  function connect() {
    if (es) es.close();
    es = new EventSource("/api/stream");
    es.onmessage = (e) => {
      try { const d = JSON.parse(e.data); audio.target = d.b; audio.wave = d.w; audio.live = d.live; } catch (_) {}
    };
    es.onerror = () => { es.close(); setTimeout(connect, 1500); };
  }

  function fake(t) { // animation simulée si la capture audio est indisponible
    const out = [];
    for (let i = 0; i < 64; i++) {
      const f = i / 64;
      const beat = Math.pow(Math.max(0, Math.sin(t * 4.1)), 6) * (1 - f);
      out.push(Math.max(0, 0.25 + 0.35 * (1 - f) * (0.5 + 0.5 * Math.sin(t * 2.3 + i * 0.45)) +
        0.15 * Math.sin(t * 5.7 + i * 1.7) + beat * 0.5));
    }
    return out;
  }

  function step(t) {
    const src = audio.live ? audio.target : (audio.playing ? fake(t) : audio.target);
    for (let i = 0; i < 64; i++) {
      const v = src[i] || 0, d = audio.bands[i];
      audio.bands[i] = d + (v - d) * (v > d ? 0.55 : 0.2);
    }
    for (let i = 0; i < 128; i++) {
      const v = audio.live ? (audio.wave[i] || 0) : (audio.playing ? Math.sin(t * 6 + i * 0.25) * 0.4 * Math.sin(t * 1.3 + i * 0.05) : 0);
      audio.waveDisp[i] += (v - audio.waveDisp[i]) * 0.5;
    }
    let b = 0; for (let i = 0; i < 7; i++) b += audio.bands[i]; b /= 7;
    audio.bass += (b - audio.bass) * 0.35;
  }

  const val = (i) => Math.min(1, (audio.bands[i] || 0) * audio.sens);
  function sample(f) { // f ∈ [0,1] → valeur interpolée sur les 64 bandes
    const x = Math.min(0.999, Math.max(0, f)) * 63, i = Math.floor(x), k = x - i;
    return val(i) * (1 - k) + val(i + 1) * k;
  }
  const spread = (f) => Math.pow(f, 1.35) * 0.92; // donne plus de place aux basses/médiums

  /* ---------- couleurs ---------- */
  function accentFrom(img) {
    try {
      const c = document.createElement("canvas"); c.width = c.height = 32;
      const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(img, 0, 0, 32, 32);
      const d = x.getImageData(0, 0, 32, 32).data;
      let sx = 0, sy = 0, wsum = 0;
      for (let p = 0; p < d.length; p += 4) {
        const r = d[p] / 255, g = d[p + 1] / 255, bl = d[p + 2] / 255;
        const mx = Math.max(r, g, bl), mn = Math.min(r, g, bl), l = (mx + mn) / 2, dl = mx - mn;
        if (dl < 0.12 || mx < 0.2) continue;
        const s = dl / (1 - Math.abs(2 * l - 1) + 1e-6);
        let h = mx === r ? ((g - bl) / dl) % 6 : mx === g ? (bl - r) / dl + 2 : (r - g) / dl + 4;
        h *= 60; const w = s * s * mx;
        sx += Math.cos(h * Math.PI / 180) * w; sy += Math.sin(h * Math.PI / 180) * w; wsum += w;
      }
      if (wsum < 1.5) return null;
      return (Math.atan2(sy, sx) * 180 / Math.PI + 360) % 360;
    } catch (_) { return null; }
  }
  function hexToHue(hex) {
    const n = parseInt(hex.slice(1), 16), r = (n >> 16 & 255) / 255, g = (n >> 8 & 255) / 255, b = (n & 255) / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    if (!d) return 285;
    let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return (h * 60 + 360) % 360;
  }
  function palette(h) {
    if (h == null) h = 290;
    return { h, c1: `hsl(${h},95%,64%)`, c2: `hsl(${(h + 42) % 360},95%,68%)`, c3: `hsl(${(h + 300) % 360},90%,60%)` };
  }

  /* ---------- rendus ---------- */
  function halo(ctx, o) {
    const n = Math.round(150 * Math.max(0.6, Math.min(1.3, o.r / 120)) + 40);
    const base = o.r * 1.1, maxL = o.r * 0.95;
    // lueur
    const g = ctx.createRadialGradient(o.cx, o.cy, o.r * 0.9, o.cx, o.cy, o.r * (2.2 + audio.bass * 0.6));
    g.addColorStop(0, o.pal.c1.replace("hsl", "hsla").replace(")", `,${0.28 + audio.bass * 0.3})`));
    g.addColorStop(1, "hsla(0,0%,0%,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(o.cx, o.cy, o.r * 3.2, 0, TAU); ctx.fill();
    ctx.lineCap = "round"; ctx.lineWidth = Math.max(1.2, o.r * 0.018);
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU - Math.PI / 2;
      const half = i < n / 2 ? i / (n / 2) : (n - i) / (n / 2);
      const v = sample(spread(half));
      const len = o.r * 0.06 + v * maxL;
      const c = Math.cos(a), s = Math.sin(a);
      ctx.strokeStyle = v > 0.55 ? o.pal.c2 : o.pal.c1;
      ctx.globalAlpha = 0.45 + v * 0.55;
      ctx.beginPath(); ctx.moveTo(o.cx + c * base, o.cy + s * base);
      ctx.lineTo(o.cx + c * (base + len), o.cy + s * (base + len)); ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  function ring(ctx, o) {
    const layers = [[1, 1, o.pal.c1], [0.7, 0.75, o.pal.c2], [0.45, 0.5, o.pal.c3]];
    const n = 120;
    layers.forEach(([amp, alpha, col], L) => {
      ctx.beginPath();
      for (let i = 0; i <= n; i++) {
        const a = (i / n) * TAU + o.t * (0.15 + L * 0.07) * (L % 2 ? -1 : 1);
        const half = i < n / 2 ? i / (n / 2) : (n - i) / (n / 2);
        const rr = o.r * (1.12 + L * 0.06) + sample(spread(half)) * o.r * 0.7 * amp;
        const x = o.cx + Math.cos(a) * rr, y = o.cy + Math.sin(a) * rr;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.closePath(); ctx.strokeStyle = col; ctx.globalAlpha = alpha;
      ctx.lineWidth = Math.max(1.5, o.r * (0.025 - L * 0.006)); ctx.stroke();
    });
    ctx.globalAlpha = 1;
  }

  function vgrad(ctx, b, o) {
    const g = ctx.createLinearGradient(0, b.y + b.h, 0, b.y);
    g.addColorStop(0, o.pal.c1); g.addColorStop(1, o.pal.c2); return g;
  }
  function rrect(ctx, x, y, w, h, r) {
    r = Math.min(r, w / 2, Math.abs(h) / 2);
    ctx.beginPath(); ctx.roundRect ? ctx.roundRect(x, y, w, h, r) : ctx.rect(x, y, w, h); ctx.fill();
  }

  function bars(ctx, o) {
    const b = o.band, n = b.w > 400 ? 56 : 28, gap = b.w / n * 0.32, bw = b.w / n - gap;
    ctx.fillStyle = vgrad(ctx, b, o);
    for (let i = 0; i < n; i++) {
      const v = sample(spread(i / (n - 1))), h = Math.max(bw * 0.6, v * b.h);
      rrect(ctx, b.x + i * (bw + gap) + gap / 2, b.y + b.h - h, bw, h, bw / 2);
    }
  }

  function mirror(ctx, o) {
    const b = o.band, n = b.w > 400 ? 64 : 30, gap = b.w / n * 0.35, bw = b.w / n - gap, mid = b.y + b.h / 2;
    const g = ctx.createLinearGradient(b.x, 0, b.x + b.w, 0);
    g.addColorStop(0, o.pal.c1); g.addColorStop(1, o.pal.c2); ctx.fillStyle = g;
    for (let i = 0; i < n; i++) {
      const v = sample(spread(i / (n - 1))), h = Math.max(bw * 0.8, v * b.h * 0.5);
      const x = b.x + i * (bw + gap) + gap / 2;
      ctx.globalAlpha = 1; rrect(ctx, x, mid - h, bw, h, bw / 2);
      ctx.globalAlpha = 0.35; rrect(ctx, x, mid + bw * 0.4, bw, h * 0.8, bw / 2);
    }
    ctx.globalAlpha = 1;
  }

  function blocks(ctx, o) {
    const b = o.band, cols = b.w > 400 ? 32 : 14, rows = b.w > 400 ? 14 : 8;
    const cw = b.w / cols, rh = b.h / rows, gx = cw * 0.18, gy = rh * 0.28;
    for (let i = 0; i < cols; i++) {
      const lit = Math.round(sample(spread(i / (cols - 1))) * rows);
      for (let r = 0; r < rows; r++) {
        const on = r < lit;
        ctx.fillStyle = on ? (r >= rows * 0.75 ? o.pal.c2 : o.pal.c1) : "rgba(255,255,255,0.05)";
        ctx.globalAlpha = on ? 0.55 + 0.45 * (r / rows) : 1;
        rrect(ctx, b.x + i * cw + gx / 2, b.y + b.h - (r + 1) * rh + gy / 2, cw - gx, rh - gy, 2);
      }
    }
    ctx.globalAlpha = 1;
  }

  function wave(ctx, o) {
    const b = o.band, mid = b.y + b.h / 2, w = audio.waveDisp, n = w.length;
    const g = ctx.createLinearGradient(b.x, 0, b.x + b.w, 0);
    g.addColorStop(0, o.pal.c1); g.addColorStop(0.5, o.pal.c2); g.addColorStop(1, o.pal.c1);
    ctx.strokeStyle = g; ctx.lineJoin = ctx.lineCap = "round";
    [[8, 0.18], [3.5, 0.45], [1.8, 1]].forEach(([lw, a]) => {
      ctx.globalAlpha = a; ctx.lineWidth = lw * (b.w > 400 ? 1 : 0.6); ctx.beginPath();
      for (let i = 0; i < n; i++) {
        const env = Math.sin((i / (n - 1)) * Math.PI);
        const y = mid + w[i] * b.h * 0.45 * env * Math.min(1.6, audio.sens);
        const x = b.x + (i / (n - 1)) * b.w;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.stroke();
    });
    ctx.globalAlpha = 1;
  }

  function aurora(ctx, o) {
    const b = o.band, n = 120, big = b.w > 400;
    const layers = [[o.pal.c3, 0.55, 1.25, 0.9], [o.pal.c1, 0.7, 1.0, 1.7], [o.pal.c2, 0.85, 0.75, 2.6]];
    layers.forEach(([col, a, amp, ph]) => {
      const pts = [];
      for (let i = 0; i <= n; i++) {
        const f = i / n, env = Math.pow(Math.sin(f * Math.PI), 1.2);
        const v = sample(spread(Math.abs(f - 0.5) * 2)) * 0.85 + 0.12 + 0.08 * Math.sin(o.t * 0.9 + f * 7 + ph);
        pts.push([b.x + f * b.w, b.y + b.h - Math.max(0, v) * b.h * amp * env]);
      }
      // voile coloré
      const g = ctx.createLinearGradient(0, b.y - b.h * 0.2, 0, b.y + b.h);
      g.addColorStop(0, col); g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g; ctx.globalAlpha = a * 0.75; ctx.beginPath(); ctx.moveTo(b.x, b.y + b.h);
      pts.forEach(([x, y]) => ctx.lineTo(x, y));
      ctx.lineTo(b.x + b.w, b.y + b.h); ctx.closePath(); ctx.fill();
      // crête lumineuse
      ctx.strokeStyle = col; ctx.lineJoin = "round";
      [[big ? 7 : 4, 0.25], [big ? 2.2 : 1.4, 1]].forEach(([lw, al]) => {
        ctx.globalAlpha = a * al; ctx.lineWidth = lw; ctx.beginPath();
        pts.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.stroke();
      });
    });
    ctx.globalAlpha = 1;
  }

  const R = { halo, ring, bars, mirror, blocks, wave, aurora };
  function draw(ctx, style, o) {
    ctx.save(); ctx.globalCompositeOperation = "lighter";
    (R[style] || halo)(ctx, o);
    ctx.restore();
  }

  window.Syne = { STYLES, audio, connect, step, draw, accentFrom, hexToHue, palette };
})();
