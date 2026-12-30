#!/usr/bin/env python3
"""Build the distributable zips for ModelCheck (free) and ModelCheck Pro.

Run from the modelcheck/ directory:  python tools/package.py
Free edition only (e.g. on a public CI runner without pro/):
    python tools/package.py --free-only --version 0.1.0 --out-dir dist
Outputs: dist/modelcheck-free-v0.1.0.zip, dist/modelcheck-pro-v1.0.0.zip
Never includes the real car model, internal PRICING/PUBLISH docs, caches or reports.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
    "examples/demo-cube/demo_cube.obj",
    "examples/demo-cube/demo_cube.mtl",
    "examples/demo-cube/demo_cube.stl",
    "examples/demo-cube/demo_cube.dxf",
    "examples/demo-cube/spec.json",
    "examples/demo-cube/README.md",
]


def add(zf: zipfile.ZipFile, rel: str, arc: str) -> None:
    src = ROOT / rel
    if not src.is_file():
        raise SystemExit(f"missing file: {rel}")
    zf.write(src, arc)


def build_free(dist: Path, version: str) -> Path:
    dist.mkdir(parents=True, exist_ok=True)
    out = dist / f"modelcheck-free-v{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in FREE_FILES:
            add(zf, rel, f"modelcheck/{rel}")
    return out


def build_pro(dist: Path) -> Path:
    dist.mkdir(parents=True, exist_ok=True)
    out = dist / f"modelcheck-pro-v{PRO_VERSION}.zip"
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build ModelCheck distributable zips")
    parser.add_argument("--free-only", action="store_true", help="build only modelcheck-free-<version>.zip")
    parser.add_argument("--version", default=FREE_VERSION, help=f"free edition version (default: {FREE_VERSION})")
    parser.add_argument("--out-dir", default=str(ROOT / "dist"), help="output directory (default: dist/)")
    args = parser.parse_args(argv)
    version = args.version.strip()
    if not version or any(ch in version for ch in "/\\ :"):
        parser.error("--version must be a plain version string such as 0.1.0")

    dist = Path(args.out_dir)
    dist.mkdir(parents=True, exist_ok=True)
    outputs = [build_free(dist, version)]
    if not args.free_only:
        outputs.append(build_pro(dist))
    for p in outputs:
        try:
            shown = p.resolve().relative_to(ROOT)
        except ValueError:
            shown = p
        print(f"{shown}  {p.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
