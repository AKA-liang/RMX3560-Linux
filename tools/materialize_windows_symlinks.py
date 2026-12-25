#!/usr/bin/env python3
"""Windows extraction loses symlinks; materialize the missing links as copies.

Only used for local offline kernel build. Archive and destination layout:
  realme-AndroidU-kernel-source-master.tar.gz -> sources/realme-kernel-full
  realme-AndroidU-vendor-source-master.tar.gz -> sources/vendor
"""

from __future__ import annotations

import os
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOBS = [
    (ROOT / "sources" / "realme-AndroidU-vendor-source-master.tar.gz", ROOT / "sources"),
    (ROOT / "sources" / "realme-AndroidU-kernel-source-master.tar.gz", ROOT / "sources" / "realme-kernel-full"),
    (ROOT / "sources" / "mt6895-mainline-6.18-qqcandy.tar.gz", ROOT / "sources" / "mt6895-mainline-6.18"),
]


def main() -> None:
    missing: list[tuple[str, str]] = []
    copied = skipped = cyclic = 0
    for archive, base in JOBS:
        print(f"archive {archive.name} -> {base}")
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar.getmembers():
                if not member.issym():
                    continue
                rel = "/".join(member.name.split("/")[1:])
                dst = (base / rel).resolve()
                if not str(dst).lower().startswith(str(base.resolve()).lower() + os.sep):
                    raise RuntimeError(f"unsafe destination: {dst}")
                if os.path.lexists(dst):
                    skipped += 1
                    continue
                target = (dst.parent / member.linkname).resolve()
                # Some vendor archive members are recursive/self symlinks
                # (e.g. fmradio/Build/<variant> -> ..). Copying them would
                # create an unbounded directory tree, so record and skip them.
                if target == dst or target == dst.parent or target in dst.parents or dst in target.parents:
                    cyclic += 1
                    print(f"  cyclic-skip {rel} -> {member.linkname}")
                    continue
                if not target.exists():
                    missing.append((rel, member.linkname))
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                if target.is_dir():
                    shutil.copytree(target, dst, symlinks=False, dirs_exist_ok=True)
                    print(f"  dir  {rel} <- {member.linkname}")
                else:
                    shutil.copy2(target, dst)
                    print(f"  file {rel} <- {member.linkname}")
                copied += 1
    print(f"materialized={copied} already_present={skipped} cyclic_skipped={cyclic} unresolved={len(missing)}")
    for rel, target in missing:
        print(f"  UNRESOLVED {rel} -> {target}")
    if missing:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
