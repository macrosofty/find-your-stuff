"""What counts as a document, a photo, a song, a video.

Two ideas live here:

* **Type categories** — classify a file by its extension. These produce the
  headline counts ("1,240 documents and 3,000 photos").
* **Known folders** — the familiar folder names a person's stuff tends to live
  in (Documents, Pictures, Downloads…). The scanner uses these to find a user's
  profile and to group the preview; the copy step (later) maps each to the
  matching folder in your home.

Both lists are deliberately conservative. Better to miss an exotic format than
to sweep up half the drive and lie about what we found.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Category:
    """A type category: a friendly label, the extensions that belong to it, and
    the folder in your home it copies into."""

    key: str
    label: str
    extensions: frozenset[str]
    # XDG user-dir name (xdg-user-dir DOCUMENTS etc.); the copy step resolves it.
    xdg_dir: str
    folder_hints: tuple[str, ...] = field(default=())


def _ext(*names: str) -> frozenset[str]:
    return frozenset("." + n.lower().lstrip(".") for n in names)


CATEGORIES: tuple[Category, ...] = (
    Category(
        key="documents",
        label="Documents",
        xdg_dir="DOCUMENTS",
        folder_hints=("Documents", "My Documents"),
        extensions=_ext(
            "doc", "docx", "odt", "rtf", "txt", "md",
            "pdf", "epub",
            "xls", "xlsx", "ods", "csv",
            "ppt", "pptx", "odp",
            "pages", "numbers", "key",
        ),
    ),
    Category(
        key="pictures",
        label="Photos",
        xdg_dir="PICTURES",
        folder_hints=("Pictures", "My Pictures", "Photos", "Camera Roll"),
        extensions=_ext(
            "jpg", "jpeg", "png", "gif", "bmp", "tif", "tiff",
            "heic", "heif", "webp", "svg",
            "raw", "cr2", "cr3", "nef", "arw", "dng", "orf", "rw2",
        ),
    ),
    Category(
        key="music",
        label="Music",
        xdg_dir="MUSIC",
        folder_hints=("Music", "My Music"),
        extensions=_ext(
            "mp3", "flac", "wav", "m4a", "aac", "ogg", "oga",
            "opus", "wma", "aiff", "aif",
        ),
    ),
    Category(
        key="videos",
        label="Videos",
        xdg_dir="VIDEOS",
        folder_hints=("Videos", "My Videos", "Movies"),
        extensions=_ext(
            "mp4", "m4v", "mkv", "avi", "mov", "wmv", "flv",
            "webm", "mpg", "mpeg", "3gp",
        ),
    ),
)

# Folder names that are "places, not types": anything inside them is your stuff
# regardless of extension. Recorded as known folders, copied wholesale later.
LOCATION_FOLDERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Downloads", ("Downloads",)),
    ("Desktop", ("Desktop",)),
)

# Folders we never descend into: the operating system's own, app guts, and the
# bins. None of it is "your stuff", and skipping it keeps the scan quick and honest.
SKIP_DIRS: frozenset[str] = frozenset(
    name.lower()
    for name in (
        "Windows", "Windows.old", "WinSxS",
        "Program Files", "Program Files (x86)", "ProgramData",
        "$Recycle.Bin", "$RECYCLE.BIN", "System Volume Information",
        "AppData", "Application Data", "Local Settings",
        "$WinREAgent", "Recovery", "PerfLogs", "MSOCache",
        ".Trash", ".Trash-1000", "lost+found",
        "node_modules", ".git", ".cache", "__pycache__",
    )
)

_EXT_TO_CATEGORY: dict[str, Category] = {
    ext: cat for cat in CATEGORIES for ext in cat.extensions
}


def classify(path: Path | str) -> Category | None:
    """Return the type category for a file by its extension, or None if it's
    not a kind of stuff we recognise."""
    suffix = Path(path).suffix.lower()
    return _EXT_TO_CATEGORY.get(suffix) if suffix else None
