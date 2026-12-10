// Scène 3D temps réel : la colonne des six calques, de la surface aux abysses.
// Les modèles viennent de Blender (models/dive.glb), servis par Supabase Storage.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Water } from "three/addons/objects/Water.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

const KEYS = ["mary", "bermuda", "bloop", "titanic", "nemo", "mariana"];
const LAYER_Y = { mary: 0, bermuda: -15, bloop: -30, titanic: -45, nemo: -60, mariana: -75 };
const ACCENT = { mary: 0x9dffcf, bermuda: 0xff4a3a, bloop: 0x53e6ff, titanic: 0xffb36a, nemo: 0x6f8bff, mariana: 0xff6fd6 };
const CABLE = new THREE.Vector3(0, 0, -4.4);
const clamp01 = (t) => Math.min(1, Math.max(0, t));
const smoother = (t) => t * t * t * (t * (t * 6 - 15) + 10);

export async function startScene({ canvas, asset, onProgress, getRtl }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  renderer.setSize(innerWidth, innerHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, innerWidth / innerHeight, 0.1, 5000);
  scene.fog = new THREE.FogExp2(0x061420, 0.006);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.35;

  /* ---------------------------------------------------------------- ciel de nuit + lune */
  const MOON = new THREE.Vector3(0.55, 0.16, -1).normalize();   // à droite, comme le rendu Blender
  const sky = new THREE.Mesh(new THREE.SphereGeometry(2500, 48, 24), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { moon: { value: MOON } },
    vertexShader: `varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }`,
    fragmentShader: /* glsl */`
      uniform vec3 moon; varying vec3 vD;
      float hash(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
      void main(){
        vec3 d = normalize(vD); float h = d.y;
        vec3 c = mix(vec3(.30,.16,.12), vec3(.035,.05,.09), smoothstep(0., .14, h));
        c = mix(c, vec3(.006,.01,.02), smoothstep(.12, .8, h));
        c = mix(c, vec3(.01,.015,.02), smoothstep(0., -.1, h));
        vec3 g = floor(d * 300.); float s = step(.9975, hash(g)) * smoothstep(.05, .4, h);
        c += vec3(.9,.95,1.) * s * (.4 + .6 * hash(g + 3.));
        float m = max(dot(d, moon), 0.);
        c += vec3(.8,.85,1.) * smoothstep(.9996, .99975, m) * 3. + vec3(.25,.3,.45) * pow(m, 60.) * .5;
        gl_FragColor = vec4(c, 1.);
      }`,
  }));
  scene.add(sky);

  /* ---------------------------------------------------------------- mer réfléchissante */
  const normals = await new THREE.TextureLoader().loadAsync(asset("waternormals.png"));
  normals.wrapS = normals.wrapT = THREE.RepeatWrapping;
  const water = new Water(new THREE.PlaneGeometry(5000, 5000), {
    textureWidth: 512, textureHeight: 512, waterNormals: normals, sunDirection: MOON.clone(),
    sunColor: 0xcfe0ff, waterColor: 0x021620, distortionScale: 2.6, fog: true,
  });
  water.rotation.x = -Math.PI / 2;
  water.material.uniforms.size.value = 3.0;
  scene.add(water);

  // la même surface vue d'en dessous : ondulations claires qui se perdent dans le bleu
  const below = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.ShaderMaterial({
    side: THREE.BackSide, uniforms: { t: { value: 0 }, fogCol: { value: new THREE.Color() } },
    vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform float t; uniform vec3 fogCol; varying vec3 vW;
      void main(){
        vec2 p = vW.xz * .18;
        float r = sin(p.x * 2.1 + t * .7 + sin(p.y * 1.7 + t * .5)) + sin(p.y * 2.6 - t * .6 + sin(p.x * 1.3 - t * .4));
        r = pow(clamp(r * .5 + .5, 0., 1.), 3.);
        vec3 c = mix(vec3(.02,.17,.24), vec3(.6,.92,1.), r);
        float d = length(cameraPosition - vW);
        gl_FragColor = vec4(mix(c, fogCol, smoothstep(10., 90., d)), 1.);
      }`,
  }));
  below.rotation.x = -Math.PI / 2;
  below.position.y = -0.05;
  scene.add(below);

  /* ---------------------------------------------------------------- lumières */
  const moonLight = new THREE.DirectionalLight(0xbcd2ff, 1.6);
  moonLight.position.copy(MOON).multiplyScalar(100);
  scene.add(moonLight);
  const hemi = new THREE.HemisphereLight(0x3a5a80, 0x05080c, 0.6);
  scene.add(hemi);
  const lamp = new THREE.SpotLight(0xe4f1ff, 0, 60, Math.PI / 6, 0.5, 1.2);
  camera.add(lamp, lamp.target);
  lamp.position.set(0.6, 0.6, 0);
  lamp.target.position.set(0, -0.8, -10);
  scene.add(camera);

  /* ---------------------------------------------------------------- câble central + impulsions */
  const cableMat = new THREE.MeshBasicMaterial({ color: 0x5fd6ea, transparent: true, opacity: 0.55, fog: true });
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 90, 8), cableMat);
  cable.position.set(CABLE.x, -42, CABLE.z);
  scene.add(cable);
  const pulses = [];
  const pulseGeo = new THREE.SphereGeometry(0.11, 12, 8);
  for (let i = 0; i < 14; i++) {
    const m = new THREE.Mesh(pulseGeo, new THREE.MeshBasicMaterial({ color: 0xbff8ff }));
    m.userData.o = i / 14;
    pulses.push(m);
    scene.add(m);
  }

  /* ---------------------------------------------------------------- modèles Blender */
  const gltf = await new GLTFLoader().loadAsync(asset("dive.glb"), (e) => e.total && onProgress?.(e.loaded / e.total));
  const root = gltf.scene;
  const anim = { layers: {}, objs: {}, rings: [], jellies: [] };
  const mats = {};
  root.traverse((o) => {
    if (!o.isMesh) return;
    const m = o.material;
    mats[m.name] = m;
    if (m.emissiveIntensity > 1) m.emissiveIntensity *= 0.22;
    if (m.name === "sail" || m.name === "foam") m.side = THREE.DoubleSide;
    if (m.name.startsWith("pedestal")) { m.roughness = Math.max(m.roughness, 0.45); }
    if (m.name === "swirl") { m.emissive = new THREE.Color(0x3fd0e0); m.emissiveIntensity = 0.35; m.color.set(0x06303c); }
  });
  for (const key of KEYS) {
    const layer = root.getObjectByName("layer_" + key);
    if (!layer) continue;
    scene.add(layer);
    layer.position.y = LAYER_Y[key];
    anim.layers[key] = layer;
    anim.objs[key] = layer.getObjectByName("obj_" + key);
    if (key !== "mary") {
      const pl = new THREE.PointLight(ACCENT[key], 7, 12, 1.6);
      pl.position.set(-3, 5, 4);
      layer.add(pl);
      // bras qui relie le socle au câble central
      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 1.0), cableMat);
      arm.position.set(0, -0.15, CABLE.z + 0.5);
      layer.add(arm);
    }
  }
  root.traverse((o) => { if (/^bloop_ring\d$/.test(o.name)) anim.rings.push(o); });
  const named = (n) => root.getObjectByName(n) || scene.getObjectByName(n);
  anim.ship = named("mc_ship");
  anim.capsule = named("nemo_capsule");
  anim.trieste = named("mariana_trieste");
  anim.core = named("bloop_core");
  anim.vortex = named("bermuda_vortex");   // le tourbillon et ses rubans d'écume tournent
  anim.peds = KEYS.slice(1).map((k) => anim.layers[k]?.getObjectByName("pedestal")).filter(Boolean);
  for (const o of [anim.ship, anim.capsule, anim.trieste]) if (o) o.userData.base = { p: o.position.clone(), r: o.rotation.clone() };

  // méduses clonées autour des calques profonds
  const tpl = root.getObjectByName("jelly_tpl");
  if (tpl) {
    for (let i = 0; i < 16; i++) {
      const j = tpl.clone();
      const a = Math.random() * Math.PI * 2, r = 7 + Math.random() * 9;
      j.position.set(Math.cos(a) * r, -24 - Math.random() * 56, Math.sin(a) * r - 3);
      j.scale.setScalar(0.5 + Math.random() * 0.7);
      j.userData.ph = Math.random() * 10;
      j.userData.y = j.position.y;
      anim.jellies.push(j);
      scene.add(j);
    }
  }

  // faisceau du bathyscaphe
  if (anim.trieste) {
    const beam = new THREE.Mesh(new THREE.ConeGeometry(2.4, 9, 32, 1, true), new THREE.MeshBasicMaterial({
      color: 0xffe2a8, transparent: true, opacity: 0.035, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    }));
    beam.position.set(2.3, -3.2, 0);
    beam.rotation.z = -0.55;
    anim.trieste.add(beam);
    const sp = new THREE.SpotLight(0xffe2a8, 60, 25, 0.5, 0.6, 1.2);
    sp.position.set(1.2, 0.5, 0);
    sp.target.position.set(4, -6, 0);
    anim.trieste.add(sp, sp.target);
  }

  /* ---------------------------------------------------------------- neige marine + rayons */
  const N = 2200, pos = new Float32Array(N * 3), seed = new Float32Array(N);
  for (let i = 0; i < N; i++) { pos[i * 3] = Math.random() * 60; pos[i * 3 + 1] = Math.random() * 40; pos[i * 3 + 2] = Math.random() * 60; seed[i] = Math.random(); }
  const pg = new THREE.BufferGeometry();
  pg.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  pg.setAttribute("seed", new THREE.BufferAttribute(seed, 1));
  const snowMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { cam: { value: new THREE.Vector3() }, t: { value: 0 }, op: { value: 0 }, sz: { value: 22 } },
    vertexShader: /* glsl */`
      uniform vec3 cam; uniform float t, sz; attribute float seed; varying float a; varying float y;
      void main(){
        vec3 b = vec3(60., 40., 60.), p = position;
        p.y -= t * (.12 + seed * .3); p.x += sin(t * .3 + seed * 20.) * .5;
        p = mod(p - cam + b * .5, b) - b * .5 + cam; y = p.y;
        vec4 mv = viewMatrix * vec4(p, 1.);
        gl_PointSize = max(sz * (.4 + seed) / max(-mv.z, .1), 0.);
        a = smoothstep(32., 4., -mv.z) * smoothstep(1.5, 5., -mv.z);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `uniform float op; varying float a; varying float y;
      void main(){ if (y > -.4) discard; float d = length(gl_PointCoord - .5); if (d > .5) discard; gl_FragColor = vec4(.75,.9,1., (1. - d * 2.) * op * a); }`,
  });
  const snow = new THREE.Points(pg, snowMat);
  snow.frustumCulled = false;
  scene.add(snow);

  const rayMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { op: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }`,
    fragmentShader: `uniform float op; varying vec2 vUv; void main(){ float e = smoothstep(0.,.5,vUv.x) * smoothstep(1.,.5,vUv.x); gl_FragColor = vec4(.5,.85,.95, e * pow(vUv.y, 2.) * op * .2); }`,
  });
  const rays = [];
  for (let i = 0; i < 14; i++) {
    const r = new THREE.Mesh(new THREE.PlaneGeometry(1.5 + Math.random() * 3.5, 40), rayMat);
    const a = Math.random() * Math.PI * 2, d = 6 + Math.random() * 18;
    r.position.set(Math.cos(a) * d, -20, Math.sin(a) * d - 4);
    r.userData.tilt = (Math.random() - 0.5) * 0.3;
    rays.push(r);
    scene.add(r);
  }

  /* ---------------------------------------------------------------- parcours de caméra */
  const V = (x, y, z) => new THREE.Vector3(x, y, z);
  const CAM = [
    [V(-1.5, 3.0, 31), V(0.5, 5.4, 0), 0.5],                // accueil : titre en haut, le bateau dans la bande du milieu
    [V(10, 3.0, 13), V(0.6, 3.2, 0), 0.64],                 // Mary Celeste
    ...KEYS.slice(1).map((k) => [V(6.5, LAYER_Y[k] + 4.6, 12.5), V(0, LAYER_Y[k] + 1.4, 0), 0.64]),
    [V(16, -30, 36), V(0, -42, -3), 0.62],                  // la preuve : vue d'ensemble de la colonne
  ];
  const DEEP = [[0, 0x0d4f66, 0.03], [20, 0x08354a, 0.034], [45, 0x041c2a, 0.038], [80, 0x010609, 0.042]];
  const fogCol = new THREE.Color(), tmp = new THREE.Color();
  const fogAt = (d) => {
    for (let i = 0; i < DEEP.length - 1; i++) {
      const [d0, c0, f0] = DEEP[i], [d1, c1, f1] = DEEP[i + 1];
      if (d <= d1) { const t = clamp01((d - d0) / (d1 - d0)); fogCol.set(c0).lerp(tmp.set(c1), t); return f0 + (f1 - f0) * t; }
    }
    fogCol.set(DEEP.at(-1)[1]); return DEEP.at(-1)[2];
  };

  let sections = [];
  const measure = () => {
    sections = [...document.querySelectorAll("[data-key]")].map((el) => {
      const k = +el.dataset.key, top = el.offsetTop, h = el.offsetHeight;
      return { k, anchor: k === 0 ? 0 : top + (h - innerHeight) / 2 };
    }).sort((a, b) => a.k - b.k);
  };
  const keyFromScroll = (y) => {
    if (!sections.length || y <= sections[0].anchor) return 0;
    for (let i = 0; i < sections.length - 1; i++) {
      const a = sections[i].anchor, b = sections[i + 1].anchor;
      if (y < b) return i + smoother(clamp01(((y - a) / (b - a) - 0.1) / 0.8));
    }
    return sections.length - 1;
  };

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.7, 0.45, 0.72);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  const resize = () => {
    renderer.setSize(innerWidth, innerHeight);
    composer.setSize(innerWidth, innerHeight);
    camera.aspect = innerWidth / innerHeight;
    camera.fov = camera.aspect < 0.8 ? 58 : 40;
    camera.updateProjectionMatrix();
    measure();
  };
  addEventListener("resize", resize);
  resize();
  document.fonts?.ready.then(measure);
  addEventListener("load", measure);

  const mouse = new THREE.Vector2(), mouseS = new THREE.Vector2();
  addEventListener("pointermove", (e) => mouse.set(e.clientX / innerWidth * 2 - 1, e.clientY / innerHeight * 2 - 1));

  const setCenter = (c) => {
    if (innerWidth < 860) c = 0.5;
    if (getRtl()) c = 1 - c;
    if (Math.abs(c - 0.5) < 0.003) { camera.clearViewOffset(); return; }
    const full = (c > 0.5 ? c : 1 - c) * 2 * innerWidth;
    camera.setViewOffset(full, innerHeight, c > 0.5 ? 0 : full - innerWidth, 0, innerWidth, innerHeight);
  };

  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clock = new THREE.Clock();
  const cp = new THREE.Vector3(), ct = new THREE.Vector3();
  let f = 0, visible = true;

  function tick() {
    requestAnimationFrame(tick);
    if (!visible) return;
    const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
    f += (keyFromScroll(scrollY) - f) * (reduced ? 1 : 1 - Math.pow(0.002, dt));
    const i0 = Math.floor(f), i1 = Math.min(i0 + 1, CAM.length - 1), u = f - i0;
    cp.lerpVectors(CAM[i0][0], CAM[i1][0], u);
    ct.lerpVectors(CAM[i0][1], CAM[i1][1], u);
    // petite orbite lente pour que la scène vive même sans scroll
    const orbit = reduced ? 0 : Math.sin(t * 0.12) * 0.9;
    mouseS.lerp(mouse, 1 - Math.pow(0.03, dt));
    cp.x += orbit + mouseS.x * 0.8;
    cp.y -= mouseS.y * 0.5;
    camera.position.copy(cp);
    camera.lookAt(ct);
    setCenter(THREE.MathUtils.lerp(CAM[i0][2], CAM[i1][2], u));

    const under = camera.position.y < 0, depth = Math.max(0, -camera.position.y);
    const overview = clamp01(f - 6);  // en vue d'ensemble on dissipe le brouillard pour voir toute la colonne
    if (under) { scene.fog.density = THREE.MathUtils.lerp(fogAt(depth), 0.007, overview); scene.fog.color.copy(fogCol); scene.background = fogCol; }
    else { scene.fog.color.set(0x0a1420); scene.fog.density = 0.0045; scene.background = null; }
    sky.visible = water.visible = !under;
    below.visible = under;
    sky.position.copy(camera.position);
    below.material.uniforms.t.value = t;
    below.material.uniforms.fogCol.value.copy(scene.fog.color);
    water.material.uniforms.time.value = t * 0.5;
    const light = Math.exp(-depth / 25);
    moonLight.intensity = under ? 1.2 * light : 1.6;
    hemi.intensity = under ? 0.25 + 0.5 * light : 0.6;
    lamp.intensity = under ? 90 * clamp01((depth - 8) / 20) : 0;
    snowMat.uniforms.cam.value.copy(camera.position);
    snowMat.uniforms.t.value = t;
    snowMat.uniforms.op.value = under ? 0.75 * clamp01(depth / 4) : 0;
    snowMat.uniforms.sz.value = 22 * renderer.getPixelRatio();
    rayMat.uniforms.op.value = under ? clamp01(1 - depth / 40) : 0;
    for (const r of rays) r.rotation.set(0, Math.atan2(camera.position.x - r.position.x, camera.position.z - r.position.z), r.userData.tilt);

    if (!reduced) animate(t, dt);
    composer.render(dt);
  }

  function animate(t, dt) {
    for (const k of KEYS.slice(1)) if (anim.objs[k]) anim.objs[k].rotation.y += dt * 0.16;  // chaque instrument tourne sur son socle
    anim.peds.forEach((p, i) => { p.rotation.y -= dt * (0.05 + i * 0.006); });
    if (anim.ship) {
      const b = anim.ship.userData.base;
      anim.ship.position.y = b.p.y + Math.sin(t * 0.9) * 0.12;
      anim.ship.rotation.x = b.r.x + Math.sin(t * 0.7) * 0.03;
      anim.ship.rotation.z = b.r.z + Math.sin(t * 0.55) * 0.02;
    }
    anim.rings.forEach((r, i) => {
      const s = 1 + 0.12 * Math.sin(t * 2.2 - i * 0.7);
      r.scale.setScalar(s);
    });
    if (anim.core) anim.core.scale.setScalar(1 + Math.sin(t * 3) * 0.2);
    if (mats.beacon) mats.beacon.emissiveIntensity = 1 + 10 * Math.pow(0.5 + 0.5 * Math.sin(t * 3.2), 6);
    if (mats.lantern) mats.lantern.emissiveIntensity = 6 + Math.sin(t * 7) * 1.5 + Math.sin(t * 13) * 0.8;
    if (anim.vortex) anim.vortex.rotation.y -= dt * 0.9;
    if (mats.ember) mats.ember.emissiveIntensity = 3 + 2.5 * Math.abs(Math.sin(t * 9) * Math.sin(t * 5.3));
    if (mats.heat) mats.heat.emissiveIntensity = 2.6 + Math.sin(t * 2.2) * 0.8;
    if (anim.capsule) { const b = anim.capsule.userData.base; anim.capsule.position.y = b.p.y + Math.sin(t * 0.6) * 0.35; anim.capsule.rotation.y = b.r.y + t * 0.2; }
    if (anim.trieste) { const b = anim.trieste.userData.base; anim.trieste.position.y = b.p.y + Math.sin(t * 0.5) * 0.25; }
    for (const j of anim.jellies) {
      j.position.y = j.userData.y + Math.sin(t * 0.8 + j.userData.ph) * 0.8;
      const p = 1 + Math.sin(t * 2.2 + j.userData.ph) * 0.08;
      j.scale.set(j.scale.x, j.scale.x * (2 - p), j.scale.x);
    }
    pulses.forEach((p) => {
      const ph = (t * 0.06 + p.userData.o) % 1;
      p.position.set(CABLE.x, 2 - ph * 88, CABLE.z);
      p.scale.setScalar(0.6 + 0.6 * Math.sin(ph * Math.PI));
    });
  }

  // on n'anime plus quand le décor est masqué (sections du bas)
  const stage = document.getElementById("stage");
  new MutationObserver(() => { visible = !stage.classList.contains("off"); }).observe(stage, { attributes: true });
  tick();
  return { measure };
}
