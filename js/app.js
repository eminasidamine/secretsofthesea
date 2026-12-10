import { T, EVENTS, DEPTHS, APPROX } from "./content.js?v=4";
import { img, asset, ready, loadEvents } from "./images.js?v=4";
import { initSound, play, playing, preload } from "./sound.js?v=4";

await ready; // Supabase Storage d'abord, fichiers locaux en secours
// liste des événements du menu du bas (events.json dans le bucket) : ordre, photo, son, couleur
const MANIFEST = await loadEvents();
const MENU = (MANIFEST?.events || EVENTS.map((id) => ({ id, image: `thumb_${id}.webp`, sound: `sound_${id}.mp3` })))
  .filter((e) => EVENTS.includes(e.id));
const SOUND_OF = Object.fromEntries(MENU.map((e) => [e.id, e.sound || `sound_${e.id}.mp3`]));
initSound((id) => { const f = SOUND_OF[id] || `sound_${id}.mp3`; return [asset(f), `sounds/${f}`]; });
document.documentElement.dataset.source = MANIFEST?.from || "none";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const LANGS = ["en", "fr", "ar"];

/* ------------------------------------------------------------- langue (anglais par défaut) */
let lang = "en";
try {
  const q = new URLSearchParams(location.search).get("lang");
  const saved = localStorage.getItem("sots-lang");
  lang = LANGS.includes(q) ? q : LANGS.includes(saved) ? saved : "en";
} catch (e) { /* stockage indisponible : anglais */ }

const get = (path, l = lang) => path.split(".").reduce((o, k) => (o == null ? o : o[k]), T[l]);
const nf = (n, l = lang) => new Intl.NumberFormat(l === "ar" ? "ar-u-nu-latn" : l === "fr" ? "fr-FR" : "en-GB").format(n);
// ⁦…⁩ : isole le nombre pour qu'il reste lisible dans une phrase en arabe
const depthText = (id, l = lang) => "⁦" + (DEPTHS[id] === 0 ? T[l].surface : (APPROX[id] ? "≈ " : "") + nf(DEPTHS[id], l) + " m") + "⁩";
const code = (i) => `E${i + 1}`;

