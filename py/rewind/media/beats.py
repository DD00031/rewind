"""Beat detection on the audio clips, used to snap slide changes to the music.

Uses librosa when it is installed (`uv tool install 'rewind[audio] @ git+...'`), otherwise a small
numpy beat tracker: spectral-flux onsets, tempo from autocorrelation with a prior around 120 BPM,
and the beat phase that lines up best with the onsets. Both assume a steady tempo, which holds for
most 30-second clips.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from rewind.store.db import Store

SR = 22050
HOP = 512
N_FFT = 2048


@dataclass
class BeatInfo:
    bpm: float
    beats: list[float]  # seconds from the start of the clip
    engine: str


def decode(path: Path, sr: int = SR) -> np.ndarray:
    """Mono float32 samples via ffmpeg (works for every format ffmpeg reads)."""
    from rewind.media.clips import ffmpeg_path

    ff = ffmpeg_path()
    if not ff:
        raise RuntimeError("ffmpeg not found on PATH")
    out = subprocess.run([ff, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def onset_envelope(y: np.ndarray, sr: int = SR, hop: int = HOP, n_fft: int = N_FFT) -> np.ndarray:
    y = np.concatenate([np.zeros(n_fft // 2, dtype=y.dtype), y])  # centre frame i on sample i*hop
    if len(y) < n_fft:
        return np.zeros(1)
    n = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * np.hanning(n_fft), axis=1))
    logmag = np.log1p(100 * mag)
    flux = np.maximum(0, np.diff(logmag, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    # Remove the slow trend so loud passages don't dominate, keep only rises.
    w = max(1, int(0.4 * sr / hop))
    trend = np.convolve(flux, np.ones(w) / w, mode="same")
    env = np.maximum(0, flux - trend)
    peak = env.max()
    return env / peak if peak > 0 else env


def estimate_tempo(env: np.ndarray, sr: int = SR, hop: int = HOP, lo: float = 60, hi: float = 200) -> float:
    """Beat period in seconds."""
    fps = sr / hop
    e = env - env.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1:]
    min_lag, max_lag = int(fps * 60 / hi), min(len(ac) - 2, int(fps * 60 / lo) + 1)
    if max_lag <= min_lag:
        return 0.5
    lags = np.arange(min_lag, max_lag + 1)
    bpm = 60 * fps / lags
    prior = np.exp(-0.5 * (np.log2(bpm / 120)) ** 2)  # one octave std around 120 BPM, like librosa
    score = ac[lags] * prior
    i = int(np.argmax(score))
    lag = float(lags[i])
    if 0 < i < len(lags) - 1:  # parabolic refinement for a fractional lag
        a, b, c = score[i - 1], score[i], score[i + 1]
        denom = a - 2 * b + c
        if denom != 0:
            lag += 0.5 * (a - c) / denom
    return lag / fps


def _peak(env: np.ndarray, centre: float, radius: float) -> tuple[float, float]:
    """Highest onset near `centre` (sub-frame, parabolic) and its strength."""
    n = len(env)
    lo, hi = max(0, int(centre - radius)), min(n, int(centre + radius) + 1)
    if hi - lo < 1:
        return centre, 0.0
    j = lo + int(np.argmax(env[lo:hi]))
    x = float(j)
    if 0 < j < n - 1:
        a, b, c = env[j - 1], env[j], env[j + 1]
        d = a - 2 * b + c
        if d != 0:
            x += 0.5 * (a - c) / d
    return x, float(env[j])


def track_beats(env: np.ndarray, period: float, sr: int = SR, hop: int = HOP) -> tuple[float, list[float]]:
    """A steady beat grid: best phase for the estimated period, then period and phase refitted to the
    onset peaks nearest each beat (so a slightly-off tempo doesn't drift over the clip)."""
    fps = sr / hop
    p = period * fps  # in envelope frames
    n = len(env)
    best, off = -1.0, 0.0
    for o in np.arange(0, p, 0.25):
        score = float(np.interp(np.arange(o, n - 1, p), np.arange(n), env).sum())
        if score > best:
            best, off = score, o
    for _ in range(3):
        ks, xs, ws = [], [], []
        for k, pos in enumerate(np.arange(off, n - 1, p)):
            x, w = _peak(env, pos, 0.2 * p)
            if w > 0.2:
                ks.append(k), xs.append(x), ws.append(w)
        if len(ks) < 4:
            break
        slope, icpt = np.polyfit(ks, xs, 1, w=ws)
        if not (0.9 * p < slope < 1.1 * p):
            break
        p, off = float(slope), float(icpt) % float(slope)
    return p / fps, [round(float(x) / fps, 3) for x in np.arange(off, n - 1, p)]


def detect_numpy(y: np.ndarray, sr: int = SR) -> BeatInfo:
    env = onset_envelope(y, sr)
    period, beats = track_beats(env, estimate_tempo(env, sr), sr)
    return BeatInfo(bpm=round(60 / period, 2), beats=beats, engine="numpy")


def detect_librosa(y: np.ndarray, sr: int = SR) -> BeatInfo:
    import librosa

    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    return BeatInfo(bpm=round(float(np.atleast_1d(tempo)[0]), 2), beats=[round(float(b), 3) for b in beats],
                    engine="librosa")


def engine() -> str:
    """librosa if importable, unless REWIND_BEATS=numpy."""
    if os.environ.get("REWIND_BEATS", "").lower() == "numpy":
        return "numpy"
    try:
        import librosa  # noqa: F401
    except ImportError:
        return "numpy"
    return "librosa"


def detect(path: Path, eng: str | None = None) -> BeatInfo:
    y = decode(path)
    info = detect_librosa(y) if (eng or engine()) == "librosa" else detect_numpy(y)
    if len(info.beats) < 4:
        raise ValueError("no steady beat found")
    return info


def analyze_clips(store: Store, clips_dir: Path, progress: Callable[[str, int, int], None] | None = None,
                  redo: bool = False) -> dict[str, int]:
    """Detect beats for every clip that has none yet. Resumable."""
    where = "" if redo else "WHERE bpm IS NULL"
    todo = store.con.execute(f"SELECT track_key, path FROM clips {where}").fetchall()
    eng = engine()
    got = {"analyzed": 0, "failed": 0}
    for i, (tkey, name) in enumerate(todo):
        if progress:
            progress("beats", i, len(todo))
        f = clips_dir / name
        try:
            info = detect(f, eng)
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError):
            got["failed"] += 1
            continue
        store.con.execute("UPDATE clips SET bpm = ?, beats = ?, beat_engine = ? WHERE track_key = ?",
                          [info.bpm, info.beats, info.engine, tkey])
        got["analyzed"] += 1
    got["engine"] = eng  # type: ignore[assignment]
    return got
