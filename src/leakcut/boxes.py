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
from typing import List, Optional

from .patterns import Hit, scan_text


@dataclass
class TextBox:
    text: str
    box: tuple  # (x0, y0, x1, y1) in pixels
    chars: Optional[List[tuple]] = None  # one box per character, when the OCR gives them


@dataclass
class Placement:
    hit: Hit            # the detected secret
    box: tuple          # where it is on the frame
    fake: str           # what to paste over it


def _bounds(vertices: list) -> tuple:
    xs = [v.get("x", 0) for v in vertices]
    ys = [v.get("y", 0) for v in vertices]
    return (min(xs), min(ys), max(xs), max(ys))


def _union(boxes: list) -> tuple:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _words(full: dict) -> List[TextBox]:
    """Words with a box per character, from Vision's fullTextAnnotation."""
    out: List[TextBox] = []
    for page in full.get("pages") or []:
        for block in page.get("blocks") or []:
            for para in block.get("paragraphs") or []:
                for word in para.get("words") or []:
                    text, chars = "", []
                    for s in word.get("symbols") or []:
                        poly = (s.get("boundingBox") or {}).get("vertices") or []
                        if poly and s.get("text"):
                            text += s["text"]
                            chars += [_bounds(poly)] * len(s["text"])
                    if text:
                        out.append(TextBox(text=text, box=_union(chars), chars=chars))
    return out


def parse_vision_response(resp: dict) -> List[TextBox]:
    """Parse a Google Cloud Vision annotate response into text boxes.

    Accepts either a single AnnotateImageResponse (`{"textAnnotations": [...]}`)
    or a batch (`{"responses": [ ... ]}`). Uses the per-character boxes when the
    response has them. Otherwise it takes the word boxes, skipping the first
    textAnnotation, which is the whole page's text.

    Raises RuntimeError if Vision reported an error for the image: it does that
    inside a 200 response, and an unread frame must not pass for a clean one.
    """
    out: List[TextBox] = []
    responses = resp.get("responses", [resp])
    for r in responses:
        if r.get("error"):
            raise RuntimeError(f"Vision could not read the image: {r['error'].get('message', r['error'])}")
        words = _words(r.get("fullTextAnnotation") or {})
        if words:
            out += words
            continue
        for a in (r.get("textAnnotations") or [])[1:]:
            poly = (a.get("boundingPoly") or {}).get("vertices") or []
            if poly:
                out.append(TextBox(text=a.get("description", ""), box=_bounds(poly)))
    return out


def _lines(boxes: List[TextBox]) -> List[List[TextBox]]:
    """Group boxes that sit on the same row, left to right."""
    lines: List[List[TextBox]] = []
    for b in sorted(boxes, key=lambda b: (b.box[1] + b.box[3]) / 2):
        for line in reversed(lines):
            ref = line[0].box
            overlap = min(ref[3], b.box[3]) - max(ref[1], b.box[1])
            if overlap > 0.5 * min(ref[3] - ref[1], b.box[3] - b.box[1]):
                line.append(b)
                break
        else:
            lines.append([b])
    return [sorted(line, key=lambda b: b.box[0]) for line in lines]


def _join(line: List[TextBox]) -> tuple:
    """The row as text, plus the pixel box behind each character (None = a gap).

    OCR splits on punctuation, so `sk-abc` comes back as three boxes. The gap
    between boxes, relative to text height, says whether there was a real space.
    """
    text, where = "", []
    prev = None
    for b in line:
        if prev is not None:
            height = max(prev[3] - prev[1], b.box[3] - b.box[1])
            gap = b.box[0] - prev[2]
            sep = "\n" if gap > 3 * height else " " if gap > 0.3 * height else ""
            text += sep
            where += [None] * len(sep)
        text += b.text
        # Without character boxes, any hit covers the whole word: too much, never too little.
        where += b.chars if b.chars and len(b.chars) == len(b.text) else [b.box] * len(b.text)
        prev = b.box
    return text, where


def secrets_in_boxes(boxes: List[TextBox], fake_fn=None) -> List[Placement]:
    """Find secrets, including ones the OCR split over several boxes, and where to cover them."""
    from .cover import fake_for
    fake_fn = fake_fn or fake_for
    placements: List[Placement] = []
    # Whole rows first, then each box alone in case joining hid a match.
    for group in _lines(boxes) + [[b] for b in boxes]:
        text, where = _join(group)
        for hit in scan_text(text):
            box = _union([w for w in where[hit.start:hit.end] if w])
            if any(p.hit.kind == hit.kind and _union([p.box, box]) == p.box for p in placements):
                continue
            placements.append(Placement(hit=hit, box=box, fake=fake_fn(hit.kind)))
    return placements
