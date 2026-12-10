# Secrets of the Sea — Les secrets de la mer

Site web en 3D qui raconte six énigmes vraies de l'océan, de la surface jusqu'à 10 935 m de profondeur :

| # | Événement | Profondeur | Date |
|---|-----------|-----------|------|
| E1 | Le Mary Celeste : un bateau retrouvé intact, sans personne à bord | surface | 1872 |
| E2 | Le Triangle des Bermudes : avions et bateaux disparus | surface | depuis 1945 |
| E3 | Le Bloop : un son énorme enregistré sous l'eau | ≈ 1 000 m | 1997 |
| E4 | Le Titanic : le paquebot qui a coulé après avoir heurté un iceberg | 3 800 m | 1912 |
| E5 | Le point Nemo : le point le plus isolé, cimetière des engins spatiaux | ≈ 4 000 m | depuis 1971 |
| E6 | La fosse des Mariannes : l'endroit le plus profond des océans | ≈ 10 935 m | plongée de 1960 |

**Langues** : anglais par défaut, puis français et arabe (affichage de droite à gauche). On change de langue avec un menu déroulant : en haut à droite, dans la fenêtre d'histoire et en bas de page. Lien direct : `?lang=en`, `?lang=fr`, `?lang=ar`.

**Téléphone** : tout le site s'adapte à partir de 375 px de large (cartes qui glissent au doigt, histoire en plein écran, boutons de 44 px minimum).

## Ce que contient le site

- **Mise en page** : une seule grille (12 colonnes, largeur max 1440 px) pour toutes les sections ; le texte est à gauche, la 3D à droite.
- **Accueil** : titre sur une ligne en haut, le Mary Celeste dans la bande du milieu, texte en bas à gauche et trois chiffres clés en bas à droite.
- **Six chapitres « Depth 1 of 6 »** : le texte reste fixé pendant que la caméra plonge le long d'une colonne lumineuse. Chaque chapitre a son numéro (01 à 06) et une fiche date / profondeur / statut. Un rail à droite montre la profondeur et les six chapitres (cliquables). Chaque événement est posé sur un socle qui tourne, avec ses animations : bateau qui tangue, bouées qui clignotent, ondes du Bloop, bathyscaphe et son faisceau, méduses, neige marine…
- **Sons** : un son d'ambiance par événement (vagues et cloche, morse, le Bloop, sifflet du Titanic, rentrée d'une capsule, sonar des abysses). Le bouton son en haut est coupé par défaut ; une fois activé, le son suit le chapitre à l'écran. Chaque chapitre, carte et histoire a aussi un bouton « Listen ».
- **Histoires** : « Read the story » ouvre le récit complet de l'événement (3 langues), avec date, profondeur, lieu, la légende et ce que l'on sait, et des flèches vers l'événement précédent ou suivant.
- **« The proof »** : un fait chiffré, avec deux encadrés « The legend » / « What we know » et une vue d'ensemble de la colonne.
- **« Six case files »** : les six objets autour de l'abîme (rendu Blender).
- **« Where to start »** (le menu du bas) : six cartes construites à partir de `events.json` dans Supabase Storage (ordre, photo, son, couleur). Chaque carte ouvre l'histoire ; le bouton sur la photo joue le son.
- **« Timeline »** : la chronologie de 1872 à 2012.
- **Fin** : la surface vue depuis les profondeurs, avec la coque du Mary Celeste en ombre chinoise.

Le site s'inspire de la structure de https://baptistebouault.com/en/ (scène 3D au scroll, chapitres, bloc preuve, cartes, chronologie, grande fin), avec son propre contenu et ses propres images.

## Lancer le site en local

```bash
cd ~/Downloads/secrets-de-la-mer
python3 -m http.server 8765
```

Puis ouvrir http://localhost:8765 dans Chrome ou Firefox. La 3D a besoin de WebGL ; sans WebGL, le site affiche les images Blender fixes à la place.

## Supabase Storage

