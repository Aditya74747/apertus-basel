/* 3D penguin mascot of the digital assistant: our own model, built from three.js primitives.
 *
 * Source file. The page loads the bundled, minified build `penguin3d.js` (three.js included, so it
 * works offline / air-gapped, no CDN). Rebuild after changes:
 *   npx esbuild src/css_voicebot/web/penguin3d.src.js --bundle --minify --format=esm \
 *       --legal-comments=inline --outfile=src/css_voicebot/web/penguin3d.js
 *
 * API
 *   const p = mountPenguin(container, { interactive: true, scale: 1 })   // null if WebGL is missing
 *   p.setMood("idle" | "listening" | "thinking" | "talking" | "happy")
 *   p.wave();  p.hop();  p.dispose();
 * Respects prefers-reduced-motion (one still frame, no loop) and pauses when off-screen.
 */
import {
  Quaternion, Vector3, AmbientLight, CapsuleGeometry, Timer, ConeGeometry, CylinderGeometry, DirectionalLight, Group,
  HemisphereLight, Mesh, MeshStandardMaterial, PerspectiveCamera, Scene, SphereGeometry, TorusGeometry,
  WebGLRenderer, Color, SRGBColorSpace,
} from "three";

const BLUE = 0x00a5df;      // CSS blue (from the logo)
const BLUE_DARK = 0x0088bf;
const BLUE_LIGHT = 0x7fd3f2;
const WHITE = 0xffffff;
const NAVY = 0x0b2a5b;

function mat(color, extra = {}) {
  return new MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.0, ...extra });
}

function sphere(r, color, sx = 1, sy = 1, sz = 1, seg = 40) {
  const m = new Mesh(new SphereGeometry(r, seg, seg), typeof color === "number" ? mat(color) : color);
  m.scale.set(sx, sy, sz);
  return m;
}

