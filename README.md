<div align="center">

# 🎧 Syne Visualizer

**Your music, right on your desktop. A live wallpaper for Spotify and Deezer, with an audio visualizer and synced lyrics.**

**English** · [Français](README.fr.md)

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)](#-requirements)
[![Spotify](https://img.shields.io/badge/Spotify-Desktop-1DB954?logo=spotify&logoColor=white)](https://www.spotify.com/download/)
[![Deezer](https://img.shields.io/badge/Deezer-Desktop-A238FF?logo=deezer&logoColor=white)](https://www.deezer.com/download)
[![UI](https://img.shields.io/badge/UI-pywebview-8A2BE2)](https://pywebview.flowrl.com)
[![License](https://img.shields.io/badge/license-MIT-c2185b)](LICENSE)
[![Status](https://img.shields.io/badge/status-beta-f0a030)](#)

<img src="docs/demo.gif" alt="Syne Visualizer in action" width="860">

</div>

## ✨ Features

- 🔌 **Works with Spotify and Deezer, no account or API key.** Syne reads what's playing through Windows' media controls: title, artist, cover art and position. Spotify takes priority when several players are open; any other player that shows up in Windows' media controls should work too.
- 🌊 **A real audio visualizer.** Your PC's sound is captured live (WASAPI loopback) and analyzed by FFT, so it reacts to the music, not to a fake animation.
- 🖼️ **Lives on your wallpaper**, behind your desktop icons. Colors are picked automatically from the cover art.
- 🎤 **Synced lyrics** from [LRCLIB](https://lrclib.net), with a word-by-word gradient fill.
- 🎯 **Learned sync** (optional). The first time you listen to a song, Syne isolates the vocals and aligns every word on the voice. From the next listen on, the lyrics land right on time.
- 🌍 **Translation** under each line for songs in another language, into the interface language.
- 🇬🇧🇫🇷 **English and French interface**, switchable in one click from the settings panel.
- 🎨 **7 styles**: Halo, Ring, Bars, Mirror, Blocks, Wave, Aurora.

<div align="center">
<img src="docs/styles.png" alt="The 7 visualizer styles" width="860">
</div>

## ⚙️ Settings panel

Click the Syne icon in the notification area to open the settings. Each style tile previews live what's playing. Switch between English and French with the **EN / FR** toggle in the title bar.

<div align="center">
<img src="docs/panel.png" alt="Settings panel" width="760">
</div>

## 📦 Requirements

- Windows 10 or 11
- Python 3.11 or newer ([python.org](https://www.python.org/downloads/))
- The Spotify or Deezer desktop app
- For learned sync: an NVIDIA GPU is recommended (it also runs on the CPU, more slowly)

## 🚀 Installation

1. Download or clone this repository.
2. Double-click `install.bat`.
3. Launch `Syne Visualizer.vbs`.

The settings panel opens and the visualizer settles in behind your desktop icons. Closing the panel doesn't quit Syne: it stays in the notification area, near the clock.

### Build a standalone .exe

Double-click `builder.bat`. It installs PyInstaller and compiles Syne into `dist\Syne Visualizer\Syne Visualizer.exe`, plus a ready-to-share `dist\SyneVisualizer-windows.zip`. The .exe runs without Python installed: perfect for a GitHub release.

### Learned sync (optional)

Double-click `install-apprentissage.bat`. It creates an isolated Python environment (`.learn-env`) with PyTorch, without touching your other projects. Plan for about 4 GB of disk space. The models (Hybrid Demucs to isolate the vocals, MMS to align the words) are downloaded automatically on first use.

## 🎹 Usage

| Action | How |
| --- | --- |
| Open the settings | Click the Syne icon in the notification area |
| Lyrics later / earlier (this song) | `Ctrl+Alt+Page Down` / `Ctrl+Alt+Page Up` |
| Back to the original timing | `Ctrl+Alt+0` (numpad) |
| Sync the lyrics to what you hear | `Ctrl+Alt+S` right when a line starts |
| Quit | "Quit" button in the panel, or the tray icon menu |

If the lyrics always show up a little early (Voicemeeter, Bluetooth headphones…), raise **Audio output latency** in the panel.

**Lyrics not found?** Drop an `Artist - Title.lrc` file into the `lyrics/` folder, then click "Reload" in the panel. It takes priority over LRCLIB.

**Translation.** By default Syne uses [MyMemory](https://mymemory.translated.net): free, no account, about 5,000 characters a day. For better quality and more volume, paste a [DeepL API Free](https://www.deepl.com/pro-api) key into the panel. Songs already in the interface language are not translated.

## 🧠 How it works

```
Spotify / Deezer ──► Windows media controls (SMTC) ──► title, artist, cover art, position
PC audio ──► WASAPI loopback capture ──► FFT ──► visualizer
LRCLIB ──► LRC lyrics ──► [learned sync] ──► word-by-word display
                              │
            recording ──► Hybrid Demucs (vocals) ──► MMS forced aligner (words)
```

| File | Role |
| --- | --- |
| `syne.py` | Engine: music players, audio, lyrics, translation, local server, wallpaper, hotkeys |
| `align.py` | Learned sync, run in the background at low priority |
| `web/` | The interface: wallpaper, settings panel, visualizer renderer |

**Privacy.** Everything runs locally. The only network requests go to LRCLIB (lyrics) and, if translation is on, to MyMemory or DeepL. Settings live in `%APPDATA%\SyneVisualizer`. For learned sync, only the timing is kept; the audio recording is deleted right after analysis.

## 🙏 Credits

- Lyrics: [LRCLIB](https://lrclib.net)
- Vocal separation: Hybrid Demucs (Meta) via [torchaudio](https://pytorch.org/audio)
- Word alignment: MMS forced aligner (Meta) via torchaudio
- Windows: [pywebview](https://pywebview.flowrl.com)

The screenshots use a demo track: the cover art and lyrics were made for this README.

## 📄 License

[MIT](LICENSE)
