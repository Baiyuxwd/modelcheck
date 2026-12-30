# ModelCheck

**3D 交付物一键验收：OBJ / STL / DXF 跨格式一致性检查 + 规格比对 + HTML 验收报告。**

[![ModelCheck QA](https://github.com/Baiyuxwd/modelcheck/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Baiyuxwd/modelcheck/actions/workflows/ci.yml)
[![Release](https://github.com/Baiyuxwd/modelcheck/actions/workflows/release.yml/badge.svg)](https://github.com/Baiyuxwd/modelcheck/actions/workflows/release.yml)

导出完模型，先跑 ModelCheck——30 秒生成一份可以直接发给客户或同事的验收报告。

![ModelCheck 报告预览](examples/su7/report_preview.png)

> 免费版 **v0.1.0** · Pro 版 **v1.0.0**（商业版，独立分发）· 需要 Python 3.9+ · **零第三方依赖**（不需要 `pip install` 任何东西）· 所有检查在本机完成，不上传任何模型数据。
>
> [下载最新版（GitHub Releases）](https://github.com/Baiyuxwd/modelcheck/releases/latest)
>
> Pro 早鸟 ¥99 ·「交付体检」¥500 起/次 · 购买与咨询：<1147036735@qq.com>

---

## 它解决什么问题

把模型交给客户、导入 CAD、送去 3D 打印之前，经常出现这些"返工级"问题：

- OBJ / STL / DXF 三个文件的面数对不上（导出时丢了或多出了面）
- 网格里有退化面（面积为 0 的三角面），导致切片软件报错或 CAD 导入异常
- 各格式包围盒有偏差，或者最终尺寸和规格书对不上
- DXF 单位设成了英寸/无单位，CAD 里打开尺寸差 25.4 倍
- OBJ 里用到的材质在 MTL 中没定义，或者 DXF 的图层和 OBJ 材质对不上号

ModelCheck 直接读取**导出的文件本身**，逐项检查并给出 PASS / FAIL 结论，而不是相信导出日志里的"成功"。

## 下载渠道（含镜像）

| 渠道 | 链接 | 适用场景 |
|---|---|---|
| GitHub Releases（主渠道） | [modelcheck-free-v0.1.0.zip](https://github.com/Baiyuxwd/modelcheck/releases/download/v0.1.0/modelcheck-free-v0.1.0.zip) | 海外 / GitHub 可直连 |
| jsDelivr CDN（镜像） | [modelcheck-free-v0.1.0.zip](https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/modelcheck-free-v0.1.0.zip) | 中国大陆 / GitHub Release 下载缓慢时 |
| 源码包（codeload） | [modelcheck-v0.1.0-source.zip](https://codeload.github.com/Baiyuxwd/modelcheck/zip/refs/tags/v0.1.0) | 不想装 Git，解压即用（自动生成） |
| 单文件（jsDelivr） | [modelcheck.py](https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@v0.1.0/modelcheck.py) | 只取主程序 |

- jsDelivr 备用域名：把 `cdn.jsdelivr.net` 换成 `fastly.jsdelivr.net` / `gcore.jsdelivr.net` / `testingcf.jsdelivr.net`。
- 校验和（SHA-256）见 [SHA256SUMS.txt](https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/SHA256SUMS.txt)。Windows：`certutil -hashfile modelcheck-free-v0.1.0.zip SHA256`；macOS / Linux：`sha256sum -c SHA256SUMS.txt`。
- 镜像说明、实测状态与维护方式见 [MIRRORS.md](MIRRORS.md)。
- 主仓库：https://github.com/Baiyuxwd/modelcheck ；jsDelivr 镜像自仓库 `downloads` 分支，分支缓存约 12 小时，刷新命令：`curl https://purge.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/`。

## 快速开始

```bash
# 最基本的用法：检查一个目录里的 OBJ / STL / DXF（自动读取同目录 spec.json）
python modelcheck.py <目录>

# 带规格目标 + 自定义输出
python modelcheck.py <目录> --spec spec.json --out report.html --json report.json
```

**示例（用本机已导出的 SU7 概念模型；仓库不包含模型文件本身，只保留 `spec.json` 与示例报告）**，在 `modelcheck/` 目录下执行（`../xiaomi-su7-max` 换成你的导出目录）：

```bash
python modelcheck.py ../xiaomi-su7-max \
  --spec examples/su7/spec.json \
  --out examples/su7/report.html \
  --json examples/su7/report.json
```

输出：

```
ModelCheck v0.1.0 — Xiaomi SU7 Max · 外观概念模型 v2（交付验收示例）
  [通过] 文件可解析: 所有找到的导出文件均解析成功。
  [通过] 三角面数一致: 各格式三角面数一致。
  [通过] 几何健康（退化面 / 微面）: 所有格式的退化面与微面均为 0（阈值 1e-09 / 0.0001 单位²）。
  [通过] 包围盒一致: 各格式包围盒最大坐标偏差 0.0004（容差 0.5）。
  [通过] 规格目标（spec.json）: 全部规格目标均在容差内。
  [通过] DXF 单位与版本: DXF 单位为 毫米 (Millimeters)，符合预期。
  [通过] DXF 实体完整性: DXF 中只包含 3DFACE 实体，且每个面顶点完整。
  [通过] 材质 / 图层对齐: OBJ 的 36 个材质与 DXF 的 36 个图层按前缀 “SU7_” 一一对应。
  [通过] OBJ 材质定义完整: OBJ 引用的材质全部在 MTL 中有定义。
结果: 全部通过（9 通过 / 0 未通过 / 0 提醒） · 用时 0.97s
HTML 报告: .../examples/su7/report.html
```

完整示例报告见 [`examples/su7/report.html`](examples/su7/report.html)。

### 命令行参数

| 参数 | 说明 |
|---|---|
| `paths` | 模型所在目录，或直接给一个/多个 `.obj` `.stl` `.dxf` 文件 |
| `--spec FILE` | 规格 JSON（不传时自动读取目标目录下的 `spec.json`） |
| `--out FILE` | HTML 报告输出路径（默认 `<目录>/report.html`） |
| `--json FILE` | 同时写出机器可读的 JSON 报告 |
| `--tol N` | 包围盒一致性容差（默认 `0.5`，也可由 spec 的 `bbox_tol` 指定） |
| `--eps N` | 退化面面积阈值（默认 `1e-9` 单位²） |
| `--tiny-eps N` | 微面面积阈值（默认 `1e-4` 单位²） |
| `--title TEXT` | 报告里的项目名（默认取 `spec.name` 或目录名） |
| `--version` | 显示版本号 |

**退出码**：`0` 全部通过（含仅有"提醒"的情况）；`1` 有任意一项"未通过"。可以直接接进 CI / 批处理脚本，验收不通过就阻断发布。

## GitHub Actions 流水线（CI/CD）

仓库内置两条 GitHub Actions 工作流，把 ModelCheck、GitHub 官方 Actions（`actions/checkout`、`actions/setup-python`、`actions/upload-artifact`、`actions/github-script`）和 runner 预装的 `gh` CLI 串成一条可追溯的流水线，不依赖任何第三方 Action：

| 工作流 | 触发条件 | 流水线步骤 |
|---|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | push 到 `main`、PR、手动 `workflow_dispatch` | 检出代码 → Python 3.12 → 用 `examples/demo-cube` 跑 9 项验收 → 运行回归测试 → 摘要写入 Job Summary → 上传 HTML / JSON / Markdown 制品 → PR 中创建或原位更新一条验收评论（按 `<!-- modelcheck-qa -->` 标记去重） |
| [`release.yml`](.github/workflows/release.yml) | 推送 `v*` 标签、手动指定已有标签 | 校验标签与 `modelcheck.py` 版本一致 → 重跑完整 QA → 构建 `modelcheck-free-v<version>.zip` 与 `SHA256SUMS.txt` → `gh release create`，标签已有 Release 时改用 `gh release upload --clobber` 幂等覆盖 |

本地一条命令跑同一条流水线（无需安装任何依赖）：

```bash
python tools/run_pipeline.py                              # 验收 demo + 回归测试 + build/summary.md
python tools/run_pipeline.py --release --version 0.1.0 --dist dist   # 额外产出免费版 zip + SHA256SUMS.txt
```

产物：`build/report.html`、`build/report.json`、`build/summary.md`（GitHub Actions 中对应 `modelcheck-qa-report` 制品）；验收不通过时 `modelcheck.py` 以退出码 `1` 结束，GitHub Actions 的后续普通步骤会被跳过，Job 标红，`if: always()` 的摘要、制品和 PR 评论仍会执行，方便定位问题。

`examples/demo-cube/` 是 `tools/make_demo_fixture.py` 生成的确定性样例（100 × 60 × 40 mm 立方体，OBJ+MTL / 二进制 STL / ASCII DXF，12 个三角面），避免在 CI 里存放真实车型大文件。想在自己的仓库接入 ModelCheck，只需要在 `setup-python` 之后加三步：

```yaml
- uses: actions/checkout@v4
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: python modelcheck.py models/my-model --out build/report.html --json build/report.json
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: modelcheck-report
    path: build/
```

维护命令：`python tools/make_demo_fixture.py examples/demo-cube` 重新生成样例；`python tools/test_pipeline.py` 跑回归（正例 9/9、错误规格必须退出码 1、摘要、免费版打包、工作流结构）；`python tools/package.py --free-only --version 0.1.0 --out-dir dist` 只打免费版 zip（公开 CI 没有 `pro/` 源码时用）。

## Pro 版（商业版）：批量验收 + 扩展规则 + PDF + Max 脚本

免费版解决"一个模型、导出文件一致性"；Pro 在保留全部 9 项检查的基础上，加了交付流水线里真正费时间的那一段：

- **一次验收多个项目** → 输出 `index.html` 汇总页 + `summary.json` + `summary.csv`，某个项目失败不会中断整批
- **四项扩展规则**：贴图文件缺失（C10）、OBJ/STL 法线翻转（C11）、非流形边与开放边（C12）、UV 越界/零面积/重叠（C13）
- **PDF 报告**（本机 Edge / Chrome 无头打印，不需额外安装依赖）
- **3ds Max 脚本** `pro/max/ModelCheck.ms`：在 Max 里选格式、一键导出并直接跑验收（**未经真实 Max 实机验证**，详见 Pro 文档）
- `--fail-on-warn`：把"提醒"也当未通过，适合更严格的验收门禁

```bash
# 在 Pro 版解压后的 modelcheck/ 目录下
python pro/modelcheck_pro.py ../xiaomi-su7-max --out ../modelcheck-report/su7-pro --pdf
```

完整说明见 Pro 版压缩包附带的 `pro/README.md`（公开仓库只包含免费版，不含 `pro/` 源码），授权见文末"授权"一节。

## 购买与咨询

- **免费版**：直接从上文渠道下载，无需注册、无需付费。
- **Pro 版 v1.0.0**：早鸟价 **¥99**（前 50 份，标准价 ¥199），包含免费版全部 9 项检查 + 批量多项目与汇总页（HTML / JSON / CSV）+ PDF 报告 + C10–C13 扩展规则（贴图 / 法线 / 流形 / UV）+ `--fail-on-warn` + 3ds Max 导出脚本 + 12 个月更新。3ds Max 脚本**尚未在真实 Max 中实机验证**，购买后按你的 Max 版本配合调通。
- **交付体检**：**¥500 起 / 次**（3 个工作日），把导出的 OBJ / STL / DXF 发来，返回 HTML + PDF 验收报告和问题定位清单（不含模型修复）。**定制验收规则**：¥800 起。
- **联系方式**：邮箱 <1147036735@qq.com>（请注明 "ModelCheck Pro" 或 "交付体检"）。Pro 与体检服务目前采用**手动交付**：邮件确认需求 → 付款 → 发送压缩包 / 交付报告。
- **授权与退款**：Pro 授权本人 / 本公司内部项目使用，可自由分享给客户的验收报告，不得转售或公开源码；Python 部分与描述不符可 14 天内全额退款，Max 脚本调不通可退。

## 检查项

| ID | 检查项 | 判定逻辑 |
|---|---|---|
| C1 | 文件可解析 | 每个找到的文件都能正常读取；解析失败会报出具体原因 |
| C2 | 三角面数一致 | 各格式的三角面数必须完全相等；只有一种格式时给"提醒" |
| C3 | 几何健康（退化面 / 微面） | 有面积 `< eps` 的三角面 → 未通过；只有 `< tiny-eps` 的微面 → 提醒 |
| C4 | 包围盒一致 | 各格式 `min` / `max` 六个坐标的最大偏差 ≤ 容差（默认 0.5） |
| C5 | 规格目标 | 按 `spec.json` 的 `targets` 逐项比对尺寸 / 面数 / 材质数等（可选） |
| C6 | DXF 单位与版本 | `$INSUNITS` 是否符合预期（默认 4 = 毫米），并显示 `$ACADVER` |
| C7 | DXF 实体完整性 | 每个 `3DFACE` 顶点完整；出现其他类型实体时提醒 |
| C8 | 材质 / 图层对齐 | OBJ 用到的材质与 DXF 用到的图层一一对应（配置 `layer_prefix` 时按前缀精确映射；否则比对数量） |
| C9 | OBJ 材质定义完整 | OBJ 引用的每个材质都在 `.mtl` 中有 `newmtl` 定义 |

报告里还会给出：结论横幅、6 张摘要卡（格式 / 三角面 / 退化面 / 包围盒 / 材质图层 / DXF 单位）、逐项检查详情、文件清单、三种格式的包围盒对比表。整个报告是单个自包含 HTML，无外部依赖，可离线打开、直接打印成 PDF。

## spec.json 规格文件

所有字段都是可选的；不写 `spec.json` 也能跑（只做通用检查）。

```json
{
  "name": "我的模型 · 交付验收",
  "dxf_units": 4,
  "layer_prefix": "SU7_",
  "bbox_tol": 0.5,
  "eps": 1e-9,
  "tiny_eps": 1e-4,
  "targets": [
    {"label": "车长 L", "metric": "bbox.size.x", "expected": 4997.0, "tol": 0.5},
    {"label": "总高 H", "metric": "bbox.size.z", "expected": 1440.0, "tol": 0.5},
    {"label": "三角面数", "metric": "triangles", "expected": 64481, "tol": 0},
    {"label": "材质数", "metric": "materials", "expected": 36, "tol": 0},
    {"label": "退化面", "metric": "degenerate_faces", "expected": 0, "tol": 0}
  ]
}
```

| 字段 | 默认 | 说明 |
|---|---|---|
| `name` | 目录名 | 报告里的项目标题 |
| `dxf_units` | `4` | 期望的 DXF `$INSUNITS`：`1` 英寸、`4` 毫米、`5` 厘米、`6` 米、`0` 无单位 等 |
| `layer_prefix` | 无 | 如果 DXF 图层是 `前缀 + 材质名大写` 的形式，填写前缀即可做精确一一对应校验 |
| `bbox_tol` | `0.5` | 包围盒一致性的容差 |
| `eps` / `tiny_eps` | `1e-9` / `1e-4` | 退化面 / 微面面积阈值（单位：文件单位的平方） |
| `targets` | `[]` | 规格目标列表：`label` 显示名、`metric` 指标、`expected` 期望值、`tol` 容差（整数类指标默认 0，长度类默认 0.5） |

`metric` 支持：`bbox.size.x` / `.y` / `.z`、`bbox.min.x/y/z`、`bbox.max.x/y/z`、`triangles`、`materials`、`layers`、`degenerate_faces`、`tiny_faces`。

更通用的空白模板见 [`examples/spec.example.json`](examples/spec.example.json)。

## 当前限制（v0.1 如实说明）

- **只检查已导出的文件**，不读取 3ds Max 等建模软件的场景内存；不包含自动修复（只发现问题、定位问题，不改模型文件）。
- 不解析 `.dwg`（二进制），只支持 ASCII `.dxf`。
- OBJ 中的多边形面会按扇形自动三角化；STL 支持二进制和 ASCII；DXF 只统计 `3DFACE` 实体。
- 面积阈值使用的是**文件单位²**（毫米模型即 mm²）。如果模型单位是米，请自行调整 `eps` / `tiny_eps`。
- 免费版不做流形 / 法线 / UV / 贴图丢失检查——这些在 **Pro 版已提供**（C10–C13）；Pro 与免费版都**不做自相交检测**，也不自动修复模型。
- 同一个目录里每种格式只能有一个文件（多个会提示你把它们分开）。
- 免费版一次只检查一个模型目录；批量多项目请用 Pro 版。

## Pro 版已提供（v1.0.0）

- [x] 批量模式：一次检查多个项目，输出汇总报告（HTML / JSON / CSV）
- [x] PDF 报告导出
- [x] 自定义规则：贴图丢失、法线翻转、UV 重叠、流形检查（C10–C13）
- [x] 3ds Max 端脚本：导出 + 调用验收（`pro/max/ModelCheck.ms`，未在真实 Max 中验证）
- [ ] 直接读取 `.dwg`（需要 ODA File Converter 或 AutoCAD，仍属后续路线）
- [ ] 中英文报告切换

## 目录结构

```
modelcheck/
├── modelcheck.py              # 主程序（单文件，零依赖）
├── README.md
├── LICENSE                    # 免费版 MIT 许可
├── .github/workflows/
│   ├── ci.yml                 # QA：验收 → 测试 → 摘要/制品 → PR 评论
│   └── release.yml            # 发布：校验版本 → 打 zip/校验和 → GitHub Release
├── assets/                    # 项目封面图（cover_1280x720.png）与源文件
├── examples/
│   ├── spec.example.json      # 通用规格模板
│   ├── demo-cube/             # CI 用的确定性立方体样例（OBJ/STL/DXF + spec）
│   └── su7/                   # 用 SU7 概念模型跑出的示例
│       ├── spec.json
│       ├── report.html
│       ├── report.json
│       └── report_preview.png
└── tools/
    ├── make_demo_fixture.py   # 生成 examples/demo-cube
    ├── run_pipeline.py        # 本地一条命令跑完整流水线
    ├── ci_summary.py          # JSON 报告 → Markdown 摘要 / PR 评论
    ├── test_pipeline.py       # 流水线回归测试
    └── package.py             # 重新打发布用压缩包
```

> 本仓库包含免费版全部源码；`pro/` 为独立分发的商业版，**不在本仓库中**，说明见 [Pro 版（商业版）](#pro-版商业版批量验收--扩展规则--pdf--max-脚本) 一节。

## 说明

- 演示模型（`xiaomi-su7-max`）仅用于展示能力，属于依据公开尺寸与照片比例制作的程序化外观概念模型，**不随本工具商业售卖**，演示中也未使用任何商标素材做产品宣传。
- 隐私：ModelCheck 只在本机读取文件、生成报告，不联网、不上传。
- 授权：免费版（仓库根目录及 `examples/`）采用 MIT 许可，可免费使用、修改、再分发（请保留版权声明）；`pro/` 目录为商业版，采用其附带的 `pro/LICENSE.txt` 商业许可，购买后可用于本人/本公司的商业项目与客户交付，但不得转售或公开再分发 Pro 源码。