function buildPenguin() {
  const root = new Group();      // moved by hop / sway
  const body = new Group();      // breathing, leaning
  root.add(body);

  // Body: one rounded egg, blue. White belly + face sit on its front.
  const torso = sphere(1, BLUE, 1, 1.22, 0.95);
  body.add(torso);
  const belly = sphere(1, WHITE, 0.78, 1.0, 0.62);
  belly.position.set(0, -0.12, 0.42);
  body.add(belly);
  // Face mask: two white lobes, like a heart, under the eyes.
  for (const x of [-0.27, 0.27]) {
    const lobe = sphere(0.42, WHITE, 1, 1.05, 0.7);
    lobe.position.set(x, 0.42, 0.6);
    body.add(lobe);
  }

  // Eyes with highlights (eyelids are faked by scaling the eye group on Y).
  const eyes = [];
  for (const x of [-0.25, 0.25]) {
    const eye = new Group();
    eye.position.set(x, 0.5, 0.93);
    const pupil = sphere(0.11, mat(NAVY, { roughness: 0.25 }), 1, 1.25, 0.6);
    const shine = sphere(0.035, mat(WHITE, { emissive: 0xffffff, emissiveIntensity: 0.6 }));
    shine.position.set(0.035, 0.05, 0.06);
    eye.add(pupil, shine);
    body.add(eye);
    eyes.push(eye);
  }
  // Cheeks
  for (const x of [-0.45, 0.45]) {
    const cheek = sphere(0.1, mat(0xbfeaf9, { roughness: 0.8 }), 1.3, 0.7, 0.4);
    cheek.position.set(x, 0.3, 0.88);
    body.add(cheek);
  }
  // Beak: a short cone pointing forward; scaled on Y while talking.
  const beak = new Group();
  beak.position.set(0, 0.33, 0.98);
  const upper = new Mesh(new ConeGeometry(0.13, 0.26, 28), mat(BLUE_DARK, { roughness: 0.35 }));
  upper.rotation.x = Math.PI / 2;
  upper.scale.set(1.2, 1, 0.75);
  upper.position.z = 0.1;
  beak.add(upper);
  body.add(beak);

  // Flippers pivot at the shoulder so they can wave.
  const flippers = [];
  for (const side of [-1, 1]) {
    const pivot = new Group();
    pivot.position.set(side * 0.9, 0.15, 0.05);
    const fl = new Mesh(new CapsuleGeometry(0.2, 0.5, 8, 20), mat(BLUE_DARK));
    fl.scale.set(0.75, 1, 1.25);
    fl.position.set(side * 0.12, -0.38, 0);
    fl.rotation.z = side * 0.35;
    pivot.add(fl);
    pivot.rotation.z = side * 0.12;  // rotation.z = side * raise
    body.add(pivot);
    flippers.push(pivot);
  }

  // Feet
  for (const x of [-0.35, 0.35]) {
    const foot = sphere(0.22, BLUE_LIGHT, 1.2, 0.45, 1.5);
    foot.position.set(x, -1.2, 0.35);
    root.add(foot);
  }

  // Headset: band over the head, ear cups, mic boom (the mic glows while listening).
  const headset = new Group();
  const band = new Mesh(new TorusGeometry(0.98, 0.06, 16, 60, Math.PI), mat(WHITE, { roughness: 0.35 }));
  band.position.set(0, 0.3, 0);
  band.scale.set(1, 1.05, 1);
  headset.add(band);
  for (const side of [-1, 1]) {
    const cup = new Mesh(new CylinderGeometry(0.2, 0.2, 0.14, 32), mat(WHITE, { roughness: 0.35 }));
    cup.rotation.z = Math.PI / 2;
    cup.position.set(side * 0.98, 0.3, 0);
    headset.add(cup);
    const ring = new Mesh(new TorusGeometry(0.2, 0.03, 12, 32), mat(BLUE_DARK));
    ring.rotation.y = Math.PI / 2;
    ring.position.set(side * 1.06, 0.3, 0);
    headset.add(ring);
  }
  // Mic boom from the left ear cup towards the beak.
  const from = new Vector3(-1.0, 0.22, 0.12), to = new Vector3(-0.42, 0.12, 0.9);
  const len = from.distanceTo(to);
  const boom = new Mesh(new CylinderGeometry(0.028, 0.028, len, 12), mat(WHITE, { roughness: 0.35 }));
  boom.position.copy(from).lerp(to, 0.5);
  boom.quaternion.copy(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), to.clone().sub(from).normalize()));
  headset.add(boom);
  const micMat = mat(WHITE, { emissive: new Color(BLUE), emissiveIntensity: 0, roughness: 0.3 });
  const mic = sphere(0.08, micMat);
  mic.position.copy(to);
  headset.add(mic);
  body.add(headset);

  return { root, body, eyes, beak, flippers, micMat };
}

