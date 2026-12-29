#!/usr/bin/env python3
"""Build the distributable zips for ModelCheck (free) and ModelCheck Pro.

Run from the modelcheck/ directory:  python tools/package.py
Outputs: dist/modelcheck-free-v0.1.0.zip, dist/modelcheck-pro-v1.0.0.zip
Never includes the demo model, internal PRICING/PUBLISH docs, caches or reports.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
FREE_VERSION = "0.1.0"
PRO_VERSION = "1.0.0"

SKIP_DIRS = {"__pycache__", ".git", "dist", "modelcheck-report", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
FREE_FILES = [
    "modelcheck.py",
    "README.md",
    "MIRRORS.md",
    "LICENSE",
    "examples/spec.example.json",
    "examples/su7/spec.json",
    "examples/su7/report.html",
    "examples/su7/report.json",
    "examples/su7/report_preview.png",
]


def add(zf: zipfile.ZipFile, rel: str, arc: str) -> None:
    src = ROOT / rel
    if not src.is_file():
        raise SystemExit(f"missing file: {rel}")
    zf.write(src, arc)


def build_free() -> Path:
    out = DIST / f"modelcheck-free-v{FREE_VERSION}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in FREE_FILES:
            add(zf, rel, f"modelcheck/{rel}")
    return out


def build_pro() -> Path:
    out = DIST / f"modelcheck-pro-v{PRO_VERSION}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in FREE_FILES:
            add(zf, rel, f"modelcheck/{rel}")
        for src in sorted((ROOT / "pro").rglob("*")):
            if not src.is_file():
                continue
            if any(part in SKIP_DIRS for part in src.parts):
                continue
            if src.suffix in SKIP_SUFFIXES:
                continue
            zf.write(src, "modelcheck/" + src.relative_to(ROOT).as_posix())
    return out


def main() -> int:
    DIST.mkdir(exist_ok=True)
    for p in (build_free(), build_pro()):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
