"""Read video metadata with ffprobe and flag what identifies a person or place.

A demo video carries more than its pixels: GPS tags, a device serial, the
account name baked into a software screen-recorder, a caption track. This
module reads the container tags and points at the risky ones.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from typing import Dict, List

# Tag keys (lower-cased) that identify a person, place or device.
_RISKY = {
    "location": "GPS location",
    "com.apple.quicktime.location.iso6709": "GPS location",
    "location-eng": "GPS location",
    "make": "device make",
    "model": "device model",
    "com.apple.quicktime.make": "device make",
    "com.apple.quicktime.model": "device model",
    "device_serial": "device serial",
    "com.apple.quicktime.author": "author name",
    "artist": "author name",
    "author": "author name",
    "copyright": "copyright / name",
    "comment": "free-text comment",
    "handler_name": "recorder / handler",
}


@dataclass(frozen=True)
class MetaFinding:
    key: str
    why: str
    value: str


def read_metadata(path: str) -> Dict:
    """Return ffprobe's JSON for ``path``. Raises if ffprobe is missing."""
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe not found. Install ffmpeg to read video metadata.")
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", path],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    return json.loads(out.stdout or "{}")


def _tags(probe: Dict) -> Dict[str, str]:
    tags: Dict[str, str] = {}
    for tag in (probe.get("format", {}) or {}).get("tags", {}).items():
        tags[tag[0].lower()] = str(tag[1])
    for st in probe.get("streams", []) or []:
        for k, v in (st.get("tags", {}) or {}).items():
            tags.setdefault(k.lower(), str(v))
    return tags


# Generic handler names every file carries; not identifying.
_BORING = {"soun", "vide", "none", "videohandler", "soundhandler",
           "gpac iso video handler", "gpac iso audio handler",
           "core media video", "core media audio",
           "isomedia file produced by google, 5-11-2011",
           "bento4 video handler", "bento4 sound handler"}


def flag(probe: Dict) -> List[MetaFinding]:
    """Pick the privacy-relevant tags out of an ffprobe result."""
    out: List[MetaFinding] = []
    for k, v in _tags(probe).items():
        if k in _RISKY and v and v.strip().lower() not in _BORING:
            out.append(MetaFinding(key=k, why=_RISKY[k], value=v))
    return out
