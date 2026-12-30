# Demo Cube — CI 流水线验收样例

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
