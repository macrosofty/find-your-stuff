"""Find and read browser bookmarks on the source, read-only.

Bookmarks live under a profile's `AppData` (or `.config` / `.mozilla` on a
Linux layout) — folders the file scan deliberately skips — so this does its own
small, targeted probe of the known locations. Two formats:

* **Firefox** — `places.sqlite`, read with SQLite in immutable mode (no locks,
  safe on a copied or read-only file).
* **Chrome / Edge / Chromium** — a `Bookmarks` JSON file (same shape for all).

The migration output is a single Netscape **HTML** file — the format every
browser can import. Pushing bookmarks straight into a running browser's profile
is fiddly and browser-specific; the HTML export always works.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass
from pathlib import Path

from .scan import _user_profiles

_FIREFOX_GLOBS: tuple[str, ...] = (
    "AppData/Roaming/Mozilla/Firefox/Profiles/*/places.sqlite",
    ".mozilla/firefox/*/places.sqlite",
)

# browser label -> where its Bookmarks JSON lives, relative to a profile root.
_CHROMIUM_GLOBS: dict[str, tuple[str, ...]] = {
    "Chrome": (
        "AppData/Local/Google/Chrome/User Data/*/Bookmarks",
        ".config/google-chrome/*/Bookmarks",
    ),
    "Edge": (
        "AppData/Local/Microsoft/Edge/User Data/*/Bookmarks",
        ".config/microsoft-edge/*/Bookmarks",
    ),
    "Chromium": (
        "AppData/Local/Chromium/User Data/*/Bookmarks",
        ".config/chromium/*/Bookmarks",
    ),
}


@dataclass(frozen=True)
class BrowserProfile:
    browser: str  # "Firefox", "Chrome", "Edge", "Chromium"
    kind: str  # "firefox" | "chromium"
    path: Path  # the bookmark source file
    profile_name: str


@dataclass(frozen=True)
class Bookmark:
    title: str
    url: str
    browser: str


def _profile_roots(source: Path) -> list[Path]:
    """Where a person's per-app data might sit: each user profile, and the
    source itself (someone may point straight at a profile or a backup)."""
    roots = _user_profiles(source)
    return [source, *roots] if roots else [source]


def find_browser_profiles(source: Path | str) -> list[BrowserProfile]:
    source = Path(source).expanduser()
    found: list[BrowserProfile] = []
    seen: set[str] = set()

    def add(profile: BrowserProfile) -> None:
        key = str(profile.path)
        if key not in seen:
            seen.add(key)
            found.append(profile)

    for root in _profile_roots(source):
        for pattern in _FIREFOX_GLOBS:
            for match in root.glob(pattern):
                if match.is_file():
                    add(BrowserProfile("Firefox", "firefox", match, match.parent.name))
        for browser, patterns in _CHROMIUM_GLOBS.items():
            for pattern in patterns:
                for match in root.glob(pattern):
                    if match.is_file():
                        add(BrowserProfile(browser, "chromium", match, match.parent.name))
    return found


def _read_firefox(path: Path, browser: str) -> list[Bookmark]:
    # Imported lazily: a Python built without sqlite3 (some minimal builds) just
    # means no Firefox bookmarks, not a crash. Chrome/Edge still work.
    try:
        import sqlite3
    except ImportError:
        return []

    out: list[Bookmark] = []
    uri = f"file:{path}?mode=ro&immutable=1"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return out
    try:
        rows = con.execute(
            "SELECT b.title, p.url FROM moz_bookmarks b "
            "JOIN moz_places p ON b.fk = p.id "
            "WHERE b.type = 1 AND p.url IS NOT NULL"
        ).fetchall()
    except sqlite3.Error:
        return out
    finally:
        con.close()
    for title, url in rows:
        if url and url.startswith(("http://", "https://")):
            out.append(Bookmark(title=title or url, url=url, browser=browser))
    return out


def _read_chromium(path: Path, browser: str) -> list[Bookmark]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out: list[Bookmark] = []

    def walk(node: dict) -> None:
        if node.get("type") == "url" and node.get("url", "").startswith(("http://", "https://")):
            out.append(Bookmark(title=node.get("name") or node["url"], url=node["url"], browser=browser))
        for child in node.get("children", []) or []:
            if isinstance(child, dict):
                walk(child)

    for root in (data.get("roots") or {}).values():
        if isinstance(root, dict):
            walk(root)
    return out


def read_bookmarks(profile: BrowserProfile) -> list[Bookmark]:
    if profile.kind == "firefox":
        return _read_firefox(profile.path, profile.browser)
    return _read_chromium(profile.path, profile.browser)


def collect_bookmarks(source: Path | str) -> list[Bookmark]:
    """All bookmarks across every browser profile on the source, deduplicated
    by URL (first sighting wins), in discovery order."""
    seen: set[str] = set()
    out: list[Bookmark] = []
    for profile in find_browser_profiles(source):
        for bm in read_bookmarks(profile):
            if bm.url not in seen:
                seen.add(bm.url)
                out.append(bm)
    return out


def export_html(bookmarks: list[Bookmark], dest: Path | str) -> int:
    """Write a Netscape bookmark file grouped by browser. Returns the count."""
    dest = Path(dest).expanduser()
    by_browser: dict[str, list[Bookmark]] = {}
    for bm in bookmarks:
        by_browser.setdefault(bm.browser, []).append(bm)

    lines = [
        "<!DOCTYPE NETSCAPE-Bookmark-file-1>",
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
        "<TITLE>Bookmarks</TITLE>",
        "<H1>Bookmarks from your old drive</H1>",
        "<DL><p>",
    ]
    for browser, items in by_browser.items():
        lines.append(f"    <DT><H3>From {html.escape(browser)}</H3>")
        lines.append("    <DL><p>")
        for bm in items:
            href = html.escape(bm.url, quote=True)
            lines.append(f'        <DT><A HREF="{href}">{html.escape(bm.title)}</A>')
        lines.append("    </DL><p>")
    lines.append("</DL><p>")

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(bookmarks)


def bookmarks_summary_sentence(bookmarks: list[Bookmark]) -> str:
    if not bookmarks:
        return "No browser bookmarks here."
    browsers = sorted({bm.browser for bm in bookmarks})
    listed = browsers[0] if len(browsers) == 1 else ", ".join(browsers[:-1]) + " and " + browsers[-1]
    word = "bookmark" if len(bookmarks) == 1 else "bookmarks"
    return f"Found {len(bookmarks):,} {word} ({listed})."
