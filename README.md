# Syne Visualizer

Un fond d'écran musical pour Windows, connecté à Spotify : la pochette entourée d'un visualiseur qui réagit au son, les paroles synchronisées en grand sur le bureau, et un panneau de réglages épuré.

- **Aucun compte développeur Spotify** : Syne lit la musique en cours via les contrôles média de Windows.
- **Vrai visualiseur audio** : le son du PC est capté en direct (WASAPI loopback) et analysé par FFT.
- **Paroles synchronisées** depuis [LRCLIB](https://lrclib.net), avec remplissage mot par mot en dégradé aux couleurs de la pochette.
- **Synchro apprise** (optionnel) : à la première écoute, Syne isole la voix et cale chaque mot dessus ; dès l'écoute suivante, les paroles tombent pile.
- **Traduction** en français sous chaque ligne pour les chansons étrangères.
- **7 styles** : Halo, Anneau, Barres, Miroir, Blocs, Onde, Aurora.

## Prérequis

- Windows 10 ou 11
- Python 3.11 ou plus récent ([python.org](https://www.python.org/downloads/))
- L'application Spotify pour ordinateur
- Pour la synchro apprise : une carte graphique NVIDIA est recommandée (ça marche aussi sur le processeur, en plus lent)

## Installation

1. Télécharge ou clone le dépôt.
2. Double-clique sur `install.bat`.
3. Lance `Syne Visualizer.vbs`.

Le panneau de réglages s'ouvre, et le visualiseur s'installe derrière les icônes du bureau. Fermer le panneau ne quitte pas Syne : il reste dans la zone de notification (icône près de l'horloge).

### Synchro apprise (optionnel)

Double-clique sur `install-apprentissage.bat`. Il crée un environnement Python isolé (`.learn-env`) avec PyTorch, sans toucher à tes autres projets. Prévois environ 4 Go d'espace disque. Les modèles (Hybrid Demucs pour isoler la voix, MMS pour aligner les mots) sont téléchargés automatiquement au premier usage.

## Utilisation

| Action | Comment |
| --- | --- |
| Ouvrir les réglages | Clic sur l'icône Syne dans la zone de notification |
| Paroles plus tard / plus tôt (ce morceau) | `Ctrl+Alt+Page suiv.` / `Ctrl+Alt+Page préc.` |
| Revenir au calage d'origine | `Ctrl+Alt+0` (pavé numérique) |
| Caler les paroles sur ce que tu entends | `Ctrl+Alt+S` pile quand une ligne commence |
| Quitter | Bouton « Quitter » du panneau ou menu de l'icône |

Si les paroles arrivent toujours un peu trop tôt (Voicemeeter, casque Bluetooth…), monte le réglage **Latence de ta sortie audio** dans le panneau.

### Paroles introuvables

Dépose un fichier `Artiste - Titre.lrc` dans le dossier `lyrics/`, puis clique sur « Recharger » dans le panneau. Il est prioritaire sur LRCLIB.

### Traduction

Par défaut, Syne utilise [MyMemory](https://mymemory.translated.net) (gratuit, sans compte, environ 5 000 caractères par jour). Pour une meilleure qualité et plus de volume, colle une clé [DeepL API Free](https://www.deepl.com/pro-api) dans le panneau. Les chansons déjà en français ne sont pas traduites.

## Comment ça marche

```
Spotify ──► contrôles média Windows (SMTC) ──► titre, artiste, pochette, position
Son du PC ──► capture WASAPI loopback ──► FFT ──► visualiseur
LRCLIB ──► paroles LRC ──► [synchro apprise] ──► affichage mot par mot
                              │
         enregistrement ──► Hybrid Demucs (voix) ──► MMS forced aligner (mots)
```

- `syne.py` : moteur (Spotify, audio, paroles, traduction, serveur local, fond d'écran, raccourcis).
- `align.py` : apprentissage de la synchro, lancé en arrière-plan à basse priorité.
- `web/` : l'interface (fond d'écran, panneau, moteur de rendu des visualiseurs).

Tout tourne en local. Les seules requêtes réseau vont à LRCLIB (paroles) et, si la traduction est activée, à MyMemory ou DeepL. Les réglages sont rangés dans `%APPDATA%\SyneVisualizer`. Pour la synchro apprise, seul le minutage est conservé ; l'enregistrement audio est supprimé juste après l'analyse.

## Crédits

- Paroles : [LRCLIB](https://lrclib.net)
- Séparation de la voix : Hybrid Demucs (Meta) via [torchaudio](https://pytorch.org/audio)
- Alignement : MMS forced aligner (Meta) via torchaudio
- Fenêtres : [pywebview](https://pywebview.flowrl.com)

## Licence

[MIT](LICENSE)
