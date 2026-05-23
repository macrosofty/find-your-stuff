"""Bookmark tests. The Chrome/Edge path (JSON) runs everywhere. The Firefox
path needs sqlite3, which a minimally-built Python may lack, so those cases
skip cleanly — the engine itself degrades the same way (see browsers.py)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from find_your_stuff.engine.browsers import (
    Bookmark,
    bookmarks_summary_sentence,
    collect_bookmarks,
    export_html,
    find_browser_profiles,
)

HAS_SQLITE = importlib.util.find_spec("_sqlite3") is not None
needs_sqlite = pytest.mark.skipif(not HAS_SQLITE, reason="Python built without sqlite3")


def _make_chrome(user_data_default: Path) -> None:
    user_data_default.mkdir(parents=True, exist_ok=True)
    data = {
        "roots": {
            "bookmark_bar": {
                "type": "folder",
                "children": [
                    {"type": "url", "name": "Example", "url": "https://example.com"},
                    {"type": "url", "name": "Arch", "url": "https://archlinux.org"},
                    {
                        "type": "folder",
                        "name": "Nested",
                        "children": [{"type": "url", "name": "Deep", "url": "https://deep.example"}],
                    },
                    {"type": "url", "name": "JS", "url": "javascript:void(0)"},  # dropped
                ],
            },
            "other": {"type": "folder", "children": []},
        }
    }
    (user_data_default / "Bookmarks").write_text(json.dumps(data), encoding="utf-8")


def _make_firefox(profile_dir: Path) -> None:
    import sqlite3

    profile_dir.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(profile_dir / "places.sqlite")
    con.executescript(
        """
        CREATE TABLE moz_places (id INTEGER PRIMARY KEY, url TEXT);
        CREATE TABLE moz_bookmarks (id INTEGER PRIMARY KEY, type INTEGER,
            fk INTEGER, parent INTEGER, title TEXT);
        INSERT INTO moz_places (id, url) VALUES
            (1,'https://example.com'), (2,'https://kde.org'), (3,'place:recent');
        INSERT INTO moz_bookmarks (type, fk, parent, title) VALUES
            (1,1,0,'Example'), (1,2,0,'KDE'), (2,NULL,0,'A folder'), (1,3,0,'Recent');
        """
    )
    con.commit()
    con.close()


@pytest.fixture
def chrome_drive(tmp_path: Path) -> Path:
    _make_chrome(tmp_path / "Users/Mom/AppData/Local/Google/Chrome/User Data/Default")
    return tmp_path


@pytest.fixture
def both_drive(chrome_drive: Path) -> Path:
    _make_firefox(chrome_drive / "Users/Mom/AppData/Roaming/Mozilla/Firefox/Profiles/abc.default")
    return chrome_drive


# ---- Chrome / JSON path (always) ------------------------------------------

def test_find_chrome(chrome_drive: Path):
    assert [p.browser for p in find_browser_profiles(chrome_drive)] == ["Chrome"]


def test_chrome_bookmarks_filtered_and_nested(chrome_drive: Path):
    urls = sorted(b.url for b in collect_bookmarks(chrome_drive))
    assert urls == ["https://archlinux.org", "https://deep.example", "https://example.com"]


def test_chrome_summary(chrome_drive: Path):
    line = bookmarks_summary_sentence(collect_bookmarks(chrome_drive))
    assert line.startswith("Found 3 bookmarks") and "Chrome" in line


def test_export_html(chrome_drive: Path, tmp_path: Path):
    bms = collect_bookmarks(chrome_drive)
    dest = tmp_path / "out" / "Bookmarks.html"
    assert export_html(bms, dest) == len(bms)
    text = dest.read_text(encoding="utf-8")
    assert "NETSCAPE-Bookmark-file-1" in text
    assert 'HREF="https://archlinux.org"' in text and "From Chrome" in text


def test_no_browsers(tmp_path: Path):
    assert collect_bookmarks(tmp_path) == []
    assert bookmarks_summary_sentence([]) == "No browser bookmarks here."


def test_html_escapes_titles(tmp_path: Path):
    dest = tmp_path / "b.html"
    export_html([Bookmark("A & B <tag>", "https://x.example?a=1&b=2", "Chrome")], dest)
    text = dest.read_text(encoding="utf-8")
    assert "A &amp; B &lt;tag&gt;" in text and "a=1&amp;b=2" in text


# ---- Firefox / sqlite path (skips if no sqlite3) --------------------------

@needs_sqlite
def test_find_both_browsers(both_drive: Path):
    assert sorted(p.browser for p in find_browser_profiles(both_drive)) == ["Chrome", "Firefox"]


@needs_sqlite
def test_dedup_across_browsers(both_drive: Path):
    # example.com is in both browsers but kept once; Firefox place: is dropped.
    urls = sorted(b.url for b in collect_bookmarks(both_drive))
    assert urls == [
        "https://archlinux.org",
        "https://deep.example",
        "https://example.com",
        "https://kde.org",
    ]


@needs_sqlite
def test_summary_both(both_drive: Path):
    line = bookmarks_summary_sentence(collect_bookmarks(both_drive))
    assert line.startswith("Found 4 bookmarks") and "Chrome" in line and "Firefox" in line