Le site charge tous ses fichiers depuis Supabase Storage : les 15 images, les 6 sons (`sound_*.mp3`), la liste des événements `events.json`, le modèle 3D `dive.glb` et la texture de l'eau `waternormals.png` (24 fichiers).

- Projet : `https://xeyxoqvccfcnemxywvba.supabase.co`
- Bucket public : `sea-secrets`
- Configuration : `js/config.js` (URL + clé publique *publishable*, déjà remplies)
- État : les 24 fichiers sont en ligne et identiques aux copies locales (vérifié le 10 décembre 2026).
- Après chaque envoi, augmente `ASSET_VERSION` dans `js/config.js` pour que les visiteurs ne gardent pas les anciens fichiers en cache.

**Renvoyer les fichiers** (après de nouveaux rendus Blender). Remplace `COLLE_TA_CLE_ICI` par ta clé secrète `sb_secret_...` (Project Settings → API Keys). La commande crée le bucket s'il n'existe pas et remplace les anciens fichiers :

```bash
cd ~/Downloads/secrets-de-la-mer
SUPABASE_URL=https://xeyxoqvccfcnemxywvba.supabase.co SUPABASE_SERVICE_ROLE_KEY=COLLE_TA_CLE_ICI node scripts/upload-to-supabase.mjs
```

La clé secrète ne sert qu'à cette commande, sur ta machine. Ne la mets jamais dans le code du site et ne la partage pas. Après usage, tu peux l'effacer de l'historique avec `history -c && history -w`.

Si le bucket ne répond pas en 3 secondes, ou si un fichier précis manque, le site utilise automatiquement les copies locales (`renders/`, `sounds/`, `data/`, `models/`).

## Modifier la 3D (Blender)

Tous les modèles, lumières et caméras sont dans `blender/render_scenes.py`.

```bash
blender --background --python blender/render_scenes.py                 # tous les rendus (≈ 5 min)
blender --background --python blender/render_scenes.py -- hero         # un seul rendu
blender --background --python blender/render_scenes.py -- --preview    # aperçu rapide basse résolution
blender --background --python blender/render_scenes.py -- --export     # modèle 3D du site → models/dive.glb
python3 scripts/optimize_images.py                                      # PNG → WebP dans renders/
```

Les six miniatures des cartes partagent la même caméra et la même taille d'objet, au format 16:10 (comme les cartes du site). L'accueil garde le haut de l'image libre pour le titre.

Modèles améliorés : rubans d'écume lumineux qui tournent dans le tourbillon des Bermudes, canots, grand mât et stalactites de rouille sur le Titanic, bouclier chauffé au rouge et braises sur la capsule de Point Nemo.

## Sons

```bash
python3 scripts/make_sounds.py            # les 6 sons → sounds/sound_*.mp3 (synthèse, aucun fichier externe)
python3 scripts/make_sounds.py bloop      # un seul son
```

Relancer ensuite l'envoi vers Supabase.

## Fichiers

| Fichier | Rôle |
|---------|------|
| `index.html` | structure de la page |
| `css/style.css` | design sombre, responsive, arabe RTL |
| `js/content.js` | tous les textes (EN / FR / AR) |
| `js/app.js` | langues, décor au scroll, rail des chapitres, histoires, sons, menu du bas, chronologie |
| `js/sound.js` | lecture des sons (Web Audio, fondus, marche aussi sur iPhone) |
| `data/events.json` | liste des événements du menu du bas (envoyée dans Supabase) |
| `scripts/make_sounds.py` | fabrique les 6 sons |
| `js/scene3d.js` | scène 3D temps réel (mer, colonne, socles, animations) |
| `js/config.js`, `js/images.js` | connexion à Supabase Storage, avec repli local |
| `blender/render_scenes.py` | modèles et rendus Blender |
| `scripts/optimize_images.py` | conversion des rendus en WebP |
| `scripts/make_water_normals.py` | texture des vagues |
| `scripts/upload-to-supabase.mjs` | envoi des fichiers dans le bucket |
| `vendor/` | Three.js 0.170 et supabase-js 2.45 en local (licence MIT) |

