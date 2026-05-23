"""Copy the found folders into your home — safely.

The rules, in order:

* **Read the source, only ever write the destination.** Never the other way.
* **Never overwrite.** A file already in your home that looks the same (same
  size) is left alone and counted as skipped. One that differs is copied
  alongside under a "(from old drive)" name, so nothing is lost either way.
* **Best-effort.** A file that won't copy is noted in the report, not fatal.
* **Honest.** The report is the real tally: copied, skipped, renamed, failed.

We do the copy ourselves (file by file) rather than handing the folder to KIO,
because merging *into* an existing home folder and keeping this collision
behaviour is something we want full control over. KIO, when present, is used
for the nicety of opening the result afterwards — see `kio.py`.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .categories import SKIP_DIRS
from .destinations import home_folder_for
from .scan import KnownFolder, human_bytes


@dataclass(frozen=True)
class CopyPair:
    """Copy the contents of `source` into `dest`, merging."""

    kind: str
    source: Path
    dest: Path


@dataclass
class CopyReport:
    copied_files: int = 0
    copied_bytes: int = 0
    skipped_existing: int = 0
    renamed: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    completed: bool = True  # False if cancelled

    @property
    def total_seen(self) -> int:
        return self.copied_files + self.skipped_existing + len(self.failed)


ProgressFn = Callable[[int, int, str], None]  # files_done, bytes_done, current name
CancelFn = Callable[[], bool]


def plan_copy(folders: list[KnownFolder], home: Path | None = None) -> list[CopyPair]:
    """Map each found folder to its home destination, dropping anything unsafe
    (a destination inside its own source, or the source missing)."""
    pairs: list[CopyPair] = []
    for kf in folders:
        source = Path(kf.path)
        if not source.is_dir():
            continue
        dest = home_folder_for(kf.kind, home)
        src_r, dst_r = source.resolve(), dest.resolve()
        if dst_r == src_r or src_r in dst_r.parents or dst_r in src_r.parents:
            # Copying a folder into itself (or its own child/parent) — skip it.
            continue
        pairs.append(CopyPair(kind=kf.kind, source=source, dest=dest))
    return pairs


def _free_name(dest_file: Path) -> Path:
    """A non-colliding path next to dest_file: 'name (from old drive).ext',
    then 'name (from old drive 2).ext', …"""
    stem, suffix = dest_file.stem, dest_file.suffix
    candidate = dest_file.with_name(f"{stem} (from old drive){suffix}")
    n = 2
    while candidate.exists():
        candidate = dest_file.with_name(f"{stem} (from old drive {n}){suffix}")
        n += 1
    return candidate


def run_copy(
    pairs: list[CopyPair],
    *,
    progress: ProgressFn | None = None,
    should_cancel: CancelFn | None = None,
) -> CopyReport:
    """Execute a copy plan, merging each source into its destination."""
    report = CopyReport()

    for pair in pairs:
        for dirpath, dirnames, filenames in os.walk(pair.source):
            dirnames[:] = [
                d for d in dirnames
                if d.lower() not in SKIP_DIRS and not d.startswith(".")
            ]
            if should_cancel and should_cancel():
                report.completed = False
                return report

            rel = Path(dirpath).relative_to(pair.source)
            dest_dir = pair.dest / rel
            for name in filenames:
                if name.startswith("."):
                    continue
                src_file = Path(dirpath) / name
                if src_file.is_symlink() or not src_file.is_file():
                    continue
                try:
                    size = src_file.stat().st_size
                    dest_file = dest_dir / name
                    if dest_file.exists():
                        if dest_file.stat().st_size == size:
                            report.skipped_existing += 1
                            continue
                        dest_file = _free_name(dest_file)
                        report.renamed += 1
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dest_file)
                    report.copied_files += 1
                    report.copied_bytes += size
                except OSError as exc:
                    report.failed.append((str(src_file), str(exc)))
                    continue

                if progress:
                    progress(report.copied_files, report.copied_bytes, name)

    return report


def report_sentence(report: CopyReport) -> str:
    """A dry, friendly summary of how the copy went."""
    if report.copied_files == 0 and report.skipped_existing and not report.failed:
        return "Everything was already in your home folder — nothing to copy."

    bits: list[str] = []
    if report.copied_files:
        files = "file" if report.copied_files == 1 else "files"
        bits.append(
            f"Copied {report.copied_files:,} {files} "
            f"({human_bytes(report.copied_bytes)}) into your home folder."
        )
    if report.skipped_existing:
        bits.append(f"Skipped {report.skipped_existing:,} you already had.")
    if report.renamed:
        kept = "copy" if report.renamed == 1 else "copies"
        bits.append(f"Kept {report.renamed:,} {kept} alongside a file with the same name.")
    if report.failed:
        n = len(report.failed)
        items = "item" if n == 1 else "items"
        bits.append(f"{n:,} {items} wouldn't copy — left them be.")
    if not report.completed:
        bits.append("Stopped early, as you asked.")

    return " ".join(bits) if bits else "Nothing to copy."
