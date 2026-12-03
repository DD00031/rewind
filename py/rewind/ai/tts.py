"""Narration: one WAV per slide caption, with Kokoro (ONNX: same model on Metal, CUDA and CPU).

Needs the `tts` extra (kokoro-onnx). The model files (~340 MB) are downloaded once, on first use or
by `rewind setup --models`, into the user cache (~/.cache/rewind/models/kokoro), shared by all projects.
"""

from __future__ import annotations

import hashlib
import wave
from collections.abc import Callable
from pathlib import Path

import numpy as np

MODEL_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}
DEFAULT_VOICE = "af_heart"


def model_dir() -> Path:
    from rewind.render import cache_root

    return cache_root() / "models" / "kokoro"


class TTSUnavailable(RuntimeError):
    pass


def fetch_models(dest: Path, log: Callable[[str], None]) -> Path:
    import httpx

    dest.mkdir(parents=True, exist_ok=True)
    for name, url in MODEL_FILES.items():
        f = dest / name
        if f.is_file() and f.stat().st_size > 0:
            continue
        log(f"tts: downloading {name} (once) from {url.split('/releases')[0]}")
        tmp = f.with_suffix(f.suffix + ".part")
        with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r:
            r.raise_for_status()
            with tmp.open("wb") as fh:
                for chunk in r.iter_bytes(1 << 20):
                    fh.write(chunk)
        tmp.replace(f)
    return dest


class Kokoro:
    def __init__(self, model_dir: Path, device_pref: str, log: Callable[[str], None]):
        try:
            import onnxruntime as ort
            from kokoro_onnx import Kokoro as K
        except ImportError as e:
            raise TTSUnavailable("TTS needs the `tts` extra: uv tool install \"rewind[tts] @ git+https://github.com/DD00031/rewind\"") from e
        from rewind.ai import device

        fetch_models(model_dir, log)
        providers = device.select(device_pref).onnx_providers()
        opts = ort.SessionOptions()
        opts.log_severity_level = 3  # errors only
        session = ort.InferenceSession(str(model_dir / "kokoro-v1.0.onnx"), opts, providers=providers)
        self.k = K.from_session(session, str(model_dir / "voices-v1.0.bin"))

    def __call__(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        samples, sr = self.k.create(text, voice=voice, speed=speed, lang="en-us")
        return np.asarray(samples, dtype=np.float32), sr


def write_wav(path: Path, y: np.ndarray, sr: int) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    y = np.asarray(y, dtype=np.float32)
    peak = float(np.abs(y).max()) if len(y) else 0
    if peak > 0:
        y = y * (0.89 / peak)
    lead = np.zeros(int(0.05 * sr), dtype=np.float32)  # tiny pad so the first syllable isn't clipped
    y = np.concatenate([lead, y, lead])
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    tmp.replace(path)
    return round(len(y) / sr, 3)


def narrate(lines: dict[str, str], out_dir: Path, rel_prefix: str, synth: Callable[[str], tuple[np.ndarray, int] | bytes],
            progress: Callable[[str, int, int], None] | None = None) -> dict[str, dict]:
    """slide id -> {src, duration, text}. Files are named by a hash of the text, so unchanged lines are reused."""
    out: dict[str, dict] = {}
    for i, (sid, text) in enumerate(lines.items()):
        if progress:
            progress("tts", i, len(lines))
        name = f"{sid}-{hashlib.sha1(text.encode()).hexdigest()[:8]}.wav"
        path = out_dir / name
        if path.is_file():
            with wave.open(str(path)) as w:
                duration = round(w.getnframes() / w.getframerate(), 3)
        else:
            res = synth(text)
            if isinstance(res, bytes):  # from the remote worker: a finished WAV
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(res)
                with wave.open(str(path)) as w:
                    duration = round(w.getnframes() / w.getframerate(), 3)
            else:
                duration = write_wav(path, *res)
        out[sid] = {"src": f"{rel_prefix}/{name}", "duration": duration, "text": text}
    return out
