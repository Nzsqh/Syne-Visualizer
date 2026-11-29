"""
Syne Visualizer — fond d'écran musical pour Spotify, Deezer… (Windows 10/11).

- Lit la musique en cours via les contrôles média de Windows (SMTC) : Spotify en priorité, sinon Deezer
  ou tout autre lecteur qui s'y déclare. Aucun compte ni clé d'API.
- Capture le son du PC (WASAPI loopback) pour animer le visualiseur.
- Récupère les paroles synchronisées sur LRCLIB.
- Affiche le tout derrière les icônes du bureau ; réglages dans un panneau ouvert depuis la zone de notification.
"""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import queue
import subprocess
import json
import logging
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_NAME = "Syne Visualizer"
# Version compilée (.exe PyInstaller) : les ressources sont dans le bundle, les fichiers de l'utilisateur
# (dossier lyrics, environnement d'apprentissage) à côté de l'exe.
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RES = Path(getattr(sys, "_MEIPASS", ROOT))
WEB = RES / "web"
DATA = Path(os.environ.get("APPDATA", str(ROOT))) / "SyneVisualizer"
DATA.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA / "settings.json"
LYRICS_DIR = ROOT / "lyrics"
LYRICS_DIR.mkdir(exist_ok=True)
PORT = 47821
WALL_TITLE = "SyneVisualizerWallpaper"

logging.basicConfig(
    filename=str(DATA / "syne.log"), level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("syne")

try:  # pixels physiques pour couvrir tout l'écran
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

# --------------------------------------------------------------------------- réglages
DEFAULTS = {
    "lang": "en",              # en | fr : langue de l'interface (et de la traduction des paroles)
    "style": "halo",           # halo | ring | bars | mirror | blocks | wave | aurora
    "accent": "auto",          # auto | custom
    "accent_custom": "#c86bff",
    "bg": "cover",             # cover | custom | black
    "bg_ext": "",
    "dim": 0.45,
    "viz_pos": "center",       # left | center | right
    "viz_size": 1.0,
    "sensitivity": 1.0,
    "lyrics": True,
    "lyrics_pos": "auto",      # auto | left | right | bottom
    "lyrics_size": 1.0,
    "show_info": True,
    "autostart": False,
    "lyrics_delay": 0.0,       # décalage global (s) : positif = paroles plus tard
    "track_delays": {},        # décalage par morceau
    "karaoke": True,           # remplissage mot par mot en dégradé
    "learn": True,             # apprend la synchro exacte de chaque morceau écouté
    "translate": False,        # traduction française sous les paroles
    "deepl_key": "",           # facultatif : clé DeepL API Free (sinon MyMemory)
}


class Settings:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = dict(DEFAULTS)
        self.version = 1
        try:
            self.data.update(json.loads(SETTINGS_FILE.read_text("utf-8")))
        except Exception:
            pass

    def update(self, patch: dict):
        with self.lock:
            for k, v in patch.items():
                if k in DEFAULTS:
                    self.data[k] = v
            self.version += 1
            SETTINGS_FILE.write_text(json.dumps(self.data, indent=2), "utf-8")
        if "autostart" in patch:
            set_autostart(bool(patch["autostart"]))

    def snapshot(self):
        with self.lock:
            return dict(self.data), self.version

    def delay_for(self, key):
        with self.lock:
            return float(self.data.get("track_delays", {}).get(key, 0.0))

    def set_delay(self, key, value):
        with self.lock:
            d = dict(self.data.get("track_delays", {}))
            d[key] = round(value, 2)
            self.data["track_delays"] = d
            self.version += 1
            SETTINGS_FILE.write_text(json.dumps(self.data, indent=2), "utf-8")

    def nudge(self, key, delta=None):
        """delta=None : remet à zéro le décalage du morceau."""
        if not key:
            return
        with self.lock:
            d = dict(self.data.get("track_delays", {}))
            v = 0.0 if delta is None else round(d.get(key, 0.0) + delta, 2)
            if abs(v) < 0.005:
                d.pop(key, None)
            else:
                d[key] = v
            self.data["track_delays"] = d
            self.version += 1
            SETTINGS_FILE.write_text(json.dumps(self.data, indent=2), "utf-8")


SETTINGS = Settings()


def set_autostart(on: bool):
    startup = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/SyneVisualizer.vbs"
    if on:
        if FROZEN:
            cmd = f'"""{sys.executable}"" --silent"'
        else:
            pyw = Path(sys.executable).with_name("pythonw.exe")
            exe = pyw if pyw.exists() else Path(sys.executable)
            cmd = f'"""{exe}"" ""{ROOT / "syne.py"}"" --silent"'
        startup.write_text(f'CreateObject("WScript.Shell").Run {cmd}, 0\n', "utf-8")
    elif startup.exists():
        startup.unlink()


# --------------------------------------------------------------------------- Spotify / médias Windows
class Media:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"active": False}
        self.cover: bytes | None = None
        self.cover_ver = 0
        self.key = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.manager = None
        self.on_track = None  # callback(artist, title, album, duration)

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="media").start()

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._main())

    async def _main(self):
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionManager as Manager
        while self.manager is None:
            try:
                self.manager = await Manager.request_async()
            except Exception as e:
                log.warning("SMTC indisponible: %s", e)
                await asyncio.sleep(3)
        while True:
            try:
                await self._poll()
            except Exception as e:
                log.debug("poll: %s", e)
            await asyncio.sleep(0.35)

    def _session(self):
        try:
            for s in self.manager.get_sessions():
                if "spotify" in (s.source_app_user_model_id or "").lower():
                    return s
        except Exception:
            pass
        return self.manager.get_current_session()

    async def _poll(self):
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
        s = self._session()
        if s is None:
            with self.lock:
                self.state = {"active": False}
            return
        props = await s.try_get_media_properties_async()
        info = s.get_playback_info()
        tl = s.get_timeline_properties()
        title, artist, album = props.title or "", props.artist or "", props.album_title or ""
        playing = info.playback_status == Status.PLAYING
        dur = tl.end_time.total_seconds() if tl and tl.end_time else 0.0
        raw = tl.position.total_seconds() if tl and tl.position else 0.0

        key = f"{artist}\u0001{title}"
        if key != self.key:
            self.key = key
            self.cover = await self._thumb(props.thumbnail)
            self.cover_ver += 1
            if self.on_track and title:
                self.on_track(artist, title, album, dur)

        # Spotify ne publie sa position que toutes les ~4,5 s, mais avec l'heure exacte de la mesure :
        # position réelle = position publiée + temps écoulé depuis. Calculée à chaque requête (voir snapshot).
        try:
            lu = tl.last_updated_time.timestamp()
        except Exception:
            lu = None
        with self.lock:
            self.state = {
                "active": bool(title), "title": title, "artist": artist, "album": album,
                "playing": playing, "raw": raw, "lu": lu, "dur": dur, "cover_ver": self.cover_ver,
                "app": s.source_app_user_model_id or "",
                "key": f"{artist}|{title}",
            }

    async def _thumb(self, ref):
        if ref is None:
            return None
        try:
            from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions
            stream = await ref.open_read_async()
            size = int(stream.size)
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            try:
                return bytes(memoryview(buf))
            except Exception:
                reader = DataReader.from_buffer(buf)
                data = bytearray(buf.length)
                reader.read_bytes(data)
                return bytes(data)
        except Exception as e:
            log.warning("pochette: %s", e)
            return None

    def snapshot(self):
        with self.lock:
            st = dict(self.state)
        if st.get("active"):
            raw, lu, dur = st.pop("raw", 0.0), st.pop("lu", None), st.get("dur") or 0
            pos = raw
            if st.get("playing") and lu:
                age = time.time() - lu
                if 0 <= age < 30:
                    pos = raw + age
            st["pos"] = min(pos, dur) if dur else pos
            st["at"] = time.time()
        return st

    def command(self, name, value=None):
        if not self.loop:
            return

        async def go():
            s = self._session()
            if s is None:
                return
            if name == "toggle":
                await s.try_toggle_play_pause_async()
            elif name == "next":
                await s.try_skip_next_async()
            elif name == "prev":
                await s.try_skip_previous_async()
            elif name == "seek":
                await s.try_change_playback_position_async(int(float(value) * 10_000_000))

        asyncio.run_coroutine_threadsafe(go(), self.loop)


