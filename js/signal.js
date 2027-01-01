// NeuroHand signal monitor — SIMULATOR.
// Draws a made-up EEG signal for C3, Cz and C4 so people can see how the monitor will work
// before the real headset stream is connected. Nothing here is real brain data.
(function () {
  'use strict';
  const FS = 250;            // samples per second
  const WINDOW = 4;          // seconds shown on screen
  const N = FS * WINDOW;
  const CH = 3;              // C3, Cz, C4
  const state = { task: 'rest', hand: 'left', noise: 'low', paused: false };

  try {
    const h = window.NH && NH.getHand && NH.getHand();
    if (h === 'left' || h === 'right') state.hand = h;
  } catch (e) { /* ignore */ }

  const canvases = Array.from(document.querySelectorAll('canvas[data-ch]'));
  if (!canvases.length) return;
  const buf = Array.from({ length: CH }, () => new Float32Array(N));
  let head = 0, t = 0;
  // Slowly moving mu amplitude per channel so the change looks gradual, like real ERD
  const mu = [1, 0.55, 1];
  const phase = [0, 1.3, 2.1];
  const alphaF = [10.2, 10.6, 9.9];
  // Pink-ish background noise per channel
  const lp = [0, 0, 0], lp2 = [0, 0, 0];

  function targetMu(ch) {
    if (ch === 1) return 0.55;
    if (state.task !== 'imagine') return 1;
    // Left-hand imagery lowers mu over the right hemisphere (C4), and the other way round
    const contra = state.hand === 'left' ? 2 : 0;
    return ch === contra ? 0.35 : 1;
  }

  function gauss() { return Math.sqrt(-2 * Math.log(Math.random() || 1e-9)) * Math.cos(2 * Math.PI * Math.random()); }

  function step() {
    const noiseAmp = state.noise === 'high' ? 14 : 4;
    for (let ch = 0; ch < CH; ch++) {
      mu[ch] += (targetMu(ch) - mu[ch]) * 0.004;
      phase[ch] += 2 * Math.PI * (alphaF[ch] + 0.3 * Math.sin(t * 0.7 + ch)) / FS;
      const muWave = 18 * mu[ch] * Math.sin(phase[ch]) * (0.8 + 0.2 * Math.sin(t * 1.9 + ch * 2));
      const beta = 4 * mu[ch] * Math.sin(phase[ch] * 2.05 + ch);
      lp[ch] = lp[ch] * 0.97 + gauss() * 1.6;
      lp2[ch] = lp2[ch] * 0.995 + gauss() * 0.4;
      let v = muWave + beta + lp[ch] + lp2[ch] * 2 + gauss() * noiseAmp * 0.4;
      if (state.noise === 'high') v += 8 * Math.sin(2 * Math.PI * 50 * t) + (Math.random() < 0.0015 ? 60 * Math.sign(gauss()) : 0);
      buf[ch][head] = v;
    }
    head = (head + 1) % N;
    t += 1 / FS;
  }

  // Mu-band power over the last second, with a simple 8–13 Hz Goertzel sum
  function muPower(ch) {
    const L = FS;
    let total = 0;
    for (let f = 8; f <= 13; f++) {
      const w = 2 * Math.PI * f / FS, c = 2 * Math.cos(w);
      let s1 = 0, s2 = 0;
      for (let i = 0; i < L; i++) {
        const x = buf[ch][(head - L + i + N) % N];
        const s = x + c * s1 - s2; s2 = s1; s1 = s;
      }
      total += s1 * s1 + s2 * s2 - c * s1 * s2;
    }
    return Math.sqrt(total) / L;
  }

  const css = () => getComputedStyle(document.documentElement);
  function sizeCanvas(cv) {
    const r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(r.width * dpr)), h = Math.max(1, Math.round(r.height * dpr));
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  }

  function draw() {
    const st = css();
    const ink = st.getPropertyValue('--teal').trim() || '#0f766e';
    const grid = st.getPropertyValue('--line').trim() || '#e1e6e5';
    canvases.forEach((cv) => {
      sizeCanvas(cv);
      const ch = +cv.dataset.ch, ctx = cv.getContext('2d'), W = cv.width, H = cv.height;
      ctx.clearRect(0, 0, W, H);
      ctx.strokeStyle = grid; ctx.lineWidth = 1;
      ctx.beginPath();
      for (let s = 1; s < WINDOW; s++) { const x = Math.round(W * s / WINDOW) + 0.5; ctx.moveTo(x, 0); ctx.lineTo(x, H); }
      ctx.moveTo(0, Math.round(H / 2) + 0.5); ctx.lineTo(W, Math.round(H / 2) + 0.5);
      ctx.stroke();
      ctx.strokeStyle = ink; ctx.lineWidth = Math.max(1, (window.devicePixelRatio || 1) * 1.2);
      ctx.beginPath();
      const scale = H / 2 / 70;
      for (let i = 0; i < N; i++) {
        const x = (i / (N - 1)) * W;
        const y = H / 2 - buf[ch][(head + i) % N] * scale;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.stroke();
    });
  }

  const bars = Array.from(document.querySelectorAll('[data-bar]'));
  const vals = Array.from(document.querySelectorAll('[data-val]'));
  const read = document.getElementById('sig-read');
  const TH = document.documentElement.lang === 'th';
  function updateStats() {
    const p = [0, 1, 2].map(muPower);
    const ref = 7.5; // about the resting level
    p.forEach((v, i) => {
      const pct = Math.max(4, Math.min(100, (v / ref) * 100));
      if (bars[i]) bars[i].style.width = pct.toFixed(0) + '%';
      if (vals[i]) vals[i].textContent = pct.toFixed(0) + '%';
    });
    // Highlight the bar that dropped
    const drop = state.task === 'imagine' ? (state.hand === 'left' ? 2 : 0) : -1;
    document.querySelectorAll('.sig-bar[data-row]').forEach((el) => el.classList.toggle('is-drop', +el.dataset.row === drop && p[drop] / ref < 0.6));
    if (!read) return;
    read.classList.toggle('is-active', state.task === 'imagine');
    if (state.task === 'rest') {
      read.textContent = TH ? 'กำลังพัก: สมองทั้งสองข้างมีจังหวะคลื่นที่แรงและสม่ำเสมอ' : 'Relaxing: both sides of the brain show a strong, steady rhythm.';
    } else {
      const left = state.hand === 'left';
      read.textContent = TH
        ? `กำลังนึกกำมือ${left ? 'ซ้าย' : 'ขวา'}: คลื่นสมองซีก${left ? 'ขวา (C4)' : 'ซ้าย (C3)'} อ่อนลง AI เห็นแบบนี้แล้วจะสั่งให้มือ 3D กำ`
        : `Imagining a ${left ? 'left' : 'right'}-hand grip: the rhythm on the ${left ? 'right side (C4)' : 'left side (C3)'} gets weaker. The AI sees this and closes the 3D hand.`;
    }
  }

  function bindSeg(attr, key) {
    const btns = Array.from(document.querySelectorAll('[data-' + attr + ']'));
    const sync = () => btns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset[attr] === state[key])));
    btns.forEach((b) => b.addEventListener('click', () => { state[key] = b.dataset[attr]; sync(); updateStats(); }));
    sync();
  }
  bindSeg('task', 'task');
  bindSeg('hand', 'hand');

  const pauseBtn = document.getElementById('sig-pause');
  if (pauseBtn) pauseBtn.addEventListener('click', () => {
    state.paused = !state.paused;
    pauseBtn.textContent = state.paused ? (TH ? 'เล่นต่อ' : 'Resume') : (TH ? 'หยุดชั่วคราว' : 'Pause');
  });

  // Fill the window first so the screen is not empty
  for (let i = 0; i < N; i++) step();
  let last = performance.now(), acc = 0, statT = 0;
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (!state.paused && !document.hidden) {
      acc += dt * FS;
      while (acc >= 1) { step(); acc -= 1; }
      statT += dt;
      if (statT > 0.25) { statT = 0; updateStats(); }
    }
    draw();
    requestAnimationFrame(frame);
  }
  updateStats();
  requestAnimationFrame(frame);
})();
