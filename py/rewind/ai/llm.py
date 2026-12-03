"""A small client for any OpenAI-compatible chat endpoint (Ollama, LM Studio, llama.cpp, mlx_lm.server).

Structured output: we ask for a JSON schema (falling back to plain JSON mode, then to the prompt
alone, for servers that don't support it), validate with pydantic, and retry once with the error.
"""

from __future__ import annotations

import json
import re
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from rewind.config.settings import LLMConfig

T = TypeVar("T", bound=BaseModel)

THINK = re.compile(r"<think>.*?</think>", re.S)


class LLMError(RuntimeError):
    pass


def _json_block(text: str) -> str:
    text = THINK.sub("", text).strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    return text[start:] if start > 0 else text


class LLM:
    def __init__(self, cfg: LLMConfig, http: httpx.Client | None = None, api_key: str | None = None):
        self.cfg = cfg
        self.http = http or httpx.Client(timeout=cfg.timeout_seconds)
        self.base = cfg.base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._format = "json_schema"  # downgraded once if the server rejects it
        self._reasoning = cfg.reasoning_effort

    @property
    def model(self) -> str:
        return self.cfg.model

    def available(self) -> tuple[bool, str]:
        """(ok, message): is the server up and does it have the model?"""
        try:
            r = self.http.get(f"{self.base}/models", headers=self.headers, timeout=5)
            r.raise_for_status()
        except httpx.HTTPError as e:
            return False, f"no LLM server at {self.base} ({e.__class__.__name__}); start Ollama/LM Studio or set ai.llm.base_url"
        ids = [m.get("id") for m in r.json().get("data", []) if isinstance(m, dict)]
        if ids and self.cfg.model not in ids:
            return False, f"model {self.cfg.model!r} not found at {self.base}; available: {', '.join(ids[:8])}"
        return True, f"{self.cfg.model} at {self.base}"

    def _post(self, messages: list[dict], schema: type[BaseModel]) -> str:
        body: dict = {"model": self.cfg.model, "messages": messages, "temperature": self.cfg.temperature, "stream": False}
        formats = ("json_schema", "json_object", "none")
        fmt = self._format
        while True:
            if self._reasoning:
                body["reasoning_effort"] = self._reasoning
            else:
                body.pop("reasoning_effort", None)
            if fmt == "json_schema":
                body["response_format"] = {"type": "json_schema",
                                           "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema(), "strict": False}}
            elif fmt == "json_object":
                body["response_format"] = {"type": "json_object"}
            else:
                body.pop("response_format", None)
            try:
                r = self.http.post(f"{self.base}/chat/completions", json=body, headers=self.headers)
            except httpx.HTTPError as e:
                raise LLMError(f"LLM request failed: {e}") from e
            if r.status_code in (400, 422):
                if self._reasoning and "reason" in r.text.lower():
                    self._reasoning = None  # server doesn't take reasoning_effort
                    continue
                if fmt != "none":
                    fmt = self._format = formats[formats.index(fmt) + 1]
                    continue
            if r.status_code >= 400:
                raise LLMError(f"LLM server answered {r.status_code}: {r.text[:200]}")
            msg = (r.json().get("choices") or [{}])[0].get("message") or {}
            return msg.get("content") or ""

    def chat_json(self, system: str, user: str, schema: type[T]) -> T:
        """Ask, validate, retry once with the validation error; raises LLMError."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        last = ""
        for attempt in range(2):
            text = self._post(messages, schema)
            try:
                return schema.model_validate(json.loads(_json_block(text)))
            except (json.JSONDecodeError, ValidationError) as e:
                last = str(e).splitlines()[0] if str(e) else e.__class__.__name__
                if attempt == 0:
                    messages += [{"role": "assistant", "content": text},
                                 {"role": "user", "content": f"That wasn't valid ({last}). Reply with the corrected JSON only."}]
        raise LLMError(f"LLM output didn't validate twice: {last}")
