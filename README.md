# leakcut

<p align="center">
  <img src="header.png" alt="leakcut: finds API keys, emails, card numbers and GPS tags in a demo video and covers them with harmless fakes." width="820">
</p>

<p align="center">Find what a demo video leaks, on screen and in its metadata, before you publish it.</p>

<p align="center">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776ab">
  <img alt="deps" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

![A terminal frame before and after leakcut: API keys, an email, a card number and a phone number are replaced with harmless look-alikes](before-after.png)

<p align="center"><sub>All values in the frame are invented. 6 of 6 were covered, and OCR on the result could not read the originals back.</sub></p>

## How it works

```mermaid
flowchart LR
  V[demo.mp4] --> M[Metadata<br/>GPS, device, author]
  V --> F[Frames] --> O[OCR<br/>Google Vision or Tesseract] --> S[Secret patterns<br/>keys, cards, emails, phones]
  M --> C1[Strip the tags]
  S --> C2[Paste a safe fake<br/>over each one]
  C1 --> R[Scan again]
  C2 --> R
```

| | Finds | Covers | Checks again |
|---|---|---|---|
| Container metadata | ✅ | ✅ strips every tag | ✅ automatic |
| Secrets on screen | ✅ with OCR | ✅ frame by frame | run the OCR again |
| Lower face (lip reading) | ✅ face detection | ✅ blur or solid box | not tested against a lip-reading model |
| Small screens and reflections in the shot | ❌ | ❌ | ❌ |
| Keystroke sounds | ❌ | ❌ | ❌ |

`cover-frame` works on single images. It does not put covered frames back into a video yet.

## Quick start

```bash
pip install git+https://github.com/MinjaeKIM753/leakcut

leakcut scan demo.mp4                      # what is in the metadata
leakcut scan demo.mp4 --text frames.txt    # plus text you pulled from the frames
leakcut cover demo.mp4 -o clean.mp4        # write a copy with the tags removed
```

Metadata needs `ffmpeg` installed. `scan` exits non-zero when it finds something, so it can fail a CI job.

Cover the secrets in a frame:

```bash
pip install "leakcut[vision] @ git+https://github.com/MinjaeKIM753/leakcut"
export GOOGLE_VISION_API_KEY=...
leakcut cover-frame frame.png --ocr google -o covered.png
```

`--ocr google` uploads the frame to Google. Use `--ocr tesseract` to keep it on your machine.

## What it recognises

| Kind | Examples | Replaced with |
|---|---|---|
| API keys and tokens | OpenAI, AWS, GitHub, Google, Stripe, Slack, JWT, private keys | a zeroed value in the same format |
| Payment cards | 13 to 19 digits that pass the Luhn check | `4242 4242 4242 4242` |
| Contact details | email, Korean phone number | `user@example.com`, `010-0000-0000` |
| Korean resident number | `YYMMDD-NNNNNNN` | `000000-0000000` |
| Video metadata | GPS, device make and model, author, serial, comments | removed |

Reports mask every hit, so a report never prints a full secret.

## What a model can still read

![GPT-6.3 Astra read 4 of 4 secrets in plain view, 0 of 4 when blurred or pixelated over 8 runs, and 56% of words from silent lip clips where random guessing gets 19%](what-leaks.png)

| Test (GPT-6.3 Astra, 2026-12-20) | Result |
|---|---|
| 4 secrets on screen, not covered | read 4 of 4 |
| Same 4 secrets, blurred 3 to 6 px or pixelated 6 to 10 px, 8 runs | read 0 of 4, refused when asked to recover them |
| 8 silent mouth clips (GRID) | 56% of words, 1 of 8 full sentences. Random guessing gets about 19% |
| 8 typing videos, sound only | no better than an unrelated sentence |
| 8 typing videos, picture and sound | 1 of 8 partly recovered, from a laptop screen at the edge of the shot |

Check the corners of the frame for other screens before you make a blur stronger.

<details>
<summary><b>Choose what to cover, and the lower-face option</b></summary>

```bash
pip install "leakcut[mouth] @ git+https://github.com/MinjaeKIM753/leakcut"   # Pillow and OpenCV

leakcut cover-frame frame.png --cover mouth --mouth box -o out.png
leakcut cover-frame frame.png --cover screen,mouth --vision-json saved.json --mouth blur -o out.png
leakcut cover-frame frame.png --mouth box --face-box 60,120,260,440 -o out.png   # skip detection
```

It covers the whole lower face, because lip-reading models also use the cheeks and jaw ([arXiv 2003.03206](https://arxiv.org/pdf/2003.03206)). Use `box` when it matters.

</details>

<details>
<summary><b>OCR engines, keys and cost</b></summary>

| Engine | Runs | Needs |
|---|---|---|
| `GoogleVisionClient` | cloud | Cloud Vision API enabled, a standard API key. Keys bound to a service account (`AQ.…`) get a 401 |
| `TesseractClient` | your machine | the `tesseract` binary and `leakcut[tesseract]` |
| `SavedVisionClient` | offline | a saved Vision response, used by the tests |
| your own | anywhere | a class with `.boxes(path) -> list[TextBox]` |

Google's price is 1,000 images free per month, then $1.50 per 1,000. One frame is one image.

</details>

<details>
<summary><b>From Python</b></summary>

```python
from leakcut import scan_text, sample_frames, GoogleVisionClient, secrets_in_boxes
from leakcut.compose import cover_image

for hit in scan_text(open("frames.txt", encoding="utf-8").read()):
    print(hit.kind, hit.masked)

client = GoogleVisionClient()                 # key from GOOGLE_VISION_API_KEY
for frame in sample_frames("demo.mp4", "frames/", fps=1):
    places = secrets_in_boxes(client.boxes(frame))
    if places:
        cover_image(frame, places, frame.replace("frames/", "clean/"))
```

</details>

MIT
