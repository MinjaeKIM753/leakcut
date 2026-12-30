"""Sample frames from a video for OCR. Needs ffmpeg; no key.

We don't OCR every frame, since most repeat. One frame per second (default) is plenty
to catch a credential that sits on screen, and keeps the Vision bill near zero.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import List


def _have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def sample_frames(video: str, out_dir: str, fps: float = 1.0) -> List[str]:
    """Write out_dir/frame-00001.png … at `fps` frames per second. Returns paths."""
    if not _have_ffmpeg():
        raise RuntimeError("ffmpeg not found; needed to sample frames")
    os.makedirs(out_dir, exist_ok=True)
    pattern = os.path.join(out_dir, "frame-%05d.png")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video,
           "-vf", f"fps={fps}", pattern]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.strip().splitlines()[-1:]}")
    return sorted(os.path.join(out_dir, f) for f in os.listdir(out_dir)
                  if f.startswith("frame-") and f.endswith(".png"))
