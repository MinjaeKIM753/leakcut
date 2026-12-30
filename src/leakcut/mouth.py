"""Cover the lower face so lip-reading can't recover what was said.

Lip-reading models read cheeks and jaw, not just the lips
(https://arxiv.org/pdf/2003.03206), so leakcut covers the whole lower face, not
a tight mouth box. Face detection is pluggable the same way OCR is: anything
with ``.faces(path) -> list[box]`` works, or you pass the boxes yourself (no
model, no dependency — the OCR-less path for this channel too).
"""

from __future__ import annotations

from typing import List, Optional, Protocol, Sequence, Tuple

Box = Tuple[int, int, int, int]  # x0, y0, x1, y1


def lower_face_region(face: Box, coverage: float = 0.55, pad: float = 0.08,
                      bounds: Optional[Box] = None) -> Box:
    """Return the lower `coverage` of a face box, padded for cheeks and jaw.

    coverage is the fraction of the face's height, measured up from the chin,
    to cover. Clamped to `bounds` (the image rectangle) when given.
    """
    x0, y0, x1, y1 = face
    w, h = x1 - x0, y1 - y0
    top = y0 + int(h * (1.0 - coverage))
    px = int(w * pad)
    region = [x0 - px, top, x1 + px, y1 + int(h * pad)]
    if bounds:
        bx0, by0, bx1, by1 = bounds
        region[0], region[1] = max(region[0], bx0), max(region[1], by0)
        region[2], region[3] = min(region[2], bx1), min(region[3], by1)
    return (region[0], region[1], region[2], region[3])


class FaceDetector(Protocol):
    def faces(self, image_path: str) -> List[Box]: ...


class OpenCVFaceDetector:
    """Frontal-face boxes via OpenCV's Haar cascade (optional extra [mouth])."""

    def __init__(self, scale: float = 1.1, neighbours: int = 5) -> None:
        self.scale = scale
        self.neighbours = neighbours

    def faces(self, image_path: str) -> List[Box]:
        try:
            import cv2  # noqa: WPS433
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("OpenCVFaceDetector needs opencv: "
                               "pip install 'leakcut[mouth]'") from e
        img = cv2.imread(image_path)
        if img is None:
            raise OSError(f"could not read image: {image_path}")
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        found = cascade.detectMultiScale(gray, self.scale, self.neighbours)
        return [(int(x), int(y), int(x + w), int(y + h)) for (x, y, w, h) in found]


def cover_lower_face(image_path: str, faces: Sequence[Box], out_path: str,
                     mode: str = "blur", coverage: float = 0.55) -> str:
    """Blur (pixelate) or box the lower face of each given face. Needs Pillow."""
    try:
        from PIL import Image, ImageDraw  # noqa: WPS433
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Pillow is needed to cover the lower face: "
                           "pip install 'leakcut[mouth]'") from e
    img = Image.open(image_path).convert("RGB")
    bounds = (0, 0, img.width, img.height)
    draw = ImageDraw.Draw(img)
    for face in faces:
        x0, y0, x1, y1 = lower_face_region(face, coverage=coverage, bounds=bounds)
        if x1 <= x0 or y1 <= y0:
            continue
        if mode == "box":
            draw.rectangle([x0, y0, x1, y1], fill=(0, 0, 0))
        else:  # pixelate: shrink then scale back so lip motion can't be recovered
            crop = img.crop((x0, y0, x1, y1))
            small = crop.resize((max(1, (x1 - x0) // 16), max(1, (y1 - y0) // 16)))
            img.paste(small.resize((x1 - x0, y1 - y0)), (x0, y0))
    img.save(out_path)
    return out_path
