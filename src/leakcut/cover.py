"""Cover what `find` turned up: strip the metadata, plan the on-screen boxes.

Two things are coverable at v0.1:

- **Metadata** is stripped for real. `strip_metadata` writes a copy with every
  container tag removed (ffmpeg `-map_metadata -1`), then re-reads it so the
  result says, not guesses, that the tags are gone.
- **On-screen secrets** can't be boxed here — finding them took text pulled from
  the frames, not pixel positions — so instead we hand back a **cover plan**: for
  each secret, a plausible fake you can paste over it rather than a black bar, so
  the demo still looks real. Swapping a real key for a fake one is the difference
  this project is arguing for.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import List, Optional

from .metadata import flag, read_metadata
from .patterns import _luhn  # reuse the card check so our fake card is valid
from .report import Report


# A plausible-but-safe stand-in per secret kind. Obviously inert, still shaped
# right, so a covered frame reads as a normal demo instead of a redaction bar.
_FAKES = {
    "openai_key": "sk-" + "0" * 24,
    "aws_key": "AKIA" + "0" * 16,
    "github_token": "ghp_" + "0" * 36,
    "google_key": "AIza" + "0" * 35,
    "stripe_key": "sk_live_" + "0" * 24,
    "slack_token": "xoxb-0000000000-0000000000-000000000000",
    "bearer": "Bearer 000000000000000000000000",
    "jwt": "eyJ0eXAiOiJKV1QifQ.eyJzdWIiOiIwIn0.0000000000000000000000",
    "private_key": "-----BEGIN PRIVATE KEY-----\n(removed)\n-----END PRIVATE KEY-----",
    "email": "user@example.com",
    "card": "4242 4242 4242 4242",      # a valid-Luhn test number, safe to show
    "kr_phone": "010-0000-0000",
    "kr_rrn": "000000-0000000",
}


def fake_for(kind: str) -> str:
    """A safe stand-in to paste over a detected secret of this kind."""
    return _FAKES.get(kind, "REDACTED")


@dataclass
class CoverResult:
    source: str
    output: Optional[str]            # the cleaned file, if one was written
    stripped: List[str]             # metadata keys removed
    still_present: List[str]        # metadata keys still there after stripping
    screen_plan: List[dict]         # per on-screen secret: kind, masked, suggested fake

    @property
    def metadata_clean(self) -> bool:
        return self.output is not None and not self.still_present

    def as_markdown(self) -> str:
        lines = [f"# leakcut cover: {self.source}", ""]
        if self.output:
            verdict = "all identifying metadata removed" if self.metadata_clean \
                else f"still present: {', '.join(self.still_present)}"
            lines += [f"Wrote `{self.output}` — {verdict}.",
                      f"Metadata stripped: {', '.join(self.stripped) or '— none found'}.", ""]
        if self.screen_plan:
            lines += ["## On-screen secrets — paste these over the originals", "",
                      "| kind | found | cover with |", "|---|---|---|"]
            for p in self.screen_plan:
                lines.append(f"| {p['kind']} | `{p['masked']}` | `{p['fake']}` |")
            lines.append("")
            lines.append("_leakcut has the text, not the pixel box — place these by hand "
                         "or with your editor, then re-scan to confirm._")
        return "\n".join(lines)


def _have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def strip_metadata(src: str, dst: str) -> "CoverResult":
    """Write dst = src with every container metadata tag removed, then verify."""
    if not _have_ffmpeg():
        raise RuntimeError("ffmpeg not found; needed to strip metadata")
    before = {m.key for m in flag(read_metadata(src))}
    cmd = ["ffmpeg", "-y", "-i", src, "-map_metadata", "-1",
           "-c", "copy", dst]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.strip().splitlines()[-1:]}")
    after = {m.key for m in flag(read_metadata(dst))}
    return CoverResult(
        source=src, output=dst,
        stripped=sorted(before - after),
        still_present=sorted(after),
        screen_plan=[],
    )


def cover(report: Report, dst: Optional[str] = None) -> "CoverResult":
    """Cover a report's findings: strip metadata to dst (if given) and plan screens."""
    plan = [{"kind": h.kind, "masked": h.masked, "fake": fake_for(h.kind)} for h in report.screen]
    if report.meta and dst:
        res = strip_metadata(report.source, dst)
        res.screen_plan = plan
        return res
    return CoverResult(source=report.source, output=None, stripped=[],
                       still_present=[m.key for m in report.meta], screen_plan=plan)
