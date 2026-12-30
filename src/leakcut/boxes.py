"""Turn a vision model's OCR into on-screen secret boxes.

This is the piece that closes leakcut's gap: `scan_text` knows a secret is
present, but not *where* on the frame. An OCR model that returns text **with
bounding boxes** (Google Cloud Vision, for one) gives the position, so a secret
can be covered in the right place instead of by hand.

Pure stdlib. Parsing a saved response and mapping it to secrets needs no network
and no key — only the actual OCR call (see vision.py) and the image compositing
(see compose.py, which needs Pillow) touch anything external.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .patterns import Hit, scan_text


@dataclass
class TextBox:
    text: str
    box: tuple  # (x0, y0, x1, y1) in pixels


@dataclass
class Placement:
    hit: Hit            # the detected secret
    box: tuple          # where it is on the frame
    fake: str           # what to paste over it


def _bounds(vertices: list) -> tuple:
    xs = [v.get("x", 0) for v in vertices]
    ys = [v.get("y", 0) for v in vertices]
    return (min(xs), min(ys), max(xs), max(ys))


def parse_vision_response(resp: dict) -> List[TextBox]:
    """Parse a Google Cloud Vision annotate response into text boxes.

    Accepts either a single AnnotateImageResponse (`{"textAnnotations": [...]}`)
    or a batch (`{"responses": [ ... ]}`). The first textAnnotation is the whole
    page's text, so it is skipped; the rest are the word/line boxes we want.
    """
    out: List[TextBox] = []
    responses = resp.get("responses", [resp])
    for r in responses:
        anns = r.get("textAnnotations") or []
        for a in anns[1:]:  # [0] is the full-page blob
            poly = (a.get("boundingPoly") or {}).get("vertices") or []
            if not poly:
                continue
            out.append(TextBox(text=a.get("description", ""), box=_bounds(poly)))
    return out


def secrets_in_boxes(boxes: List[TextBox], fake_fn=None) -> List[Placement]:
    """For each box whose text contains a secret, say where to cover it."""
    from .cover import fake_for
    fake_fn = fake_fn or fake_for
    placements: List[Placement] = []
    for b in boxes:
        for hit in scan_text(b.text):
            placements.append(Placement(hit=hit, box=b.box, fake=fake_fn(hit.kind)))
    return placements
