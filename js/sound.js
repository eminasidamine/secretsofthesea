// Sons d'ambiance : un par événement, lus en boucle avec un fondu enchaîné.
// Web Audio (et non <audio>.volume) pour que les fondus marchent aussi sur iPhone.
// Rien ne joue tant que le visiteur n'a pas touché un bouton son (règle des navigateurs).

let ctx = null, master = null;
const buffers = new Map();   // id → Promise<AudioBuffer>
let current = null;          // { id, src, gain }
let urlOf = (id) => id;

export function initSound(resolveUrl) { urlOf = resolveUrl; }

function audio() {
  if (!ctx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    ctx = new AC();
    master = ctx.createGain();
    master.gain.value = 0.8;
    master.connect(ctx.destination);
  }
  if (ctx.state === "suspended") ctx.resume();
  return ctx;
}

function load(id) {
  if (!buffers.has(id)) {
    // urlOf(id) peut donner plusieurs adresses : Supabase d'abord, copie locale ensuite
    const urls = [].concat(urlOf(id));
    const get = (k) => fetch(urls[k]).then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
      .catch((e) => (k + 1 < urls.length ? get(k + 1) : Promise.reject(e)));
    buffers.set(id, get(0)
      // Safari ancien : decodeAudioData ne rend pas de promesse
      .then((ab) => new Promise((ok, ko) => audio().decodeAudioData(ab, ok, ko)))
      .catch((e) => { buffers.delete(id); throw e; }));
  }
  return buffers.get(id);
}

/** Précharge sans jouer (ex. le chapitre suivant). */
export function preload(id) { if (ctx) load(id).catch(() => {}); }

/** Joue l'ambiance `id` (fondu de `fade` s) ; null = silence. */
export async function play(id, fade = 1.2) {
  const c = audio();
  if (current?.id === id) return;
  const old = current;
  current = id ? { id } : null;
  if (old?.gain) {
    const g = old.gain.gain;
    g.cancelScheduledValues(c.currentTime);
    g.setValueAtTime(g.value, c.currentTime);
    g.linearRampToValueAtTime(0, c.currentTime + fade);
    old.src.stop(c.currentTime + fade + 0.05);
  }
  if (!id) return;
  let buf;
  try { buf = await load(id); } catch (e) { console.warn("son indisponible :", id, e); return; }
  if (current?.id !== id) return;          // un autre son a été demandé entre-temps
  const src = c.createBufferSource();
  src.buffer = buf;
  src.loop = true;
  const gain = c.createGain();
  gain.gain.setValueAtTime(0, c.currentTime);
  gain.gain.linearRampToValueAtTime(1, c.currentTime + fade);
  src.connect(gain).connect(master);
  src.start();
  Object.assign(current, { src, gain });
}

export const playing = () => current?.id || null;

// onglet caché : on coupe ; retour : on reprend
document.addEventListener("visibilitychange", () => {
  if (!ctx) return;
  if (document.hidden) ctx.suspend(); else if (current) ctx.resume();
});
