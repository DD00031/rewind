"""`rewind ai --worker`: run the heavy AI stages for another machine on the local network.

The worker exposes audio analysis, TTS and image generation over HTTP; the other machine sets
`ai.remote: http://<worker>:8766` and sends 30 s audio excerpts, caption text or image prompts.
Only that material crosses the network: no listen history, no stats.

Set REWIND_WORKER_TOKEN on both machines to require a shared token (recommended off localhost).
"""

from __future__ import annotations

import os
from functools import cached_property

import tempfile
from pathlib import Path

import httpx
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel

TOKEN_ENV = "REWIND_WORKER_TOKEN"


class TTSReq(BaseModel):
    text: str
    voice: str
    speed: float = 1.0


class ImageReq(BaseModel):
    key: str
    prompt: str
    width: int
    height: int
    seed: int


def create_app(cfg, log=print):
    from rewind.ai import audio_analysis as aa
    from rewind.ai import device

    token = os.environ.get(TOKEN_ENV)

    def auth(authorization: str | None = Header(default=None)) -> None:
        if token and authorization != f"Bearer {token}":
            raise HTTPException(401, "bad or missing worker token")

    app = FastAPI(title="rewind ai worker", dependencies=[Depends(auth)])

    class Engines:
        """Loaded lazily, once."""

        @cached_property
        def clap(self):
            return aa.load_clap(cfg.ai.audio_analysis.engine, cfg.ai.device, log)

        @cached_property
        def tts(self):
            from rewind.ai.tts import Kokoro

            return Kokoro(cfg.data_dir / "cache" / "models" / "kokoro", cfg.ai.device, log)

        @cached_property
        def image(self):
            from rewind.ai.image import engine

            return engine(cfg, log)

    eng = Engines()

    @app.get("/info")
    def info():
        d = device.select(cfg.ai.device)
        return {"device": d.kind, "name": d.name, "memory_gb": d.memory_gb,
                "analysis_engine": "clap" if eng.clap else "numpy", "image_engine": cfg.ai.image.engine,
                "tts_engine": cfg.ai.tts.engine}

    @app.post("/analyze")
    async def analyze(request: Request):
        y, sr = aa.from_wav(await request.body())
        if sr != aa.SR:
            y = np.interp(np.arange(0, len(y), sr / aa.SR), np.arange(len(y)), y).astype(np.float32)
        f = aa.analyze_samples(y, clap=eng.clap)
        return f.__dict__

    @app.post("/tts")
    def tts(req: TTSReq):
        from rewind.ai.tts import write_wav

        y, sr = eng.tts(req.text, req.voice, req.speed)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "v.wav"
            write_wav(p, y, sr)
            return Response(p.read_bytes(), media_type="audio/wav")

    @app.post("/image")
    def image(req: ImageReq):
        from rewind.ai.image import ImageJob

        return Response(eng.image(ImageJob(**req.model_dump())), media_type="image/png")

    return app


class RemoteWorker:
    def __init__(self, url: str, http: httpx.Client | None = None):
        token = os.environ.get(TOKEN_ENV)
        self.http = http or httpx.Client(base_url=url.rstrip("/"), timeout=900)
        if token:
            self.http.headers["Authorization"] = f"Bearer {token}"
        self.url = url

    def info(self) -> dict:
        try:
            r = self.http.get("/info", timeout=10)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise RuntimeError(f"AI worker at {self.url} not reachable: {e}") from e
        return r.json()

    def analyze(self, y: np.ndarray):
        from rewind.ai.audio_analysis import Features, to_wav

        r = self.http.post("/analyze", content=to_wav(y), headers={"content-type": "audio/wav"})
        r.raise_for_status()
        return Features(**r.json())

    def tts(self, text: str, voice: str, speed: float) -> bytes:
        r = self.http.post("/tts", json={"text": text, "voice": voice, "speed": speed})
        r.raise_for_status()
        return r.content

    def image(self, job) -> bytes:
        r = self.http.post("/image", json=job.__dict__)
        r.raise_for_status()
        return r.content
