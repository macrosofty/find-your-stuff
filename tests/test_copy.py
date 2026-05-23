"""Copy-engine tests: copy a fake drive's folders into a fake home and check
the rules hold — merge, skip-identical, rename-on-conflict, honest tally."""

from __future__ import annotations

from pathlib import Path

import pytest

from find_your_stuff.engine import plan_copy, report_sentence, run_copy, scan
from find_your_stuff.engine.copy import CopyPair
from find_your_stuff.engine.destinations import home_folder_for


def _touch(path: Path, data: bytes = b"x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


@pytest.fixture
def drive(tmp_path: Path) -> Path:
    mom = tmp_path / "drive" / "Users" / "Mom"
    _touch(mom / "Documents" / "letter.docx", b"hello")
    _touch(mom / "Documents" / "sub" / "deep.pdf", b"deep")
    _touch(mom / "Pictures" / "beach.jpg", b"image")
    _touch(mom / "Documents" / ".secret.docx", b"no")  # hidden, not copied
    return tmp_path / "drive"


def test_plan_maps_to_home(drive: Path, tmp_path: Path):
    home = tmp_path / "home"
    pairs = plan_copy(scan(drive).known_folders, home)
    by_kind = {p.kind: p for p in pairs}
    assert by_kind["Documents"].dest == home / "Documents"
    assert by_kind["Pictures"].dest == home / "Pictures"


def test_copy_merges_and_preserves_tree(drive: Path, tmp_path: Path):
    home = tmp_path / "home"
    report = run_copy(plan_copy(scan(drive).known_folders, home))
    assert (home / "Documents" / "letter.docx").read_bytes() == b"hello"
    assert (home / "Documents" / "sub" / "deep.pdf").read_bytes() == b"deep"
    assert (home / "Pictures" / "beach.jpg").exists()
    assert not (home / "Documents" / ".secret.docx").exists()  # hidden skipped
    assert report.copied_files == 3
    assert report.completed


def test_skip_identical(drive: Path, tmp_path: Path):
    home = tmp_path / "home"
    # Pre-seed an identical-size file; it should be left alone.
    _touch(home / "Documents" / "letter.docx", b"hello")  # same 5 bytes
    report = run_copy(plan_copy(scan(drive).known_folders, home))
    assert report.skipped_existing == 1
    assert report.copied_files == 2


def test_rename_on_conflict(drive: Path, tmp_path: Path):
    home = tmp_path / "home"
    # Different content/size at the same name -> keep both.
    _touch(home / "Documents" / "letter.docx", b"DIFFERENT CONTENT")
    report = run_copy(plan_copy(scan(drive).known_folders, home))
    assert report.renamed == 1
    assert (home / "Documents" / "letter.docx").read_bytes() == b"DIFFERENT CONTENT"
    assert (home / "Documents" / "letter (from old drive).docx").read_bytes() == b"hello"


def test_never_writes_source(drive: Path, tmp_path: Path):
    before = sorted(p.name for p in (drive / "Users" / "Mom" / "Documents").iterdir())
    run_copy(plan_copy(scan(drive).known_folders, tmp_path / "home"))
    after = sorted(p.name for p in (drive / "Users" / "Mom" / "Documents").iterdir())
    assert before == after


def test_plan_refuses_self_copy(tmp_path: Path):
    docs = tmp_path / "Documents"
    _touch(docs / "a.txt", b"hi")
    # Source == destination: must be dropped from the plan.
    from find_your_stuff.engine.scan import KnownFolder

    kf = KnownFolder(kind="Documents", path=str(docs), file_count=1)
    assert plan_copy([kf], tmp_path) == []


def test_cancel_stops_copy(drive: Path, tmp_path: Path):
    report = run_copy(
        plan_copy(scan(drive).known_folders, tmp_path / "home"),
        should_cancel=lambda: True,
    )
    assert report.completed is False


def test_report_sentence_wording(drive: Path, tmp_path: Path):
    report = run_copy(plan_copy(scan(drive).known_folders, tmp_path / "home"))
    line = report_sentence(report)
    assert line.startswith("Copied 3 files")
    assert "home folder" in line


def test_home_folder_reads_user_dirs(tmp_path: Path):
    home = tmp_path / "home"
    cfg = home / ".config"
    cfg.mkdir(parents=True)
    (cfg / "user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Papers"\n')
    # XDG_CONFIG_HOME defaults to ~/.config in the resolver, so this is picked up.
    assert home_folder_for("Documents", home) == home / "Papers"
    assert home_folder_for("Music", home) == home / "Music"  # fallback


def test_copypair_is_frozen():
    pair = CopyPair(kind="Documents", source=Path("/a"), dest=Path("/b"))
    with pytest.raises(Exception):
        pair.kind = "Pictures"  # type: ignore[misc]
