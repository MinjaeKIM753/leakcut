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