/* ------------------------------------------------------------- construction des blocs */
function buildChapters() {
  $("#chapters").innerHTML = EVENTS.map((id, i) => `
    <section class="ch" id="ch-${id}" data-bg="ch_${id}" data-key="${i + 1}" data-depth="${DEPTHS[id]}">
      <div class="ch-pin">
        <div class="wrap">
          <div class="ch-copy reveal">
            <p class="ch-num" aria-hidden="true">0${i + 1}</p>
            <p class="label"><span data-chapter="${i}"></span></p>
            <h2 class="display" data-ev="${id}.title"></h2>
            <p class="ch-line" data-t="lines.${id}"></p>
            <dl class="meta">
              <div><dt data-t="story.date"></dt><dd data-ev="${id}.year"></dd></div>
              <div><dt data-t="story.depth"></dt><dd data-depth-of="${id}"></dd></div>
              <div><dt data-t="story.status"></dt><dd data-status-word="${id}"></dd></div>
            </dl>
            <div class="actions">
              <button class="btn" data-open="${id}"><span data-t="ui.read"></span><i aria-hidden="true">→</i></button>
              <button class="btn line" data-listen="${id}" aria-pressed="false"><i class="eq" aria-hidden="true"><b></b><b></b><b></b></i><span data-t="ui.listen"></span></button>
            </div>
          </div>
        </div>
      </div>
    </section>`).join("");
  $("#rail").innerHTML = EVENTS.map((id, i) =>
    `<li><a href="#ch-${id}" data-rail="${i}"><b>${code(i)}</b><span data-t="short.${id}"></span></a></li>`).join("");
  $("#index").innerHTML = EVENTS.map((id, i) =>
    `<li><b>${code(i)}</b><span data-t="short.${id}"></span><em data-depth-of="${id}"></em></li>`).join("");
  // menu du bas : une carte par événement, dans l'ordre et avec la photo donnés par events.json (Supabase)
  $("#cards").innerHTML = MENU.map((e) => {
    const i = EVENTS.indexOf(e.id);
    return `
    <article class="card reveal" style="--accent:${e.accent || "#6cc3ff"}">
      <button class="card-hit" data-open="${e.id}" aria-labelledby="card-t-${e.id}"></button>
      <div class="ph"><img loading="lazy" alt="" data-src="${e.image || `thumb_${e.id}.webp`}"><span class="ph-tag" data-depth-of="${e.id}"></span>
        <button class="ph-sound" data-listen="${e.id}" aria-pressed="false"><i class="eq" aria-hidden="true"><b></b><b></b><b></b></i><span class="sr" data-t="ui.listen"></span></button></div>
      <p class="card-meta"><b>${e.code || code(i)}</b><span data-ev="${e.id}.year"></span></p>
      <h3 id="card-t-${e.id}" data-ev="${e.id}.title"></h3>
      <p data-ev="${e.id}.desc"></p>
      <p class="status" data-status="${e.id}"></p>
      <p class="card-more"><span data-t="ui.read"></span> →</p>
    </article>`;
  }).join("");
  // décor : un calque par section qui a un rendu Blender
  const bgs = [...new Set($$("[data-bg]").map((s) => s.dataset.bg))];
  $("#layers").innerHTML = bgs.map((b) => `<img alt="" data-layer="${b}" data-src="${b}.webp">`).join("");
  $$("[data-src]").forEach((el) => { el.src = img(el.dataset.src); });
  $$("[data-img]").forEach((s) => { $(".bg", s).src = img(s.dataset.img); });
}

function applyLang(l) {
  lang = l;
  const html = document.documentElement;
  html.lang = l;
  html.dir = T[l].dir;
  document.title = T[l].nav.brand;
  $$("[data-t]").forEach((el) => { const v = get(el.dataset.t); if (typeof v === "string") el.textContent = v; });
  $$("[data-ev]").forEach((el) => { const [id, k] = el.dataset.ev.split("."); el.textContent = T[l].events[id][k]; });
  $$("[data-chapter]").forEach((el) => { el.textContent = T[l].chapter(+el.dataset.chapter + 1); });
  $$("[data-depth-of]").forEach((el) => { el.textContent = depthText(el.dataset.depthOf); });
  $$("[data-status-word]").forEach((el) => { el.textContent = T[l].events[el.dataset.statusWord].status[0]; });
  $("#stats").innerHTML = "";
  T[l].hero.stats.forEach(([v, k]) => {
    const d = document.createElement("div");
    d.innerHTML = "<dt></dt><dd></dd>";
    d.firstChild.textContent = v; d.lastChild.textContent = k;
    $("#stats").append(d);
  });
  $$("[data-status]").forEach((el) => {
    const [b, rest] = T[l].events[el.dataset.status].status;
    el.innerHTML = `<span><strong></strong> <span></span></span>`;
    el.querySelector("strong").textContent = b;
    el.querySelector("strong + span").textContent = rest;
  });
  $("#rows").innerHTML = T[l].rows.map((r, i) =>
    `<div class="row${i >= 4 ? " extra" : ""}"><b></b><div><b></b><span></span></div></div>`).join("");
  $$("#rows .row").forEach((row, i) => {
    const [d, t, s] = T[l].rows[i];
    const bs = row.querySelectorAll("b");
    bs[0].textContent = d; bs[1].textContent = t; row.querySelector("span").textContent = s;
  });
  syncMore();
  $$("[data-lang]").forEach((b) => { b.classList.toggle("on", b.dataset.lang === l); b.setAttribute("aria-selected", b.dataset.lang === l); });
  $("#lang-cur").textContent = { en: "EN", fr: "FR", ar: "ع" }[l];
  $$("[data-lang-select]").forEach((sel) => { sel.value = l; });
  if (current) fillStory(current);
  syncSound();
  try { localStorage.setItem("sots-lang", l); } catch (e) { /* ignore */ }
}