MEDIA = Media()


# --------------------------------------------------------------------------- audio (visualiseur)
class Audio:
    N = 64
    WAVE = 128

    def __init__(self):
        self.lock = threading.Lock()
        self.bands = [0.0] * self.N
        self.wave = [0.0] * self.WAVE
        self.last = 0.0
        self.ok = False
        self.peak = 0.3

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="audio").start()

    def _run(self):
        try:
            import numpy as np
            import pyaudiowpatch as pyaudio
        except Exception as e:
            log.warning("audio désactivé (%s) — animation simulée", e)
            return
        while True:
            try:
                self._capture(np, pyaudio)
            except Exception as e:
                log.warning("capture audio: %s", e)
            self.ok = False
            time.sleep(2)

    def _capture(self, np, pyaudio):
        p = pyaudio.PyAudio()
        try:
            wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            spk = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
            if not spk.get("isLoopbackDevice"):
                for lb in p.get_loopback_device_info_generator():
                    if spk["name"] in lb["name"]:
                        spk = lb
                        break
                else:
                    raise RuntimeError("pas de périphérique loopback")
            ch = int(spk["maxInputChannels"]) or 2
            rate = int(spk["defaultSampleRate"])
            nfft = 2048
            ring = np.zeros(nfft, np.float32)
            win = np.hanning(nfft).astype(np.float32)
            freqs = np.fft.rfftfreq(nfft, 1 / rate)
            edges = np.searchsorted(freqs, np.geomspace(32, 16000, self.N + 1))
            tilt = np.linspace(0, 14, self.N)
            smooth = np.zeros(self.N, np.float32)
            name = spk["name"]

            def cb(data, frames, info, status):
                nonlocal ring, smooth
                x = np.frombuffer(data, np.float32)
                if ch > 1:
                    x = x.reshape(-1, ch).mean(axis=1)
                try:
                    RECORDER.feed(x, rate)
                except Exception as e:
                    log.debug("recorder: %s", e)
                n = len(x)
                if n >= nfft:
                    ring = x[-nfft:].copy()
                else:
                    ring = np.roll(ring, -n)
                    ring[-n:] = x
                spec = np.abs(np.fft.rfft(ring * win))
                vals = np.array([spec[a:max(b, a + 1)].max() for a, b in zip(edges[:-1], edges[1:])])
                db = 20 * np.log10(vals + 1e-9) + tilt
                lvl = np.clip((db - 2) / 48, 0, 1) ** 1.6
                self.peak = max(float(lvl.max()), self.peak * 0.997, 0.25)
                lvl = np.clip(lvl / self.peak, 0, 1)
                up = lvl > smooth
                smooth = np.where(up, smooth + (lvl - smooth) * 0.65, smooth + (lvl - smooth) * 0.18)
                step = max(1, nfft // self.WAVE)
                w = ring[::step][: self.WAVE]
                amp = float(np.abs(w).max()) or 1.0
                with self.lock:
                    self.bands = smooth.round(3).tolist()
                    self.wave = (w / max(amp, 0.08)).round(3).tolist()
                    self.last = time.monotonic()
                return (None, pyaudio.paContinue)

            stream = p.open(format=pyaudio.paFloat32, channels=ch, rate=rate, input=True,
                            input_device_index=spk["index"], frames_per_buffer=512,
                            stream_callback=cb)
            self.ok = True
            log.info("capture audio: %s @ %s Hz", name, rate)
            while stream.is_active():
                time.sleep(3)
                cur = p.get_device_info_by_index(
                    p.get_host_api_info_by_type(pyaudio.paWASAPI)["defaultOutputDevice"])
                if cur["name"] not in name:  # la sortie audio a changé
                    break
            stream.stop_stream()
            stream.close()
        finally:
            p.terminate()

    def frame(self):
        with self.lock:
            if time.monotonic() - self.last > 0.12:  # silence : WASAPI n'envoie plus rien
                self.bands = [round(b * 0.85, 3) for b in self.bands]
                self.wave = [round(w * 0.8, 3) for w in self.wave]
            return {"b": self.bands, "w": self.wave, "live": self.ok}


AUDIO = Audio()


# --------------------------------------------------------------------------- paroles (LRCLIB)
class Lyrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = {"status": "idle", "lines": []}
        self.version = 0
        self.cache: dict[str, list] = {}
        self.current = None
        self.args = None
        self.raw: dict[str, list] = {}  # paroles d'origine (avant apprentissage), par morceau

    def request(self, artist, title, album, dur, force=False):
        key = f"{artist}|{title}"
        self.current = key
        self.args = (artist, title, album, dur)
        if force:
            self.cache.pop(key, None)
        with self.lock:
            self.data = {"status": "loading", "lines": []}
            self.version += 1
        threading.Thread(target=self._fetch, args=(key, artist, title, album, dur), daemon=True).start()

    @staticmethod
    def _get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "SyneVisualizer/1.0 (local app)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read().decode("utf-8"))

    @staticmethod
    def _parse(lrc: str):
        out = []
        for line in lrc.splitlines():
            stamps = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", line)
            body = re.sub(r"\[[^\]]*\]", "", line)
            words = None
            if re.search(r"<\d+:\d+(?:\.\d+)?>", body):  # LRC enrichi : minutage mot par mot
                parts = re.split(r"<(\d+):(\d+(?:\.\d+)?)>", body)
                words = [{"t": int(parts[i]) * 60 + float(parts[i + 1]), "w": parts[i + 2].strip()}
                         for i in range(1, len(parts) - 2, 3) if parts[i + 2].strip()]
                text = " ".join(w["w"] for w in words)
            else:
                text = body.strip()
            for m, sec in stamps:
                item = {"t": int(m) * 60 + float(sec), "text": text}
                if words:
                    item["words"] = words
                out.append(item)
        out.sort(key=lambda x: x["t"])
        return out

    @staticmethod
    def _norm(x):
        return re.sub(r"[^a-z0-9]+", "", x.lower())

    def _local(self, artist, title):
        """Fichiers .lrc déposés par l'utilisateur dans le dossier lyrics/."""
        want_full, want_title = self._norm(f"{artist}{title}"), self._norm(title)
        match = None
        for f in LYRICS_DIR.glob("*.lrc"):
            stem = self._norm(f.stem)
            if stem == want_full:
                match = f
                break
            if stem == want_title and match is None:
                match = f
        if match:
            try:
                return self._parse(match.read_text("utf-8", errors="replace"))
            except Exception as e:
                log.warning("lrc local: %s", e)
        return None

    def _fetch(self, key, artist, title, album, dur):
        local = self._local(artist, title)
        lines = local or self.cache.get(key)
        if lines is None:
            lines = []
            clean = re.sub(r"\s*[-(\[].*(remaster|version|edit|live|feat\.?).*$", "", title, flags=re.I).strip() or title
            main_artist = re.split(r",| & | feat\.? | x ", artist, flags=re.I)[0].strip()
            tries = []
            q = {"artist_name": artist, "track_name": title, "album_name": album}
            if dur:
                q["duration"] = int(round(dur))
            tries.append("https://lrclib.net/api/get?" + urllib.parse.urlencode(q))
            for a, t in {(artist, title), (main_artist, clean)}:
                tries.append("https://lrclib.net/api/search?" + urllib.parse.urlencode(
                    {"artist_name": a, "track_name": t}))
            for url in tries:
                try:
                    res = self._get(url)
                except Exception:
                    continue
                cands = res if isinstance(res, list) else [res]
                cands = [c for c in cands if c and c.get("syncedLyrics")]
                if dur:
                    cands.sort(key=lambda c: abs((c.get("duration") or 0) - dur))
                if cands:
                    lines = self._parse(cands[0]["syncedLyrics"])
                    break
            self.cache[key] = lines
        self.raw[key] = lines
        lines, aligned = LEARNER.apply(key, lines)
        if key != self.current:
            return
        with self.lock:
            self.data = {"status": "ok" if lines else "none", "lines": lines, "tr": {}, "tr_status": "",
                         "aligned": aligned}
            self.version += 1
        if lines and SETTINGS.snapshot()[0].get("translate"):
            TRANSLATOR.start(key, lines)

    def set_translations(self, key, tr, status):
        if key != self.current:
            return
        with self.lock:
            self.data = dict(self.data, tr=dict(tr), tr_status=status)
            self.version += 1

    def translate_current(self):
        d, _ = self.snapshot()
        if d.get("lines") and self.current:
            TRANSLATOR.start(self.current, d["lines"])

    def snapshot(self):
        with self.lock:
            return dict(self.data), self.version


LYRICS = Lyrics()


# --------------------------------------------------------------------------- apprentissage de la synchro
class Learner:
    """Garde le minutage appris (mot par mot) de chaque morceau et lance l'aligneur en arrière-plan."""
    DIR = DATA / "aligned"
    JOBS = DATA / "jobs"

    def __init__(self):
        self.DIR.mkdir(exist_ok=True)
        self.JOBS.mkdir(exist_ok=True)
        for old in self.JOBS.glob("*"):
            old.unlink()
        self.q: queue.Queue = queue.Queue()
        self.status: dict[str, str] = {}
        threading.Thread(target=self._worker, daemon=True, name="learner").start()

    def path(self, key):
        return self.DIR / (hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + ".json")

    def load(self, key):
        try:
            return json.loads(self.path(key).read_text("utf-8"))
        except Exception:
            return None

    def done_ratio(self, key, n_lines):
        al = self.load(key)
        if not al or al.get("n") != n_lines or not n_lines:
            return 0.0
        speak = sum(1 for l in LYRICS.raw.get(key, []) if l["text"].strip()) or n_lines
        return len(al["lines"]) / speak

    def needs(self, key):
        raw = LYRICS.raw.get(key)
        return bool(raw) and self.done_ratio(key, len(raw)) < 0.85

    def apply(self, key, lines):
        """Remplace le minutage LRC par le minutage appris quand il existe."""
        al = self.load(key) if lines else None
        if not al or al.get("n") != len(lines):
            return lines, 0
        out = []
        for i, l in enumerate(lines):
            a = al["lines"].get(str(i))
            if a and a.get("score", 1) < 0.3 and abs(a["t"] - l["t"]) > 1.0:
                a = None  # résultat douteux : on garde la ligne d'origine
            out.append(dict(l, t=a["t"], words=a["words"]) if a else dict(l))
        # garde l'ordre chronologique même si une ligne apprise a bougé
        for i in range(1, len(out)):
            if out[i]["t"] < out[i - 1]["t"]:
                out[i]["t"] = out[i - 1]["t"] + 0.01
        return out, len(al["lines"])

    def submit(self, key, wav, rate, mask):
        lines = LYRICS.raw.get(key)
        if not lines:
            return
        job = self.JOBS / (hashlib.sha1(key.encode()).hexdigest()[:16] + f"_{int(time.time())}.npz")
        import numpy as np
        np.savez(job, wav=wav, rate=np.int32(rate), mask=mask,
                 lines=np.array(json.dumps([{"t": l["t"], "text": l["text"]} for l in lines], ensure_ascii=False)))
        self.status[key] = "queued"
        self.q.put((key, job, len(lines)))

    ENV_PY = ROOT / ".learn-env" / "Scripts" / "python.exe"  # environnement isolé (PyTorch CUDA)

    @classmethod
    def _torch_ready(cls):
        return cls.ENV_PY.exists() and (cls.ENV_PY.parent.parent / "Lib" / "site-packages" / "torchaudio").exists()

    def _worker(self):
        while True:
            key, job, n = self.q.get()
            while not self._torch_ready():  # PyTorch pas encore installé : on garde l'enregistrement en attente
                self.status[key] = "queued"
                time.sleep(30)
            out = job.with_suffix(".json")
            self.status[key] = "processing"
            t0 = time.time()
            try:
                py = self.ENV_PY
                with open(DATA / "align.log", "a", encoding="utf-8") as lf:
                    lf.write(f"\n=== {key}\n")
                    lf.flush()
                    r = subprocess.run([str(py), str(RES / "align.py"), str(job), str(out)],
                                       stdout=lf, stderr=subprocess.STDOUT, timeout=900,
                                       creationflags=0x08000000 | 0x00004000)  # sans fenêtre, priorité basse
                if r.returncode != 0 or not out.exists():
                    raise RuntimeError(f"code {r.returncode}")
                new = json.loads(out.read_text("utf-8"))
                old = self.load(key)
                if old and old.get("n") == new["n"]:  # fusionne avec ce qui avait déjà été appris
                    old["lines"].update(new["lines"])
                    new = old
                self.path(key).write_text(json.dumps(new, ensure_ascii=False), "utf-8")
                self.status[key] = "done"
                log.info("synchro apprise : %s (%d lignes, %.0f s)", key, len(new["lines"]), time.time() - t0)
                SETTINGS.nudge(key, None)  # le minutage appris est exact : plus besoin de décalage manuel
                if LYRICS.current == key and LYRICS.args:
                    LYRICS.request(*LYRICS.args)
            except Exception as e:
                self.status[key] = "failed"
                log.warning("apprentissage échoué (%s) : %s", key, e)
            finally:
                for f in (job, out):
                    try:
                        f.unlink()
                    except Exception:
                        pass

    def state(self, key, n_lines):
        st = self.status.get(key)
        if st in ("queued", "processing"):
            return st
        if self.done_ratio(key, n_lines) >= 0.85:
            return "done"
        if RECORDER.key == key and RECORDER.buf is not None:
            return "recording"
        return st or ""


class Recorder:
    """Enregistre le son du morceau en cours, rangé selon la position Spotify (gère pauses et retours en arrière)."""
    BLOCK = 0.1

    def __init__(self):
        self.key = None
        self.buf = None
        self.mask = None
        self.rate = 0
        self.ptr = None
        self.lock = threading.Lock()

    def coverage(self):
        return float(self.mask.mean()) if self.mask is not None else 0.0

    def _finish(self):
        if self.buf is not None and self.coverage() > 0.25:
            LEARNER.submit(self.key, self.buf, self.rate, self.mask)
        self.buf = self.mask = None

    def feed(self, x, rate):
        import numpy as np
        m = MEDIA.snapshot()
        key = m.get("key")
        with self.lock:
            if key != self.key:
                self._finish()
                self.key = key
                s, _ = SETTINGS.snapshot()
                dur = m.get("dur") or 0
                if s.get("learn") and m.get("active") and 20 < dur < 900 and LEARNER.needs(key):
                    self.rate = rate
                    self.buf = np.zeros(int((dur + 2) * rate), np.float32)
                    self.mask = np.zeros(int((dur + 2) / self.BLOCK) + 1, bool)
            if not m.get("playing"):
                self.ptr = None
            if self.buf is None or not m.get("playing") or rate != self.rate:
                if self.buf is None and key and LYRICS.raw.get(key) and SETTINGS.snapshot()[0].get("learn") \
                        and m.get("playing") and LEARNER.needs(key) and LEARNER.status.get(key) not in ("queued", "processing"):
                    self.key = None  # paroles arrivées après le début : on (re)démarre l'enregistrement
                return
            # Les paquets arrivent par rafales : on les colle bout à bout (flux continu) et on ne se
            # recale sur la position Spotify qu'en cas de vrai saut (pause, retour en arrière, avance).
            target = int(m["pos"] * rate) - len(x)
            if self.ptr is None or abs(target - self.ptr) > 0.3 * rate:
                self.ptr = target
            start, end = self.ptr, self.ptr + len(x)
            self.ptr = end
            if start < 0 or end > len(self.buf):
                return
            self.buf[start:end] = x
            self.mask[int(start / rate / self.BLOCK):int(np.ceil(end / rate / self.BLOCK))] = True
            if self.coverage() > 0.97:
                self._finish()
                self.key = key  # morceau complet : on n'enregistre plus jusqu'au suivant


# --------------------------------------------------------------------------- traduction
class Translator:
    FILE = DATA / "translations.json"

    def __init__(self):
        self.lock = threading.Lock()
        try:
            raw = json.loads(self.FILE.read_text("utf-8"))
        except Exception:
            raw = {}
        # clés « langue|texte » ; les anciennes entrées sans préfixe étaient des traductions françaises
        self.cache = {k if k[:3] in ("fr|", "en|") else "fr|" + k: v for k, v in raw.items()}
        self.running = None
        self.lang = "en"

    def _save(self):
        with self.lock:
            self.FILE.write_text(json.dumps(self.cache, ensure_ascii=False), "utf-8")

    def start(self, key, lines):
        if self.running == key:
            return
        self.running = key
        threading.Thread(target=self._run, args=(key, lines), daemon=True).start()

    def _run(self, key, lines):
        try:
            s, _ = SETTINGS.snapshot()
            self.lang = lang = "fr" if s.get("lang") == "fr" else "en"
            texts = list(dict.fromkeys(l["text"] for l in lines if l["text"].strip()))
            tr = {t: self.cache[f"{lang}|{t}"] for t in texts if f"{lang}|{t}" in self.cache}
            todo = [t for t in texts if t not in tr]
            if tr and not todo and not any(tr.values()):
                LYRICS.set_translations(key, tr, "same")
                return
            LYRICS.set_translations(key, tr, "loading" if todo else "ok")
            if not todo:
                return
            if s.get("deepl_key"):
                status = self._deepl(key, todo, tr, s["deepl_key"].strip())
            else:
                status = self._mymemory(key, todo, tr)
            self._save()
            LYRICS.set_translations(key, tr, status)
        except Exception as e:
            log.warning("traduction: %s", e)
            LYRICS.set_translations(key, {}, "error")
        finally:
            self.running = None

    def _deepl(self, key, todo, tr, api_key):
        host = "api-free.deepl.com" if api_key.endswith(":fx") else "api.deepl.com"
        for i in range(0, len(todo), 40):
            chunk = todo[i:i + 40]
            req = urllib.request.Request(
                f"https://{host}/v2/translate", method="POST",
                data=json.dumps({"text": chunk, "target_lang": "FR" if self.lang == "fr" else "EN-US"}).encode(),
                headers={"Authorization": f"DeepL-Auth-Key {api_key}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.loads(r.read().decode())["translations"]
            src = self.lang.upper()
            if i == 0 and sum(x.get("detected_source_language") == src for x in res) > len(res) / 2:
                for t in todo:
                    self.cache[f"{self.lang}|{t}"] = ""
                return "same"
            for t, x in zip(chunk, res):
                v = x["text"] if x.get("detected_source_language") != src else ""
                self.cache[f"{self.lang}|{t}"] = tr[t] = v
            LYRICS.set_translations(key, tr, "loading")
        return "ok"

    def _mymemory(self, key, todo, tr):
        def ask(text):
            u = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(
                {"q": text[:480], "langpair": f"autodetect|{self.lang}"})
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "SyneVisualizer/1.0"}), timeout=10) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                try:
                    return json.loads(e.read().decode())
                except Exception:
                    return {"responseStatus": e.code}

        # détection : si les paroles sont déjà dans la langue cible, on ne dépense pas le quota
        probe = ask(" ".join(sorted(todo, key=len)[-3:]))
        if "DISTINCT" in str(probe.get("responseDetails", "")).upper() or \
                str(probe.get("responseData", {}).get("detectedLanguage", "")).lower().startswith(self.lang):
            for t in todo:
                self.cache[f"{self.lang}|{t}"] = ""
            return "same"
        for n, t in enumerate(todo):
            r = ask(t)
            if r.get("quotaFinished") or r.get("responseStatus") in (429, "429"):
                return "quota"
            txt = (r.get("responseData") or {}).get("translatedText") or ""
            if "MYMEMORY WARNING" in txt.upper() or "DISTINCT" in txt.upper():
                txt = ""
            self.cache[f"{self.lang}|{t}"] = tr[t] = txt if txt.strip().lower() != t.strip().lower() else ""
            if n % 4 == 3:
                LYRICS.set_translations(key, tr, "loading")
        return "ok"


