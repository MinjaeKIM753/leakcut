import json
import subprocess
import sys

from leakcut import scan_text, flag, Report
from leakcut.patterns import Hit


def test_finds_common_secrets_masked():
    text = ("api key sk-ABCDEFGHIJKLMNOPQRSTUVWX now, "
            "email a@b.com, token ghp_" + "a" * 36)
    kinds = {h.kind for h in scan_text(text)}
    assert {"openai_key", "email", "github_token"} <= kinds
    # the value is never printed in full
    for h in scan_text(text):
        assert h.masked != text[h.start:h.end] or h.kind == "email"


def test_openai_key_tail_only():
    (h,) = [x for x in scan_text("sk-ABCDEFGHIJKLMNOPQRSTUVWX") if x.kind == "openai_key"]
    assert h.masked.startswith("…") and h.masked.endswith("UVWX")
    assert "ABCDEF" not in h.masked


def test_card_needs_luhn():
    assert not any(h.kind == "card" for h in scan_text("1234 5678 9012 3456"))  # fails luhn
    assert any(h.kind == "card" for h in scan_text("4242 4242 4242 4242"))  # valid test card


def test_no_false_positive_on_plain_text():
    assert scan_text("just a normal sentence about demos and videos") == []


def test_kr_phone_and_rrn():
    kinds = {h.kind for h in scan_text("연락처 010-1234-5678 주민 900101-1234567")}
    assert "kr_phone" in kinds and "kr_rrn" in kinds


def test_metadata_flag_picks_gps_and_device():
    probe = {"format": {"tags": {"location": "+37.56+126.97/", "comment": "demo"}},
             "streams": [{"tags": {"make": "Apple", "handler_name": "Jane's Mac"}}]}
    found = {m.key for m in flag(probe)}
    assert "location" in found and "make" in found and "comment" in found
    assert "handler_name" in found  # a custom recorder name is identifying


def test_metadata_ignores_boilerplate():
    # The generic handler names every mp4 carries are not flagged.
    probe = {"streams": [{"tags": {"handler_name": "SoundHandler"}},
                         {"tags": {"handler_name": "VideoHandler"}}]}
    assert flag(probe) == []


def test_report_markdown_and_clean():
    rep = Report(source="x.mp4")
    assert rep.clean and "No on-screen secrets" in rep.as_markdown()
    rep.screen = [Hit("openai_key", "…UVWX", 0, 10)]
    md = rep.as_markdown()
    assert not rep.clean and "openai_key" in md and "`…UVWX`" in md


def test_cli_scan_text(tmp_path):
    f = tmp_path / "ocr.txt"
    f.write_text("key sk-ABCDEFGHIJKLMNOPQRSTUVWX", encoding="utf-8")
    out = subprocess.run([sys.executable, "-m", "leakcut.cli", "scan-text", str(f), "--json"],
                        capture_output=True, text=True)
    assert out.returncode == 1  # something leaked
    data = json.loads(out.stdout)
    assert data["clean"] is False and data["screen"][0]["kind"] == "openai_key"


def test_fake_for_is_safe_but_shaped():
    from leakcut import fake_for, scan_text
    # the fake card must itself pass Luhn (so it reads as a real number on screen)
    assert any(h.kind == "card" for h in scan_text(fake_for("card")))
    assert fake_for("email") == "user@example.com"
    assert fake_for("kr_rrn") == "000000-0000000"
    assert fake_for("unknown_kind") == "REDACTED"


def test_cover_plan_without_ffmpeg_path():
    from leakcut import Report, cover
    from leakcut.patterns import Hit
    rep = Report(source="x.mp4", screen=[Hit("openai_key", "…ABCD", 0, 5)])
    res = cover(rep, dst=None)  # no dst → plan only, no ffmpeg
    assert res.output is None
    assert res.screen_plan[0]["kind"] == "openai_key"
    assert res.screen_plan[0]["fake"].startswith("sk-")
    assert "paste these over" in res.as_markdown()


def test_strip_metadata_removes_tags(tmp_path):
    import shutil
    import subprocess
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        import pytest
        pytest.skip("ffmpeg/ffprobe not installed")
    src = tmp_path / "in.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=navy:s=120x90:d=1",
                    "-metadata", "location=+37.56+126.97/",
                    "-metadata", "comment=secret demo", str(src)], check=True)
    from leakcut import flag, read_metadata, cover, Report
    rep = Report(source=str(src), meta=flag(read_metadata(str(src))))
    assert rep.meta  # the source really does carry tags
    dst = tmp_path / "out.mp4"
    res = cover(rep, str(dst))
    assert res.metadata_clean and dst.exists()
    assert flag(read_metadata(str(dst))) == []  # verified clean