/* ------------------------------------------------------------- chronologie */
const rowsEl = $("#rows"), moreBtn = $("#more");
function syncMore() { moreBtn.textContent = get(rowsEl.classList.contains("open") ? "timeline.less" : "timeline.more"); }
moreBtn.addEventListener("click", () => { rowsEl.classList.toggle("open"); syncMore(); });

/* ------------------------------------------------------------- fenêtre « histoire » */
const dlg = $("#story");
let current = null;
function fillStory(id) {
  current = id;
  const i = EVENTS.indexOf(id), e = T[lang].events[id], s = T[lang].story;
  delete $("#st-img").dataset.fallback;
  $("#st-img").src = img(MENU.find((m) => m.id === id)?.image || `thumb_${id}.webp`);
  $("#st-listen").dataset.listen = id;
  dlg.style.setProperty("--accent", MENU.find((m) => m.id === id)?.accent || "#6cc3ff");
  $("#st-kicker").textContent = `${code(i)} · ${T[lang].chapter(i + 1)}`;
  $("#st-title").textContent = e.title;
  $("#st-meta").innerHTML = "";
  [[s.date, e.year], [s.depth, depthText(id)], [s.place, e.place]].forEach(([k, v]) => {
    const d = document.createElement("div");
    d.innerHTML = "<dt></dt><dd></dd>";
    d.firstChild.textContent = k; d.lastChild.textContent = v;
    $("#st-meta").append(d);
  });
  const body = $("#st-body");
  body.dir = T[lang].dir;
  body.replaceChildren(...e.story.map((t) => Object.assign(document.createElement("p"), { textContent: t })));
  $("#st-legend").textContent = e.legend;
  $("#st-fact").textContent = e.fact;
  const prev = $("#st-prev"), next = $("#st-next"), rtl = lang === "ar";
  prev.disabled = i === 0; next.disabled = i === EVENTS.length - 1;
  prev.textContent = (rtl ? "→ " : "← ") + s.prev + (i > 0 ? ` · ${code(i - 1)}` : "");
  next.textContent = (i < 5 ? `${code(i + 1)} · ` : "") + s.next + (rtl ? " ←" : " →");
}
function openStory(id) {
  fillStory(id);
  if (!dlg.open) dlg.showModal();
  dlg.scrollTop = 0;
  if (soundOn) setSound(id);   // le son suit l'histoire ouverte
  syncSound();
}
dlg.addEventListener("close", () => { current = null; if (soundOn) setSound(manual || ambientId()); syncSound(); });
dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
$("#st-close").addEventListener("click", () => dlg.close());
$("#st-prev").addEventListener("click", () => openStory(EVENTS[EVENTS.indexOf(current) - 1]));
$("#st-next").addEventListener("click", () => openStory(EVENTS[EVENTS.indexOf(current) + 1]));

/* ------------------------------------------------------------- sons */
// soundOn : le visiteur a activé le son. Le son suit alors le chapitre à l'écran,
// ou l'événement choisi (bouton « Écouter », histoire ouverte).
let soundOn = false, manual = null;
function ambientId() { return activeChapter >= 0 ? EVENTS[activeChapter] : null; }
function setSound(id) { play(id); syncSound(); }
function syncSound() {
  const now = playing();
  $$("[data-listen]").forEach((b) => {
    const on = soundOn && b.dataset.listen === now;
    b.setAttribute("aria-pressed", on);
    b.classList.toggle("on", on);
    const sp = b.querySelector("span");
    if (sp) sp.textContent = get(on ? "ui.stop" : "ui.listen");
  });
  const snd = $("#snd");
  snd.setAttribute("aria-pressed", soundOn);
  snd.classList.toggle("on", soundOn);
  $("#snd-label").textContent = get(soundOn ? "ui.soundOn" : "ui.soundOff");
}
$("#snd").addEventListener("click", () => {
  soundOn = !soundOn;
  manual = null;
  setSound(soundOn ? (current || ambientId() || EVENTS[0]) : null);
});

