/* 3D penguin mascot of the digital assistant: our own model, built from three.js primitives.
 *
 * Source file. The page loads the bundled, minified build `penguin3d.js` (three.js included, so it
 * works offline / air-gapped, no CDN). Rebuild after changes:
 *   npx esbuild src/css_voicebot/web/penguin3d.src.js --bundle --minify --format=esm \
 *       --legal-comments=inline --outfile=src/css_voicebot/web/penguin3d.js
 *
 * API
 *   const p = mountPenguin(container, { interactive: true, scale: 1, variant: "claris" })   // null without WebGL
 *   variant: "claris" (bow on the head, lashes) or "claus" (bow tie, hair tuft); same CSS blue + white.
 *   p.setMood("idle" | "listening" | "thinking" | "talking" | "happy")
 *     idle: breathes, blinks; dozes off with floating "Z"s after 3.5 s
 *     listening: puts on the headset (mic glows) · thinking: spiral eyes · talking: megaphone + sound waves
 *   p.wave();  p.hop();  p.dispose();
 * Respects prefers-reduced-motion (one still frame, no loop) and pauses when off-screen.
 */
import {
  CanvasTexture, DoubleSide, MeshBasicMaterial, PlaneGeometry, Sprite, SpriteMaterial,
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

// Small canvas textures: "Z" for sleeping, a spiral for thinking eyes.
function canvasTexture(draw, size = 128) {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  draw(c.getContext("2d"), size);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  return t;
}
const zTexture = () => canvasTexture((g, n) => {
  g.font = `900 ${n * 0.8}px system-ui, sans-serif`;
  g.textAlign = "center"; g.textBaseline = "middle";
  g.lineWidth = n * 0.08; g.strokeStyle = "#ffffff"; g.strokeText("Z", n / 2, n / 2);
  g.fillStyle = "#0B2A5B"; g.fillText("Z", n / 2, n / 2);
});
const spiralTexture = () => canvasTexture((g, n) => {
  g.fillStyle = "#ffffff"; g.beginPath(); g.arc(n / 2, n / 2, n * 0.48, 0, Math.PI * 2); g.fill();
  g.strokeStyle = "#0B2A5B"; g.lineWidth = n * 0.07; g.lineCap = "round"; g.beginPath();
  for (let a = 0; a < Math.PI * 6; a += 0.08) {
    const r = (a / (Math.PI * 6)) * n * 0.42;
    const x = n / 2 + Math.cos(a) * r, y = n / 2 + Math.sin(a) * r;
    a === 0 ? g.moveTo(x, y) : g.lineTo(x, y);
  }
  g.stroke();
});

function buildPenguin(variant = "claris") {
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

  // Megaphone (喇叭) for talking: narrow end at the beak side, bell pointing out to the right.
  const mega = new Group();
  const bell = new Mesh(new CylinderGeometry(0.11, 0.36, 0.6, 32, 1, true),
    mat(WHITE, { side: DoubleSide, roughness: 0.35 }));
  bell.rotation.z = Math.PI / 2;
  mega.add(bell);
  const rimRing = new Mesh(new TorusGeometry(0.36, 0.035, 12, 40), mat(BLUE_DARK));
  rimRing.rotation.y = Math.PI / 2;
  rimRing.position.x = 0.3;
  mega.add(rimRing);
  const cap = new Mesh(new CylinderGeometry(0.12, 0.12, 0.12, 24), mat(BLUE_DARK));
  cap.rotation.z = Math.PI / 2;
  cap.position.x = -0.34;
  mega.add(cap);
  const handle = new Mesh(new CylinderGeometry(0.045, 0.045, 0.28, 12), mat(BLUE_DARK));
  handle.position.set(-0.12, -0.2, 0);
  mega.add(handle);
  const waves = [];
  for (let i = 0; i < 3; i++) {
    const w = new Mesh(new TorusGeometry(0.3, 0.03, 8, 32, Math.PI * 0.9),
      new MeshBasicMaterial({ color: BLUE, transparent: true, opacity: 0 }));
    w.rotation.set(0, Math.PI / 2, -Math.PI * 0.45);
    w.position.x = 0.45;
    mega.add(w);
    waves.push(w);
  }
  mega.position.set(0.98, 0.3, 0.75);
  mega.rotation.y = -0.55;
  body.add(mega);

  // Sleeping Zs above the head.
  const zMat = () => new SpriteMaterial({ map: zTexture(), transparent: true, opacity: 0, depthWrite: false });
  const zs = [0, 1, 2].map(() => { const z = new Sprite(zMat()); root.add(z); return z; });

  // Thinking eyes: spirals that replace the pupils and spin.
  const spirals = [];
  const spiralMat = new MeshBasicMaterial({ map: spiralTexture(), transparent: true });
  for (const e of eyes) {
    const sp = new Mesh(new PlaneGeometry(0.3, 0.3), spiralMat);
    sp.position.set(e.position.x, e.position.y, 1.01);
    sp.visible = false;
    body.add(sp);
    spirals.push(sp);
  }

  // Two characters the user can pick: Claris and Claus. Only small accessories differ.
  if (variant === "claus") {
    // Bow tie under the face, navy, and a little hair tuft.
    const tie = new Group();
    for (const side of [-1, 1]) {
      const wing = new Mesh(new ConeGeometry(0.15, 0.26, 4), mat(NAVY, { roughness: 0.45 }));
      wing.rotation.set(Math.PI / 4, 0, side * Math.PI / 2);
      wing.scale.set(1, 1, 0.45);
      wing.position.x = side * 0.12;
      tie.add(wing);
    }
    tie.add(sphere(0.075, mat(NAVY, { roughness: 0.45 }), 1, 1, 0.7));
    tie.position.set(0, 0.0, 0.98);
    body.add(tie);
    for (const [x, rz, h] of [[-0.08, 0.35, 0.34], [0.06, -0.15, 0.42], [0.18, -0.55, 0.3]]) {
      const tuft = new Mesh(new ConeGeometry(0.07, h, 12), mat(BLUE_DARK));
      tuft.position.set(x, 1.26 + h / 2 - 0.08, 0.05);
      tuft.rotation.z = rz;
      body.add(tuft);
    }
  } else {
    // Bow on the head (white with a blue knot) and three lashes per eye.
    const bow = new Group();
    for (const side of [-1, 1]) {
      const loop = sphere(0.2, mat(WHITE, { roughness: 0.4 }), 1.25, 0.8, 0.55);
      loop.position.x = side * 0.2;
      loop.rotation.z = side * 0.35;
      bow.add(loop);
    }
    bow.add(sphere(0.09, mat(BLUE_DARK, { roughness: 0.4 })));
    bow.position.set(0.42, 1.08, 0.38);
    bow.rotation.set(-0.35, 0.25, -0.5);
    body.add(bow);
    for (const e of eyes) {
      const side = Math.sign(e.position.x);
      for (let i = 0; i < 3; i++) {
        const lash = new Mesh(new CapsuleGeometry(0.012, 0.07, 4, 8), mat(NAVY));
        lash.position.set(side * (0.05 + i * 0.045), 0.15 - i * 0.012, 0.02);
        lash.rotation.z = -side * (0.35 + i * 0.35);
        e.add(lash);
      }
    }
  }

  return { root, body, eyes, beak, flippers, micMat, headset, mega, waves, zs, spirals };
}

export function mountPenguin(container, { interactive = true, scale = 1, variant = "claris" } = {}) {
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

  const p = buildPenguin(variant);
  p.root.position.y = 0.05;
  scene.add(p.root);

  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clock = new Timer();
  let mood = "idle", moodSince = 0, waveUntil = 0, hopUntil = 0, nextBlink = 1.5, blinkT = -1;
  const state = { headset: 0, mega: 0, sleep: 0 };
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
    const { root, body, eyes, beak, flippers, micMat, headset, mega, waves, zs, spirals } = p;
    // Defaults (idle)
    let breathe = 1 + Math.sin(t * 2.2) * 0.018;
    let sway = Math.sin(t * 0.9) * 0.05;
    let lean = 0, yaw = 0, bounce = 0;
    let raiseL = 0.12, raiseR = 0.12;
    let beakOpen = 1;
    let micGlow = 0;

    let headsetOn = 0, megaOn = 0, sleepy = 0, swirl = false;
    const busy = t < waveUntil || t < hopUntil;
    if (mood === "idle" && !busy && t - moodSince > 3.5) {   // dozes off after a few quiet seconds
      sleepy = 1; breathe = 1 + Math.sin(t * 1.3) * 0.03; sway = Math.sin(t * 0.6) * 0.07; lean = 0.08;
    }
    if (mood === "listening") {          // puts the headset on, leans in, mic glows
      headsetOn = 1;
      lean = 0.12; micGlow = 0.6 + Math.sin(t * 6) * 0.4; raiseL = 2.5; sway *= 0.4;   // flipper to the ear
    } else if (mood === "thinking") {    // looks up to the side, taps a flipper
      yaw = Math.sin(t * 1.3) * 0.35; lookTarget.y = -0.6; raiseR = 2.2 + Math.sin(t * 5) * 0.12;  // flipper to the chin
      swirl = true;                      // eyes turn into spinning spirals
    } else if (mood === "talking") {     // beak moves, small bobs
      beakOpen = 1 + Math.abs(Math.sin(t * 11)) * 0.55; bounce = Math.abs(Math.sin(t * 5.5)) * 0.04;
      megaOn = 1; raiseR = 1.25 + Math.sin(t * 11) * 0.05;   // holds the megaphone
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
    eyes.forEach(e => { e.scale.y = sleepy ? 0.09 : lid; e.visible = !swirl; });
    spirals.forEach((sp, i) => { sp.visible = swirl; sp.rotation.z = (i ? -1 : 1) * t * 5; });

    // Props ease in and out.
    state.headset += (headsetOn - state.headset) * 0.12;
    const h = state.headset;
    headset.visible = h > 0.02;
    headset.position.y = (1 - h) * 1.3;
    headset.scale.setScalar(Math.max(0.001, 0.6 + 0.4 * h));
    state.mega += (megaOn - state.mega) * 0.15;
    mega.visible = state.mega > 0.02;
    mega.scale.setScalar(Math.max(0.001, state.mega));
    waves.forEach((w, i) => {
      const k = ((t * 1.6 + i / 3) % 1);
      w.position.x = 0.4 + k * 0.6;
      w.scale.setScalar(0.6 + k * 0.9);
      w.material.opacity = megaOn ? (1 - k) * 0.8 : 0;
    });
    state.sleep += (sleepy - state.sleep) * 0.05;
    zs.forEach((z, i) => {
      const k = ((t * 0.35 + i / 3) % 1);
      z.position.set(0.75 + k * 0.5, 1.25 + k * 0.9, 0.2);
      z.scale.setScalar(0.22 + k * 0.25);
      z.material.opacity = state.sleep * Math.sin(Math.PI * k);
    });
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
    setMood(m) {
      if (m !== mood) { clock.update(); moodSince = clock.getElapsed(); }
      mood = m; if (m !== "thinking") lookTarget.y = 0; kick();
    },
    wave() { clock.update(); waveUntil = clock.getElapsed() + 1.6; moodSince = waveUntil; kick(); },
    hop() { clock.update(); hopUntil = clock.getElapsed() + 0.6; moodSince = hopUntil; kick(); },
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
