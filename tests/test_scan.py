"""Engine tests: build a fake drive in a tmp dir and check what the scan makes
of it. No real hardware, no Qt."""

from __future__ import annotations

from pathlib import Path

import pytest

from find_your_stuff.engine import classify, scan, summary_sentence
from find_your_stuff.engine.scan import human_bytes


def _touch(path: Path, size: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


@pytest.fixture
def fake_drive(tmp_path: Path) -> Path:
    """A drive shaped like it came off the machine with all the windows."""
    mom = tmp_path / "Users" / "Mom"
    _touch(mom / "Documents" / "letter.docx")
    _touch(mom / "Documents" / "taxes.pdf")
    _touch(mom / "Pictures" / "beach.jpg")
    _touch(mom / "Pictures" / "braai.png")
    _touch(mom / "Pictures" / "phone.heic")
    _touch(mom / "Downloads" / "installer.exe")  # not a recognised type
    _touch(mom / "Downloads" / "track.mp3")
    _touch(mom / "Music" / "album.flac")
    _touch(mom / "Desktop" / "notes.txt")
    _touch(mom / ".hidden_cache" / "junk.jpg")   # hidden dir, pruned
    _touch(mom / "Documents" / ".secret.docx")   # hidden file, skipped

    # Stuff we must never sweep up.
    _touch(tmp_path / "Windows" / "System32" / "notepad.exe")
    _touch(tmp_path / "Program Files" / "app" / "thing.pdf")
    _touch(tmp_path / "Users" / "Public" / "shared.jpg")  # system profile
    return tmp_path


def test_profiles_found(fake_drive: Path):
    result = scan(fake_drive)
    assert [Path(p).name for p in result.profiles] == ["Mom"]


def test_type_counts(fake_drive: Path):
    result = scan(fake_drive)
    cats = result.categories
    assert cats["documents"].count == 3       # docx, pdf, txt(Desktop)
    assert cats["pictures"].count == 3         # jpg, png, heic (hidden + Public excluded)
    assert cats["music"].count == 2            # mp3 (Downloads) + flac
    assert cats["videos"].count == 0
    assert result.found_anything


def test_system_and_hidden_excluded(fake_drive: Path):
    result = scan(fake_drive)
    # notepad.exe, the Program Files pdf, Public's jpg, the hidden ones: all gone.
    # What's left under Mom: 3 docs + 3 photos + 2 (Downloads) + 1 (Music) = 9.
    assert result.total_files == 9
    assert result.other_files == 1             # installer.exe only


def test_known_folders(fake_drive: Path):
    result = scan(fake_drive)
    by_kind = {kf.kind: kf for kf in result.known_folders}
    assert set(by_kind) == {"Documents", "Pictures", "Downloads", "Music", "Desktop"}
    assert by_kind["Downloads"].file_count == 2   # exe + mp3, counted by location
    assert by_kind["Documents"].file_count == 2   # .secret.docx skipped


def test_summary_sentence(fake_drive: Path):
    line = summary_sentence(scan(fake_drive))
    assert line.startswith("Found 3 documents, 3 photos and 2 songs")


def test_empty_source(tmp_path: Path):
    result = scan(tmp_path)
    assert not result.found_anything
    assert result.total_files == 0
    assert "Couldn't find" in summary_sentence(result)


def test_cancel_stops_walk(fake_drive: Path):
    result = scan(fake_drive, should_cancel=lambda: True)
    assert result.completed is False


def test_loose_folder_without_profile(tmp_path: Path):
    """Point it at a plain folder of photos — no Users/ layout."""
    _touch(tmp_path / "holiday" / "1.jpg")
    _touch(tmp_path / "holiday" / "2.jpg")
    result = scan(tmp_path)
    assert result.profiles == []
    assert result.categories["pictures"].count == 2


@pytest.mark.parametrize(
    "name,key",
    [
        ("a.DOCX", "documents"),
        ("b.JPG", "pictures"),
        ("c.flac", "music"),
        ("d.mkv", "videos"),
        ("e.exe", None),
        ("noext", None),
    ],
)
def test_classify(name: str, key: str | None):
    cat = classify(name)
    assert (cat.key if cat else None) == key


@pytest.mark.parametrize(
    "n,expected",
    [(0, "0 bytes"), (512, "512 bytes"), (1536, "1.5 KB"), (5 * 1024**3, "5.0 GB")],
)
def test_human_bytes(n: int, expected: str):
    assert human_bytes(n) == expected
