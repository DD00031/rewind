"""Classify where a listen came from (spotify / navidrome / other) from its additional_info."""

from __future__ import annotations

import re

from rewind.config.settings import OriginRule


class OriginClassifier:
    def __init__(self, rules: list[OriginRule]):
        self.rules = [
            (r.origin, [(field, re.compile(pattern, re.IGNORECASE)) for field, pattern in r.match.items()])
            for r in rules
        ]

    def classify(self, additional_info: dict | None) -> str:
        ai = additional_info or {}
        for origin, matchers in self.rules:
            ok = True
            for field, rx in matchers:
                v = ai.get(field)
                if v is None or v == "":
                    ok = False
                    break
                text = " ".join(map(str, v)) if isinstance(v, list) else str(v)
                if not rx.search(text):
                    ok = False
                    break
            if ok and matchers:
                return origin
        return "other"
