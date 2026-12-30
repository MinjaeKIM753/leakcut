"""Paste the cover over a frame. Needs Pillow (optional extra `[vision]`).

Given a frame and the placements from `boxes.secrets_in_boxes`, draw each cover
in place: a solid patch the colour of the box, with the safe fake value on top,
so the result looks like a real screen rather than a redaction bar.
"""

from __future__ import annotations

from typing import List

from .boxes import Placement


def _text_colour(patch, fill: tuple) -> tuple:
    """The colour in the patch furthest from its background: the original text's."""
    colours = patch.getcolors(patch.width * patch.height) or []
    best = max((c for _, c in colours), default=fill,
               key=lambda c: sum(abs(a - b) for a, b in zip(c, fill)))
    if sum(abs(a - b) for a, b in zip(best, fill)) > 90:
        return best
    return (20, 20, 20) if sum(fill) > 420 else (235, 235, 235)


def cover_image(image_path: str, placements: List[Placement], out_path: str,
                box_only: bool = False) -> str:
    """Write out_path = image with each secret covered by its fake value."""
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: WPS433
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Pillow is needed to composite covers: pip install 'leakcut[vision]'") from e

    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    for p in placements:
        x0, y0, x1, y1 = p.box
        # Sample the box's own top-left pixel so the patch blends in.
        fill = img.getpixel((max(0, x0), max(0, y0)))
        colour = _text_colour(img.crop((x0, y0, x1, y1)), fill)
        # OCR boxes hug the glyphs; one extra pixel hides their soft edges.
        draw.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], fill=fill)
        if not box_only:
            size = max(8, y1 - y0)
            while True:
                try:
                    font = ImageFont.truetype("DejaVuSansMono.ttf", size)
                except OSError:
                    font = ImageFont.load_default()
                    break
                # Shrink until the fake fits, so it never runs over its neighbour.
                if size <= 8 or draw.textlength(p.fake, font=font) <= x1 - x0:
                    break
                size -= 1
            draw.text((x0, (y0 + y1) / 2), p.fake, fill=colour, font=font, anchor="lm")
    img.save(out_path)
    return out_path
