"""Create, verify, restore and prune backups."""
from __future__ import annotations

import fnmatch
import glob
import hashlib
import json
import os
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

SKIP = ["node_modules", "__pycache__", ".venv", "venv", ".git", ".cache", "*.pyc", ".DS_Store", "Thumbs.db"]
MANIFEST = ".backup-manifest.json"
STAMP = "%Y%m%d-%H%M%S"


class BackupError(Exception):
    pass


@dataclass(frozen=True)
class Backup:
    path: Path
    taken: datetime


def _files(root: Path, skip: list[str], exclude_dir: Path) -> Iterator[Path]:
    ignored = lambda name: any(fnmatch.fnmatch(name, p) for p in skip)
    for folder, dirs, names in os.walk(root):
        here = Path(folder)
        # Editing dirs in place stops os.walk going into them at all.
        dirs[:] = sorted(d for d in dirs if not ignored(d) and (here / d).resolve() != exclude_dir)
        for name in sorted(names):
            if not ignored(name) and not (here / name).is_symlink():
                yield here / name


def _hash(fh) -> str:
    h = hashlib.sha256()
    while chunk := fh.read(1 << 20):
        h.update(chunk)
    return h.hexdigest()


def list_backups(name: str, dest: Path) -> list[Backup]:
    found = []
    for path in dest.glob(f"{glob.escape(name)}_*.zip"):
        try:
            found.append(Backup(path, datetime.strptime(path.stem.removeprefix(f"{name}_"), STAMP)))
        except ValueError:
            continue  # someone else's zip; leave it alone
    return sorted(found, key=lambda b: b.taken)


def read_manifest(path: Path) -> dict[str, str]:
    try:
        with zipfile.ZipFile(path) as z:
            return json.loads(z.read(MANIFEST))
    except (KeyError, zipfile.BadZipFile) as err:
        raise BackupError(f"{path.name} is not a complete backup") from err


def create(src: Path, dest: Path, extra_skip: list[str] = (), now: datetime | None = None) -> Path | None:
    """Write a backup. Returns None when nothing changed since the last one."""
    src, dest = src.resolve(), dest.resolve()
    if not src.is_dir():
        raise BackupError(f"{src} is not a folder")
    dest.mkdir(parents=True, exist_ok=True)

    files = list(_files(src, [*SKIP, *extra_skip], dest))
    if not files:
        raise BackupError("nothing to back up")
    manifest = {}
    for f in files:
        with f.open("rb") as fh:
            manifest[f.relative_to(src).as_posix()] = _hash(fh)

    previous = list_backups(src.name, dest)
    if previous:
        try:
            if read_manifest(previous[-1].path) == manifest:
                return None
        except BackupError:
            pass  # the last one is damaged, so make a new one

    final = dest / f"{src.name}_{(now or datetime.now()).strftime(STAMP)}.zip"
    partial = final.with_suffix(".partial")
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
            for f in files:
                z.write(f, f.relative_to(src).as_posix())
            z.writestr(MANIFEST, json.dumps(manifest))
        bad = verify(partial)
        if bad:
            raise BackupError(f"files changed while being copied: {', '.join(bad[:3])}. Try again")
        partial.rename(final)  # a name ending in .zip always means a finished backup
    finally:
        partial.unlink(missing_ok=True)
    return final


def verify(path: Path) -> list[str]:
    """Names whose contents do not match the hashes taken from the original files."""
    manifest, bad = read_manifest(path), []
    with zipfile.ZipFile(path) as z:
        for name, expected in manifest.items():
            try:
                with z.open(name) as fh:
                    ok = _hash(fh) == expected
            except (KeyError, zipfile.BadZipFile, EOFError):
                ok = False
            if not ok:
                bad.append(name)
    return bad


def restore(path: Path, target: Path) -> int:
    if target.exists() and any(target.iterdir()):
        raise BackupError(f"{target} is not empty; restore into a new folder")
    if bad := verify(path):
        raise BackupError(f"{len(bad)} damaged file(s), first: {bad[0]}")
    manifest = read_manifest(path)
    with zipfile.ZipFile(path) as z:
        for name in manifest:
            if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts:
                raise BackupError(f"unsafe path in archive: {name}")
            z.extract(name, target)
    return len(manifest)


def prune(name: str, dest: Path, keep: int) -> list[Path]:
    """Delete the oldest backups, keeping the newest `keep`."""
    if keep < 1:
        raise BackupError("--keep must be at least 1")
    old = [b.path for b in list_backups(name, dest)[:-keep]]
    for path in old:
        path.unlink()
    return old
