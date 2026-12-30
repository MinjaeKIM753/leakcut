"""Paste the cover over a frame. Needs Pillow (optional extra `[vision]`).

Given a frame and the placements from `boxes.secrets_in_boxes`, draw each cover
in place: a solid patch the colour of the box, with the safe fake value on top,
so the result looks like a real screen rather than a redaction bar.
"""

from __future__ import annotations

from typing import List

from .boxes import Placement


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
        draw.rectangle([x0, y0, x1, y1], fill=fill)
        if not box_only:
            height = max(8, y1 - y0 - 2)
            try:
                font = ImageFont.truetype("DejaVuSansMono.ttf", height)
            except Exception:
                font = ImageFont.load_default()
            # dark text on light patch, light on dark, by luminance
            lum = 0.299 * fill[0] + 0.587 * fill[1] + 0.114 * fill[2]
            colour = (20, 20, 20) if lum > 140 else (235, 235, 235)
            draw.text((x0 + 2, y0 + 1), p.fake, fill=colour, font=font)
    img.save(out_path)
    return out_path
