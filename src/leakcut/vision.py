"""Get OCR text + boxes for a frame. The one part that needs a key.

Two clients share one interface so the rest of leakcut never cares which is in
use:

- `SavedVisionClient` replays a saved JSON response — no network, no key. The
  tests and offline development run on this.
- `GoogleVisionClient` calls Cloud Vision for real. It sends no key itself: in
  this project the network proxy injects `x-goog-api-key`, exactly like the
  Gemini setup. Enable the Vision API and add the key, then it works.

Cost, for reference: Vision's first 1,000 images each month are free, then
$1.50 per 1,000. One sampled frame is one image, so a short demo sampled a few
times a second stays inside the free tier.
"""

from __future__ import annotations

import base64
import json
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


class GoogleVisionClient:
    """Call Cloud Vision images:annotate. Sends no key — the proxy injects it."""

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
        req = urllib.request.Request(self.endpoint, data=body,
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            return parse_vision_response(json.loads(r.read().decode("utf-8")))
