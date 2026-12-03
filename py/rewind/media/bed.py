"""A royalty-free backing loop for share-safe videos, synthesized here so there is nothing to license.

Drums, bass and a pad over Am–F–C–G at a fixed tempo; the beat grid is known exactly, so slide
changes can snap to it like they do to detected beats in real clips.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 112
BARS = 16
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G (MIDI)


def _hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def _add(buf: np.ndarray, at: int, sig: np.ndarray, gain: tuple[float, float]) -> None:
    end = min(len(buf), at + len(sig))
    if end > at:
        buf[at:end, 0] += sig[: end - at] * gain[0]
        buf[at:end, 1] += sig[: end - at] * gain[1]


def synth(bpm: int = BPM, bars: int = BARS, seed: int = 3) -> tuple[np.ndarray, list[float]]:
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    total = int(round(bars * 4 * beat * SR))
    out = np.zeros((total, 2))
    step = beat / 2  # eighth notes

    n = int(0.35 * SR)
    t = np.arange(n) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 75 * np.exp(-t / 0.04)) / SR) * _env(n, 0.002, 0.12)
    n = int(0.25 * SR)
    clap = np.diff(rng.standard_normal(n + 1)) * _env(n, 0.001, 0.07) * 0.35
    n = int(0.06 * SR)
    hat = np.diff(rng.standard_normal(n + 2), 2) * _env(n, 0.0005, 0.018) * 0.12

    for bar in range(bars):
        chord = CHORDS[bar % len(CHORDS)]
        b0 = bar * 4 * beat
        # pad: 6 harmonics per note, slightly detuned between channels, swells over the bar
        n = int(4 * beat * SR)
        tt = np.arange(n) / SR
        swell = np.minimum(1, tt / 0.4) * np.minimum(1, (n / SR - tt) / 0.3)
        for note in chord:
            for ch, det in ((0, -0.08), (1, 0.08)):
                f = _hz(note + det)
                tone = sum(np.sin(2 * np.pi * f * h * tt) / h ** 1.6 for h in range(1, 7))
                out[int(b0 * SR):int(b0 * SR) + n, ch] += tone[: total - int(b0 * SR)] * swell[: total - int(b0 * SR)] * 0.05
        for e in range(8):
            at = int((b0 + e * step) * SR)
            if e in (0, 4) or (e == 7 and bar % 2):
                _add(out, at, kick, (0.9, 0.9))
            if e in (2, 6):
                _add(out, at, clap, (0.8, 0.7))
            _add(out, at, hat * (1.0 if e % 2 else 0.55), (0.45, 0.75))
            # bass: root, octave on the off-beats
            nb = int(step * SR * 0.9)
            tb = np.arange(nb) / SR
            f = _hz(chord[0] - 24 + (12 if e % 2 else 0))
            bass = np.tanh(2.2 * np.sin(2 * np.pi * f * tb)) * _env(nb, 0.004, 0.18) * 0.22
            _add(out, at, bass, (1, 1))

    out = np.tanh(out * 1.2)
    out *= 0.89 / max(1e-9, np.abs(out).max())
    beats = [round(k * beat, 4) for k in range(bars * 4)]
    return out, beats


def write_bed(dest: Path, bpm: int = BPM, bars: int = BARS) -> dict:
    """Write the loop as 16-bit WAV (once) and return {src name, bpm, beats, duration}."""
    audio, beats = synth(bpm, bars)
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        pcm = (audio * 32767).astype("<i2")
        tmp = dest.with_suffix(".tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        tmp.replace(dest)
    return {"bpm": float(bpm), "beats": beats, "duration": round(len(audio) / SR, 3)}
