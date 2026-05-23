"""Walk a source and report what's there, honestly.

The scan is deliberately scoped to a person's *own* stuff: it finds user
profiles (a `Users/` or `home/` layout), prunes the operating-system folders
(see `SKIP_DIRS`), and skips hidden files. It counts by type for the headline
("1,240 documents and 3,000 photos") and records the familiar folders
(Documents, Downloads…) the copy step will work in.

Best-effort throughout: an unreadable folder is noted in `errors`, not fatal.
A scan that finds nothing returns an empty-but-valid result — no pretending.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .categories import CATEGORIES, LOCATION_FOLDERS, SKIP_DIRS, classify

MAX_SAMPLES = 8
MAX_ERRORS = 50

# Profile folders under Users/ that belong to the system, not a person.
_SYSTEM_PROFILES: frozenset[str] = frozenset(
    ("public", "default", "default user", "all users", "defaultuser0")
)

# Friendly singular/plural nouns for the headline sentence.
_NOUNS: dict[str, tuple[str, str]] = {
    "documents": ("document", "documents"),
    "pictures": ("photo", "photos"),
    "music": ("song", "songs"),
    "videos": ("video", "videos"),
}

# Folder name (lowercased) -> the canonical kind we report it as.
_HINT_TO_KIND: dict[str, str] = {}
for _cat in CATEGORIES:
    _canonical = _cat.folder_hints[0] if _cat.folder_hints else _cat.label
    for _h in _cat.folder_hints:
        _HINT_TO_KIND[_h.lower()] = _canonical
for _kind, _hints in LOCATION_FOLDERS:
    for _h in _hints:
        _HINT_TO_KIND[_h.lower()] = _kind


@dataclass
class CategoryCount:
    key: str
    label: str
    count: int = 0
    total_bytes: int = 0
    samples: list[str] = field(default_factory=list)


@dataclass
class KnownFolder:
    """A familiar folder found on the source — the unit the copy step moves."""

    kind: str
    path: str
    file_count: int = 0
    total_bytes: int = 0


@dataclass
class ScanResult:
    source: str
    profiles: list[str] = field(default_factory=list)
    categories: dict[str, CategoryCount] = field(default_factory=dict)
    known_folders: list[KnownFolder] = field(default_factory=list)
    total_files: int = 0
    total_bytes: int = 0
    other_files: int = 0
    errors: list[str] = field(default_factory=list)
    completed: bool = True  # False if the caller cancelled mid-walk

    @property
    def found_anything(self) -> bool:
        return any(c.count for c in self.categories.values())


# Optional hooks the GUI passes in to stay responsive.
ProgressFn = Callable[[int, str], None]
CancelFn = Callable[[], bool]


def _user_profiles(source: Path) -> list[Path]:
    """Profile dirs under a Users/ or home/ layout, system ones removed."""
    for container in ("Users", "home"):
        base = source / container
        if not base.is_dir():
            continue
        try:
            children = sorted(p for p in base.iterdir() if p.is_dir())
        except OSError:
            return []
        return [p for p in children if p.name.lower() not in _SYSTEM_PROFILES]
    return []


def _search_roots(source: Path) -> tuple[list[Path], list[Path]]:
    """Return (roots_to_walk, profiles_found)."""
    profiles = _user_profiles(source)
    return (profiles or [source]), profiles


def _known_folders_under(roots: list[Path]) -> list[tuple[Path, KnownFolder]]:
    found: list[tuple[Path, KnownFolder]] = []
    seen: set[str] = set()
    for root in roots:
        try:
            children = sorted(p for p in root.iterdir() if p.is_dir())
        except OSError:
            continue
        for child in children:
            kind = _HINT_TO_KIND.get(child.name.lower())
            if kind and str(child) not in seen:
                seen.add(str(child))
                found.append((child, KnownFolder(kind=kind, path=str(child))))
    return found


def scan(
    source: Path | str,
    *,
    progress: ProgressFn | None = None,
    should_cancel: CancelFn | None = None,
) -> ScanResult:
    """Scan `source` for a person's documents, photos, music and videos."""
    source = Path(source).expanduser()
    roots, profiles = _search_roots(source)

    result = ScanResult(
        source=str(source),
        profiles=[str(p) for p in profiles],
        categories={c.key: CategoryCount(c.key, c.label) for c in CATEGORIES},
    )
    known = _known_folders_under(roots)
    result.known_folders = [kf for _, kf in known]

    def _record_error(exc: OSError) -> None:
        if len(result.errors) < MAX_ERRORS:
            result.errors.append(str(exc))

    def _enclosing_known(dirpath: str) -> KnownFolder | None:
        d = Path(dirpath)
        for kpath, kf in known:
            if d == kpath or kpath in d.parents:
                return kf
        return None

    files_seen = 0
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root, onerror=_record_error):
            dirnames[:] = [
                d for d in dirnames
                if d.lower() not in SKIP_DIRS and not d.startswith(".")
            ]
            if should_cancel and should_cancel():
                result.completed = False
                return result

            kf = _enclosing_known(dirpath)
            for name in filenames:
                if name.startswith("."):
                    continue
                fpath = os.path.join(dirpath, name)
                if os.path.islink(fpath):
                    continue
                try:
                    if not os.path.isfile(fpath):
                        continue
                    size = os.path.getsize(fpath)
                except OSError as exc:
                    _record_error(exc)
                    continue

                result.total_files += 1
                result.total_bytes += size
                files_seen += 1

                cat = classify(name)
                if cat is not None:
                    cc = result.categories[cat.key]
                    cc.count += 1
                    cc.total_bytes += size
                    if len(cc.samples) < MAX_SAMPLES:
                        cc.samples.append(name)
                else:
                    result.other_files += 1

                if kf is not None:
                    kf.file_count += 1
                    kf.total_bytes += size

                if progress and files_seen % 500 == 0:
                    progress(files_seen, dirpath)

    # Drop known folders that turned out empty — don't offer to copy nothing.
    result.known_folders = [kf for kf in result.known_folders if kf.file_count]
    if progress:
        progress(files_seen, str(source))
    return result


def human_bytes(n: int) -> str:
    """Round bytes to a friendly unit: 12.3 GB, 950 KB, 0 bytes."""
    if n < 1024:
        return f"{n} bytes"
    units = ("KB", "MB", "GB", "TB", "PB")
    size = float(n)
    for unit in units:
        size /= 1024
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
    return f"{size:.1f} {units[-1]}"  # unreachable; keeps type-checkers happy


def summary_sentence(result: ScanResult) -> str:
    """A dry, friendly one-liner: 'Found 1,240 documents and 3,000 photos —
    about 12.3 GB in all.'"""
    parts: list[str] = []
    for cat in CATEGORIES:
        cc = result.categories.get(cat.key)
        if not cc or not cc.count:
            continue
        singular, plural = _NOUNS.get(cat.key, (cat.label.lower(), cat.label.lower()))
        noun = singular if cc.count == 1 else plural
        parts.append(f"{cc.count:,} {noun}")

    if not parts:
        return "Couldn't find documents, photos, music or videos here. Point me at another folder?"

    if len(parts) == 1:
        listed = parts[0]
    else:
        listed = ", ".join(parts[:-1]) + " and " + parts[-1]

    counted = sum(c.total_bytes for c in result.categories.values())
    return f"Found {listed} — about {human_bytes(counted)} in all."
