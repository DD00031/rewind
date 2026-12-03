"""Per-track audio features for the mood/energy slide: tempo, energy, valence, brightness, mode.

Engines:
- numpy (always available): loudness, onset density, tempo and spectral centroid for energy; major/minor
  key strength (chroma against Krumhansl profiles) plus brightness for valence. A rough but steady guess.
- librosa+clap (the `ai` extra): CLAP audio embeddings scored against text prompts ("calm, relaxing music"
  vs "energetic, intense music"; "sad" vs "happy"), blended with the numpy measures. The embeddings are
  stored too, for grouping.

Runs over the most played matched library tracks, a 30 s excerpt each; resumable. With `ai.remote` set,
the excerpt is sent to `rewind ai --worker` on another machine instead.
"""

from __future__ import annotations

import io
import subprocess
import wave
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from rewind.media.beats import HOP, N_FFT, SR, detect_numpy, onset_envelope

EXCERPT_S = 30

# Krumhansl-Kessler key profiles
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


@dataclass
class Features:
    engine: str
    bpm: float
    energy: float  # 0..1
    valence: float  # 0..1
    brightness: float  # 0..1
    mode: str  # major | minor
    embedding: list[float] | None = field(default=None, repr=False)


def _clip01(x: float) -> float:
    return float(min(1.0, max(0.0, x)))


def numpy_features(y: np.ndarray, sr: int = SR) -> Features:
    if len(y) < sr * 3:
        raise ValueError("excerpt too short")
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-9)
    loud = _clip01((20 * np.log10(rms) + 32) / 24)  # -32 dBFS -> 0, -8 dBFS -> 1

    env = onset_envelope(y, sr)
    onset_rate = _clip01(float(np.mean(env > 0.25)) * 4)  # share of frames with a clear onset
    beat = detect_numpy(y, sr)
    tempo = _clip01((beat.bpm - 70) / 90)

    n = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(0, n, 4)[:, None]  # every 4th frame is plenty
    mag = np.abs(np.fft.rfft(y[idx] * np.hanning(N_FFT), axis=1))
    freqs = np.fft.rfftfreq(N_FFT, 1 / sr)
    power = mag.sum(axis=0)
    centroid = float((freqs * power).sum() / max(power.sum(), 1e-9))
    brightness = _clip01((centroid - 800) / 3200)

    # chroma: fold 55 Hz - 5 kHz bins onto pitch classes
    band = (freqs > 55) & (freqs < 5000)
    pcs = (np.round(12 * np.log2(freqs[band] / 440.0)) + 9) % 12  # 0 = C
    chroma = np.array([power[band][pcs == k].sum() for k in range(12)])
    chroma = chroma / max(chroma.sum(), 1e-9)
    maj = max(np.corrcoef(chroma, np.roll(MAJOR, k))[0, 1] for k in range(12))
    mnr = max(np.corrcoef(chroma, np.roll(MINOR, k))[0, 1] for k in range(12))
    mode = "major" if maj >= mnr else "minor"
    majorness = _clip01(0.5 + 2.5 * (maj - mnr))

    energy = _clip01(0.5 * loud + 0.25 * onset_rate + 0.25 * tempo)
    valence = _clip01(0.5 * majorness + 0.3 * brightness + 0.2 * tempo)
    return Features("numpy", round(beat.bpm, 1), round(energy, 3), round(valence, 3), round(brightness, 3), mode)


def _tensor(out):
    """transformers <5 returns the projected embedding; 5.x returns an output object holding it."""
    return out if hasattr(out, "norm") else out.pooler_output


class Clap:
    """laion/clap-htsat-unfused via transformers, on the device rewind.ai.device picks."""

    PROMPTS = {
        "energy": ("calm, quiet, relaxing music", "energetic, loud, intense music"),
        "valence": ("sad, dark, melancholic music", "happy, bright, cheerful music"),
    }

    def __init__(self, device_pref: str = "auto", model: str = "laion/clap-htsat-unfused"):
        import torch
        from transformers import ClapModel, ClapProcessor

        from rewind.ai import device

        self.torch = torch
        self.device = device.torch_device(device.select(device_pref))
        self.model = ClapModel.from_pretrained(model).to(self.device).eval()
        self.proc = ClapProcessor.from_pretrained(model)
        texts = [t for pair in self.PROMPTS.values() for t in pair]
        with torch.no_grad():
            inp = self.proc(text=texts, return_tensors="pt", padding=True).to(self.device)
            t = _tensor(self.model.get_text_features(**inp))
        self.text = torch.nn.functional.normalize(t, dim=-1)

    def __call__(self, y: np.ndarray, sr: int = SR) -> tuple[dict[str, float], list[float]]:
        torch = self.torch
        y48 = np.interp(np.arange(0, len(y), sr / 48000), np.arange(len(y)), y).astype(np.float32)
        chunks = [y48[i:i + 480000] for i in range(0, max(1, len(y48) - 240000), 480000)] or [y48]
        with torch.no_grad():
            try:  # transformers 5 renamed `audios` to `audio`
                inp = self.proc(audio=chunks, sampling_rate=48000, return_tensors="pt")
            except TypeError:
                inp = self.proc(audios=chunks, sampling_rate=48000, return_tensors="pt")
            a = _tensor(self.model.get_audio_features(**inp.to(self.device)))
            a = torch.nn.functional.normalize(a.mean(0, keepdim=True), dim=-1)
            sims = (a @ self.text.T)[0] * 100
        scores = {}
        for i, key in enumerate(self.PROMPTS):
            pair = torch.softmax(sims[2 * i: 2 * i + 2], dim=0)
            scores[key] = float(pair[1])
        return scores, [round(float(x), 5) for x in a[0].cpu()]


