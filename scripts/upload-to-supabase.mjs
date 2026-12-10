// Envoie dans Supabase Storage : les images (renders/*.webp), les sons (sounds/*.mp3),
// la liste des événements (data/events.json), le modèle 3D et la texture de l'eau (models/).
//
//   SUPABASE_URL=https://xxxx.supabase.co SUPABASE_SERVICE_ROLE_KEY=... node scripts/upload-to-supabase.mjs
//
// Accepte la nouvelle clé secrète (sb_secret_...) comme l'ancienne clé service_role (eyJ...).
// Cette clé ne sert qu'ici, sur ta machine : ne la mets jamais dans le code du site.
import { readdir, readFile } from "node:fs/promises";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const URL_ = (process.env.SUPABASE_URL || "").trim().replace(/\/(rest\/v1\/?)?$/, "").replace(/\/$/, "");
const KEY = (process.env.SUPABASE_SERVICE_ROLE_KEY || "").trim();
const BUCKET = process.env.SUPABASE_BUCKET || "sea-secrets";

if (!URL_ || !KEY) {
  console.error("✗ Définis SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY dans la même commande (voir le README).");
  process.exit(1);
}
if (KEY === "ta_cle_secrete" || KEY.length < 20) {
  console.error("✗ Remplace « ta_cle_secrete » par ta vraie clé secrète (Supabase → Project Settings → API Keys → sb_secret_...).");
  process.exit(1);
}
if (KEY.startsWith("sb_publishable_")) {
  console.error("✗ Ceci est la clé publique (publishable). Il faut la clé SECRÈTE : sb_secret_... ou service_role.");
  process.exit(1);
}
// Storage exige les deux en-têtes, pour les nouvelles clés (sb_secret_...) comme pour les anciennes (eyJ...).
const headers = { apikey: KEY, Authorization: `Bearer ${KEY}` };
console.log(`Projet : ${URL_}\nBucket : ${BUCKET}\n`);

// 1. crée le bucket public s'il n'existe pas encore
const mk = await fetch(`${URL_}/storage/v1/bucket`, {
  method: "POST",
  headers: { ...headers, "Content-Type": "application/json" },
  body: JSON.stringify({ id: BUCKET, name: BUCKET, public: true }),
});
const mkBody = await mk.text();
if (mk.ok) console.log(`✓ Bucket "${BUCKET}" créé (public).`);
else if (/already exists|Duplicate/i.test(mkBody)) console.log(`✓ Bucket "${BUCKET}" déjà présent.`);
else {
  console.error(`✗ Impossible de créer le bucket (HTTP ${mk.status}) : ${mkBody}`);
  console.error("  Vérifie que la clé est bien la clé secrète de CE projet.");
  process.exit(1);
}

// 2. envoie chaque fichier (remplace s'il existe déjà)
const TYPES = { webp: "image/webp", png: "image/png", glb: "model/gltf-binary", mp3: "audio/mpeg", json: "application/json" };
const files = [
  ...(await readdir(join(ROOT, "renders"))).filter((f) => f.endsWith(".webp")).map((f) => ["renders", f]),
  ...(await readdir(join(ROOT, "models"))).filter((f) => /\.(glb|png)$/.test(f)).map((f) => ["models", f]),
  ...(await readdir(join(ROOT, "sounds"))).filter((f) => f.endsWith(".mp3")).map((f) => ["sounds", f]),
  ["data", "events.json"],
];
let ok = 0;
for (const [dir, f] of files) {
  const res = await fetch(`${URL_}/storage/v1/object/${BUCKET}/${f}`, {
    method: "POST",
    headers: { ...headers, "Content-Type": TYPES[f.split(".").pop()], "x-upsert": "true", "cache-control": f.endsWith(".json") ? "max-age=60" : "max-age=3600" },
    body: await readFile(join(ROOT, dir, f)),
  });
  if (res.ok) ok++;
  console.log(res.ok ? "✓" : "✗", f, res.ok ? "" : `(HTTP ${res.status}) ${await res.text()}`);
}
console.log(`\n${ok}/${files.length} fichiers envoyés.`);
if (ok === files.length) console.log(`Vérifie ici : ${URL_}/storage/v1/object/public/${BUCKET}/hero.webp`);
else process.exit(1);
