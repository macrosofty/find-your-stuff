"""KIO, used when the host has it — never a hard dependency.

The copy itself is ours (see `copy.py`); KIO's KDE-native bits are a nicety we
reach for only if they're installed, falling back to the freedesktop opener
otherwise. Today that's "open the folder I copied into" once we're done.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def kio_available() -> bool:
    """Is a KIO client on the host (kioclient / kioclient5)?"""
    return bool(shutil.which("kioclient") or shutil.which("kioclient5"))


def open_folder(path: Path | str) -> bool:
    """Open a folder in the user's file manager. Prefers KIO, falls back to
    xdg-open. Best-effort: returns True if something was launched."""
    path = str(path)
    for argv in (
        ["kioclient", "exec", path],
        ["kioclient5", "exec", path],
        ["xdg-open", path],
    ):
        if shutil.which(argv[0]) is None:
            continue
        try:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False