export function mountPenguin(container, { interactive = true, scale = 1 } = {}) {
  let renderer;
  try {
    renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  } catch (e) {
    return null; // no WebGL: the caller keeps the SVG
  }
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.domElement.style.cssText = "width:100%;height:100%;display:block";
  renderer.domElement.setAttribute("aria-hidden", "true");
  container.appendChild(renderer.domElement);

  const scene = new Scene();
  const camera = new PerspectiveCamera(30, 1, 0.1, 50);
  camera.position.set(0, 0.1, 8.6 / scale);
  scene.add(new HemisphereLight(0xffffff, 0xbfe6f5, 1.6));
  scene.add(new AmbientLight(0xffffff, 0.35));
  const key = new DirectionalLight(0xffffff, 2.2);
  key.position.set(2.5, 3, 4);
  scene.add(key);
  const rim = new DirectionalLight(0x9fdcf5, 1.2);
  rim.position.set(-3, 2, -3);
  scene.add(rim);

  const p = buildPenguin();
  p.root.position.y = 0.05;
  scene.add(p.root);

  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clock = new Timer();
  let mood = "idle", waveUntil = 0, hopUntil = 0, nextBlink = 1.5, blinkT = -1;
  let look = { x: 0, y: 0 }, lookTarget = { x: 0, y: 0 };
  let visible = true, raf = 0, disposed = false;

  function resize() {
    const w = container.clientWidth || 100, h = container.clientHeight || 100;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  resize();
  const ro = window.ResizeObserver ? new ResizeObserver(resize) : null;
  if (ro) ro.observe(container);

  function onPointer(e) {
    const r = container.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    lookTarget.x = Math.max(-1, Math.min(1, (e.clientX - cx) / 400));
    lookTarget.y = Math.max(-1, Math.min(1, (e.clientY - cy) / 400));
  }
  if (interactive && !reduced) window.addEventListener("pointermove", onPointer, { passive: true });

  function pose(t) {
    const { root, body, eyes, beak, flippers, micMat } = p;
    // Defaults (idle)
    let breathe = 1 + Math.sin(t * 2.2) * 0.018;
    let sway = Math.sin(t * 0.9) * 0.05;
    let lean = 0, yaw = 0, bounce = 0;
    let raiseL = 0.12, raiseR = 0.12;
    let beakOpen = 1;
    let micGlow = 0;

    if (mood === "listening") {          // leans in, mic glows, flipper to the ear
      lean = 0.12; micGlow = 0.6 + Math.sin(t * 6) * 0.4; raiseL = 2.5; sway *= 0.4;   // flipper to the ear
    } else if (mood === "thinking") {    // looks up to the side, taps a flipper
      yaw = Math.sin(t * 1.3) * 0.35; lookTarget.y = -0.6; raiseR = 2.2 + Math.sin(t * 5) * 0.12;  // flipper to the chin
    } else if (mood === "talking") {     // beak moves, small bobs
      beakOpen = 1 + Math.abs(Math.sin(t * 11)) * 0.55; bounce = Math.abs(Math.sin(t * 5.5)) * 0.04;
      raiseR = 0.5 + Math.sin(t * 3) * 0.35;
    } else if (mood === "happy") {
      bounce = Math.abs(Math.sin(t * 7)) * 0.12; raiseL = raiseR = 1.4 + Math.sin(t * 7) * 0.35;
    }
    if (t < waveUntil) {                 // right flipper up, waving
      raiseR = 2.4 + Math.sin(t * 14) * 0.45;
    }
    if (t < hopUntil) {
      const k = 1 - (hopUntil - t) / 0.6;
      bounce += Math.sin(Math.PI * k) * 0.45;
    }

    // Blink
    if (t > nextBlink && blinkT < 0) blinkT = t;
    let lid = 1;
    if (blinkT >= 0) {
      const k = (t - blinkT) / 0.16;
      lid = k < 1 ? Math.max(0.08, Math.abs(1 - 2 * k)) : 1;
      if (k >= 1) { blinkT = -1; nextBlink = t + 2.5 + Math.random() * 3; }
    }

    look.x += (lookTarget.x - look.x) * 0.08;
    look.y += (lookTarget.y - look.y) * 0.08;

    body.scale.set(1 / Math.sqrt(breathe), breathe, 1 / Math.sqrt(breathe));
    root.rotation.z = sway;
    root.rotation.y = yaw + look.x * 0.45;
    body.rotation.x = lean + look.y * 0.18;
    root.position.y = 0.05 + bounce;
    eyes.forEach(e => { e.scale.y = lid; });
    beak.scale.set(1, beakOpen, 1);
    flippers[0].rotation.z += (-raiseL - flippers[0].rotation.z) * 0.2;
    flippers[1].rotation.z += (raiseR - flippers[1].rotation.z) * 0.2;
    micMat.emissiveIntensity += (micGlow - micMat.emissiveIntensity) * 0.2;
  }

  function frame() {
    raf = 0;
    if (disposed) return;
    clock.update(); pose(clock.getElapsed());
    renderer.render(scene, camera);
    if (!reduced && visible && !document.hidden) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf && !disposed) raf = requestAnimationFrame(frame); }

  const io = window.IntersectionObserver
    ? new IntersectionObserver(es => { visible = es.some(e => e.isIntersecting); if (visible) kick(); })
    : null;
  if (io) io.observe(container);
  document.addEventListener("visibilitychange", kick);
  kick();

  return {
    setMood(m) { mood = m; if (m !== "thinking") lookTarget.y = 0; if (reduced) kick(); },
    wave() { clock.update(); waveUntil = clock.getElapsed() + 1.6; kick(); },
    hop() { clock.update(); hopUntil = clock.getElapsed() + 0.6; kick(); },
    dispose() {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      if (ro) ro.disconnect();
      if (io) io.disconnect();
      window.removeEventListener("pointermove", onPointer);
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
