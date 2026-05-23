"""Where a found folder lands in your home.

We honour the user's XDG folder choices (parsed from
``~/.config/user-dirs.dirs`` — no subprocess, works the same inside an
AppImage), and fall back to the conventional ``~/Documents`` names when the
file or an entry is missing.
"""

from __future__ import annotations

from pathlib import Path

# KnownFolder.kind -> (XDG user-dir key, conventional fallback folder name).
_KIND_TO_XDG: dict[str, tuple[str, str]] = {
    "Documents": ("DOCUMENTS", "Documents"),
    "Pictures": ("PICTURES", "Pictures"),
    "Music": ("MUSIC", "Music"),
    "Videos": ("VIDEOS", "Videos"),
    "Downloads": ("DOWNLOAD", "Downloads"),
    "Desktop": ("DESKTOP", "Desktop"),
}


def _read_user_dirs(home: Path) -> dict[str, Path]:
    """Parse <home>/.config/user-dirs.dirs into {XDG key: absolute path}."""
    config = home / ".config" / "user-dirs.dirs"
    out: dict[str, Path] = {}
    try:
        text = config.read_text()
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("XDG_") or "=" not in line:
            continue
        key, _, raw = line.partition("=")
        value = raw.strip().strip('"')
        value = value.replace("$HOME", str(home)).replace("${HOME}", str(home))
        # key looks like XDG_DOCUMENTS_DIR -> DOCUMENTS
        short = key.removeprefix("XDG_").removesuffix("_DIR")
        if value:
            out[short] = Path(value)
    return out


def home_folder_for(kind: str, home: Path | None = None) -> Path:
    """The folder in your home that a found folder of this `kind` copies into."""
    home = home or Path.home()
    xdg_key, fallback = _KIND_TO_XDG.get(kind, ("", kind))
    if xdg_key:
        configured = _read_user_dirs(home).get(xdg_key)
        if configured is not None:
            return configured
    return home / fallback
