"""Pick which leaks to cover.

leakcut can touch several channels; you rarely want all of them on every clip.
A CoverConfig says which to cover and how, so the user chooses: strip metadata
only, box on-screen secrets, blur the speaker's lower face, or any mix.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Set


class Leak(str, Enum):
    """A channel that can leak a secret from a demo video."""

    METADATA = "metadata"      # GPS, device, author tags inside the file
    SCREEN = "screen"          # secrets shown as on-screen text (needs OCR)
    MOUTH = "mouth"            # lip-reading from the speaker's lower face
    KEY_SOUND = "key_sound"    # keystroke audio (measured, not auto-covered yet)
    REFLECTION = "reflection"  # screen reflected in glasses/eyes (measured only)


# The channels leakcut can actually cover today.
COVERABLE: Set[Leak] = {Leak.METADATA, Leak.SCREEN, Leak.MOUTH}


@dataclass
class CoverConfig:
    """Which leaks to cover, and the options for each."""

    leaks: Set[Leak] = field(default_factory=lambda: set(COVERABLE))
    mouth_mode: str = "blur"      # "blur" (pixelate) or "box" (solid)
    mouth_coverage: float = 0.55  # fraction of face height treated as lower face
    box_only: bool = False        # screen: patch only, don't write the fake value

    def wants(self, leak: Leak) -> bool:
        return leak in self.leaks

    @classmethod
    def from_names(cls, names: Iterable[str], **kw) -> "CoverConfig":
        """Build from names like ['screen', 'mouth']; empty means cover all."""
        chosen: Set[Leak] = set()
        for name in names:
            key = (name or "").strip().lower()
            if not key:
                continue
            chosen.add(Leak(key))  # ValueError on an unknown name — caught by the CLI
        return cls(leaks=chosen or set(COVERABLE), **kw)