document.addEventListener("click", (e) => {
  const sb = e.target.closest("[data-listen]");
  if (sb) {
    e.stopPropagation();
    const id = sb.dataset.listen;
    if (soundOn && playing() === id) { soundOn = false; manual = null; setSound(null); }
    else { soundOn = true; manual = id; setSound(id); }
    return;
  }
  const o = e.target.closest("[data-open]");
  if (o) openStory(o.dataset.open);
  const l = e.target.closest("[data-lang]");
  if (l) { applyLang(l.dataset.lang); setMenu(false); }
  else if (!e.target.closest("#lang-menu")) setMenu(false);
});

/* ------------------------------------------------------------- menu déroulant des langues */
$$("[data-lang-select]").forEach((sel) => sel.addEventListener("change", () => applyLang(sel.value)));
const langBtn = $("#lang-btn"), langMenu = $("#lang-menu");
function setMenu(open) { langMenu.classList.toggle("open", open); langBtn.setAttribute("aria-expanded", open); }
langBtn.addEventListener("click", () => setMenu(!langMenu.classList.contains("open")));
addEventListener("keydown", (e) => { if (e.key === "Escape") setMenu(false); });

$("#share").addEventListener("click", async () => {
  const btn = $("#share");
  try { await navigator.clipboard.writeText(location.href.split("#")[0]); } catch (e) { /* ignore */ }
  btn.textContent = get("end.copied");
  setTimeout(() => { btn.textContent = get("end.share"); }, 1600);
});

buildChapters();
applyLang(lang);

const io = new IntersectionObserver((ents) => ents.forEach((en) => {
  if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
}), { threshold: 0.12 });
$$(".reveal").forEach((el) => io.observe(el));

/* ------------------------------------------------------------- décor au scroll */
const stage = $("#stage"), header = $(".top"), gauge = $("#gauge");
const gaugeValue = $("#gauge-value"), gaugeFill = $("#gauge-fill");
const bgSections = $$("[data-bg]"), chapters = $$(".ch"), centre = $(".centre"), railLinks = $$("[data-rail]");
let activeBg = "", deep = 0, activeChapter = -1;

function onScroll() {
  const mid = innerHeight * 0.55;
  let best = bgSections[0];
  for (const s of bgSections) { const r = s.getBoundingClientRect(); if (r.top < mid) best = s; }
  if (best.dataset.bg !== activeBg) {
    activeBg = best.dataset.bg;
    $$("#layers img").forEach((im) => im.classList.toggle("on", im.dataset.layer === activeBg));
  }
  stage.classList.toggle("off", centre.getBoundingClientRect().top < innerHeight * 0.5);
  header.classList.toggle("solid", scrollY > innerHeight * 0.6);

  // profondeur réelle interpolée entre les chapitres
  const centres = chapters.map((c) => { const r = c.getBoundingClientRect(); return r.top + r.height / 2 - innerHeight / 2; });
  let depth = 0, frac = 0;
  if (centres[0] > 0) depth = 0;
  else {
    for (let i = 0; i < centres.length; i++) {
      if (centres[i] <= 0 && (i === centres.length - 1 || centres[i + 1] > 0)) {
        const a = +chapters[i].dataset.depth, b = i < centres.length - 1 ? +chapters[i + 1].dataset.depth : a;
        const t = i < centres.length - 1 ? Math.min(1, -centres[i] / (centres[i + 1] - centres[i])) : 0;
        depth = a + (b - a) * t;
        frac = (i + t) / (centres.length - 1);
      }
    }
  }
  deep = Math.min(1, depth / 4000);
  gaugeValue.textContent = `${nf(Math.round(depth / 5) * 5, "en")} m`;
  gaugeFill.style.height = `${frac * 100}%`;
  // chapitre actif dans le rail
  let act = -1;
  chapters.forEach((c, i) => { if (c.getBoundingClientRect().top < innerHeight * 0.5) act = i; });
  railLinks.forEach((a, i) => { a.classList.toggle("on", i === act); a.classList.toggle("past", i < act); });
  if (act !== activeChapter) {
    activeChapter = act;
    // en changeant de chapitre, le son suit le nouveau chapitre (sauf si une histoire est ouverte)
    if (soundOn && !current && act >= 0) { manual = null; setSound(EVENTS[act]); }
    if (soundOn && act >= 0 && act < EVENTS.length - 1) preload(EVENTS[act + 1]);
  }
  const firstTop = chapters[0].getBoundingClientRect().top, lastBottom = chapters[chapters.length - 1].getBoundingClientRect().bottom;
  gauge.classList.toggle("off", firstTop > innerHeight * 0.6 || lastBottom < innerHeight * 0.4);
}
addEventListener("scroll", onScroll, { passive: true });
addEventListener("resize", onScroll);
onScroll();