def analyze_samples(y: np.ndarray, sr: int = SR, clap: Clap | None = None) -> Features:
    f = numpy_features(y, sr)
    if clap is not None:
        scores, emb = clap(y, sr)
        f = Features("clap", f.bpm, round(0.5 * f.energy + 0.5 * scores["energy"], 3),
                     round(0.35 * f.valence + 0.65 * scores["valence"], 3), f.brightness, f.mode, emb)
    return f


def load_clap(engine: str, device_pref: str, log: Callable[[str], None]) -> Clap | None:
    if engine != "librosa+clap":
        return None
    try:
        return Clap(device_pref)
    except ImportError:
        log("audio analysis: CLAP needs the `ai` extra (torch + transformers); using the numpy engine")
    except Exception as e:  # model download/load problems shouldn't stop the batch
        log(f"audio analysis: couldn't load CLAP ({e.__class__.__name__}: {e}); using the numpy engine")
    return None


def excerpt(source: str | Path, duration_ms: int | None, sr: int = SR) -> np.ndarray:
    """30 s from ~35% into the track, mono float32, decoded by ffmpeg (file path or http URL)."""
    from rewind.media.clips import ffmpeg_path

    ff = ffmpeg_path()
    if not ff:
        raise RuntimeError("ffmpeg not found on PATH")
    dur = (duration_ms or 0) / 1000
    start = 0 if dur < EXCERPT_S + 10 else min(dur * 0.35, dur - EXCERPT_S - 5)
    out = subprocess.run([ff, "-v", "error", "-ss", f"{start:.2f}", "-t", str(EXCERPT_S), "-i", str(source),
                          "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], check=True, capture_output=True,
                         timeout=180).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def to_wav(y: np.ndarray, sr: int = SR) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def from_wav(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767
    return (y.reshape(-1, ch).mean(axis=1) if ch > 1 else y), sr


def wanted(store, limit: int, redo_engine: str | None = None) -> list[tuple]:
    """(track_key, nd song id, path, duration_ms, clip file) for the most played tracks still to analyse:
    matched library tracks, plus any track that has a clip."""
    skip = "AND f.track_key IS NULL" if redo_engine is None else "AND (f.track_key IS NULL OR f.engine != ?)"
    params = [] if redo_engine is None else [redo_engine]
    return store.con.execute(
        "WITH plays AS (SELECT track_key, count(*) n FROM listens WHERE NOT is_duplicate GROUP BY 1) "
        "SELECT p.track_key, s.id, s.path, s.duration_ms, c.path FROM plays p "
        "LEFT JOIN track_matches m USING (track_key) LEFT JOIN nd_songs s ON s.id = m.nd_song_id "
        "LEFT JOIN clips c ON c.track_key = p.track_key "
        f"LEFT JOIN audio_features f ON f.track_key = p.track_key WHERE (s.id IS NOT NULL OR c.path IS NOT NULL) {skip} "
        "ORDER BY p.n DESC LIMIT ?", [*params, limit]).fetchall()


def analyze_library(store, cfg, log: Callable[[str], None] = print,
                    progress: Callable[[str, int, int], None] | None = None) -> dict:
    """Resumable batch over the library. Upgrades numpy results when CLAP becomes available."""
    from rewind.enrich.run import navidrome_client

    ac = cfg.ai.audio_analysis
    if ac.engine == "none":
        log("audio analysis: disabled in config")
        return {}
    remote = None
    if cfg.ai.remote:
        from rewind.ai.worker import RemoteWorker

        remote = RemoteWorker(cfg.ai.remote)
        clap = None
        target = remote.info().get("analysis_engine", "numpy")
    else:
        clap = load_clap(ac.engine, cfg.ai.device, log)
        target = "clap" if clap else "numpy"
    todo = wanted(store, ac.limit, redo_engine=target if target == "clap" else None)
    nd = navidrome_client(cfg)
    root = cfg.navidrome.music_root
    got = {"analyzed": 0, "no_audio": 0, "failed": 0, "engine": target}
    clips_dir = cfg.media_dir / "clips"
    for i, (tkey, sid, path, dur, clip) in enumerate(todo):
        if progress:
            progress("analysis", i, len(todo))
        if root and path and (Path(root) / path).is_file():
            src: str | Path = Path(root) / path
        elif clip and (clips_dir / clip).is_file():
            src, dur = clips_dir / clip, None  # already a 30 s excerpt
        elif nd is not None and sid:
            src = nd.download_url(sid)
        else:  # no music_root file, no clip and no Navidrome song id
            got["no_audio"] += 1
            continue
        try:
            y = excerpt(src, dur)
            f = remote.analyze(y) if remote else analyze_samples(y, clap=clap)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            got["failed"] += 1
            if got["failed"] <= 3:
                log(f"audio analysis: {tkey}: {e.__class__.__name__}: {str(e)[:120]}")
            continue
        store.con.execute(
            "INSERT OR REPLACE INTO audio_features (track_key, engine, bpm, energy, valence, brightness, mode, embedding) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [tkey, f.engine, f.bpm, f.energy, f.valence, f.brightness, f.mode, f.embedding])
        got["analyzed"] += 1
    return got
