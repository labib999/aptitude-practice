"""Backup and atomic-write helpers shared by generation and migration.

No Gemini, no environment loading, no project paths baked in.  All destinations
are supplied by the caller, which makes the helpers easy to test with temporary
directories.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


class BackupError(RuntimeError):
    """Raised when a required backup cannot be created."""


def backup_file(path: Path, backup_dir: Path | None = None) -> Path:
    """Copy *path* byte-for-byte into *backup_dir* without overwriting anything.

    The unique suffix loop and exclusive create mode guarantee that an existing
    backup is never replaced.  If the source is missing or the copy fails, the
    caller must not proceed with the production write.
    """
    source = Path(path)
    if not source.is_file():
        raise BackupError(f"Cannot back up missing file: {source}")

    directory = Path(backup_dir) if backup_dir is not None else source.parent / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    original = source.read_bytes()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for suffix in range(1000):
        extra = "" if suffix == 0 else f"-{suffix}"
        target = directory / f"{source.stem}.{stamp}{extra}{source.suffix}.bak"
        try:
            with target.open("xb") as handle:
                handle.write(original)
            return target
        except FileExistsError:
            continue
    raise BackupError(f"Could not find a free backup name in {directory}")


def write_json_atomic(path: Path, data) -> Path:
    """Write JSON via a sibling temp file and atomic replace (existing behaviour)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    temp.replace(target)
    return target
