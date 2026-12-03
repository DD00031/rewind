"""The one place that decides where AI models run. `auto` = cuda, then mps, then cpu.

Every AI component asks this module; nothing hardcodes a device.
"""

from __future__ import annotations

import os
import platform
import subprocess
from dataclasses import dataclass
from functools import lru_cache

LOW_MEMORY_GB = 10  # below this, image generation uses a small model or is skipped


@dataclass(frozen=True)
class Device:
    kind: str  # cuda | mps | cpu
    name: str
    memory_gb: float | None  # VRAM for cuda, unified memory for mps, RAM for cpu
    torch: bool  # whether PyTorch is installed

    @property
    def low_memory(self) -> bool:
        return self.memory_gb is not None and self.memory_gb < LOW_MEMORY_GB

    def onnx_providers(self) -> list[str]:
        """onnxruntime execution providers to try, best first (only those actually available)."""
        try:
            import onnxruntime as ort
        except ImportError:
            return ["CPUExecutionProvider"]
        have = set(ort.get_available_providers())
        # CoreML only takes part of most graphs (Kokoro: ~half, in 100+ pieces) and measured no faster
        # than CPU on an M1 Max, so Apple silicon uses the CPU provider.
        want = {"cuda": ["CUDAExecutionProvider"]}.get(self.kind, [])
        return [p for p in want if p in have] + ["CPUExecutionProvider"]


def _system_memory_gb() -> float | None:
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True).stdout
            return int(out) / 2**30
        if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (OSError, ValueError, subprocess.CalledProcessError):
        pass
    return None


@lru_cache(maxsize=4)
def select(preference: str = "auto") -> Device:
    try:
        import torch
    except ImportError:
        torch = None
    cuda = bool(torch and torch.cuda.is_available())
    mps = bool(torch and getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
    if preference == "cuda" and not cuda:
        raise RuntimeError("ai.device is cuda but no CUDA device is available to PyTorch")
    if preference == "mps" and not mps and not (torch is None and platform.system() == "Darwin"):
        raise RuntimeError("ai.device is mps but Metal isn't available to PyTorch")
    kind = preference if preference != "auto" else ("cuda" if cuda else "mps" if mps else "cpu")
    # Without torch, Apple silicon still counts as mps for ONNX (CoreML) and for reporting.
    if preference == "auto" and torch is None and platform.system() == "Darwin" and platform.machine() == "arm64":
        kind = "mps"
    if kind == "cuda":
        props = torch.cuda.get_device_properties(0)
        return Device("cuda", props.name, props.total_memory / 2**30, True)
    name = platform.processor() or platform.machine()
    if platform.system() == "Darwin":
        try:
            name = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() or name
        except OSError:
            pass
    return Device(kind, name, _system_memory_gb(), torch is not None)


def torch_device(dev: Device) -> str:
    return {"cuda": "cuda", "mps": "mps"}.get(dev.kind, "cpu") if dev.torch else "cpu"
