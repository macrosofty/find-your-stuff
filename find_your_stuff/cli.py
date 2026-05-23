"""`find-your-stuff` — the one command the satellite registry pins.

No arguments opens the window. The `scan` and `sources` subcommands run the
engine headless, so the spine is usable (and scriptable) without a display.
The GUI import is deferred so headless use never needs Qt installed.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .engine import (
    bookmarks_summary_sentence,
    collect_bookmarks,
    export_html,
    human_bytes,
    list_sources,
    plan_copy,
    report_sentence,
    run_copy,
    scan,
    summary_sentence,
)
from .engine.sources import source_for_path


def _cmd_sources(_args: argparse.Namespace) -> int:
    sources = list_sources()
    if not sources:
        print("No drives plugged in that I can see. Plug one in, or scan a folder.")
        return 0
    for s in sources:
        flag = "removable" if s.removable else "fixed"
        size = human_bytes(s.total_bytes) if s.total_bytes else "?"
        print(f"{s.display_name:<24} {s.mount_point}  ({flag}, {size})")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    src = source_for_path(args.path)
    if not src.mount_point.exists():
        print(f"Nothing at {src.mount_point} — is the drive plugged in?", file=sys.stderr)
        return 1

    seen_dirs = {"n": 0}

    def progress(files_seen: int, _current: str) -> None:
        if not args.quiet:
            print(f"\r  …{files_seen:,} files", end="", file=sys.stderr, flush=True)
        seen_dirs["n"] = files_seen

    result = scan(src.mount_point, progress=progress)
    if not args.quiet and seen_dirs["n"]:
        print("", file=sys.stderr)

    print(summary_sentence(result))
    for cat in result.categories.values():
        if cat.count:
            print(f"  {cat.label:<12} {cat.count:>7,}  ({human_bytes(cat.total_bytes)})")
    if result.known_folders:
        print("Folders worth copying:")
        for kf in result.known_folders:
            noun = "file" if kf.file_count == 1 else "files"
            print(f"  {kf.kind:<12} {kf.file_count:>7,} {noun}  {kf.path}")
    if result.errors:
        print(f"({len(result.errors)} item(s) I couldn't read — skipped them.)", file=sys.stderr)
    return 0


def _cmd_copy(args: argparse.Namespace) -> int:
    from pathlib import Path

    src = source_for_path(args.path)
    if not src.mount_point.exists():
        print(f"Nothing at {src.mount_point} — is the drive plugged in?", file=sys.stderr)
        return 1

    result = scan(src.mount_point, should_cancel=None)
    home = Path(args.to).expanduser() if args.to else None
    pairs = plan_copy(result.known_folders, home)
    if not pairs:
        print("Nothing here worth copying.")
        return 0

    print("Plan:")
    for pair in pairs:
        print(f"  {pair.kind:<12} {pair.source}  →  {pair.dest}")
    if args.dry_run:
        return 0

    def progress(files: int, _bytes: int, _name: str) -> None:
        if not args.quiet:
            print(f"\r  …{files:,} copied", end="", file=sys.stderr, flush=True)

    report = run_copy(pairs, progress=progress)
    if not args.quiet and report.copied_files:
        print("", file=sys.stderr)
    print(report_sentence(report))
    return 0


def _cmd_bookmarks(args: argparse.Namespace) -> int:
    from pathlib import Path

    src = source_for_path(args.path)
    if not src.mount_point.exists():
        print(f"Nothing at {src.mount_point} — is the drive plugged in?", file=sys.stderr)
        return 1

    bookmarks = collect_bookmarks(src.mount_point)
    print(bookmarks_summary_sentence(bookmarks))
    if not bookmarks or args.dry_run:
        return 0

    dest = Path(args.to).expanduser() if args.to else Path.home() / "Bookmarks-from-old-drive.html"
    n = export_html(bookmarks, dest)
    print(f"Saved {n:,} to {dest}.")
    return 0


def _cmd_gui(_args: argparse.Namespace) -> int:
    try:
        from .gui.app import run as run_gui
    except ImportError as exc:  # PySide6 missing — be honest, don't crash cryptically.
        print(f"The window needs PySide6, which isn't available: {exc}", file=sys.stderr)
        print("Headless? Try: find-your-stuff scan <folder>", file=sys.stderr)
        return 1
    return run_gui()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="find-your-stuff",
        description="Find the documents, photos, music and bookmarks on the "
        "drive from your old machine, and copy them over.",
    )
    parser.add_argument("--version", action="version", version=f"find-your-stuff {__version__}")
    parser.set_defaults(func=_cmd_gui)

    sub = parser.add_subparsers(title="commands")

    p_scan = sub.add_parser("scan", help="scan a drive or folder and report what's there")
    p_scan.add_argument("path", help="the drive mount point or folder to scan")
    p_scan.add_argument("-q", "--quiet", action="store_true", help="no progress chatter")
    p_scan.set_defaults(func=_cmd_scan)

    p_sources = sub.add_parser("sources", help="list drives worth scanning")
    p_sources.set_defaults(func=_cmd_sources)

    p_copy = sub.add_parser("copy", help="scan, then copy the found folders into your home")
    p_copy.add_argument("path", help="the drive mount point or folder to copy from")
    p_copy.add_argument("--to", metavar="HOME", help="copy into this folder instead of $HOME")
    p_copy.add_argument("--dry-run", action="store_true", help="show the plan, copy nothing")
    p_copy.add_argument("-q", "--quiet", action="store_true", help="no progress chatter")
    p_copy.set_defaults(func=_cmd_copy)

    p_bm = sub.add_parser("bookmarks", help="export browser bookmarks found on a drive to HTML")
    p_bm.add_argument("path", help="the drive mount point or folder to look in")
    p_bm.add_argument("--to", metavar="FILE", help="write to this file instead of ~/Bookmarks-from-old-drive.html")
    p_bm.add_argument("--dry-run", action="store_true", help="report what's there, write nothing")
    p_bm.set_defaults(func=_cmd_bookmarks)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
