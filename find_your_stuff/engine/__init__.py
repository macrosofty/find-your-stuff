"""The headless engine: find sources, scan them, classify what's there.

No Qt in here — the engine is importable and testable on its own, and the
GUI sits on top of it. Keep it that way.
"""

from .browsers import (
    Bookmark,
    BrowserProfile,
    bookmarks_summary_sentence,
    collect_bookmarks,
    export_html,
    find_browser_profiles,
    read_bookmarks,
)
from .categories import CATEGORIES, Category, classify
from .copy import CopyPair, CopyReport, plan_copy, report_sentence, run_copy
from .destinations import home_folder_for
from .scan import KnownFolder, ScanResult, human_bytes, scan, summary_sentence
from .sources import Source, list_sources

__all__ = [
    "CATEGORIES",
    "Category",
    "classify",
    "CopyPair",
    "CopyReport",
    "plan_copy",
    "run_copy",
    "report_sentence",
    "home_folder_for",
    "KnownFolder",
    "ScanResult",
    "human_bytes",
    "scan",
    "summary_sentence",
    "Source",
    "list_sources",
    "Bookmark",
    "BrowserProfile",
    "bookmarks_summary_sentence",
    "collect_bookmarks",
    "export_html",
    "find_browser_profiles",
    "read_bookmarks",
]
