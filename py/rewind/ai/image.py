"""Abstract art for the trading cards and a background, from cover palettes and genres.

Never pictures of people: prompts describe colours, shapes and textures only, and every engine gets a
negative prompt against faces, people and text. Engines:
- diffusers (the `ai` extra): sd-turbo / sdxl-turbo on the device rewind.ai.device picks, chosen by memory.
- comfyui: a running ComfyUI server (HTTP API) with a checkpoint you name in config.
- mflux (macOS, the `mflux` CLI): FLUX schnell, quantized on smaller machines.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

NEGATIVE = "person, people, face, portrait, human, body, hands, text, letters, words, logo, watermark, signature"

COLOUR_WORDS = [  # (name, rgb) for describing palette colours in prompts
    ("black", (15, 15, 18)), ("charcoal", (54, 54, 60)), ("grey", (128, 128, 128)), ("white", (240, 240, 240)),
    ("crimson", (170, 25, 45)), ("red", (220, 50, 40)), ("coral", (245, 120, 95)), ("orange", (240, 140, 40)),
    ("amber", (250, 190, 60)), ("yellow", (245, 225, 70)), ("olive", (120, 125, 50)), ("lime", (160, 220, 70)),
    ("green", (50, 150, 70)), ("emerald", (20, 120, 90)), ("teal", (30, 150, 150)), ("turquoise", (60, 210, 200)),
    ("sky blue", (110, 180, 235)), ("blue", (40, 80, 200)), ("navy", (25, 35, 90)), ("indigo", (75, 50, 150)),
    ("violet", (140, 80, 200)), ("purple", (110, 40, 130)), ("magenta", (210, 50, 160)), ("pink", (240, 150, 190)),
    ("brown", (110, 70, 40)), ("beige", (220, 200, 160)), ("gold", (200, 160, 60)),
]


def colour_name(hex_: str) -> str:
    h = hex_.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return min(COLOUR_WORDS, key=lambda c: sum((a - b) ** 2 for a, b in zip(rgb, c[1])))[0]


def prompt_for(palette: list[str] | None, genre: str | None, kind: str = "card") -> str:
    colours = ", ".join(dict.fromkeys(colour_name(c) for c in (palette or [])[:4])) or "deep blue, amber"
    mood = f"evoking {genre} music" if genre else "evoking music"
    shape = ("abstract generative art, flowing ribbons and soft geometric shapes, grain texture"
             if kind == "card" else "abstract topographic contour lines and soft gradients, minimal, lots of empty space")
    return f"{shape}, {mood}, colour palette of {colours}, high quality poster art, no text"


@dataclass
class ImageJob:
    key: str  # artist name or "background"
    prompt: str
    width: int
    height: int
    seed: int


class ImageUnavailable(RuntimeError):
    pass


class Diffusers:
    def __init__(self, model: str, device_pref: str, log: Callable[[str], None]):
        try:
            import torch
            from diffusers import AutoPipelineForText2Image
        except ImportError as e:
            raise ImageUnavailable("diffusers needs the `ai` extra (torch, diffusers, transformers)") from e
        from rewind.ai import device

        dev = device.select(device_pref)
        if model == "auto":
            if dev.kind == "cpu" or dev.low_memory:
                model = "stabilityai/sd-turbo"  # 512 px, fits in little memory
            else:
                model = "stabilityai/sdxl-turbo"
            log(f"images: using {model} on {dev.kind} ({dev.memory_gb or 0:.0f} GB)")
        self.size = 512 if "sd-turbo" in model and "sdxl" not in model else 768
        import diffusers

        # Half precision on GPUs: half the download and memory, and faster. The SDXL VAE upcasts itself
        # to fp32 for decoding (force_upcast), which avoids the black-image problem. CPU stays fp32.
        half = dev.kind in ("cuda", "mps")
        kw: dict = {"variant": "fp16"} if half else {}
        dtype = torch.float16 if half else torch.float32
        # diffusers renamed torch_dtype to dtype (0.43); older releases only know torch_dtype.
        new = tuple(int(x) for x in diffusers.__version__.split(".")[:2]) >= (0, 43)
        kw["dtype" if new else "torch_dtype"] = dtype
        self.pipe = AutoPipelineForText2Image.from_pretrained(model, **kw)
        self.pipe = self.pipe.to(device.torch_device(dev))
        if dev.low_memory:
            self.pipe.enable_attention_slicing()
        self.torch = torch
        self.device = device.torch_device(dev)

    def __call__(self, job: ImageJob) -> bytes:
        import io

        scale = self.size / max(job.width, job.height)
        w, h = (int(job.width * scale) // 8 * 8, int(job.height * scale) // 8 * 8)
        g = self.torch.Generator(device="cpu").manual_seed(job.seed)
        img = self.pipe(prompt=job.prompt, negative_prompt=NEGATIVE, num_inference_steps=2, guidance_scale=0.0,
                        width=w, height=h, generator=g).images[0]
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()


class ComfyUI:
    def __init__(self, url: str, checkpoint: str | None):
        import httpx

        if not checkpoint:
            raise ImageUnavailable("comfyui needs ai.image.comfyui_checkpoint (a checkpoint file name in ComfyUI)")
        self.http = httpx.Client(base_url=url.rstrip("/"), timeout=600)
        self.ckpt = checkpoint
        try:
            self.http.get("/system_stats").raise_for_status()
        except httpx.HTTPError as e:
            raise ImageUnavailable(f"no ComfyUI at {url}") from e

    def __call__(self, job: ImageJob) -> bytes:
        wf = {
            "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": self.ckpt}},
            "2": {"class_type": "CLIPTextEncode", "inputs": {"text": job.prompt, "clip": ["1", 1]}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE, "clip": ["1", 1]}},
            "4": {"class_type": "EmptyLatentImage", "inputs": {"width": job.width // 8 * 8, "height": job.height // 8 * 8, "batch_size": 1}},
            "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0],
                                                        "latent_image": ["4", 0], "seed": job.seed, "steps": 20, "cfg": 6.0,
                                                        "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0}},
            "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
            "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "rewind"}},
        }
        pid = self.http.post("/prompt", json={"prompt": wf, "client_id": str(uuid.uuid4())}).json()["prompt_id"]
        for _ in range(600):
            hist = self.http.get(f"/history/{pid}").json().get(pid)
            if hist and hist.get("outputs"):
                img = hist["outputs"]["7"]["images"][0]
                r = self.http.get("/view", params={"filename": img["filename"], "subfolder": img.get("subfolder", ""),
                                                   "type": img.get("type", "output")})
                r.raise_for_status()
                return r.content
            time.sleep(1)
        raise ImageUnavailable("ComfyUI didn't finish in 10 minutes")


class MFlux:
    def __init__(self, device_pref: str):
        self.bin = shutil.which("mflux-generate")
        if not self.bin:
            raise ImageUnavailable("mflux isn't installed (macOS: `uv tool install mflux`)")
        from rewind.ai import device

        self.quantize = "4" if device.select(device_pref).memory_gb and device.select(device_pref).memory_gb < 32 else "8"

    def __call__(self, job: ImageJob) -> bytes:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "img.png"
            subprocess.run([self.bin, "--model", "schnell", "--steps", "2", "-q", self.quantize, "--seed", str(job.seed),
                            "--width", str(job.width // 16 * 16), "--height", str(job.height // 16 * 16),
                            "--prompt", job.prompt + ". " + "No people, no faces, no text.", "--output", str(out)],
                           check=True, capture_output=True)
            return out.read_bytes()


def engine(cfg, log: Callable[[str], None]) -> Callable[[ImageJob], bytes]:
    ic = cfg.ai.image
    if ic.engine == "diffusers":
        return Diffusers(ic.model, cfg.ai.device, log)
    if ic.engine == "comfyui":
        return ComfyUI(ic.comfyui_url, ic.comfyui_checkpoint)
    if ic.engine == "mflux":
        return MFlux(cfg.ai.device)
    raise ImageUnavailable("image generation is off (ai.image.engine: none)")


def jobs_for(stats, limit: int) -> list[ImageJob]:
    """Card art for the top artists and one portrait background."""
    jobs: list[ImageJob] = []
    genre = stats.tops.genres[0].genre if stats.tops and stats.tops.genres else None
    for i, a in enumerate((stats.tops.artists if stats.tops else [])[:limit]):
        jobs.append(ImageJob(a.artist, prompt_for(a.palette, genre, "card"), 768, 768, seed=1000 + i))
    jobs.append(ImageJob("background", prompt_for(stats.palette, genre, "background"), 768, 1344, seed=7))
    return jobs


def generate(jobs: list[ImageJob], make: Callable[[ImageJob], bytes], out_dir: Path, rel_prefix: str,
             progress: Callable[[str, int, int], None] | None = None) -> dict[str, str]:
    """key -> media path. Files are named by a hash of the job, so reruns reuse finished images."""
    import hashlib

    out: dict[str, str] = {}
    for i, job in enumerate(jobs):
        if progress:
            progress("images", i, len(jobs))
        h = hashlib.sha1(json.dumps([job.prompt, job.width, job.height, job.seed]).encode()).hexdigest()[:10]
        slug = "".join(c if c.isalnum() else "-" for c in job.key.lower()).strip("-")[:40] or "art"
        name = f"{slug}-{h}.png"
        path = out_dir / name
        if not path.is_file():
            data = make(job)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        out[job.key] = f"{rel_prefix}/{name}"
    return out
