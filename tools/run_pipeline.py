#!/usr/bin/env python3
"""ModelCheck local pipeline — the same steps GitHub Actions runs.

Usage:
    python tools/run_pipeline.py                 # QA demo + regression + summary -> build/
    python tools/run_pipeline.py --out build
    python tools/run_pipeline.py --release       # additionally build dist zip + SHA256SUMS.txt
    python tools/run_pipeline.py --release --version 0.1.0 --dist dist

Steps (kept intentionally small and dependency-free):
  1. ModelCheck 验收：examples/demo-cube -> report.html + report.json（不通过即非零退出）
  2. 回归测试：tools/test_pipeline.py（正例 / 反例 / 摘要 / 打包）
  3. Markdown 摘要：build/summary.md（GitHub Actions 写入 Job Summary、PR 评论、制品）
  4. 可选发布构建：modelcheck-free-v<version>.zip + SHA256SUMS.txt
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def child_env() -> dict:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run(cmd: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=child_env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )


def show(result: subprocess.CompletedProcess) -> None:
    if result.stdout:
        sys.stdout.write(result.stdout if result.stdout.endswith("\n") else result.stdout + "\n")
    if result.stderr:
        sys.stderr.write(result.stderr if result.stderr.endswith("\n") else result.stderr + "\n")


def current_version() -> str:
    result = run([sys.executable, "modelcheck.py", "--version"])
    match = re.search(r"(\d+\.\d+\.\d+)", result.stdout or "")
    if not match:
        raise SystemExit("cannot determine ModelCheck version from modelcheck.py --version")
    return match.group(1)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run the ModelCheck QA / release pipeline locally")
    parser.add_argument("--out", default=str(ROOT / "build"), help="output directory for QA report (default: build/)")
    parser.add_argument("--release", action="store_true", help="also build the free-edition zip and SHA256SUMS.txt")
    parser.add_argument("--version", default="", help="package version for --release (default: modelcheck.py version)")
    parser.add_argument("--dist", default=str(ROOT / "dist"), help="release output directory (default: dist/)")
    args = parser.parse_args(argv)

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report_html = out / "report.html"
    report_json = out / "report.json"
    summary_md = out / "summary.md"
    for stale in (report_html, report_json, summary_md):
        if stale.exists():
            stale.unlink()

    failed: list[str] = []

    print("== [1/4] ModelCheck 验收：examples/demo-cube ==")
    qa = run(
        [
            sys.executable,
            "modelcheck.py",
            "examples/demo-cube",
            "--out",
            str(report_html),
            "--json",
            str(report_json),
        ]
    )
    show(qa)
    if qa.returncode != 0:
        failed.append("modelcheck")
        print(f"::error::ModelCheck exited with code {qa.returncode}")
    if not report_json.is_file():
        print("::error::report.json was not produced")

    print("\n== [2/4] 流水线回归测试：tools/test_pipeline.py ==")
    tests = run([sys.executable, "tools/test_pipeline.py"])
    show(tests)
    if tests.returncode != 0:
        failed.append("regression tests")
        print(f"::error::Regression tests exited with code {tests.returncode}")

    print("\n== [3/4] 生成 Markdown 摘要 ==")
    if report_json.is_file():
        summary = run(
            [
                sys.executable,
                "tools/ci_summary.py",
                str(report_json),
                "--html",
                str(report_html),
                "--out",
                str(summary_md),
            ]
        )
        show(summary)
        if summary.returncode != 0:
            failed.append("summary")
        elif summary_md.is_file():
            sys.stdout.write(summary_md.read_text(encoding="utf-8"))
    else:
        print("skip summary: report.json missing")

    if args.release:
        print("\n== [4/4] 构建免费版 zip 与 SHA256SUMS.txt ==")
        version = args.version.strip() or current_version()
        dist = Path(args.dist).resolve()
        dist.mkdir(parents=True, exist_ok=True)
        package = run(
            [
                sys.executable,
                "tools/package.py",
                "--free-only",
                "--version",
                version,
                "--out-dir",
                str(dist),
            ]
        )
        show(package)
        if package.returncode != 0:
            failed.append("package")
        else:
            zip_path = dist / f"modelcheck-free-v{version}.zip"
            if zip_path.is_file():
                checksum = f"{sha256_file(zip_path)}  {zip_path.name}\n"
                (dist / "SHA256SUMS.txt").write_text(checksum, encoding="utf-8", newline="\n")
                print(f"release: {zip_path}  {zip_path.stat().st_size:,} bytes")
                print(f"sha256: {checksum.strip()}")
            else:
                failed.append("package")
                print(f"::error::missing expected package {zip_path}")
    else:
        print("\n== [4/4] 跳过发布构建（仅当传 --release 时构建 zip）==")

    if failed:
        print("\n流水线结果: ❌ 未通过 — " + ", ".join(failed))
        return 1
    print("\n流水线结果: ✅ 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