/* ------------------------------------------------------------- particules (embruns puis neige marine) */
const cv = $("#fx"), cx = cv.getContext("2d");
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
let W = 0, H = 0, dpr = 1;
const P = Array.from({ length: 140 }, () => ({ x: Math.random(), y: Math.random(), s: Math.random(), v: 0.3 + Math.random() }));
function size() { dpr = Math.min(devicePixelRatio || 1, 2); W = cv.width = innerWidth * dpr; H = cv.height = innerHeight * dpr; }
addEventListener("resize", size); size();
let last = performance.now();
function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.05); last = now;
  cx.clearRect(0, 0, W, H);
  if (!stage.classList.contains("off")) {
    const under = activeBg !== "hero" && activeBg !== "ch_mary" && activeBg !== "ch_bermuda";
    for (const p of P) {
      // en surface : poussière d'embruns qui monte ; sous l'eau : neige marine qui descend
      p.y += (under ? 1 : -0.6) * p.v * dt * 0.018;
      p.x += Math.sin(now / 2400 + p.s * 30) * dt * 0.004;
      if (p.y > 1.02) p.y = -0.02; if (p.y < -0.02) p.y = 1.02;
      const r = (under ? 0.6 + p.s * 1.8 : 0.4 + p.s) * dpr;
      const a = (under ? 0.12 + 0.35 * p.s : 0.08 + 0.2 * p.s) * (under ? 0.6 + deep * 0.6 : 1);
      cx.fillStyle = under ? `rgba(190,225,240,${a})` : `rgba(255,214,170,${a})`;
      cx.beginPath(); cx.arc(p.x * W, p.y * H, r, 0, 6.283); cx.fill();
    }
  }
  if (!reduced) requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

/* ------------------------------------------------------------- 3D temps réel (sinon : rendus Blender fixes) */
const glCanvas = $("#gl");
import("./scene3d.js?v=4")
  .then(({ startScene }) => startScene({ canvas: glCanvas, asset, getRtl: () => document.documentElement.dir === "rtl" }))
  .then(() => document.body.classList.add("gl"))
  .catch((err) => { console.warn("3D indisponible, images fixes utilisées :", err?.message || err); glCanvas.remove(); });

/* ------------------------------------------------------------- parallaxe des grandes images du bas */
const bigs = $$(".centre .bg, .end .bg");
function parallax() {
  for (const im of bigs) {
    const r = im.parentElement.getBoundingClientRect();
    const p = (r.top + r.height / 2 - innerHeight / 2) / innerHeight;
    im.style.transform = `translateY(${p * -60}px) scale(1.12)`;
  }
}
addEventListener("scroll", parallax, { passive: true });
parallax();
