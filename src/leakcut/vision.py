"""Get OCR text + boxes for a frame. The one part that needs a key.

Two clients share one interface so the rest of leakcut never cares which is in
use:

- `SavedVisionClient` replays a saved JSON response — no network, no key. The
  tests and offline development run on this.
- `GoogleVisionClient` calls Cloud Vision for real. It takes the key from
  `GOOGLE_VISION_API_KEY`; with none set it sends no key, for setups where a
  proxy adds it. Use a standard API key: Vision answers 401 to keys bound to a
  service account (the ones starting with `AQ.`).

Cost, for reference: Vision's first 1,000 images each month are free, then
$1.50 per 1,000. One sampled frame is one image, so a short demo sampled a few
times a second stays inside the free tier.
"""

from __future__ import annotations

import base64
import json
import os
import urllib.request
from typing import List, Protocol

from .boxes import TextBox, parse_vision_response


class VisionClient(Protocol):
    def boxes(self, image_path: str) -> List[TextBox]:
        ...


class SavedVisionClient:
    """Replay a saved Vision response (one file, or {image_path: response})."""

    def __init__(self, response: dict, per_image: bool = False) -> None:
        self._response = response
        self._per_image = per_image

    @classmethod
    def from_file(cls, path: str, per_image: bool = False) -> "SavedVisionClient":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f), per_image=per_image)

    def boxes(self, image_path: str) -> List[TextBox]:
        resp = self._response.get(image_path, {}) if self._per_image else self._response
        return parse_vision_response(resp)


class TesseractClient:
    """Local OCR with Tesseract — no key, no cloud, no cost, works offline.

    The point of the `VisionClient` interface is that the OCR engine is swappable.
    This is the free, local option: install Tesseract and `pytesseract`, and leakcut
    never leaves the machine. Cloud Vision reads messy frames better, but for clean
    terminal/editor text Tesseract is usually enough.
    """

    def __init__(self, lang: str = "eng", min_conf: int = 40) -> None:
        self.lang = lang
        self.min_conf = min_conf

    def boxes(self, image_path: str) -> List[TextBox]:
        try:
            import pytesseract  # noqa: WPS433
            from PIL import Image  # noqa: WPS433
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("TesseractClient needs pytesseract + Pillow: "
                               "pip install 'leakcut[tesseract]' and install the tesseract binary") from e
        data = pytesseract.image_to_data(Image.open(image_path), lang=self.lang,
                                         output_type=pytesseract.Output.DICT)
        out: List[TextBox] = []
        for i, text in enumerate(data["text"]):
            if not text.strip():
                continue
            try:
                if float(data["conf"][i]) < self.min_conf:
                    continue
            except (ValueError, KeyError):
                pass
            x, y = data["left"][i], data["top"][i]
            w, h = data["width"][i], data["height"][i]
            out.append(TextBox(text=text, box=(x, y, x + w, y + h)))
        return out


class GoogleVisionClient:
    """Call Cloud Vision images:annotate."""

    ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"

    def __init__(self, endpoint: str = ENDPOINT, feature: str = "TEXT_DETECTION") -> None:
        self.endpoint = endpoint
        self.feature = feature

    def boxes(self, image_path: str) -> List[TextBox]:
        with open(image_path, "rb") as f:
            content = base64.b64encode(f.read()).decode("ascii")
        body = json.dumps({"requests": [{
            "image": {"content": content},
            "features": [{"type": self.feature}],
        }]}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        key = os.environ.get("GOOGLE_VISION_API_KEY")
        if key:
            headers["x-goog-api-key"] = key
        req = urllib.request.Request(self.endpoint, data=body,
                                     headers=headers,
                                     method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            return parse_vision_response(json.loads(r.read().decode("utf-8")))
