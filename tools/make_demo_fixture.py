#!/usr/bin/env python3
"""Generate the tiny deterministic demo model used by the CI pipeline.

Usage:
    python tools/make_demo_fixture.py [OUT_DIR]     # default: examples/demo-cube

The fixture is a 100 x 60 x 40 mm cuboid exported as OBJ+MTL, binary STL and
DXF (millimetres, layer DEMO_BODY) — 12 triangles per format, zero degenerate
faces. It is intentionally tiny so GitHub Actions can run ModelCheck in a
second without shipping a real car model. The committed copy under
examples/demo-cube/ is verified byte-for-byte against this generator by
tools/test_pipeline.py.
"""
from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path

SIZE = (100.0, 60.0, 40.0)
VERTICES = [
    (0.0, 0.0, 0.0),
    (100.0, 0.0, 0.0),
    (100.0, 60.0, 0.0),
    (0.0, 60.0, 0.0),
    (0.0, 0.0, 40.0),
    (100.0, 0.0, 40.0),
    (100.0, 60.0, 40.0),
    (0.0, 60.0, 40.0),
]
# 12 triangles, counter-clockwise when seen from outside; vertex indices are 0-based.
TRIS = [
    (0, 2, 1), (0, 3, 2),        # bottom  z = 0
    (4, 5, 6), (4, 6, 7),        # top     z = 40
    (0, 1, 5), (0, 5, 4),        # front   y = 0
    (3, 7, 6), (3, 6, 2),        # back    y = 60
    (0, 4, 7), (0, 7, 3),        # left    x = 0
    (1, 2, 6), (1, 6, 5),        # right   x = 100
]

MTL_NAME = "Body"
LAYER_NAME = "DEMO_BODY"


def num(v: float) -> str:
    """Short stable decimal representation for text formats."""
    return f"{v:g}"


def face_normal(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = math.sqrt(sum(x * x for x in n)) or 1.0
    return tuple(x / length for x in n)


def build_obj() -> str:
    lines = [
        "# ModelCheck demo cube — 100 x 60 x 40 mm, 12 triangles, 1 material",
        "mtllib demo_cube.mtl",
        "o DemoCube",
    ]
    lines += [f"v {num(x)} {num(y)} {num(z)}" for x, y, z in VERTICES]
    lines += ["usemtl Body", "s off"]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in TRIS]
    return "\n".join(lines) + "\n"


def build_mtl() -> str:
    return "\n".join(
        [
            "# ModelCheck demo cube material",
            "newmtl Body",
            "Ka 0.2 0.2 0.2",
            "Kd 0.80 0.82 0.88",
            "Ks 0.1 0.1 0.1",
            "Ns 16",
            "d 1",
            "illum 2",
        ]
    ) + "\n"


def build_stl() -> bytes:
    header = b"ModelCheck demo cube - 100 x 60 x 40 mm - binary STL".ljust(80, b" ")
    out = bytearray(header)
    out += struct.pack("<I", len(TRIS))
    for ia, ib, ic in TRIS:
        a, b, c = VERTICES[ia], VERTICES[ib], VERTICES[ic]
        out += struct.pack("<12fH", *face_normal(a, b, c), *a, *b, *c, 0)
    return bytes(out)


def _g(code: int, value) -> str:
    return f"{code}\n{value}\n"


def build_dxf() -> str:
    parts: list[str] = []
    parts += [_g(0, "SECTION"), _g(2, "HEADER")]
    parts += [_g(9, "$ACADVER"), _g(1, "AC1032")]
    parts += [_g(9, "$INSUNITS"), _g(70, 4)]
    parts += [_g(0, "ENDSEC")]

    parts += [_g(0, "SECTION"), _g(2, "TABLES"), _g(0, "TABLE"), _g(2, "LAYER"), _g(70, 2)]
    for layer in ("0", LAYER_NAME):
        parts += [_g(0, "LAYER"), _g(2, layer), _g(70, 0), _g(62, 7), _g(6, "CONTINUOUS")]
    parts += [_g(0, "ENDTAB"), _g(0, "ENDSEC")]

    parts += [_g(0, "SECTION"), _g(2, "ENTITIES")]
    for ia, ib, ic in TRIS:
        a, b, c = VERTICES[ia], VERTICES[ib], VERTICES[ic]
        parts += [_g(0, "3DFACE"), _g(8, LAYER_NAME)]
        for i, p in enumerate((a, b, c)):
            parts += [_g(10 + i, num(p[0])), _g(20 + i, num(p[1])), _g(30 + i, num(p[2]))]
    parts += [_g(0, "ENDSEC"), _g(0, "EOF")]
    return "".join(parts)


def build_spec() -> str:
    return """{
  "name": "Demo Cube · CI 验收样例",
  "dxf_units": 4,
  "layer_prefix": "DEMO_",
  "bbox_tol": 0.5,
  "targets": [
    {"label": "长度 X (mm)", "metric": "bbox.size.x", "expected": 100.0, "tol": 0.5},
    {"label": "宽度 Y (mm)", "metric": "bbox.size.y", "expected": 60.0, "tol": 0.5},
    {"label": "高度 Z (mm)", "metric": "bbox.size.z", "expected": 40.0, "tol": 0.5},
    {"label": "三角面数", "metric": "triangles", "expected": 12, "tol": 0},
    {"label": "OBJ 材质数", "metric": "materials", "expected": 1, "tol": 0},
    {"label": "退化面", "metric": "degenerate_faces", "expected": 0, "tol": 0}
  ]
}
"""


README = """# Demo Cube — CI 流水线验收样例

`tools/make_demo_fixture.py` 生成的确定性立方体样例（100 × 60 × 40 mm，12 个三角面）：

| 文件 | 说明 |
| --- | --- |
| `demo_cube.obj` + `demo_cube.mtl` | 1 个材质 `Body` |
| `demo_cube.stl` | 二进制 STL |
| `demo_cube.dxf` | ASCII DXF（AC1032，$INSUNITS = 4 毫米，图层 `DEMO_BODY`） |
| `spec.json` | 规格目标：尺寸 / 面数 / 材质数 / 退化面 |

```bash
python tools/make_demo_fixture.py examples/demo-cube
python modelcheck.py examples/demo-cube --out build/report.html --json build/report.json
```

预期：9 项检查全部通过，退出码 `0`。本目录不包含真实车型，仅用于 CI 冒烟与回归测试。
"""


def write_fixture(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "demo_cube.obj": build_obj().encode("utf-8"),
        "demo_cube.mtl": build_mtl().encode("utf-8"),
        "demo_cube.stl": build_stl(),
        "demo_cube.dxf": build_dxf().encode("utf-8"),
        "spec.json": build_spec().encode("utf-8"),
        "README.md": README.encode("utf-8"),
    }
    written: list[Path] = []
    for name, data in files.items():
        path = out_dir / name
        path.write_bytes(data)
        written.append(path)
    return written


def main() -> int:
    default = Path(__file__).resolve().parent.parent / "examples" / "demo-cube"
    parser = argparse.ArgumentParser(description="Generate the deterministic ModelCheck CI demo cube")
    parser.add_argument("out", nargs="?", default=str(default), help="output directory (default: examples/demo-cube)")
    args = parser.parse_args()
    out_dir = Path(args.out)
    for path in write_fixture(out_dir):
        print(f"wrote {path}  {path.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
