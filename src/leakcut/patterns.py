"""On-screen secret patterns.

The core is pure: give it text (from OCR, a transcript, or a caption track)
and it returns the secrets it recognises, with the match masked so the report
itself does not leak the value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

# Each pattern: a name, the regex, and how much of the tail to reveal in the
# masked form (so a human can still tell which secret it was).
_PATTERNS = [
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), 4),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), 4),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), 4),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), 4),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), 4),
    ("stripe_key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b"), 4),
    ("bearer", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b"), 4),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), 6),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), 0),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), 0),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b"), 4),
    ("kr_phone", re.compile(r"\b01[016789][ -]?\d{3,4}[ -]?\d{4}\b"), 4),
    ("kr_rrn", re.compile(r"\b\d{6}[ -]?[1-4]\d{6}\b"), 0),  # 주민등록번호 형태
]

# Things that look like a card number but are not (avoid false positives).
_CARD_FALSE = re.compile(r"^\d{4}$")


@dataclass(frozen=True)
class Hit:
    kind: str
    masked: str  # the value with the middle hidden
    start: int
    end: int


def _luhn(num: str) -> bool:
    d = [int(c) for c in num if c.isdigit()]
    if len(d) < 13:
        return False
    s, alt = 0, False
    for x in reversed(d):
        if alt:
            x *= 2
            if x > 9:
                x -= 9
        s += x
        alt = not alt
    return s % 10 == 0


def _mask(value: str, tail: int) -> str:
    v = value.strip()
    if tail <= 0 or len(v) <= tail:
        return "…" if len(v) > 4 else v[:1] + "…"
    return "…" + v[-tail:]


def scan_text(text: str) -> List[Hit]:
    """Return every secret-shaped span in ``text``, masked."""
    hits: List[Hit] = []
    seen = set()
    for kind, rx, tail in _PATTERNS:
        for m in rx.finditer(text):
            raw = m.group(0)
            if kind == "card":
                digits = re.sub(r"[ -]", "", raw)
                if not _luhn(digits):
                    continue  # not a real card number
            key = (kind, m.start())
            if key in seen:
                continue
            seen.add(key)
            hits.append(Hit(kind=kind, masked=_mask(raw, tail), start=m.start(), end=m.end()))
    return sorted(hits, key=lambda h: (h.start, h.kind))
