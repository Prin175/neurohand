// Front page: the NeuroHand headset as a 3D model that floats and turns by itself.
// Drag to turn it by hand, or use the arrow keys. Click it (or press space) to stop or restart it.
// It keeps turning slowly when the device asks for less motion, but it doesn't bob up and down then.
// If WebGL is missing, index.html swaps in a turning picture.
import * as THREE from '../vendor/three/build/three.module.min.js';
import { RoomEnvironment } from './room-env.js';
import MODEL from '../assets/headset/headset.js';

const slot = document.getElementById('headset-3d');
if (slot) init();

function init() {
  const canvas = document.createElement('canvas');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (e) {
    return; // no WebGL: keep the picture
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.8;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;
  scene.environmentIntensity = 0.75;
  const key = new THREE.DirectionalLight(0xffffff, 1.7);
  key.position.set(180, 260, 220);
  const rim = new THREE.DirectionalLight(0xdfe9ff, 1.2);
  rim.position.set(-220, 120, -200);
  scene.add(key, rim);

  const camera = new THREE.PerspectiveCamera(26, 4 / 3, 10, 3000);

  // ---------- Model: millimetres, Z up in the file, turned to Y up here ----------
  const bytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)).buffer;
  const geos = MODEL.shapes.map((s) => {
    const q = new Uint16Array(bytes(s.p)), pos = new Float32Array(q.length);
    for (let i = 0; i < q.length; i++) pos[i] = q[i] * s.s + s.o[i % 3];
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(bytes(s.n)), 3, true));
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(bytes(s.i)), 1));
    return g;
  });
  const LOOK = [{ roughness: 0.5, metalness: 0 }, { roughness: 0.95, metalness: 0 }, { roughness: 0.25, metalness: 0.95 }];
  const mats = {};
  const model = new THREE.Group();
  MODEL.parts.forEach((p) => {
    const id = p.c + p.k;
    mats[id] = mats[id] || new THREE.MeshStandardMaterial({ color: p.c, ...LOOK[p.k] });
    const mesh = new THREE.Mesh(geos[p.g], mats[id]);
    mesh.matrixAutoUpdate = false;
    mesh.matrix.fromArray(p.m);
    model.add(mesh);
  });
  const upright = new THREE.Group();
  upright.rotation.x = -Math.PI / 2;
  upright.add(model);
  const box = new THREE.Box3().setFromObject(upright);
  const mid = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  upright.position.sub(mid);
  const spin = new THREE.Group();
  spin.add(upright);
  scene.add(spin);

  // On a dark page the navy would disappear, so it gets a lighter blue there
  const navy = MODEL.parts[0].c;
  function matchPage() {
    const c = (getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g) || [255, 255, 255]).map(Number);
    const dark = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11 < 90;
    mats[navy + 0].color.set(dark ? 0x6f8fc9 : navy);
  }
  matchPage();
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { matchPage(); draw(); });

  // ---------- Turning and floating ----------
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const SPEED = 0.2;               // radians a second, about 31 s a turn
  const FLOAT = 7;                // millimetres up and down
  let time = 0;
  let yaw = -0.6, pitch = 0.2, vel = SPEED, drag = null, paused = false, seen = true, running = false, last = 0;
  const clampPitch = (v) => Math.max(-0.5, Math.min(0.9, v));

  slot.addEventListener('pointerdown', (e) => {
    if (e.button) return;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: 0 };
    slot.setPointerCapture(e.pointerId);
    slot.classList.add('is-dragging');
    vel = 0;
    wake();
  });
  slot.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.x = e.clientX; drag.y = e.clientY;
    drag.moved += Math.abs(dx) + Math.abs(dy);
    yaw += dx * 0.01;
    pitch = clampPitch(pitch + dy * 0.006);
  });
  const drop = () => { drag = null; slot.classList.remove('is-dragging'); };
  slot.addEventListener('pointerup', () => { if (drag && drag.moved < 5) paused = !paused; drop(); });
  slot.addEventListener('pointercancel', drop);
  slot.addEventListener('lostpointercapture', drop);
  slot.addEventListener('keydown', (e) => {
    if (e.key === ' ') { e.preventDefault(); paused = !paused; return; }
    const k = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0], ArrowUp: [0, -0.1], ArrowDown: [0, 0.1] }[e.key];
    if (!k) return;
    e.preventDefault();
    yaw += k[0]; pitch = clampPitch(pitch + k[1]);
    vel = 0;
    wake();
  });

  function draw() {
    spin.rotation.y = yaw;
    const bob = Math.sin(time * 1.0);                 // about 6 s up and down
    spin.position.y = 9 + FLOAT * bob;                // sits a little high, above its shadow
    spin.rotation.z = 0.025 * Math.sin(time * 0.6);
    slot.style.setProperty('--lift', (0.5 + 0.5 * bob).toFixed(3));
    camera.position.set(0, Math.sin(pitch) * dist, Math.cos(pitch) * dist);
    camera.lookAt(0, 0, 0);
    renderer.render(scene, camera);
  }
  let dist = 700;
  function resize() {
    const w = slot.clientWidth, h = slot.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // Fit the widest view of the turning model, with a little air round it
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const r = Math.hypot(size.x, size.z) / 2;
    dist = Math.max((size.y / 2 + 9 + FLOAT) / half, r / (half * camera.aspect)) * 1.06 + r;
    camera.updateProjectionMatrix();
    draw();
  }
  function frame(now) {
    if (!running) return;
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (!reduce.matches && !paused) time += dt;
    if (!drag) {
      vel += ((paused ? 0 : SPEED) - vel) * Math.min(1, dt * 1.5);   // ease back into turning after a drag
      yaw += vel * dt;
    }
    draw();
    if (!seen || document.hidden) { running = false; return; }
    requestAnimationFrame(frame);
  }
  function wake() {
    if (running || !seen || document.hidden) return;
    running = true;
    last = performance.now();
    requestAnimationFrame(frame);
  }

  slot.appendChild(canvas);
  slot.classList.add('is-live');
  new ResizeObserver(resize).observe(slot);
  new IntersectionObserver((list) => { seen = list[0].isIntersecting; wake(); }).observe(slot);
  document.addEventListener('visibilitychange', wake);
  canvas.addEventListener('webglcontextlost', () => { slot.classList.remove('is-live'); canvas.remove(); running = false; seen = false; });
  resize();
  wake();
}