TRANSLATOR = Translator()
LEARNER = Learner()
RECORDER = Recorder()
MEDIA.on_track = LYRICS.request


# --------------------------------------------------------------------------- serveur local
APP = {"panel": None, "wall": None, "tray": None}
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
        ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif", ".webp": "image/webp"}


def bg_path():
    s, _ = SETTINGS.snapshot()
    return DATA / f"background{s.get('bg_ext') or '.jpg'}"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode("utf-8"))

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/ping":
            return self._json({"app": APP_NAME})
        if path == "/api/state":
            s, sv = SETTINGS.snapshot()
            _, lv = LYRICS.snapshot()
            m = MEDIA.snapshot()
            td = SETTINGS.delay_for(m.get("key", ""))
            return self._json({"media": m, "settings": s, "settings_ver": sv, "lyrics_ver": lv,
                               "audio_live": AUDIO.ok, "track_delay": td,
                               "learn": LEARNER.state(m.get("key", ""), len(LYRICS.raw.get(m.get("key", ""), []))),
                               "rec": round(RECORDER.coverage() * 100) if RECORDER.key == m.get("key") else 0,
                               "delay": td + float(s.get("lyrics_delay") or 0)})
        if path == "/api/lyrics":
            d, v = LYRICS.snapshot()
            d["ver"] = v
            return self._json(d)
        if path == "/api/cover":
            if MEDIA.cover:
                c = MEDIA.cover
                ctype = "image/png" if c[:4] == b"\x89PNG" else "image/jpeg"
                return self._send(200, c, ctype)
            return self._send(404, b"", "text/plain")
        if path == "/api/background":
            p = bg_path()
            if p.exists():
                return self._send(200, p.read_bytes(), MIME.get(p.suffix, "image/jpeg"))
            return self._send(404, b"", "text/plain")
        if path == "/api/stream":
            return self._stream()
        name = {"/": "wallpaper.html", "/wallpaper": "wallpaper.html", "/panel": "panel.html"}.get(path, path.lstrip("/"))
        f = (WEB / name).resolve()
        if WEB in f.parents and f.is_file():
            return self._send(200, f.read_bytes(), MIME.get(f.suffix, "application/octet-stream"))
        self._send(404, b"not found", "text/plain")

    def _stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        self.close_connection = True
        try:
            while True:
                self.wfile.write(b"data: " + json.dumps(AUDIO.frame()).encode() + b"\n\n")
                self.wfile.flush()
                time.sleep(1 / 45)
        except Exception:
            pass

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/settings":
            patch = json.loads(self._body() or b"{}")
            SETTINGS.update(patch)
            if "deepl_key" in patch:  # nouvelle clé : on retente ce qui n'avait pas été traduit
                TRANSLATOR.cache = {k: v for k, v in TRANSLATOR.cache.items() if v}
            if (patch.get("translate") or "deepl_key" in patch or "lang" in patch) and SETTINGS.snapshot()[0].get("translate"):
                LYRICS.translate_current()
            return self._json({"ok": True})
        if path == "/api/calibrate":
            return self._json({"delay": calibrate()})
        if path == "/api/cmd":
            d = json.loads(self._body() or b"{}")
            MEDIA.command(d.get("name"), d.get("value"))
            return self._json({"ok": True})
        if path == "/api/background":
            ctype = self.headers.get("Content-Type", "image/jpeg")
            ext = {"image/png": ".png", "image/gif": ".gif", "image/webp": ".webp"}.get(ctype, ".jpg")
            data = self._body()
            for old in DATA.glob("background.*"):
                old.unlink()
            (DATA / f"background{ext}").write_bytes(data)
            SETTINGS.update({"bg": "custom", "bg_ext": ext})
            return self._json({"ok": True})
        if path == "/api/delay":
            d = json.loads(self._body() or b"{}")
            SETTINGS.nudge(MEDIA.snapshot().get("key"), d.get("delta"))
            return self._json({"ok": True})
        if path == "/api/lyrics/reload":
            if LYRICS.args:
                LYRICS.request(*LYRICS.args, force=True)
            return self._json({"ok": True})
        if path == "/api/lyrics/folder":
            os.startfile(str(LYRICS_DIR))
            return self._json({"ok": True})
        if path == "/api/panel":
            show_panel()
            return self._json({"ok": True})
        if path == "/api/hide":
            if APP["panel"]:
                APP["panel"].hide()
            return self._json({"ok": True})
        if path == "/api/minimize":
            if APP["panel"]:
                APP["panel"].minimize()
            return self._json({"ok": True})
        if path == "/api/reattach":
            threading.Thread(target=attach_wallpaper, daemon=True).start()
            return self._json({"ok": True})
        if path == "/api/quit":
            self._json({"ok": True})
            threading.Thread(target=quit_app, daemon=True).start()
            return
        self._json({"error": "unknown"}, 404)


