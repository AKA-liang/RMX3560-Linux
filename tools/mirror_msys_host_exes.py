#!/usr/bin/env python3
"""Give Kbuild 5.10 no-suffix host tool paths when MSYS appends .exe.

Only local build artifacts under scripts/ and usr/ are copied. The source
files are untouched. Run after host tools have been built (make prepare).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

kernel = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "sources" / "realme-kernel-full"
created = 0
for sub in ("scripts", "usr"):
    for exe in (kernel / sub).rglob("*.exe"):
        if "dummy-tools" in exe.parts:
            continue
        target = exe.with_suffix("")
        if not target.exists():
            shutil.copy2(exe, target)
            created += 1
            print(f"mirror {target.relative_to(kernel)}")
print(f"created={created}")
