import pytest

from leakcut import Leak, CoverConfig, lower_face_region


def test_config_selects_named_leaks():
    cfg = CoverConfig.from_names(["screen", "mouth"])
    assert cfg.wants(Leak.SCREEN) and cfg.wants(Leak.MOUTH)
    assert not cfg.wants(Leak.METADATA)


def test_config_empty_names_means_all_coverable():
    cfg = CoverConfig.from_names([])
    assert cfg.wants(Leak.METADATA) and cfg.wants(Leak.SCREEN) and cfg.wants(Leak.MOUTH)


def test_config_unknown_name_raises():
    with pytest.raises(ValueError):
        CoverConfig.from_names(["bogus"])


def test_lower_face_region_is_the_lower_part():
    # face box 100..200 wide, 100..300 tall (height 200), coverage 0.5
    region = lower_face_region((100, 100, 200, 300), coverage=0.5, pad=0.0)
    x0, y0, x1, y1 = region
    assert y0 == 200          # top of region = mid-face (lower half)
    assert y1 == 300          # down to the chin
    assert (x0, x1) == (100, 200)


def test_lower_face_region_clamps_to_bounds():
    region = lower_face_region((0, 0, 100, 100), coverage=0.6, pad=0.2,
                               bounds=(0, 0, 100, 100))
    x0, y0, x1, y1 = region
    assert x0 >= 0 and y0 >= 0 and x1 <= 100 and y1 <= 100


def test_cover_lower_face_boxes_the_region(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    from leakcut import cover_lower_face

    src = tmp_path / "face.png"
    Image.new("RGB", (200, 400), (200, 200, 200)).save(src)
    out = tmp_path / "out.png"
    # one face spanning the lower half; box mode paints it black
    cover_lower_face(str(src), [(40, 100, 160, 360)], str(out),
                     mode="box", coverage=0.5)
    img = Image.open(out).convert("RGB")
    # a pixel inside the lower-face region is now black
    assert img.getpixel((100, 330)) == (0, 0, 0)
    # a pixel above the region is untouched
    assert img.getpixel((100, 50)) == (200, 200, 200)
