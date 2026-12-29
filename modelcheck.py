#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ModelCheck - automatic acceptance checks for exported 3D deliverables.

Zero third-party dependencies.  Validates the OBJ / STL / DXF exports of one
model (triangle-count consistency, degenerate faces, bounding boxes, DXF units
and layers, material/layer alignment, optional spec targets against a JSON
file) and writes one self-contained HTML report.

Usage:
    python modelcheck.py <dir-or-files> [--spec spec.json] [--out report.html]
"""
from __future__ import annotations

import argparse
import html
import json
import math
import struct
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

__version__ = "0.1.0"

STATUS_LABEL = {"pass": "通过", "fail": "未通过", "warn": "提醒", "skip": "跳过"}

UNIT_NAMES = {
    0: "无单位 (Unitless)",
    1: "英寸 (Inches)",
    2: "英尺 (Feet)",
    3: "英里 (Miles)",
    4: "毫米 (Millimeters)",
    5: "厘米 (Centimeters)",
    6: "米 (Meters)",
    7: "千米 (Kilometers)",
    8: "微英寸 (Microinches)",
    9: "密耳 (Mils)",
    10: "码 (Yards)",
    11: "埃 (Angstroms)",
    12: "纳米 (Nanometers)",
    13: "微米 (Microns)",
    14: "分米 (Decimeters)",
}


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def esc(value) -> str:
    return html.escape(str(value), quote=True)


def fmt_num(value, nd: int = 3) -> str:
    if value is None:
        return "-"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.{nd}f}"


def fmt_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{n} B"


def tri_area(a, b, c) -> float:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    cx = uy * vz - uz * vy
    cy = uz * vx - ux * vz
    cz = ux * vy - uy * vx
    return 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)


def _bbox_dict(lo, hi) -> dict:
    return {
        "min": [float(v) for v in lo],
        "max": [float(v) for v in hi],
        "size": [float(hi[i] - lo[i]) for i in range(3)],
    }


def _update_bounds(lo, hi, point) -> None:
    for i in range(3):
        v = point[i]
        if v < lo[i]:
            lo[i] = v
        if v > hi[i]:
            hi[i] = v


# --------------------------------------------------------------------------- #
# parsers
# --------------------------------------------------------------------------- #
def parse_obj(path: Path, eps: float, tiny_eps: float) -> dict:
    verts: list[tuple[float, float, float]] = []
    lo = [math.inf, math.inf, math.inf]
    hi = [-math.inf, -math.inf, -math.inf]
    mat_counts: Counter[str] = Counter()
    mtl_names: list[str] = []
    current_mat = "(none)"
    triangles = degenerate = tiny = 0
    bad_faces = 0
    current_group = ""

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s or s[0] == "#":
                continue
            parts = s.split()
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                try:
                    verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    bad_faces += 1
            elif tag == "usemtl":
                current_mat = " ".join(parts[1:]) or "(none)"
            elif tag == "o" or tag == "g":
                current_group = " ".join(parts[1:])
            elif tag == "mtllib":
                mtl_names.extend(parts[1:])
            elif tag == "f" and len(parts) >= 4:
                idxs: list[int] = []
                for tok in parts[1:]:
                    raw = tok.split("/")[0]
                    if not raw:
                        continue
                    try:
                        i = int(raw)
                    except ValueError:
                        continue
                    if i < 0:
                        i = len(verts) + i
                    else:
                        i -= 1
                    if 0 <= i < len(verts):
                        idxs.append(i)
                if len(idxs) < 3:
                    bad_faces += 1
                    continue
                for k in range(1, len(idxs) - 1):
                    a, b, c = verts[idxs[0]], verts[idxs[k]], verts[idxs[k + 1]]
                    _update_bounds(lo, hi, a)
                    _update_bounds(lo, hi, b)
                    _update_bounds(lo, hi, c)
                    area = tri_area(a, b, c)
                    triangles += 1
                    mat_counts[current_mat] += 1
                    if area < eps:
                        degenerate += 1
                    if area < tiny_eps:
                        tiny += 1

    # --- sibling MTL definitions ------------------------------------------
    candidates: list[Path] = []
    for name in mtl_names:
        candidates.append(path.parent / name)
    candidates.append(path.with_suffix(".mtl"))
    defined: set[str] = set()
    mtl_files: list[Path] = []
    for cand in candidates:
        if cand.is_file() and cand not in mtl_files:
            mtl_files.append(cand)
            try:
                with cand.open("r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        s = line.strip()
                        if s.startswith("newmtl "):
                            defined.add(s.split(None, 1)[1].strip())
            except OSError:
                pass

    if triangles == 0:
        bbox = {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0], "size": [0.0, 0.0, 0.0]}
    else:
        bbox = _bbox_dict(lo, hi)

    return {
        "kind": "OBJ",
        "path": path,
        "size_bytes": path.stat().st_size,
        "ok": True,
        "error": None,
        "triangles": triangles,
        "degenerate": degenerate,
        "tiny": tiny,
        "bad_faces": bad_faces,
        "bbox": bbox,
        "materials": sorted(mat_counts),
        "material_triangles": dict(mat_counts),
        "defined_materials": sorted(defined),
        "mtl_files": [str(p) for p in mtl_files],
        "unused_defined": sorted(defined - set(mat_counts)),
        "groups": current_group,
    }


def parse_stl(path: Path, eps: float, tiny_eps: float) -> dict:
    data = path.read_bytes()
    lo = [math.inf, math.inf, math.inf]
    hi = [-math.inf, -math.inf, -math.inf]
    triangles = degenerate = tiny = 0
    fmt = "ascii"
    header_text = ""

    binary = False
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if count > 0 and 84 + 50 * count == len(data):
            binary = True

    if binary:
        fmt = "binary"
        header_text = data[:80].split(b"\x00")[0].decode("utf-8", "replace").strip()
        view = memoryview(data)[84:]
        for rec in struct.iter_unpack("<12fH", view):
            v0 = (rec[3], rec[4], rec[5])
            v1 = (rec[6], rec[7], rec[8])
            v2 = (rec[9], rec[10], rec[11])
            _update_bounds(lo, hi, v0)
            _update_bounds(lo, hi, v1)
            _update_bounds(lo, hi, v2)
            triangles += 1
            area = tri_area(v0, v1, v2)
            if area < eps:
                degenerate += 1
            if area < tiny_eps:
                tiny += 1
    else:
        text = data.decode("utf-8", "replace")
        buf: list[tuple[float, float, float]] = []
        for line in text.splitlines():
            parts = line.strip().split()
            if len(parts) >= 4 and parts[0].lower() == "vertex":
                try:
                    buf.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
                if len(buf) == 3:
                    v0, v1, v2 = buf
                    _update_bounds(lo, hi, v0)
                    _update_bounds(lo, hi, v1)
                    _update_bounds(lo, hi, v2)
                    triangles += 1
                    area = tri_area(v0, v1, v2)
                    if area < eps:
                        degenerate += 1
                    if area < tiny_eps:
                        tiny += 1
                    buf = []

    if triangles == 0:
        bbox = {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0], "size": [0.0, 0.0, 0.0]}
    else:
        bbox = _bbox_dict(lo, hi)

    return {
        "kind": "STL",
        "path": path,
        "size_bytes": path.stat().st_size,
        "ok": True,
        "error": None,
        "format": fmt,
        "header": header_text,
        "triangles": triangles,
        "degenerate": degenerate,
        "tiny": tiny,
        "bbox": bbox,
    }


def parse_dxf(path: Path, eps: float, tiny_eps: float) -> dict:
    lo = [math.inf, math.inf, math.inf]
    hi = [-math.inf, -math.inf, -math.inf]

    section: str | None = None
    expecting_name = False
    header_var: str | None = None
    dxf_version = ""
    units: int | None = None
    layers_defined: list[str] = []
    layer_def_open = False
    entity_types: Counter[str] = Counter()
    layers_used: Counter[str] = Counter()
    faces = bad_faces = triangles = degenerate = tiny = 0
    face: dict | None = None

    def finish_face(rec: dict) -> None:
        nonlocal faces, bad_faces, triangles, degenerate, tiny
        faces += 1
        n = min(len(rec["x"]), len(rec["y"]), len(rec["z"]))
        if n < 3 or n > 4 or len(rec["x"]) < 3:
            bad_faces += 1
            return
        pts = [(rec["x"][i], rec["y"][i], rec["z"][i]) for i in range(n)]
        for p in pts:
            _update_bounds(lo, hi, p)
        if rec["layer"] is not None:
            layers_used[rec["layer"]] += 1
        if n == 3 or pts[3] == pts[2]:
            tris = [(pts[0], pts[1], pts[2])]
        else:
            tris = [(pts[0], pts[1], pts[2]), (pts[0], pts[2], pts[3])]
        for a, b, c in tris:
            triangles += 1
            area = tri_area(a, b, c)
            if area < eps:
                degenerate += 1
            if area < tiny_eps:
                tiny += 1

    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        readline = fh.readline
        while True:
            code_s = readline()
            if not code_s:
                break
            val_s = readline()
            if not val_s:
                break
            try:
                code = int(code_s)
            except ValueError:
                continue
            val = val_s.strip()

            if code == 0:
                if face is not None:
                    finish_face(face)
                    face = None
                if val == "SECTION":
                    expecting_name = True
                    continue
                if val == "ENDSEC":
                    section = None
                    continue
                if section == "TABLES":
                    layer_def_open = val == "LAYER"
                elif section == "ENTITIES":
                    entity_types[val] += 1
                    if val == "3DFACE":
                        face = {"x": {}, "y": {}, "z": {}, "layer": None}
                continue

            if expecting_name:
                if code == 2:
                    section = val
                    expecting_name = False
                    header_var = None
                continue

            if section == "HEADER":
                if code == 9:
                    header_var = val
                elif header_var == "$ACADVER" and code == 1:
                    dxf_version = val
                elif header_var == "$INSUNITS" and code == 70:
                    try:
                        units = int(val)
                    except ValueError:
                        units = None
            elif section == "TABLES":
                if layer_def_open and code == 2:
                    layers_defined.append(val)
                    layer_def_open = False
            elif section == "ENTITIES":
                if face is not None:
                    if code == 8:
                        face["layer"] = val
                    elif 10 <= code <= 13:
                        try:
                            face["x"][code - 10] = float(val)
                        except ValueError:
                            pass
                    elif 20 <= code <= 23:
                        try:
                            face["y"][code - 20] = float(val)
                        except ValueError:
                            pass
                    elif 30 <= code <= 33:
                        try:
                            face["z"][code - 30] = float(val)
                        except ValueError:
                            pass

    if face is not None:
        finish_face(face)

    if triangles == 0:
        bbox = {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0], "size": [0.0, 0.0, 0.0]}
    else:
        bbox = _bbox_dict(lo, hi)

    return {
        "kind": "DXF",
        "path": path,
        "size_bytes": path.stat().st_size,
        "ok": True,
        "error": None,
        "faces": faces,
        "bad_faces": bad_faces,
        "triangles": triangles,
        "degenerate": degenerate,
        "tiny": tiny,
        "bbox": bbox,
        "materials": sorted(layers_used),
        "material_triangles": dict(layers_used),
        "layers_defined": layers_defined,
        "entity_types": dict(entity_types),
        "units": units,
        "version": dxf_version,
    }


# --------------------------------------------------------------------------- #
# discovery / spec
# --------------------------------------------------------------------------- #
def discover(paths: list[str]) -> tuple[dict[str, Path], Path]:
    found: dict[str, list[Path]] = {"OBJ": [], "STL": [], "DXF": []}
    roots: list[Path] = []
    exts = {".obj": "OBJ", ".stl": "STL", ".dxf": "DXF"}
    for raw in paths:
        p = Path(raw).expanduser()
        if not p.exists():
            raise SystemExit(f"找不到路径: {p}")
        if p.is_dir():
            roots.append(p)
            for f in sorted(p.iterdir()):
                if f.is_file() and f.suffix.lower() in exts:
                    found[exts[f.suffix.lower()]].append(f)
        elif p.is_file():
            roots.append(p.parent)
            if p.suffix.lower() in exts:
                found[exts[p.suffix.lower()]].append(p)
            else:
                raise SystemExit(f"不支持的文件类型: {p.name}（支持 .obj / .stl / .dxf）")
    selected: dict[str, Path] = {}
    for kind, items in found.items():
        if len(items) > 1:
            names = ", ".join(x.name for x in items)
            raise SystemExit(
                f"目录里发现多个 {kind} 文件（{names}）。请只保留一个，或把它们分别放进子目录后再运行。"
            )
        if items:
            selected[kind] = items[0]
    root = roots[0] if roots else Path.cwd()
    return selected, root


def load_spec(spec_arg: str | None, root: Path | None = None) -> dict:
    if spec_arg:
        sp = Path(spec_arg).expanduser()
        if not sp.is_file():
            raise SystemExit(f"找不到规格文件: {sp}")
        try:
            return json.loads(sp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"规格文件不是合法 JSON: {sp} ({exc})")
    if root is not None:
        auto = root / "spec.json"
        if auto.is_file():
            try:
                return json.loads(auto.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"规格文件不是合法 JSON: {auto} ({exc})")
    return {}


# --------------------------------------------------------------------------- #
# checks
# --------------------------------------------------------------------------- #
def _ref_format(parsed: dict) -> dict | None:
    for kind in ("OBJ", "STL", "DXF"):
        if kind in parsed and parsed[kind].get("ok"):
            return parsed[kind]
    return None


def _metric_value(metric: str, parsed: dict):
    ref = _ref_format(parsed)
    if ref is None:
        return None
    if metric == "triangles":
        return ref["triangles"]
    if metric == "degenerate_faces":
        return sum(r["degenerate"] for r in parsed.values() if r.get("ok"))
    if metric == "tiny_faces":
        return sum(r["tiny"] for r in parsed.values() if r.get("ok"))
    if metric == "materials":
        obj = parsed.get("OBJ")
        if obj and obj.get("ok"):
            return len(obj.get("material_triangles", {}))
        dxf = parsed.get("DXF")
        if dxf and dxf.get("ok"):
            return len(dxf.get("materials", []))
        return None
    if metric == "layers":
        dxf = parsed.get("DXF")
        return len(dxf.get("materials", [])) if dxf and dxf.get("ok") else None
    if metric.startswith("bbox."):
        parts = metric.split(".")
        if len(parts) == 3 and parts[1] in ("min", "max", "size") and parts[2] in ("x", "y", "z"):
            axis = "xyz".index(parts[2])
            return ref["bbox"][parts[1]][axis]
    return None


def build_checks(parsed: dict, spec: dict, tol: float, eps: float, tiny_eps: float) -> list[dict]:
    checks: list[dict] = []
    ok_formats = [k for k, r in parsed.items() if r.get("ok")]

    # C1 parse ---------------------------------------------------------------
    parse_rows: list[tuple[str, str]] = []
    parse_fail: list[str] = []
    for kind in ("OBJ", "STL", "DXF"):
        r = parsed.get(kind)
        if r is None:
            continue
        if r.get("ok"):
            parse_rows.append((f"{kind} · {r['path'].name}", f"解析成功 · {fmt_size(r['size_bytes'])}"))
        else:
            parse_fail.append(f"{kind}: {r.get('error')}")
    checks.append(
        {
            "id": "C1",
            "title": "文件可解析",
            "status": "fail" if parse_fail else "pass",
            "summary": "所有找到的导出文件均解析成功。"
            if not parse_fail
            else "以下文件无法解析：" + "；".join(parse_fail),
            "rows": parse_rows,
        }
    )

    # C2 triangle count consistency -----------------------------------------
    counts = {k: parsed[k]["triangles"] for k in ok_formats}
    if len(counts) >= 2:
        same = len(set(counts.values())) == 1
        checks.append(
            {
                "id": "C2",
                "title": "三角面数一致",
                "status": "pass" if same else "fail",
                "summary": "各格式三角面数一致。" if same
                else "各格式三角面数不一致，说明导出过程丢了或多出了面。",
                "rows": [(k, fmt_num(v)) for k, v in counts.items()],
            }
        )
    elif len(counts) == 1:
        checks.append(
            {
                "id": "C2",
                "title": "三角面数一致",
                "status": "warn",
                "summary": "只找到一种格式，无法做跨格式比对。",
                "rows": [(k, fmt_num(v)) for k, v in counts.items()],
            }
        )

    # C3 degenerate / tiny faces --------------------------------------------
    degen_rows = []
    any_degen = False
    any_tiny = False
    for k in ok_formats:
        r = parsed[k]
        degen_rows.append(
            (k, f"退化面 {r['degenerate']} · 微面 {r['tiny']} · 共 {fmt_num(r['triangles'])} 个三角面")
        )
        any_degen = any_degen or r["degenerate"] > 0
        any_tiny = any_tiny or r["tiny"] > 0
    if any_degen:
        status = "fail"
        summary = f"存在面积小于 {eps:g} 的退化三角面，送打印 / 导入 CAD 前应修复。"
    elif any_tiny:
        status = "warn"
        summary = f"没有退化面，但存在面积小于 {tiny_eps:g} 的微面，建议抽查是否需要清理。"
    else:
        status = "pass"
        summary = f"所有格式的退化面与微面均为 0（阈值 {eps:g} / {tiny_eps:g} 单位²）。"
    checks.append(
        {"id": "C3", "title": "几何健康（退化面 / 微面）", "status": status, "summary": summary, "rows": degen_rows}
    )

    # C4 bbox consistency ---------------------------------------------------
    def fmt_bbox(bb: dict) -> str:
        s = bb["size"]
        return f"{s[0]:,.2f} × {s[1]:,.2f} × {s[2]:,.2f}"

    if len(ok_formats) >= 2:
        ref = _ref_format(parsed)
        max_delta = 0.0
        for k in ok_formats:
            other = parsed[k]["bbox"]
            for field in ("min", "max"):
                for i in range(3):
                    max_delta = max(max_delta, abs(other[field][i] - ref["bbox"][field][i]))
        ok = max_delta <= tol
        rows = [(k, f"{fmt_bbox(parsed[k]['bbox'])}") for k in ok_formats]
        checks.append(
            {
                "id": "C4",
                "title": "包围盒一致",
                "status": "pass" if ok else "fail",
                "summary": f"各格式包围盒最大坐标偏差 {max_delta:.4f}（容差 {tol:g}）。"
                if ok
                else f"各格式包围盒不一致：最大坐标偏差 {max_delta:.4f}，超过容差 {tol:g}。",
                "rows": rows,
            }
        )
    elif len(ok_formats) == 1:
        checks.append(
            {
                "id": "C4",
                "title": "包围盒一致",
                "status": "skip",
                "summary": "只有一种格式，跳过包围盒交叉比对。",
            }
        )

    # C5 spec targets -------------------------------------------------------
    targets = spec.get("targets") or []
    if targets:
        trows: list[list] = []
        target_fail = 0
        for t in targets:
            label = str(t.get("label", t.get("metric", "?")))
            metric = str(t.get("metric", ""))
            expected = t.get("expected")
            actual = _metric_value(metric, parsed)
            t_tol = t.get("tol")
            if actual is None:
                trows.append(
                    [label, fmt_num(expected), "-", "-", "-", {"text": "无法获取", "cls": "bad"}]
                )
                target_fail += 1
                continue
            if t_tol is None:
                t_tol = 0 if metric in ("triangles", "materials", "layers", "degenerate_faces", "tiny_faces") else 0.5
            delta = float(actual) - float(expected) if isinstance(expected, (int, float)) else float("nan")
            ok = isinstance(expected, (int, float)) and abs(delta) <= float(t_tol)
            if not ok:
                target_fail += 1
            trows.append(
                [
                    label,
                    fmt_num(expected),
                    fmt_num(actual),
                    f"{delta:+.3f}" if not math.isnan(delta) else "-",
                    f"±{t_tol:g}",
                    {"text": "通过" if ok else "未通过", "cls": "good" if ok else "bad"},
                ]
            )
        checks.append(
            {
                "id": "C5",
                "title": "规格目标（spec.json）",
                "status": "pass" if target_fail == 0 else "fail",
                "summary": "全部规格目标均在容差内。"
                if target_fail == 0
                else f"{target_fail} 项规格目标未通过，请核对导出前的建模数据。",
                "table": {
                    "headers": ["指标", "期望", "实测", "偏差", "容差", "结果"],
                    "rows": trows,
                },
            }
        )

    # C6 DXF units / version ------------------------------------------------
    dxf = parsed.get("DXF")
    if dxf and dxf.get("ok"):
        want_units = int(spec.get("dxf_units", 4))
        got_units = dxf.get("units")
        if got_units is None:
            ustatus = "warn"
            usummary = "DXF 没有声明 $INSUNITS，无法确认单位。"
        elif got_units == want_units:
            ustatus = "pass"
            usummary = f"DXF 单位为 {UNIT_NAMES.get(got_units, got_units)}，符合预期。"
        else:
            ustatus = "fail"
            usummary = (
                f"DXF 单位为 {UNIT_NAMES.get(got_units, got_units)}，"
                f"但期望 {UNIT_NAMES.get(want_units, want_units)}。"
            )
        checks.append(
            {
                "id": "C6",
                "title": "DXF 单位与版本",
                "status": ustatus,
                "summary": usummary,
                "rows": [
                    ("$INSUNITS", f"{got_units} ({UNIT_NAMES.get(got_units, '未声明')})"),
                    ("$ACADVER", dxf.get("version") or "未声明"),
                ],
            }
        )

        # C7 DXF entity integrity -------------------------------------------
        other_entities = {k: v for k, v in dxf.get("entity_types", {}).items() if k != "3DFACE"}
        if dxf.get("bad_faces", 0) > 0:
            estatus = "fail"
            esummary = f"{dxf['bad_faces']} 个 3DFACE 顶点不全（不是 3 或 4 个顶点），实体不可用。"
        elif other_entities:
            estatus = "warn"
            esummary = "DXF 中存在 3DFACE 以外的实体：" + ", ".join(f"{k}×{v}" for k, v in other_entities.items())
        else:
            estatus = "pass"
            esummary = "DXF 中只包含 3DFACE 实体，且每个面顶点完整。"
        checks.append(
            {
                "id": "C7",
                "title": "DXF 实体完整性",
                "status": estatus,
                "summary": esummary,
                "rows": [
                    ("3DFACE 面数", f"{dxf['faces']:,}"),
                    ("转换为三角面", f"{dxf['triangles']:,}"),
                    ("其他实体", ", ".join(f"{k}×{v}" for k, v in other_entities.items()) or "无"),
                ],
            }
        )

    # C8 material / layer alignment -----------------------------------------
    obj = parsed.get("OBJ")
    if obj and obj.get("ok") and dxf and dxf.get("ok"):
        prefix = spec.get("layer_prefix")
        obj_mats = obj["materials"]
        dxf_layers = dxf["materials"]
        rows = [
            ("OBJ 使用的材质", f"{len(obj_mats)} 个"),
            ("DXF 使用的图层", f"{len(dxf_layers)} 个"),
        ]
        if prefix:
            expected_layers = {prefix + m.upper() for m in obj_mats}
            actual_layers = set(dxf_layers)
            missing = sorted(expected_layers - actual_layers)
            extra = sorted(actual_layers - expected_layers)
            ok = not missing and not extra
            if not ok:
                if missing:
                    rows.append(("缺少图层", ", ".join(missing[:8]) + (" …" if len(missing) > 8 else "")))
                if extra:
                    rows.append(("多出图层", ", ".join(extra[:8]) + (" …" if len(extra) > 8 else "")))
            summary = (
                f"OBJ 的 {len(obj_mats)} 个材质与 DXF 的 {len(dxf_layers)} 个图层按前缀 “{prefix}” 一一对应。"
                if ok
                else "材质与 DXF 图层不能一一对应（按前缀 “" + str(prefix) + "” 映射）。"
            )
            status = "pass" if ok else "fail"
        else:
            ok = len(obj_mats) == len(dxf_layers)
            status = "pass" if ok else "warn"
            summary = (
                f"OBJ 材质数（{len(obj_mats)}）与 DXF 图层数（{len(dxf_layers)}）相等。"
                if ok
                else "OBJ 材质数与 DXF 图层数不同；如果命名不完全一致属于正常，可在 spec.json 里配置 layer_prefix 做精确校验。"
            )
        checks.append(
            {"id": "C8", "title": "材质 / 图层对齐", "status": status, "summary": summary, "rows": rows}
        )

    # C9 OBJ material definitions -------------------------------------------
    if obj and obj.get("ok"):
        if not obj.get("mtl_files"):
            checks.append(
                {
                    "id": "C9",
                    "title": "OBJ 材质定义",
                    "status": "skip",
                    "summary": "未找到同名或 mtllib 声明的 .mtl 文件，跳过材质定义检查。",
                }
            )
        else:
            defined = set(obj.get("defined_materials", []))
            used = set(obj.get("materials", []))
            undefined = sorted(m for m in used if m not in defined and m != "(none)")
            unused = sorted(defined - used)
            rows = [
                ("MTL 文件", ", ".join(Path(p).name for p in obj["mtl_files"])),
                ("MTL 定义材质数", f"{len(defined)}"),
                ("OBJ 使用材质数", f"{len(used)}"),
            ]
            if undefined:
                rows.append(("未定义但被引用", ", ".join(undefined[:8]) + (" …" if len(undefined) > 8 else "")))
            if unused:
                rows.append(("已定义未使用", ", ".join(unused[:8]) + (" …" if len(unused) > 8 else "")))
            checks.append(
                {
                    "id": "C9",
                    "title": "OBJ 材质定义完整",
                    "status": "fail" if undefined else "pass",
                    "summary": "OBJ 引用的材质全部在 MTL 中有定义。"
                    if not undefined
                    else f"{len(undefined)} 个材质被 OBJ 引用但未在 MTL 中定义。",
                    "rows": rows,
                }
            )

    return checks


# --------------------------------------------------------------------------- #
# report rendering
# --------------------------------------------------------------------------- #
CSS = """
:root { --bg:#f2f4f8; --card:#ffffff; --text:#111827; --muted:#6b7280; --line:#e5e7eb;
        --accent:#2563eb; --pass:#15803d; --pass-bg:#e7f7ee; --fail:#b91c1c; --fail-bg:#fdecec;
        --warn:#b45309; --warn-bg:#fef3c7; --skip:#4b5563; --skip-bg:#eef0f3; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--text); line-height:1.55;
       font-family:-apple-system,"Segoe UI","Microsoft YaHei","PingFang SC",sans-serif; }
