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
                        help="cover secrets on one image: on-screen text and/or the lower face")
    pf.add_argument("image")
    pf.add_argument("-o", "--out", required=True)
    pf.add_argument("--cover", help="which leaks to cover, comma list of: screen,mouth "
                                    "(default: whatever the inputs allow)")
    pf.add_argument("--vision-json", help="a saved Cloud Vision annotate response (for screen text)")
    pf.add_argument("--ocr", choices=["google", "tesseract"],
                    help="read the frame now instead of using --vision-json; google uploads it to Cloud Vision")
    pf.add_argument("--box-only", action="store_true", help="screen: draw a patch, don't write the fake value")
    pf.add_argument("--mouth", choices=["blur", "box"], help="cover the speaker's lower face")
    pf.add_argument("--face-box", action="append", metavar="x0,y0,x1,y1",
                    help="lower-face source box (repeatable); if omitted, auto-detect with OpenCV")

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
            from .config import CoverConfig, Leak
            try:
                cfg = CoverConfig.from_names(a.cover.split(",") if a.cover else [],
                                             box_only=a.box_only,
                                             mouth_mode=a.mouth or "blur")
            except ValueError as e:
                print(f"error: unknown leak in --cover ({e})", file=sys.stderr)
                return 2
            # Without an explicit --cover, do what the inputs allow.
            if not a.cover:
                cfg.leaks = set()
                if a.vision_json or a.ocr:
                    cfg.leaks.add(Leak.SCREEN)
                if a.mouth or a.face_box:
                    cfg.leaks.add(Leak.MOUTH)
            if not cfg.leaks:
                print("nothing to cover: pass --ocr or --vision-json (screen) and/or --mouth",
                      file=sys.stderr)
                return 2

            work, did = a.image, []
            if cfg.wants(Leak.SCREEN):
                if not (a.vision_json or a.ocr):
                    print("error: --cover screen needs --ocr or --vision-json", file=sys.stderr)
                    return 2
                from .vision import GoogleVisionClient, SavedVisionClient, TesseractClient
                from .boxes import secrets_in_boxes
                from .compose import cover_image
                if a.vision_json:
                    client = SavedVisionClient.from_file(a.vision_json)
                else:
                    client = GoogleVisionClient() if a.ocr == "google" else TesseractClient()
                places = secrets_in_boxes(client.boxes(a.image))
                if places:
                    cover_image(work, places, a.out, box_only=cfg.box_only)
                    work = a.out
                    did.append(f"{len(places)} on-screen secret(s)")
                    for pl in places:
                        print(f"  {pl.hit.kind} at {pl.box} → {pl.fake}")
                else:
                    print("  no on-screen secrets found in the OCR text")
            if cfg.wants(Leak.MOUTH):
                from .mouth import cover_lower_face, OpenCVFaceDetector
                if a.face_box:
                    faces = [tuple(int(v) for v in b.split(",")) for b in a.face_box]
                else:
                    faces = OpenCVFaceDetector().faces(a.image)
                if faces:
                    cover_lower_face(work, faces, a.out, mode=cfg.mouth_mode,
                                     coverage=cfg.mouth_coverage)
                    work = a.out
                    did.append(f"{len(faces)} lower-face region(s) ({cfg.mouth_mode})")
                else:
                    print("  no faces found to cover")
            if work == a.image:
                print("nothing covered (no secrets or faces found)", file=sys.stderr)
                return 0
            print(f"covered {', '.join(did)} → {a.out}")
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
