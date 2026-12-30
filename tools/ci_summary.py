#!/usr/bin/env python3
"""Turn a ModelCheck JSON report into a Markdown summary for GitHub Actions.

Usage:
    python tools/ci_summary.py build/report.json --html build/report.html --out build/summary.md

The same file feeds the GitHub Job Summary, the PR sticky comment and the
uploaded artifact, so CI logs and reviewers see identical numbers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

STATUS_ICON = {"pass": "✅", "fail": "❌", "warn": "⚠️", "skip": "⏭️"}
STATUS_TEXT = {"pass": "通过", "fail": "未通过", "warn": "提醒", "skip": "跳过"}


def cell(value) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip() or "—"


def overall_label(report: dict) -> str:
    counts = report.get("counts") or {}
    fails = int(counts.get("fail", 0))
    warns = int(counts.get("warn", 0))
    passes = int(counts.get("pass", 0))
    if fails:
        return "❌ 未通过"
    if warns:
        return "⚠️ 通过（有提醒）"
    if passes:
        return "✅ 全部通过"
    return "ℹ️ 无检查结果"


def build_summary(report: dict, html_name: str | None = None) -> str:
    counts = report.get("counts") or {}
    checks = report.get("checks") or []
    files = report.get("files") or []
    tool = report.get("tool") or "ModelCheck"
    version = report.get("version") or ""
    project = report.get("project") or "(未命名项目)"
    generated = report.get("generated") or ""

    lines: list[str] = []
    lines.append(f"## {tool} 验收摘要：{cell(project)}")
    lines.append("")
    lines.append(f"**总评：{overall_label(report)}**")
    lines.append("")
    lines.append(
        "| 通过 | 未通过 | 提醒 | 跳过 | 版本 | 生成时间 |"
    )
    lines.append("| ---: | ---: | ---: | ---: | --- | --- |")
    lines.append(
        f"| {counts.get('pass', 0)} | {counts.get('fail', 0)} | {counts.get('warn', 0)} | "
        f"{counts.get('skip', 0)} | {cell(tool)} {cell(version)} | {cell(generated)} |"
    )
    lines.append("")

    lines.append("### 检查项")
    lines.append("")
    lines.append("| 编号 | 检查项 | 结果 | 说明 |")
    lines.append("| --- | --- | --- | --- |")
    for check in checks:
        status = str(check.get("status", ""))
        icon = STATUS_ICON.get(status, "•")
        label = STATUS_TEXT.get(status, status or "—")
        lines.append(
            f"| {cell(check.get('id'))} | {cell(check.get('title'))} | {icon} {label} | "
            f"{cell(check.get('summary'))} |"
        )
    lines.append("")

    if files:
        lines.append("### 已解析文件")
        lines.append("")
        lines.append("| 文件 | 格式 | 大小 | 三角面 | 状态 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for item in files:
            lines.append(
                f"| {cell(item.get('name'))} | {cell(item.get('kind'))} | "
                f"{cell(item.get('size_bytes'))} B | {cell(item.get('triangles'))} | "
                f"{cell(item.get('status'))} |"
            )
        lines.append("")

    lines.append(
        "> 报告由 [ModelCheck](https://github.com/Baiyuxwd/modelcheck) 自动生成；"
        "完整 HTML 报告请下载本次工作流的 `modelcheck-qa-report` 制品。"
    )
    if html_name:
        lines.append(f"> 报告文件：`{cell(html_name)}`")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Render ModelCheck JSON report as Markdown")
    parser.add_argument("report", help="path to ModelCheck report.json")
    parser.add_argument("--html", default="", help="HTML report path (only the filename is shown)")
    parser.add_argument("--out", default="", help="write Markdown to this file instead of stdout")
    args = parser.parse_args(argv)

    report_path = Path(args.report)
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ci_summary: failed to read {report_path}: {exc}", file=sys.stderr)
        return 2

    html_name = Path(args.html).name if args.html else None
    text = build_summary(report, html_name)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"summary: {out_path}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
