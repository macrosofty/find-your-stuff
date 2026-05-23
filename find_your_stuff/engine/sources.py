"""Find the drive someone just plugged in.

Best-effort and root-free: we read /proc/mounts and a little of /sys, surface
the external-looking mounts, and let the GUI offer "Browse a folder…" for
everything we miss. If we find nothing, we say so plainly rather than guessing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Filesystems that never hold a person's stuff — kernel and runtime plumbing.
_PSEUDO_FS: frozenset[str] = frozenset(
    (
        "proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "cgroup", "cgroup2",
        "mqueue", "debugfs", "tracefs", "securityfs", "pstore", "bpf",
        "configfs", "fusectl", "hugetlbfs", "autofs", "binfmt_misc", "ramfs",
        "efivarfs", "overlay", "squashfs", "fuse.portal", "nsfs", "rpc_pipefs",
    )
)

# Where freedesktop auto-mounters drop removable media. A mount here is almost
# always exactly the kind of drive we're looking for.
_REMOVABLE_ROOTS: tuple[str, ...] = ("/run/media/", "/media/", "/mnt/")

# Hints that a partition came from the machine with all the windows, so we know
# to look under Users/ for profiles. Never shown to the user as such.
_FOREIGN_MARKERS: tuple[str, ...] = ("Windows", "Users", "Program Files")


@dataclass(frozen=True)
class Source:
    """A place worth scanning: a mounted volume, or a folder a person picked."""

    mount_point: Path
    device: str = ""
    fstype: str = ""
    label: str = ""
    total_bytes: int = 0
    removable: bool = False
    foreign_layout: bool = False  # looks like it came from elsewhere (Users/, Windows/)

    @property
    def display_name(self) -> str:
        if self.label:
            return self.label
        return self.mount_point.name or str(self.mount_point)


def _unescape_mount(field: str) -> str:
    """/proc/mounts octal-escapes spaces (\\040) and friends. Undo that."""
    out, i = [], 0
    while i < len(field):
        if field[i] == "\\" and field[i + 1 : i + 4].isdigit():
            out.append(chr(int(field[i + 1 : i + 4], 8)))
            i += 4
        else:
            out.append(field[i])
            i += 1
    return "".join(out)


def _device_removable(device: str) -> bool:
    """Best-effort: is /dev/sdX on a disk the kernel flagged removable?"""
    base = os.path.basename(device)
    if not base.startswith(("sd", "nvme", "mmcblk")):
        return False
    # Strip the partition suffix to get the parent block device.
    disk = base.rstrip("0123456789")
    disk = disk[:-1] if disk.endswith("p") and base[:-1].endswith("p") else disk
    flag = Path("/sys/block") / disk / "removable"
    try:
        return flag.read_text().strip() == "1"
    except OSError:
        return False


def _looks_foreign(mount_point: Path) -> bool:
    try:
        names = {p.name.lower() for p in mount_point.iterdir()}
    except OSError:
        return False
    return any(marker.lower() in names for marker in _FOREIGN_MARKERS)


def _total_bytes(mount_point: Path) -> int:
    try:
        st = os.statvfs(mount_point)
        return st.f_blocks * st.f_frsize
    except OSError:
        return 0


def _iter_mounts() -> list[tuple[str, Path, str]]:
    """(device, mount_point, fstype) for every real mount in /proc/mounts."""
    try:
        raw = Path("/proc/mounts").read_text()
    except OSError:
        return []
    mounts = []
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mount_point, fstype = parts[0], _unescape_mount(parts[1]), parts[2]
        if fstype in _PSEUDO_FS or fstype.startswith("fuse.") and fstype != "fuse":
            continue
        mounts.append((device, Path(mount_point), fstype))
    return mounts


def _is_candidate(device: str, mount_point: Path, removable: bool) -> bool:
    mp = str(mount_point)
    if any(mp.startswith(root) for root in _REMOVABLE_ROOTS):
        return True
    # An honest-to-goodness removable block device mounted somewhere unusual.
    return removable and device.startswith("/dev/")


def list_sources() -> list[Source]:
    """Mounted volumes worth offering as a scan source, removable ones first.

    Empty list is a valid, honest answer — nothing external is plugged in.
    """
    sources: list[Source] = []
    for device, mount_point, fstype in _iter_mounts():
        removable = _device_removable(device)
        if not _is_candidate(device, mount_point, removable):
            continue
        sources.append(
            Source(
                mount_point=mount_point,
                device=device,
                fstype=fstype,
                label=mount_point.name,  # auto-mount path basename is the volume label
                total_bytes=_total_bytes(mount_point),
                removable=removable,
                foreign_layout=_looks_foreign(mount_point),
            )
        )
    sources.sort(key=lambda s: (not s.removable, str(s.mount_point)))
    return sources


def source_for_path(path: Path | str) -> Source:
    """Wrap an arbitrary folder (the 'Browse…' case) as a Source."""
    mount_point = Path(path).expanduser()
    return Source(
        mount_point=mount_point,
        label=mount_point.name,
        total_bytes=_total_bytes(mount_point),
        foreign_layout=_looks_foreign(mount_point),
    )