# --------------------------------------------------------------------------- fond d'écran (derrière les icônes)
user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None  # instance privée : ne touche pas aux signatures de pywebview
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40
WALL = {"hwnd": None, "parent": None, "size": None}


def _setup_user32():
    user32.FindWindowW.restype = wintypes.HWND
    user32.FindWindowExW.restype = wintypes.HWND
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.SetParent.restype = wintypes.HWND
    user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user32.SendMessageTimeoutW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM,
                                           ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
    user32.IsWindow.argtypes = [wintypes.HWND]


def attach_wallpaper():
    hwnd = WALL["hwnd"] if WALL["hwnd"] and user32.IsWindow(WALL["hwnd"]) else None
    for _ in range(0 if hwnd else 100):
        hwnd = user32.FindWindowW(None, WALL_TITLE)
        if hwnd:
            break
        time.sleep(0.1)
    if not hwnd:
        log.error("fenêtre fond d'écran introuvable")
        return
    progman = user32.FindWindowW("Progman", None)
    res = ctypes.c_size_t()
    user32.SendMessageTimeoutW(progman, 0x052C, 0xD, 0x1, 0x2, 1000, ctypes.byref(res))
    user32.SendMessageTimeoutW(progman, 0x052C, 0, 0, 0x2, 1000, ctypes.byref(res))
    time.sleep(0.2)

    # style enfant, sans bordure ni présence dans la barre des tâches
    style = user32.GetWindowLongPtrW(hwnd, -16)
    style = (style & ~0x80000000 & ~0x00C00000 & ~0x00040000) | 0x40000000
    user32.SetWindowLongPtrW(hwnd, -16, style)
    ex = user32.GetWindowLongPtrW(hwnd, -20)
    user32.SetWindowLongPtrW(hwnd, -20, (ex & ~0x00040000) | 0x00000080 | 0x08000000)

    vx, vy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    x, y = -vx, -vy  # écran principal, en coordonnées du parent (qui couvre l'écran virtuel)

    workerw = user32.FindWindowExW(progman, None, "WorkerW", None)
    if workerw:  # Windows 11 24H2 et plus récent
        defview = user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
        user32.SetParent(hwnd, progman)
        user32.SetWindowPos(hwnd, defview, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        user32.SetWindowPos(workerw, hwnd, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        parent, mode = progman, "progman"
    else:  # Windows 10 / 11 plus ancien
        found = [None]
        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(top, _):
            if user32.FindWindowExW(top, None, "SHELLDLL_DefView", None):
                found[0] = user32.FindWindowExW(None, top, "WorkerW", None)
            return True

        user32.EnumWindows(proc(cb), 0)
        parent = found[0]
        if not parent:
            log.error("WorkerW introuvable")
            return
        user32.SetParent(hwnd, parent)
        user32.SetWindowPos(hwnd, None, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        mode = "workerw"
    WALL.update(hwnd=hwnd, parent=parent, size=(w, h, vx, vy))
    log.info("fond d'écran attaché (%s) %sx%s", mode, w, h)


def wallpaper_watchdog():
    while True:
        time.sleep(4)
        try:
            p = WALL["parent"]
            size = (user32.GetSystemMetrics(0), user32.GetSystemMetrics(1),
                    user32.GetSystemMetrics(76), user32.GetSystemMetrics(77))
            if (p and not user32.IsWindow(p)) or (WALL["size"] and size != WALL["size"]):
                log.info("explorer redémarré ou écran changé — réattache")
                attach_wallpaper()
        except Exception as e:
            log.warning("watchdog: %s", e)


def refresh_desktop():
    try:
        buf = ctypes.create_unicode_buffer(520)
        user32.SystemParametersInfoW(0x73, 520, buf, 0)
        user32.SystemParametersInfoW(0x14, 0, buf, 0x2)
    except Exception:
        pass


# --------------------------------------------------------------------------- fenêtres / tray
def show_panel():
    p = APP["panel"]
    if p:
        p.show()
        p.restore()


def quit_app():
    log.info("arrêt")
    try:
        if APP["tray"]:
            APP["tray"].stop()
    except Exception:
        pass
    try:
        if APP["wall"]:
            APP["wall"].destroy()
    except Exception:
        pass
    refresh_desktop()
    os._exit(0)


def make_icon():
    from PIL import Image, ImageDraw
    S = 256
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(48):
        r = 124 - i
        c = (200 - i * 2, 90 + i * 2, 255, 255)
        d.ellipse((S / 2 - r, S / 2 - r, S / 2 + r, S / 2 + r), outline=c, width=3)
    d.ellipse((80, 80, 176, 176), fill=(15, 12, 25, 255))
    return img.resize((64, 64), Image.LANCZOS)


def run_tray():
    try:
        import pystray
        def tr(en, fr):
            return lambda _item: fr if SETTINGS.snapshot()[0].get("lang") == "fr" else en
        menu = pystray.Menu(
            pystray.MenuItem(tr("Open Syne", "Ouvrir Syne"), lambda *_: show_panel(), default=True),
            pystray.MenuItem(tr("Put the wallpaper back", "Replacer le fond d'écran"),
                             lambda *_: threading.Thread(target=attach_wallpaper, daemon=True).start()),
            pystray.MenuItem(tr("Quit", "Quitter"), lambda *_: quit_app()),
        )
        icon = pystray.Icon("syne", make_icon(), APP_NAME, menu)
        APP["tray"] = icon
        icon.run()
    except Exception as e:
        log.warning("tray: %s", e)


def calibrate():
    """L'utilisateur signale le moment où il ENTEND une ligne commencer : on recale ce morceau dessus."""
    m = MEDIA.snapshot()
    d, _ = LYRICS.snapshot()
    lines = [l for l in d.get("lines", []) if l["text"].strip()]
    if not (m.get("active") and lines):
        return None
    key = m["key"]
    s, _ = SETTINGS.snapshot()
    g, td = float(s.get("lyrics_delay") or 0), SETTINGS.delay_for(key)
    heard = m["pos"] - 0.08  # petit temps de réaction
    best = min(lines, key=lambda l: abs(l["t"] + g + td - heard))
    if abs(best["t"] + g + td - heard) > 5:
        return None
    new = round(heard - best["t"] - g, 2)
    SETTINGS.set_delay(key, new)
    log.info("calibrage %s : %+.2f s", key, new)
    return new


HOTKEYS = {  # id: (modificateurs, touche, décalage)
    1: (0x3, 0x6B, +0.25),  # Ctrl+Alt+Pavé +  → paroles plus tard
    2: (0x3, 0x6D, -0.25),  # Ctrl+Alt+Pavé -  → paroles plus tôt
    3: (0x3, 0x60, None),   # Ctrl+Alt+Pavé 0  → remise à zéro
    4: (0x3, 0x22, +0.25),  # Ctrl+Alt+Page suiv.
    5: (0x3, 0x21, -0.25),  # Ctrl+Alt+Page préc.
    6: (0x3, 0x53, "cal"),  # Ctrl+Alt+S        → « la ligne commence maintenant »
}


def run_hotkeys():
    for hid, (mod, vk, _) in HOTKEYS.items():
        if not user32.RegisterHotKey(None, hid, mod | 0x4000, vk):
            log.info("raccourci %s indisponible", hid)
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312 and msg.wParam in HOTKEYS:
            action = HOTKEYS[msg.wParam][2]
            if action == "cal":
                calibrate()
            else:
                SETTINGS.nudge(MEDIA.snapshot().get("key"), action)


def already_running():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            pass
    except OSError:
        return False
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/panel", data=b"", method="POST")
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass
    return True


def main():
    if already_running():
        return
    # le fond d'écran ne doit jamais être mis au ralenti par WebView2 (sinon les paroles prennent du retard)
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
        "--disable-background-timer-throttling --disable-renderer-backgrounding "
        "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion")
    import webview

    _setup_user32()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True, name="http").start()
    MEDIA.start()
    AUDIO.start()

    base = f"http://127.0.0.1:{PORT}"
    w, h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    APP["wall"] = webview.create_window(
        WALL_TITLE, f"{base}/wallpaper", x=0, y=0, width=w, height=h, frameless=True,
        resizable=False, focus=False, background_color="#05040a")
    APP["panel"] = webview.create_window(
        APP_NAME, f"{base}/panel", width=1040, height=680, min_size=(860, 560), frameless=True,
        easy_drag=False, background_color="#0b0a12", hidden="--silent" in sys.argv)

    def on_closing():
        threading.Thread(target=lambda: APP["panel"].hide(), daemon=True).start()
        return False

    APP["panel"].events.closing += on_closing

    def started():
        attach_wallpaper()
        threading.Thread(target=wallpaper_watchdog, daemon=True).start()
        threading.Thread(target=run_tray, daemon=True).start()
        threading.Thread(target=run_hotkeys, daemon=True).start()

    webview.start(started, private_mode=False, storage_path=str(DATA / "webview"))
    quit_app()


if __name__ == "__main__":
    if "--make-icon" in sys.argv:  # utilisé par builder.bat
        out = sys.argv[sys.argv.index("--make-icon") + 1]
        make_icon().resize((256, 256)).save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        sys.exit(0)
    main()
