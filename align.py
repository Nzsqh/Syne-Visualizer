"""
Syne Visualizer — apprentissage de la synchro.

Prend l'enregistrement d'un morceau (capturé pendant l'écoute) et ses paroles LRC,
isole la voix (Hybrid Demucs) puis aligne chaque mot sur la voix (MMS forced aligner).

Usage : python align.py job.npz sortie.json
Sortie : {"n": nb_lignes_lrc, "lines": {index: {"t": début, "words": [{"t", "w"}], "score"}}}
"""
import json
import sys
import time
import unicodedata

import numpy as np
import torch
import torchaudio
from torchaudio.pipelines import HDEMUCS_HIGH_MUSDB_PLUS as SEP
from torchaudio.pipelines import MMS_FA as FA

FA_SR = 16000
BLOCK = 0.1          # granularité du masque de couverture (s)
PRE, POST = 0.9, 0.5 # marge autour de chaque ligne LRC (s)
MIN_SCORE = 0.05     # en dessous : on garde le minutage d'origine


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def separate_vocals(wav: np.ndarray, sr: int, dev) -> torch.Tensor:
    model = SEP.get_model().to(dev).eval()
    tsr = SEP.sample_rate
    x = torch.from_numpy(wav).float()
    if sr != tsr:
        x = torchaudio.functional.resample(x, sr, tsr)
    x = x.unsqueeze(0).repeat(2, 1)
    mean, std = x.mean(), x.std() + 1e-8
    x = (x - mean) / std
    n = x.shape[1]
    chunk, ov = int(10 * tsr), int(1 * tsr)
    out, weight = torch.zeros(n), torch.zeros(n)
    vi = model.sources.index("vocals")
    start = 0
    with torch.inference_mode():
        while start < n:
            end = min(n, start + chunk)
            seg = x[:, start:end].unsqueeze(0).to(dev)
            voc = model(seg)[0, vi].mean(0).float().cpu()
            L = end - start
            w = torch.ones(L)
            f = min(ov, L // 2)
            if start > 0 and f:
                w[:f] = torch.linspace(0, 1, f)
            if end < n and f:
                w[-f:] = torch.linspace(1, 0, f)
            out[start:end] += voc * w
            weight[start:end] += w
            if end == n:
                break
            start = end - ov
    voc = out / weight.clamp(min=1e-6) * std
    del model
    if dev.type == "cuda":
        torch.cuda.empty_cache()
    return torchaudio.functional.resample(voc, tsr, FA_SR)


def normalizer(dictionary):
    allowed = {c for c in dictionary if c not in ("-", "*")}

    def norm(word: str) -> str:
        s = word.lower().replace("’", "'").replace("œ", "oe").replace("æ", "ae")
        s = unicodedata.normalize("NFKD", s)
        return "".join(c for c in s if c in allowed)
    return norm


def main(job_path, out_path):
    job = np.load(job_path, allow_pickle=False)
    wav, sr = job["wav"].astype(np.float32), int(job["rate"])
    mask = job["mask"].astype(bool)
    lines = json.loads(str(job["lines"]))
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log("périphérique", dev, "| durée", round(len(wav) / sr, 1), "s | lignes", len(lines))

    t0 = time.time()
    voc = separate_vocals(wav, sr, dev)
    log("voix isolée en", round(time.time() - t0, 1), "s")

    model = FA.get_model().to(dev).eval()
    tokenizer, aligner = FA.get_tokenizer(), FA.get_aligner()
    norm = normalizer(FA.get_dict())

    def covered(a, b):
        ia, ib = max(0, int(a / BLOCK)), min(len(mask), int(b / BLOCK) + 1)
        return ib > ia and mask[ia:ib].mean() > 0.9

    result, prev_end = {}, 0.0
    t1 = time.time()
    for i, line in enumerate(lines):
        words = line["text"].split()
        if not words:
            continue
        normed = [norm(w) for w in words]
        idx = [k for k, n in enumerate(normed) if n]
        if len(idx) < max(1, len(words) * 0.5):  # écriture non latine, chiffres… : on n'aligne pas
            continue
        nxt = lines[i + 1]["t"] if i + 1 < len(lines) else line["t"] + 6
        a = max(0.0, line["t"] - PRE, prev_end - 0.05)
        b = min(nxt + POST, a + 25)
        if b - a < 0.4 or not covered(a, b):
            continue
        dbg = f"ligne {i:3d} [{a:6.1f}-{b:6.1f}] {line['text'][:40]!r}"
        seg = voc[int(a * FA_SR):int(b * FA_SR)]
        if seg.numel() < FA_SR * 0.3:
            continue
        try:
            with torch.inference_mode():
                emission, _ = model(seg.unsqueeze(0).to(dev))
            transcript = ["*"] + [normed[k] for k in idx] + ["*"]
            spans = aligner(emission[0], tokenizer(transcript))[1:-1]
        except Exception as e:
            log(dbg, "-> erreur :", e)
            continue
        ratio = seg.numel() / emission.shape[1] / FA_SR
        starts = [a + s[0].start * ratio for s in spans]
        ends = [a + s[-1].end * ratio for s in spans]
        score = float(np.mean([t.score for s in spans for t in s]))
        log(dbg, f"-> score {score:.2f} début {starts[0]:.2f} (LRC {line['t']:.2f})")
        if score < MIN_SCORE or ends[-1] - starts[0] < 0.15:
            continue
        if score < 0.3 and abs(starts[0] - line["t"]) > 1.0:  # gros écart + faible confiance : douteux
            continue
        # mots non alignables (chiffres…) : interpolés entre leurs voisins
        times = [None] * len(words)
        for k, st in zip(idx, starts):
            times[k] = st
        for k in range(len(words)):
            if times[k] is None:
                before = next((times[j] for j in range(k - 1, -1, -1) if times[j] is not None), starts[0])
                after = next((times[j] for j in range(k + 1, len(words)) if times[j] is not None), ends[-1])
                times[k] = (before + after) / 2
        result[str(i)] = {"t": round(times[0], 3), "score": round(score, 3),
                          "words": [{"t": round(t, 3), "w": w} for t, w in zip(times, words)]}
        prev_end = ends[-1]
    log("alignement en", round(time.time() - t1, 1), "s :", len(result), "/", len(lines), "lignes")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"n": len(lines), "lines": result}, f, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
