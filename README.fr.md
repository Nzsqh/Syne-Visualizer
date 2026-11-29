<div align="center">

# 🎧 Syne Visualizer

**Ta musique, directement sur ton bureau. Un fond d'écran animé pour Spotify et Deezer, avec visualiseur audio et paroles synchronisées.**

[English](README.md) · **Français**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)](#-prérequis)
[![Spotify](https://img.shields.io/badge/Spotify-Desktop-1DB954?logo=spotify&logoColor=white)](https://www.spotify.com/download/)
[![Deezer](https://img.shields.io/badge/Deezer-Desktop-A238FF?logo=deezer&logoColor=white)](https://www.deezer.com/download)
[![UI](https://img.shields.io/badge/UI-pywebview-8A2BE2)](https://pywebview.flowrl.com)
[![Licence](https://img.shields.io/badge/licence-MIT-c2185b)](LICENSE)
[![Statut](https://img.shields.io/badge/statut-bêta-f0a030)](#)

<img src="docs/demo.gif" alt="Syne Visualizer en action" width="860">

</div>

## ✨ Fonctionnalités

- 🔌 **Marche avec Spotify et Deezer, sans compte ni clé d'API.** Syne lit la musique en cours via les contrôles média de Windows : titre, artiste, pochette et position. Spotify est prioritaire si plusieurs lecteurs sont ouverts ; tout autre lecteur qui apparaît dans les contrôles média de Windows devrait aussi marcher.
- 🌊 **Un vrai visualiseur audio.** Le son du PC est capté en direct (WASAPI loopback) et analysé par FFT : il réagit à la musique, pas à une animation factice.
- 🖼️ **Directement sur le fond d'écran**, derrière les icônes du bureau. Les couleurs sont tirées automatiquement de la pochette.
- 🎤 **Paroles synchronisées** depuis [LRCLIB](https://lrclib.net), avec remplissage mot par mot en dégradé.
- 🎯 **Synchro apprise** (optionnel). À la première écoute d'un morceau, Syne isole la voix et cale chaque mot dessus. Dès l'écoute suivante, les paroles tombent pile.
- 🌍 **Traduction** sous chaque ligne pour les chansons dans une autre langue, dans la langue de l'interface.
- 🇬🇧🇫🇷 **Interface en anglais et en français**, à changer en un clic depuis le panneau de réglages.
- 🎨 **7 styles** : Halo, Anneau, Barres, Miroir, Blocs, Onde, Aurora.

<div align="center">
<img src="docs/styles.png" alt="Les 7 styles du visualiseur" width="860">
</div>

## ⚙️ Panneau de réglages

Clique sur l'icône Syne dans la zone de notification pour ouvrir les réglages. Chaque tuile de style affiche en direct ce qui joue. Le bouton **EN / FR** dans la barre de titre change la langue.

<div align="center">
<img src="docs/panel-fr.png" alt="Panneau de réglages" width="760">
</div>

## 📦 Prérequis

- Windows 10 ou 11
- Python 3.11 ou plus récent ([python.org](https://www.python.org/downloads/))
- L'application Spotify ou Deezer pour ordinateur
- Pour la synchro apprise : une carte graphique NVIDIA est recommandée (ça marche aussi sur le processeur, en plus lent)

## 🚀 Installation

1. Télécharge ou clone le dépôt.
2. Double-clique sur `install.bat`.
3. Lance `Syne Visualizer.vbs`.

Le panneau de réglages s'ouvre et le visualiseur s'installe derrière les icônes du bureau. Fermer le panneau ne quitte pas Syne : il reste dans la zone de notification, près de l'horloge.

### Compiler un .exe autonome

Double-clique sur `builder.bat`. Il installe PyInstaller et compile Syne en `dist\Syne Visualizer\Syne Visualizer.exe`, avec une archive prête à partager, `dist\SyneVisualizer-windows.zip`. L'exe fonctionne sans Python installé : idéal pour une release GitHub.

### Synchro apprise (optionnel)

Double-clique sur `install-apprentissage.bat`. Il crée un environnement Python isolé (`.learn-env`) avec PyTorch, sans toucher à tes autres projets. Prévois environ 4 Go d'espace disque. Les modèles (Hybrid Demucs pour isoler la voix, MMS pour aligner les mots) sont téléchargés automatiquement au premier usage.

## 🎹 Utilisation

| Action | Comment |
| --- | --- |
| Ouvrir les réglages | Clic sur l'icône Syne dans la zone de notification |
| Paroles plus tard / plus tôt (ce morceau) | `Ctrl+Alt+Page suiv.` / `Ctrl+Alt+Page préc.` |
| Revenir au calage d'origine | `Ctrl+Alt+0` (pavé numérique) |
| Caler les paroles sur ce que tu entends | `Ctrl+Alt+S` pile quand une ligne commence |
| Quitter | Bouton « Quitter » du panneau ou menu de l'icône |

Si les paroles arrivent toujours un peu trop tôt (Voicemeeter, casque Bluetooth…), monte le réglage **Latence de ta sortie audio** dans le panneau.

**Paroles introuvables ?** Dépose un fichier `Artiste - Titre.lrc` dans le dossier `lyrics/`, puis clique sur « Recharger » dans le panneau. Il est prioritaire sur LRCLIB.

**Traduction.** Par défaut, Syne utilise [MyMemory](https://mymemory.translated.net) : gratuit, sans compte, environ 5 000 caractères par jour. Pour une meilleure qualité et plus de volume, colle une clé [DeepL API Free](https://www.deepl.com/pro-api) dans le panneau. Les chansons déjà dans la langue de l'interface ne sont pas traduites.

## 🧠 Comment ça marche

```
Spotify / Deezer ──► contrôles média Windows (SMTC) ──► titre, artiste, pochette, position
Son du PC ──► capture WASAPI loopback ──► FFT ──► visualiseur
LRCLIB ──► paroles LRC ──► [synchro apprise] ──► affichage mot par mot
                              │
         enregistrement ──► Hybrid Demucs (voix) ──► MMS forced aligner (mots)
```

| Fichier | Rôle |
| --- | --- |
| `syne.py` | Moteur : lecteurs de musique, audio, paroles, traduction, serveur local, fond d'écran, raccourcis |
| `align.py` | Synchro apprise, lancée en arrière-plan à basse priorité |
| `web/` | L'interface : fond d'écran, panneau, moteur de rendu des visualiseurs |

**Vie privée.** Tout tourne en local. Les seules requêtes réseau vont à LRCLIB (paroles) et, si la traduction est activée, à MyMemory ou DeepL. Les réglages sont rangés dans `%APPDATA%\SyneVisualizer`. Pour la synchro apprise, seul le minutage est conservé ; l'enregistrement audio est supprimé juste après l'analyse.

## 🙏 Crédits

- Paroles : [LRCLIB](https://lrclib.net)
- Séparation de la voix : Hybrid Demucs (Meta) via [torchaudio](https://pytorch.org/audio)
- Alignement des mots : MMS forced aligner (Meta) via torchaudio
- Fenêtres : [pywebview](https://pywebview.flowrl.com)

Les captures utilisent un morceau de démo : la pochette et les paroles ont été créées pour ce README.

## 📄 Licence

[MIT](LICENSE)
