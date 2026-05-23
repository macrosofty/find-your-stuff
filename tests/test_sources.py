"""Source-detection tests. We can't mount a real drive in CI, so we test the
parsing helpers directly and check the public functions stay well-behaved."""

from __future__ import annotations

from pathlib import Path

from find_your_stuff.engine import list_sources
from find_your_stuff.engine.sources import Source, _unescape_mount, source_for_path


def test_unescape_mount_handles_spaces():
    assert _unescape_mount(r"/run/media/elje/My\040Drive") == "/run/media/elje/My Drive"


def test_unescape_mount_plain():
    assert _unescape_mount("/mnt/data") == "/mnt/data"


def test_list_sources_returns_sources():
    sources = list_sources()
    assert isinstance(sources, list)
    assert all(isinstance(s, Source) for s in sources)


def test_source_for_path(tmp_path: Path):
    src = source_for_path(tmp_path)
    assert src.mount_point == tmp_path
    assert src.display_name == tmp_path.name


def test_foreign_layout_detected(tmp_path: Path):
    (tmp_path / "Users").mkdir()
    (tmp_path / "Windows").mkdir()
    assert source_for_path(tmp_path).foreign_layout is True


def test_display_name_prefers_label():
    src = Source(mount_point=Path("/run/media/elje/abcd"), label="Backup")
    assert src.display_name == "Backup"
