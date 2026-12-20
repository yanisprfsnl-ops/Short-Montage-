# shorts-montage

Outil gratuit pour monter des clips (vidéos IA ou non) en **short vertical 9:16** prêt pour TikTok, YouTube Shorts et Reels.

*Free tool that turns talking clips (AI-generated or not) into a ready-to-post vertical 9:16 short. English summary below.*

## Ce qu'il fait

- Recadre et assemble les clips en 720×1280, 30 i/s.
- **Sous-titres mot par mot** calés sur la voix, grâce à [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (fonctionne hors ligne, sur un simple processeur).
- **Nom du personnage** qui parle, et changement de nom au milieu d'un clip.
- **Accroche** en bandeau rouge pendant les 3 premières secondes.
- **Cartes de rétention** (bandeaux jaunes) au moment choisi.
- **Barre de progression** en bas de l'écran.
- **Carton de fin** (« PARTIE 2 ??? ») sur la dernière image figée.
- Musique de fond **optionnelle**, baissée automatiquement quand quelqu'un parle. Sans musique, on peut ajouter un son tendance directement dans TikTok.
- Floutage de zones (par exemple un texte parasite généré par l'IA).

## Installation

Il faut Python 3.9+ et [FFmpeg](https://ffmpeg.org/) (avec libass, c'est le cas des versions habituelles).

```bash
pip install -r requirements.txt
```

La police par défaut est [Anton](https://fonts.google.com/specimen/Anton) (gratuite, à installer sur l'ordinateur). On peut en choisir une autre avec `"police"`.

## Utilisation

1. Mets tes clips dans un dossier, par exemple `mon_episode/clips/`.
2. Crée `mon_episode/montage.json` (voir [`exemple/montage.json`](exemple/montage.json)).
3. Lance :

```bash
python3 shorts_montage.py mon_episode/
```

La vidéo sort dans `mon_episode/` sous le nom donné par `"sortie"`.

### Le fichier montage.json

| Clé | Rôle |
|---|---|
| `titre` | Petit texte en haut au début (ex. « PARTIE 1 ») |
| `hook`, `hook_duree` | Accroche en bandeau rouge (`\\N` = retour à la ligne) |
| `cartes` | Liste de `{"clip": n°, "at": secondes, "texte": "…", "dur": 2.2}` |
| `fin`, `fin_duree` | Carton de fin sur la dernière image |
| `langue` | Langue des dialogues pour la transcription (`fr`, `en`…) |
| `police` | Police des textes |
| `musique`, `musique_volume` | Fichier audio de fond, ou `null` pour aucun |
| `fondu` | Fondu enchaîné entre les clips, en secondes (ex. `0.4`) ; `0` = coupe sèche |
| `barre` | `false` pour enlever la barre de progression |
| `clips[].file` | Chemin du clip |
| `clips[].who` | Nom affiché du personnage |
| `clips[].who_at` | `[[secondes, "Autre nom"], …]` quand un 2e personnage parle |
| `clips[].start`, `end` | Couper le début ou la fin du clip (secondes) |
| `clips[].fix` | Corriger un mot mal transcrit : `{"argentin": "argent"}` |
| `clips[].flou` | Zones à flouter : `[[x, y, largeur, hauteur]]` en pixels 720×1280 |

Option : `--whisper-model base` (plus rapide) ou `medium` (plus précis). `--dry-run` crée seulement le fichier de sous-titres.

## Bon usage

- Si tes clips sont générés par une IA, indique-le sur la plateforme (TikTok : « Contenu généré par l'IA »).
- Respecte les conditions d'utilisation de l'outil qui a créé tes clips (filigranes, usage commercial).
- N'utilise que des clips et des musiques dont tu as les droits.

## English summary

`shorts_montage.py` assembles clips into a vertical 9:16 short with word-by-word burned-in subtitles (faster-whisper, offline, CPU), speaker name tags, a hook banner, retention cards, a progress bar, an end card and optional ducked background music. Describe the edit in `montage.json` (see `exemple/`), then run `python3 shorts_montage.py your_folder/`. Requires Python 3.9+, FFmpeg with libass and `pip install -r requirements.txt`.

## Licence

MIT — voir [LICENSE](LICENSE).
