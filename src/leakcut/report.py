"""Turn findings into a short report."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from .patterns import Hit
from .metadata import MetaFinding


@dataclass
class Report:
    source: str
    screen: List[Hit] = field(default_factory=list)  # on-screen secrets
    meta: List[MetaFinding] = field(default_factory=list)  # metadata tags

    @property
    def clean(self) -> bool:
        return not self.screen and not self.meta

    def as_dict(self) -> dict:
        return {
            "source": self.source,
            "clean": self.clean,
            "screen": [{"kind": h.kind, "value": h.masked} for h in self.screen],
            "metadata": [{"key": m.key, "why": m.why, "value": m.value} for m in self.meta],
        }

    def as_markdown(self) -> str:
        lines = [f"# leakcut report: {self.source}", ""]
        if self.clean:
            lines.append("No on-screen secrets or identifying metadata found.")
            return "\n".join(lines)
        if self.screen:
            lines += ["## On-screen secrets", "",
                      "| kind | value |", "|---|---|"]
            for h in self.screen:
                lines.append(f"| {h.kind} | `{h.masked}` |")
            lines.append("")
        if self.meta:
            lines += ["## Identifying metadata", "",
                      "| tag | what it reveals | value |", "|---|---|---|"]
            for m in self.meta:
                lines.append(f"| {m.key} | {m.why} | {m.value} |")
            lines.append("")
        return "\n".join(lines)
