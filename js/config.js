// Supabase Storage — remplis ces deux valeurs avec celles de ton projet
// (Supabase > Project Settings > API). La clé "anon" est publique par conception :
// elle peut vivre dans le code du site. Ne mets JAMAIS la clé "service_role" ici.
export const SUPABASE_URL = "https://xeyxoqvccfcnemxywvba.supabase.co";
export const SUPABASE_ANON_KEY = "sb_publishable_b78ECmKr3ro0N5jW4CnzCg_mPxIQKPJ"; // clé publique (publishable)
export const BUCKET = "sea-secrets";  // bucket public qui contient les images, les sons et events.json
export const ASSET_VERSION = "3";     // à augmenter après chaque nouvel envoi, pour vider le cache des visiteurs

// Tant que SUPABASE_URL est vide, le site lit les mêmes fichiers dans renders/ (en local).
