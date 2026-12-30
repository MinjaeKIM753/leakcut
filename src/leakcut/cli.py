"""Command line.

  leakcut scan video.mp4                 metadata only (needs ffprobe)
  leakcut scan video.mp4 --text ocr.txt  also scan text you pulled from frames
  leakcut scan-text ocr.txt              scan a text file alone, no video
  leakcut cover video.mp4 -o clean.mp4   strip metadata + plan screen covers

Finding on-screen secrets needs text from the frames first. Pull it with your
own OCR or a vision model, save it to a file, and pass it with --text. The
masking in the report means the report itself never prints the secret in full.
"""

from __future__ import annotations

import argparse
import json
import sys

from .patterns import scan_text
from .metadata import read_metadata, flag
from .report import Report
from .cover import cover


def _scan(video, text_path):
    rep = Report(source=video or text_path)
    if video:
        rep.meta = flag(read_metadata(video))
    if text_path:
        with open(text_path, encoding="utf-8") as f:
            rep.screen = scan_text(f.read())
    return rep


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="leakcut")
    sub = p.add_subparsers(dest="cmd")

    ps = sub.add_parser("scan", help="scan a video's metadata (and optional frame text)")
    ps.add_argument("video")
    ps.add_argument("--text", help="text pulled from the frames (OCR / vision model)")
    ps.add_argument("--json", action="store_true")

    pt = sub.add_parser("scan-text", help="scan a text file alone")
    pt.add_argument("text")
    pt.add_argument("--json", action="store_true")

    pc = sub.add_parser("cover", help="strip metadata to -o and plan on-screen covers")
    pc.add_argument("video")
    pc.add_argument("-o", "--out", required=True, help="where to write the cleaned video")
    pc.add_argument("--text", help="text pulled from the frames (OCR / vision model)")

    pf = sub.add_parser("cover-frame",
                        help="box out secrets on one image using a saved Vision JSON (no key)")
    pf.add_argument("image")
    pf.add_argument("--vision-json", required=True, help="a saved Cloud Vision annotate response")
    pf.add_argument("-o", "--out", required=True)
    pf.add_argument("--box-only", action="store_true", help="draw a patch, don't write the fake value")

    a = p.parse_args(argv)
    try:
        if a.cmd == "scan":
            rep = _scan(a.video, a.text)
        elif a.cmd == "scan-text":
            rep = _scan(None, a.text)
        elif a.cmd == "cover":
            rep = _scan(a.video, a.text)
            res = cover(rep, a.out)
            print(res.as_markdown())
            # non-zero if metadata could not be fully cleaned or screens remain
            return 0 if (res.metadata_clean and not res.screen_plan) else 1
        elif a.cmd == "cover-frame":
            from .vision import SavedVisionClient
            from .boxes import secrets_in_boxes
            from .compose import cover_image
            boxes = SavedVisionClient.from_file(a.vision_json).boxes(a.image)
            places = secrets_in_boxes(boxes)
            if not places:
                print("no on-screen secrets found in the OCR text", file=sys.stderr)
                return 0
            cover_image(a.image, places, a.out, box_only=a.box_only)
            print(f"covered {len(places)} secret(s) → {a.out}")
            for pl in places:
                print(f"  {pl.hit.kind} at {pl.box} → {pl.fake}")
            return 1
        else:
            p.print_help()
            return 0
    except (RuntimeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2) if a.json
          else rep.as_markdown())
    return 0 if rep.clean else 1  # non-zero exit when something leaks


if __name__ == "__main__":
    raise SystemExit(main())