.wrap { max-width:1080px; margin:0 auto; padding:32px 20px 48px; }
.top { display:flex; justify-content:space-between; align-items:flex-start; gap:20px; margin-bottom:22px; }
.brand { display:flex; gap:14px; align-items:center; }
.logo { width:46px; height:46px; border-radius:12px; background:linear-gradient(135deg,#2563eb,#1e40af);
        color:#fff; display:flex; align-items:center; justify-content:center; font-weight:800; letter-spacing:.5px; }
h1 { font-size:22px; margin:0; letter-spacing:.2px; }
.sub { color:var(--muted); font-size:14px; margin-top:2px; }
.meta { color:var(--muted); font-size:12px; text-align:right; white-space:nowrap; }
.verdict { border-radius:14px; padding:20px 24px; margin-bottom:18px; border:1px solid transparent; }
.verdict.pass { background:#e9f9f0; border-color:#b7e4cb; }
.verdict.fail { background:#fdeeee; border-color:#f3c0c0; }
.verdict-main { font-size:26px; font-weight:800; letter-spacing:1px; }
.verdict.pass .verdict-main { color:var(--pass); }
.verdict.fail .verdict-main { color:var(--fail); }
.verdict-sub { font-size:13px; color:#374151; margin-top:4px; }
.cards { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:26px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
.card .label { font-size:12px; color:var(--muted); }
.card .value { font-size:19px; font-weight:700; margin-top:2px; word-break:break-word; }
.card .unit { font-size:12px; color:var(--muted); font-weight:400; margin-left:3px; }
h2 { font-size:16px; margin:26px 0 10px; }
.checks { display:flex; flex-direction:column; gap:10px; }
.check { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
.check-head { display:flex; align-items:center; gap:10px; }
.check-title { font-weight:700; font-size:15px; flex:1; }
.check-id { color:var(--muted); font-size:12px; font-weight:600; min-width:26px; }
.badge { font-size:12px; font-weight:700; padding:2px 10px; border-radius:999px; white-space:nowrap; }
.badge.pass { background:var(--pass-bg); color:var(--pass); }
.badge.fail { background:var(--fail-bg); color:var(--fail); }
.badge.warn { background:var(--warn-bg); color:var(--warn); }
.badge.skip { background:var(--skip-bg); color:var(--skip); }
.summary { color:#374151; font-size:13.5px; margin-top:6px; }
.kvlist { margin-top:8px; display:flex; flex-direction:column; gap:2px; }
.kv { display:flex; gap:10px; font-size:12.5px; }
.kv .k { color:var(--muted); min-width:150px; }
.kv .v { color:#1f2937; font-family:ui-monospace,Consolas,"Courier New",monospace; word-break:break-all; }
table { width:100%; border-collapse:collapse; font-size:13px; background:var(--card); }
table.data { border:1px solid var(--line); border-radius:12px; overflow:hidden; }
table.data th { text-align:left; background:#f8fafc; color:#475569; font-weight:600; font-size:12px; padding:9px 12px; border-bottom:1px solid var(--line); }
table.data td { padding:9px 12px; border-bottom:1px solid var(--line); vertical-align:top; }
table.data tr:last-child td { border-bottom:none; }
table.mini { margin-top:10px; border:1px solid var(--line); border-radius:8px; overflow:hidden; font-size:12.5px; }
table.mini th { background:#f8fafc; color:#475569; font-weight:600; padding:6px 10px; text-align:left; border-bottom:1px solid var(--line); }
table.mini td { padding:6px 10px; border-bottom:1px solid var(--line); }
table.mini tr:last-child td { border-bottom:none; }
td.good { color:var(--pass); font-weight:700; }
td.bad { color:var(--fail); font-weight:700; }
.mono { font-family:ui-monospace,Consolas,"Courier New",monospace; }
footer { margin-top:34px; color:var(--muted); font-size:12px; text-align:center; }
@media (max-width:720px) { .cards { grid-template-columns:repeat(2,1fr); } .top { flex-direction:column; } .meta { text-align:left; } }
@media print { body { background:#fff; } .check, .card, table.data { break-inside:avoid; } }
"""


def render_html(report: dict) -> str:
    checks = report["checks"]
    n_pass = sum(1 for c in checks if c["status"] == "pass")
    n_fail = sum(1 for c in checks if c["status"] == "fail")
    n_warn = sum(1 for c in checks if c["status"] == "warn")
    n_skip = sum(1 for c in checks if c["status"] == "skip")
    overall = report["overall"]
    if overall == "fail":
        verdict_cls, verdict_text = "fail", "未通过"
    elif n_warn:
        verdict_cls, verdict_text = "pass", "通过（有提醒）"
    else:
        verdict_cls, verdict_text = "pass", "全部通过"

    # ---- summary cards ----
    cards_html = []
    for card in report["cards"]:
        cards_html.append(
            f'<div class="card"><div class="label">{esc(card["label"])}</div>'
            f'<div class="value">{esc(card["value"])}<span class="unit">{esc(card.get("unit", ""))}</span></div></div>'
        )

    # ---- checks ----
    checks_html = []
    for c in checks:
        rows = ""
        if c.get("rows"):
            rows = '<div class="kvlist">' + "".join(
                f'<div class="kv"><span class="k">{esc(k)}</span><span class="v">{esc(v)}</span></div>'
                for k, v in c["rows"]
            ) + "</div>"
        table = ""
        if c.get("table"):
            t = c["table"]
            head = "".join(f"<th>{esc(h)}</th>" for h in t["headers"])
            body = ""
            for row in t["rows"]:
                cells = ""
                for cell in row:
                    if isinstance(cell, dict):
                        cells += f'<td class="{esc(cell.get("cls", ""))}">{esc(cell.get("text", ""))}</td>'
                    else:
                        cells += f"<td>{esc(cell)}</td>"
                body += f"<tr>{cells}</tr>"
            table = f'<table class="mini"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'
        checks_html.append(
            f'<div class="check"><div class="check-head"><span class="check-id">{esc(c["id"])}</span>'
            f'<span class="check-title">{esc(c["title"])}</span>'
            f'<span class="badge {esc(c["status"])}">{esc(STATUS_LABEL[c["status"]])}</span></div>'
            f'<div class="summary">{esc(c["summary"])}</div>{rows}{table}</div>'
        )

    # ---- file table ----
    file_rows = ""
    for f in report["files"]:
        file_rows += (
            f'<tr><td class="mono">{esc(f["name"])}</td><td>{esc(f["kind"])}</td>'
            f'<td>{esc(fmt_size(f["size_bytes"]))}</td><td>{esc(f["status"])}</td>'
            f'<td>{esc(f.get("triangles", "-"))}</td></tr>'
        )

    # ---- bbox table ----
    bbox_html = ""
    if report.get("bbox_rows"):
        body = "".join(
            f'<tr><td>{esc(r["kind"])}</td><td class="mono">{esc(r["size"])}</td>'
            f'<td class="mono">{esc(r["min"])}</td><td class="mono">{esc(r["max"])}</td></tr>'
            for r in report["bbox_rows"]
        )
        bbox_html = (
            '<h2>包围盒对比（文件单位）</h2><table class="data"><thead><tr>'
            "<th>格式</th><th>尺寸 X × Y × Z</th><th>最小点 (min)</th><th>最大点 (max)</th>"
            f"</tr></thead><tbody>{body}</tbody></table>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ModelCheck 验收报告 · {esc(report["project"])}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="brand">
      <div class="logo">MC</div>
      <div><h1>ModelCheck 验收报告</h1><div class="sub">{esc(report["project"])}</div></div>
    </div>
    <div class="meta">生成时间：{esc(report["generated"])}<br>ModelCheck v{esc(report["version"])} · 本地离线检查</div>
  </header>

  <section class="verdict {verdict_cls}">
    <div class="verdict-main">{esc(verdict_text)}</div>
    <div class="verdict-sub">共 {len(checks)} 项检查：{n_pass} 通过 · {n_fail} 未通过 · {n_warn} 提醒 · {n_skip} 跳过</div>
  </section>

  <section class="cards">{"".join(cards_html)}</section>

  <h2>检查项</h2>
  <section class="checks">{"".join(checks_html)}</section>

  <h2>文件清单</h2>
  <table class="data"><thead><tr><th>文件</th><th>格式</th><th>大小</th><th>状态</th><th>三角面</th></tr></thead>
  <tbody>{file_rows}</tbody></table>

  {bbox_html}

  <footer>由 ModelCheck v{esc(report["version"])} 自动生成 · 所有检查在本机完成，不上传任何模型数据</footer>
</div>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        prog="modelcheck",
        description="ModelCheck — 3D 交付物自动验收（OBJ / STL / DXF），生成 HTML 验收报告",
    )
    ap.add_argument("paths", nargs="+", help="模型所在目录，或直接指定 .obj / .stl / .dxf 文件")
    ap.add_argument("--spec", default=None, help="规格 JSON（默认自动读取目录下的 spec.json）")
    ap.add_argument("--out", default=None, help="HTML 报告输出路径（默认 <目录>/report.html）")
    ap.add_argument("--json", dest="json_out", default=None, help="同时写出机器可读的 JSON 报告")
    ap.add_argument("--tol", type=float, default=None, help="包围盒一致性容差（默认 0.5，可由 spec.bbox_tol 指定）")
    ap.add_argument("--eps", type=float, default=None, help="退化面面积阈值（默认 1e-9 单位²）")
    ap.add_argument("--tiny-eps", type=float, default=None, help="微面面积阈值（默认 1e-4 单位²）")
    ap.add_argument("--title", default=None, help="报告项目名（默认取 spec.name 或目录名）")
    ap.add_argument("--version", action="version", version=f"ModelCheck {__version__}")
    args = ap.parse_args(argv)

    files, root = discover(args.paths)
    if not files:
        raise SystemExit(
            f"在 {root} 中没有找到 .obj / .stl / .dxf 文件。把导出的文件放进来，或直接把文件路径作为参数传入。"
        )

    spec = load_spec(args.spec, root if not args.spec else None)
    eps = float(args.eps if args.eps is not None else spec.get("eps", 1e-9))
    tiny_eps = float(args.tiny_eps if args.tiny_eps is not None else spec.get("tiny_eps", 1e-4))
    tol = float(args.tol if args.tol is not None else spec.get("bbox_tol", 0.5))
    project = args.title or spec.get("name") or root.name

    parsed: dict[str, dict] = {}
    started = time.perf_counter()
    for kind, path in files.items():
        t0 = time.perf_counter()
        try:
            if kind == "OBJ":
                r = parse_obj(path, eps, tiny_eps)
            elif kind == "STL":
                r = parse_stl(path, eps, tiny_eps)
            else:
                r = parse_dxf(path, eps, tiny_eps)
            r["parse_seconds"] = round(time.perf_counter() - t0, 3)
        except Exception as exc:  # keep going: report the broken file instead of crashing
            r = {
                "kind": kind,
                "path": path,
                "size_bytes": path.stat().st_size if path.exists() else 0,
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}",
                "parse_seconds": round(time.perf_counter() - t0, 3),
            }
        parsed[kind] = r

    checks = build_checks(parsed, spec, tol, eps, tiny_eps)
    n_fail = sum(1 for c in checks if c["status"] == "fail")
    overall = "fail" if n_fail else "pass"

    # ---- summary cards ----
    ref = _ref_format(parsed)
    ok_formats = [k for k, r in parsed.items() if r.get("ok")]
    cards: list[dict] = []
    cards.append({"label": "检查的格式", "value": " · ".join(ok_formats) if ok_formats else "无", "unit": ""})
    if ref:
        cards.append({"label": "三角面数", "value": fmt_num(ref["triangles"]), "unit": ""})
    total_degen = sum(parsed[k]["degenerate"] for k in ok_formats)
    cards.append({"label": "退化面合计", "value": fmt_num(total_degen), "unit": ""})
    if ref:
        s = ref["bbox"]["size"]
        cards.append(
            {"label": "包围盒 X × Y × Z", "value": f"{s[0]:,.2f} × {s[1]:,.2f} × {s[2]:,.2f}", "unit": ""}
        )
    obj = parsed.get("OBJ")
    dxf = parsed.get("DXF")
    if obj and obj.get("ok") and dxf and dxf.get("ok"):
        cards.append(
            {"label": "材质 / 图层", "value": f"{len(obj['materials'])} / {len(dxf['materials'])}", "unit": ""}
        )
    elif obj and obj.get("ok"):
        cards.append({"label": "材质数", "value": str(len(obj["materials"])), "unit": ""})
    if dxf and dxf.get("ok"):
        cards.append(
            {
                "label": "DXF 单位 / 版本",
                "value": f"{UNIT_NAMES.get(dxf.get('units'), '未声明')} · {dxf.get('version') or '-'}",
                "unit": "",
            }
        )

    # ---- file table ----
    files_table = []
    for k in ("OBJ", "STL", "DXF"):
        r = parsed.get(k)
        if r is None:
            continue
        files_table.append(
            {
                "name": r["path"].name,
                "kind": f"{k} · {r.get('format', '') or ''}".strip(" ·"),
                "size_bytes": r["size_bytes"],
                "status": "解析成功" if r.get("ok") else "解析失败",
                "triangles": fmt_num(r["triangles"]) if r.get("ok") else "-",
            }
        )

    # ---- bbox rows ----
    bbox_rows = []
    if len(ok_formats) >= 2:
        for k in ok_formats:
            bb = parsed[k]["bbox"]
            bbox_rows.append(
                {
                    "kind": k,
                    "size": f"{bb['size'][0]:,.3f} × {bb['size'][1]:,.3f} × {bb['size'][2]:,.3f}",
                    "min": "(" + ", ".join(f"{v:,.3f}" for v in bb["min"]) + ")",
                    "max": "(" + ", ".join(f"{v:,.3f}" for v in bb["max"]) + ")",
                }
            )

    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report = {
        "tool": "ModelCheck",
        "version": __version__,
        "generated": generated,
        "project": project,
        "root": str(root.resolve()),
        "overall": overall,
        "counts": {"pass": sum(1 for c in checks if c["status"] == "pass"), "fail": n_fail,
                   "warn": sum(1 for c in checks if c["status"] == "warn"),
                   "skip": sum(1 for c in checks if c["status"] == "skip")},
        "cards": cards,
        "checks": checks,
        "files": files_table,
        "bbox_rows": bbox_rows,
        "spec": {"eps": eps, "tiny_eps": tiny_eps, "bbox_tol": tol, "has_targets": bool(spec.get("targets"))},
    }

    out = Path(args.out).expanduser() if args.out else (root / "report.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(report), encoding="utf-8")

    if args.json_out:
        jpath = Path(args.json_out).expanduser()
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    elapsed = time.perf_counter() - started
    print(f"ModelCheck v{__version__} — {project}")
    for c in checks:
        print(f"  [{STATUS_LABEL[c['status']]}] {c['title']}: {c['summary']}")
    print(f"结果: {'全部通过' if overall == 'pass' else '未通过'}"
          f"（{report['counts']['pass']} 通过 / {n_fail} 未通过 / {report['counts']['warn']} 提醒）"
          f" · 用时 {elapsed:.2f}s")
    print(f"HTML 报告: {out.resolve()}")
    if args.json_out:
        print(f"JSON 报告: {Path(args.json_out).expanduser().resolve()}")
    return 0 if overall == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
