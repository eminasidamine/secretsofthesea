// Tous les fichiers du site viennent de Supabase Storage : images, sons, liste des événements,
// modèle 3D et texture de l'eau. Si le bucket ne répond pas, le site lit les copies locales.
import { SUPABASE_URL, SUPABASE_ANON_KEY, BUCKET, ASSET_VERSION } from "./config.js?v=4";

let storage = null;
let live = false;

// réseau mobile lent : on n'attend jamais Supabase plus de 3 s avant de passer aux copies locales
const quick = (url, opts = {}, ms = 3000) => {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), ms);
  return fetch(url, { ...opts, signal: c.signal }).finally(() => clearTimeout(t));
};

/** À attendre une fois au démarrage : vérifie que le bucket Supabase répond. */
export const ready = (async () => {
  if (!SUPABASE_URL || !SUPABASE_ANON_KEY || !window.supabase) return false;
  storage = window.supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY).storage.from(BUCKET);
  try {
    const res = await quick(storage.getPublicUrl("hero.webp").data.publicUrl, { method: "HEAD" });
    live = res.ok;
  } catch (e) { live = false; }
  if (!live) console.info("Supabase Storage : bucket vide ou introuvable, fichiers locaux utilisés.");
  return live;
})();

export const usingSupabase = () => live;

// dossier local de secours selon le type de fichier
const LOCAL = { webp: "renders/", mp3: "sounds/", json: "data/" };

/** URL publique d'un fichier du bucket, ex. asset("thumb_mary.webp"), asset("sound_bloop.mp3"). */
export function asset(name) {
  const local = (LOCAL[name.split(".").pop()] || "models/") + name;
  if (!live) return local;
  // ?v= : quand on renvoie de nouveaux fichiers, les téléphones ne gardent pas l'ancienne version en cache
  return storage.getPublicUrl(name).data.publicUrl + (ASSET_VERSION ? `?v=${ASSET_VERSION}` : "");
}
export const img = asset;

/** Copie locale d'un fichier (secours si Supabase ne répond pas pour ce fichier précis). */
export const localAsset = (name) => (LOCAL[name.split(".").pop()] || "models/") + name;

// une image Supabase qui échoue (réseau mobile faible…) est rechargée depuis la copie locale
document.addEventListener("error", (e) => {
  const el = e.target;
  if (el.tagName !== "IMG" || el.dataset.fallback || !el.src.startsWith("http")) return;
  el.dataset.fallback = "1";
  el.src = localAsset(decodeURIComponent(el.src.split("?")[0].split("/").pop()));
}, true);

/** Liste des événements (menu « Where to start ») : Supabase d'abord, fichier local sinon. */
export async function loadEvents() {
  for (const url of [asset("events.json"), "data/events.json"]) {
    try {
      const r = await quick(url, { cache: "no-cache" });
      if (r.ok) return { ...(await r.json()), from: url.startsWith("http") ? "supabase" : "local" };
    } catch (e) { /* on essaie la copie suivante */ }
  }
  return null;
}
