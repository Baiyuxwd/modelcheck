#!/usr/bin/env python3
"""Regression tests for the ModelCheck CI pipeline.

Run locally:
    python tools/test_pipeline.py

Covers: deterministic demo fixture, positive QA run, failing-spec gate,
Markdown summary, free-only zip packaging, and workflow structure.
Zero third-party dependencies; temp files live under build/_test_tmp.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def child_env() -> dict:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run(cmd: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=child_env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )


def require(cond: bool, message: str) -> None:
    if not cond:
        raise AssertionError(message)


def test_fixture_is_deterministic(tmp: Path) -> None:
    out = tmp / "generated"
    result = run([sys.executable, "tools/make_demo_fixture.py", str(out)])
    require(result.returncode == 0, f"generator failed: {result.stdout}\n{result.stderr}")
    committed = ROOT / "examples" / "demo-cube"
    names = sorted(p.name for p in out.iterdir())
    require(names, "generator produced no files")
    for name in names:
        fresh = (out / name).read_bytes()
        saved = (committed / name).read_bytes()
        require(fresh == saved, f"examples/demo-cube/{name} differs from tools/make_demo_fixture.py output")


def test_positive_modelcheck(tmp: Path) -> list[str]:
    out = tmp / "positive"
    cmd = [
        sys.executable,
        "modelcheck.py",
        "examples/demo-cube",
        "--out",
        str(out / "report.html"),
        "--json",
        str(out / "report.json"),
    ]
    result = run(cmd)
    require(result.returncode == 0, f"positive run should exit 0, got {result.returncode}\n{result.stdout}\n{result.stderr}")
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    require(report["tool"] == "ModelCheck", "unexpected tool name")
    require(report["overall"] == "pass", f"expected overall pass, got {report['overall']}")
    require(report["counts"]["fail"] == 0 and report["counts"]["warn"] == 0, f"unexpected counts: {report['counts']}")
    require(report["counts"]["pass"] >= 9, f"expected at least 9 passing checks, got {report['counts']}")
    require(len(report["checks"]) == 9, f"expected 9 checks, got {len(report['checks'])}")
    require((out / "report.html").is_file() and (out / "report.html").stat().st_size > 10_000, "HTML report missing or too small")
    return [str(out), str(out / "report.json")]


def test_negative_spec_gate(tmp: Path) -> None:
    model = tmp / "broken-model"
    shutil.copytree(ROOT / "examples" / "demo-cube", model)
    spec_path = model / "spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["targets"][0]["expected"] = 999.0  # deliberately wrong dimension
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    out = tmp / "negative"
    result = run(
        [
            sys.executable,
            "modelcheck.py",
            str(model),
            "--out",
            str(out / "report.html"),
            "--json",
            str(out / "report.json"),
        ]
    )
    require(result.returncode == 1, f"failing spec should exit 1, got {result.returncode}\n{result.stdout}")
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    require(report["overall"] == "fail", f"expected overall fail, got {report['overall']}")
    failed = {c["id"] for c in report["checks"] if c["status"] == "fail"}
    require("C5" in failed, f"expected C5 to fail, got {failed}")

    summary = run([sys.executable, "tools/ci_summary.py", str(out / "report.json")])
    require(summary.returncode == 0, f"summary should not crash on a failed report: {summary.stderr}")
    require("❌ 未通过" in summary.stdout, "summary must show failure verdict")
    require("C5" in summary.stdout, "summary must list the failing check")


def test_summary_and_package(tmp: Path, positive_out: str, positive_json: str) -> None:
    summary_path = tmp / "summary.md"
    result = run(
        [
            sys.executable,
            "tools/ci_summary.py",
            positive_json,
            "--html",
            str(Path(positive_out) / "report.html"),
            "--out",
            str(summary_path),
        ]
    )
    require(result.returncode == 0, f"summary failed: {result.stderr}")
    text = summary_path.read_text(encoding="utf-8")
    require("✅ 全部通过" in text and "C1" in text and "C9" in text, "summary content incomplete")
    require("demo_cube.obj" in text and "Demo Cube" in text, "summary missing file/project details")

    pkg_dir = tmp / "pkg"
    result = run(
        [
            sys.executable,
            "tools/package.py",
            "--free-only",
            "--version",
            "9.9.9",
            "--out-dir",
            str(pkg_dir),
        ]
    )
    require(result.returncode == 0, f"packaging failed: {result.stdout}\n{result.stderr}")
    zips = sorted(pkg_dir.glob("*.zip"))
    require([z.name for z in zips] == ["modelcheck-free-v9.9.9.zip"], f"unexpected zip output: {zips}")
    with zipfile.ZipFile(zips[0]) as zf:
        names = zf.namelist()
    require("modelcheck/modelcheck.py" in names, "zip missing modelcheck.py")
    require("modelcheck/examples/demo-cube/demo_cube.obj" in names, "zip missing demo fixture")
    require(not any(n.startswith("modelcheck/pro/") for n in names), "free zip must not include pro/")
    require(not any(n.startswith("modelcheck/.github/") for n in names), "zip must not include .github/")


def test_workflows() -> None:
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for needle in (
        "actions/checkout@v4",
        "actions/setup-python@v5",
        "actions/upload-artifact@v4",
        "actions/github-script@v7",
        "tools/run_pipeline.py",
        "GITHUB_STEP_SUMMARY",
        "pull_request",
    ):
        require(needle in ci, f"ci.yml missing {needle!r}")
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    for needle in (
        "actions/checkout@v4",
        "actions/setup-python@v5",
        "tools/run_pipeline.py",
        "--release",
        "gh release create",
        "gh release upload",
        "SHA256SUMS.txt",
        "tags:",
    ):
        require(needle in release, f"release.yml missing {needle!r}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    test_root = ROOT / "build" / "_test_tmp"
    if test_root.exists():
        shutil.rmtree(test_root)
    test_root.mkdir(parents=True, exist_ok=True)
    failed = 0
    checks = 0

    def case(name: str, fn) -> None:
        nonlocal failed, checks
        checks += 1
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001 - report each test failure and continue
            failed += 1
            print(f"[FAIL] {name}: {exc}")
        else:
            print(f"[PASS] {name}")
            return result

    with tempfile.TemporaryDirectory(dir=test_root, prefix="run-") as tmp_name:
        tmp = Path(tmp_name)
        case("fixture is deterministic", lambda: test_fixture_is_deterministic(tmp))
        case("positive run passes all 9 checks", lambda: test_positive_modelcheck(tmp))
        case("wrong spec blocks the pipeline (exit 1)", lambda: test_negative_spec_gate(tmp))
        positive_dir = str(tmp / "positive")
        positive_json = str(tmp / "positive" / "report.json")
        if not (tmp / "positive" / "report.json").is_file():
            tmp_probe = tmp / "probe"
            run([sys.executable, "modelcheck.py", "examples/demo-cube", "--out", str(tmp_probe / "report.html"), "--json", str(tmp_probe / "report.json")])
            positive_dir, positive_json = str(tmp_probe), str(tmp_probe / "report.json")
        case("summary and free-only package", lambda: test_summary_and_package(tmp, positive_dir, positive_json))
        case("workflow files use official actions and gh release", lambda: test_workflows())

    try:
        test_root.rmdir()
    except OSError:
        shutil.rmtree(test_root, ignore_errors=True)
    print(f"\n{checks - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
