import json
from pathlib import Path

from leakcut import (parse_vision_response, secrets_in_boxes, SavedVisionClient,
                     TextBox)

FIX = Path(__file__).parent / "fixtures" / "vision_response.json"


def _resp():
    return json.loads(FIX.read_text(encoding="utf-8"))


def test_parse_skips_fullpage_and_keeps_boxes():
    boxes = parse_vision_response(_resp())
    # the first (full-page) annotation is dropped
    texts = [b.text for b in boxes]
    assert "export" in texts and any("OPENAI_API_KEY" in t for t in texts)
    for b in boxes:
        assert len(b.box) == 4 and b.box[2] > b.box[0] and b.box[3] > b.box[1]


def test_secrets_get_a_box_and_a_fake():
    boxes = parse_vision_response(_resp())
    places = secrets_in_boxes(boxes)
    kinds = {p.hit.kind for p in places}
    assert "openai_key" in kinds and "email" in kinds
    key = next(p for p in places if p.hit.kind == "openai_key")
    assert key.fake.startswith("sk-")
    assert key.box[2] > key.box[0]  # a real region to cover


def test_saved_client_replays_response():
    client = SavedVisionClient(_resp())
    boxes = client.boxes("anything.png")
    assert boxes and isinstance(boxes[0], TextBox)


def test_saved_client_from_file():
    client = SavedVisionClient.from_file(str(FIX))
    assert client.boxes("x.png")


def test_parse_handles_single_response_shape():
    single = _resp()["responses"][0]
    assert parse_vision_response(single)  # not wrapped in {"responses": [...]}


def test_compose_covers_the_region(tmp_path):
    import pytest
    Image = pytest.importorskip("PIL.Image")
    from leakcut.compose import cover_image
    # white frame; the openai_key box is (70,10,400,28). Paint its top-left red so
    # the patch (which samples that pixel) is a known colour.
    img = Image.new("RGB", (420, 90), (255, 255, 255))
    img.putpixel((70, 10), (255, 0, 0))
    src = tmp_path / "frame.png"
    img.save(src)
    places = secrets_in_boxes(parse_vision_response(_resp()))
    out = cover_image(str(src), places, str(tmp_path / "covered.png"), box_only=True)
    covered = Image.open(out)
    assert covered.size == (420, 90)
    # a pixel in the middle of the key box, white before, is now the patch colour
    assert covered.getpixel((200, 18)) == (255, 0, 0)
    # a pixel outside any secret box is untouched
    assert covered.getpixel((410, 85)) == (255, 255, 255)


def test_any_ocr_client_plugs_in():
    # The interface is just .boxes(path) -> List[TextBox]; any OCR can supply it.
    from leakcut.boxes import TextBox
    from leakcut import secrets_in_boxes

    class MyOCR:
        def boxes(self, image_path):
            return [TextBox("token ghp_" + "a" * 36, (0, 0, 50, 10))]

    places = secrets_in_boxes(MyOCR().boxes("x.png"))
    assert places and places[0].hit.kind == "github_token"


def test_tesseract_client_is_importable_and_degrades():
    # Importable without the engine installed; errors clearly only when used.
    from leakcut import TesseractClient
    c = TesseractClient()
    import importlib.util
    if importlib.util.find_spec("pytesseract") is None:
        import pytest
        with pytest.raises(RuntimeError):
            c.boxes("nope.png")


# A real Cloud Vision response for a terminal frame full of invented secrets.
# Vision split the keys on punctuation and the card number on spaces.
def _terminal():
    f = FIX.parent
    return (json.loads((f / "vision_terminal.json").read_text(encoding="utf-8")),
            json.loads((f / "vision_terminal_truth.json").read_text(encoding="utf-8")))


def _covers_all(places, truth):
    for t in truth:
        x0, y0, x1, y1 = t["box"]
        assert any(p.hit.kind == t["kind"] and p.box[0] <= x0 + 3 and p.box[2] >= x1 - 3
                   and p.box[1] <= y0 + 3 and p.box[3] >= y1 - 3 for p in places), t["kind"]


def test_real_response_every_split_secret_is_covered():
    resp, truth = _terminal()
    places = secrets_in_boxes(parse_vision_response(resp))
    assert len(places) == len(truth)
    _covers_all(places, truth)


def test_label_in_the_same_word_is_left_alone():
    # Vision returned `ADMIN_EMAIL=jane...` as one word; only the address is a secret.
    resp, truth = _terminal()
    email = next(p for p in secrets_in_boxes(parse_vision_response(resp)) if p.hit.kind == "email")
    assert email.box[0] > 230  # the label ends at x=237


def test_without_character_boxes_the_whole_word_is_covered():
    resp, truth = _terminal()
    del resp["responses"][0]["fullTextAnnotation"]
    _covers_all(secrets_in_boxes(parse_vision_response(resp)), truth)


def test_far_apart_columns_are_not_joined():
    boxes = [TextBox(w, (x, 0, x + 40, 20)) for w, x in
             [("4111", 0), ("1111", 50), ("1111", 400), ("1111", 450)]]
    assert secrets_in_boxes(boxes) == []


def test_vision_error_is_not_a_clean_frame():
    import pytest
    with pytest.raises(RuntimeError, match="Bad image"):
        parse_vision_response({"responses": [{"error": {"code": 3, "message": "Bad image data."}}]})


def test_fake_stays_inside_its_box(tmp_path):
    import pytest
    Image = pytest.importorskip("PIL.Image")
    from leakcut import Hit, Placement
    from leakcut.compose import cover_image
    src = tmp_path / "f.png"
    Image.new("RGB", (400, 40), (255, 255, 255)).save(src)
    place = Placement(Hit("github_token", "…", 0, 1), (10, 10, 250, 30), "ghp_" + "0" * 36)
    out = Image.open(cover_image(str(src), [place], str(tmp_path / "o.png")))
    assert out.crop((252, 0, 400, 40)).getcolors() == [(148 * 40, (255, 255, 255))]
