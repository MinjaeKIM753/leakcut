# leakcut

<p align="center">
  <img src="header.png" alt="leakcut" width="640">
</p>

<p align="center">Find what a demo video leaks, on screen and in its metadata, before you publish it.</p>

<p align="center">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776ab">
  <img alt="deps" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

## Why

Teams record demos, tutorials and bug repros and ship them. The pixels get a
quick look; the rest doesn't. A single frame can show an API key in a terminal,
an email in a notification, a token in a URL. The file itself carries GPS tags,
a device model, the account name baked in by the screen recorder.

Tools that blur a region already exist. The gap this fills is **checking what a
general vision model can still read**, and the **channels nobody looks at**:
small on-screen text, reflections, and metadata.

## What works now

- **Metadata scan**: reads the container tags with ffprobe and flags GPS,
  device make/model, author, serial and free-text comments.
- **On-screen secret scan**: give it text pulled from the frames (your OCR or
  a vision model) and it finds API keys (OpenAI, AWS, GitHub, Google, Stripe,
  Slack), JWTs, private keys, cards (Luhn-checked), emails, Korean phone
  numbers and RRNs. Every hit is **masked in the report**, so the report never
  prints the secret in full.

## The plan

leakcut is one pipeline: **find → attack → cover → verify**.

| Stage | What | Status |
|---|---|---|
| find | on-screen text (+ boxes via OCR), reflections, metadata, keystroke/lip | metadata + secret patterns + Vision boxes done |
| attack | try to recover blurred/small text with a vision model, to confirm a real leak | measured on GPT-6.3 Astra (see notes) |
| cover | strip metadata for real; paste a safe fake over each on-screen secret | metadata done; box compositing done (needs OCR) |
| verify | re-scan the cleaned file and confirm it's clean | done for metadata |

An early measurement with GPT-6.3 Astra: blurred credentials did not leak and
direct recovery was refused, but **small on-screen text and reflections** read
easily, and silent **lip movement** recovered 56% of words on a tiny-vocabulary
set. So the first thing worth covering is visible/reflected screen text, not
keystroke sound.

## Quick start

```bash
pip install git+https://github.com/MinjaeKIM753/leakcut
```

```bash
leakcut scan demo.mp4                      # metadata only
leakcut scan demo.mp4 --text frames.txt    # also scan text you pulled from frames
leakcut scan-text frames.txt --json        # scan a text file alone
leakcut cover demo.mp4 -o clean.mp4 --text frames.txt   # strip metadata + plan covers
```

`frames.txt` is whatever text you got out of the frames. Run your own OCR or a
vision model over the video and save the text. The exit code is non-zero when
something leaks, so it drops into CI.

`cover` writes `clean.mp4` with every container tag removed (and re-reads it to
confirm), then prints a table: for each on-screen secret, a **safe fake to paste
over it**: a redaction that still looks like a real demo, not a black bar.

## Pixel boxes with OCR (optional)

To place the covers automatically, leakcut needs to know *where* each secret is,
which means OCR that returns bounding boxes. Cloud Vision does. With that, the
flow is: sample frames → OCR each → find secrets in the text → paste the fake
over the box → re-scan.

```bash
pip install "leakcut[vision]"   # adds Pillow for compositing
# read the frame with Cloud Vision (uploads it to Google), or --ocr tesseract to stay local
export GOOGLE_VISION_API_KEY=...
leakcut cover-frame frame.png --ocr google -o covered.png
# offline: composite from a saved Vision response, no key needed
leakcut cover-frame frame.png --vision-json saved_response.json -o covered.png
```

```python
from leakcut import sample_frames, GoogleVisionClient, secrets_in_boxes
from leakcut.compose import cover_image

client = GoogleVisionClient()                 # key from GOOGLE_VISION_API_KEY
for frame in sample_frames("demo.mp4", "frames/", fps=1):
    places = secrets_in_boxes(client.boxes(frame))
    if places:
        cover_image(frame, places, frame.replace("frames/", "clean/"))
```

The real OCR call needs the Cloud Vision API enabled and a standard API key. Keys
bound to a service account (`AQ.…`) get a 401 from Vision. **Cost:** Vision's first 1,000 images per month are free,
then $1.50 per 1,000. One sampled frame is one image, so a short demo sampled a
few times a second stays free. Everything except that one call runs offline, and
the tests replay a saved response (`SavedVisionClient`) so no key is needed to
develop against it.

**The OCR engine is swappable.** Anything with `.boxes(path) -> list[TextBox]`
works, so you are not tied to Cloud Vision:

- `GoogleVisionClient`: cloud, best on messy frames, needs a key.
- `TesseractClient`: local, free, offline (`pip install 'leakcut[tesseract]'`
  plus the tesseract binary); good enough for clean terminal/editor text.
- your own: wrap any OCR in a tiny class and pass it in.

Note that metadata stripping and verification need no OCR at all; OCR is only for
locating on-screen text to box.

## Cover the lower face (lip-reading) (optional, v0.4)

Someone can read a password or PIN off the speaker's lips. leakcut covers the
**whole lower face**, not a tight mouth box. Lip-reading models read cheeks and
jaw too ([arXiv 2003.03206](https://arxiv.org/pdf/2003.03206)).

```bash
pip install 'leakcut[mouth]'    # Pillow + OpenCV, for auto face detection
leakcut cover-frame frame.png --mouth blur -o covered.png          # auto-detect faces
leakcut cover-frame frame.png --mouth box --face-box 60,120,260,440 -o covered.png
```

`--mouth blur` pixelates the region, `--mouth box` paints it
solid. Neither has been tested against a lip-reading model yet, so use `box` when
it matters. Face detection is pluggable like OCR: `OpenCVFaceDetector`, or
pass `--face-box` yourself (no model, no dependency).

## Pick what to cover

You rarely want every channel touched. Choose with `--cover`:

```bash
leakcut cover-frame frame.png --cover screen,mouth --vision-json saved.json --mouth blur -o out.png
leakcut cover-frame frame.png --cover mouth --mouth blur -o out.png     # lower face only
```

`CoverConfig` is the same choice in code: `metadata`, `screen`, `mouth` today;
`key_sound` and `reflection` are measured but not auto-covered yet.

```python
from leakcut import scan_text
for hit in scan_text(open("frames.txt", encoding="utf-8").read()):
    print(hit.kind, hit.masked)
```

MIT.
