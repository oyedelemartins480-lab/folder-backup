"""Command line entry point."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core


def size(path: Path) -> str:
    n = path.stat().st_size / 1024
    return f"{n:.1f} KB" if n < 1024 else f"{n / 1024:.1f} MB"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="folder-backup", description="Versioned zip backups of a folder.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run", help="back up a folder")
    p.add_argument("src", type=Path); p.add_argument("dest", type=Path)
    p.add_argument("--keep", type=int, metavar="N", help="keep only the newest N")
    p.add_argument("--skip", action="append", default=[], metavar="PATTERN", help="also skip these names")
    p = sub.add_parser("list", help="show backups of a folder")
    p.add_argument("src", type=Path); p.add_argument("dest", type=Path)
    p = sub.add_parser("verify", help="check a backup is intact")
    p.add_argument("zip", type=Path)
    p = sub.add_parser("restore", help="unpack a backup into a new folder")
    p.add_argument("zip", type=Path); p.add_argument("target", type=Path)
    a = ap.parse_args(argv)

    try:
        if a.cmd == "run":
            if a.keep is not None and a.keep < 1:
                raise core.BackupError("--keep must be at least 1")
            made = core.create(a.src, a.dest, a.skip)
            if made is None:
                print("No changes since the last backup.")
            else:
                print(f"Saved and verified {made.name} ({size(made)}, {len(core.read_manifest(made))} files)")
            if a.keep:
                for old in core.prune(a.src.resolve().name, a.dest, a.keep):
                    print(f"Removed {old.name}")
        elif a.cmd == "list":
            backups = core.list_backups(a.src.resolve().name, a.dest)
            for b in backups:
                print(f"{b.taken:%d %b %Y %H:%M}  {size(b.path):>9}  {b.path.name}")
            print(f"{len(backups)} backup(s)")
        elif a.cmd == "verify":
            bad = core.verify(a.zip)
            if bad:
                raise core.BackupError(f"{len(bad)} damaged file(s): {', '.join(bad[:5])}")
            print(f"{a.zip.name} is intact.")
        else:
            print(f"Restored {core.restore(a.zip, a.target)} files to {a.target}")
    except (core.BackupError, OSError) as err:
        print(f"folder-backup: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
