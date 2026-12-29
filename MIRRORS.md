# ModelCheck 下载镜像说明

> 面向中国大陆网络环境准备的备用下载渠道。GitHub 仓库是唯一官方来源；镜像只原样分发文件，不修改内容。

## 可用渠道（2026-12-29 实测）

| 渠道 | 地址 | 实测 | 备注 |
|---|---|---|---|
| GitHub Releases（主渠道） | https://github.com/Baiyuxwd/modelcheck/releases/tag/v0.1.0 | 页面/API 正常；资产 CDN 间歇超时 | 海外首选 |
| jsDelivr CDN（推荐备用） | https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/modelcheck-free-v0.1.0.zip | 200，2.5s | 国内可直连；另有 fastly / gcore / testingcf 三个域名 |
| jsDelivr 校验和文件 | https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/SHA256SUMS.txt | 200 | 与 zip 同分支、同版本 |
| jsDelivr 单文件主程序 | https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@v0.1.0/modelcheck.py | 200 | 固定到 tag，不随 main 变化 |
| 源码包（codeload 自动生成） | https://codeload.github.com/Baiyuxwd/modelcheck/zip/refs/tags/v0.1.0 | 200，1.1s | 解压即用，不含模型源文件 |
| GitHub 分支只读文件 | https://raw.githubusercontent.com/Baiyuxwd/modelcheck/downloads/modelcheck-free-v0.1.0.zip | 取决于网络 | downloads 分支只放发布产物 |

本次实测未采用的渠道：

- 第三方 GitHub 加速站：gh-proxy.com、ghfast.top、ghproxy.net、ghproxy.cc、gh.llkk.cc、github.moeyy.xyz、mirror.ghproxy.com、gh-proxy.net 测试时均超时或返回 5xx，未列入正式渠道。
- Gitee / GitCode：站点可以访问，但创建镜像仓库需要单独注册账号，暂未开通；以后开通可作为第二镜像源。
- Gumroad：不用于本项目分发。

## 校验方式

下载后请校验 SHA-256，确认与 `SHA256SUMS.txt` 中记录一致：

Windows（PowerShell / CMD）：

```
certutil -hashfile modelcheck-free-v0.1.0.zip SHA256
```

macOS / Linux：

```
sha256sum -c SHA256SUMS.txt
```

期望值以 [SHA256SUMS.txt](https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/SHA256SUMS.txt) 为准，也见 GitHub Release 说明。

## 镜像结构与更新流程（维护者）

- `downloads` 分支是独立分支，只包含 `modelcheck-free-v0.1.0.zip`、`SHA256SUMS.txt`、`README.md` 三个文件。
- 发布新版本时：重新 `python tools/package.py` → 用新 zip 替换该分支文件 → 更新 `SHA256SUMS.txt` → 推送 `downloads` 分支 → 运行 `curl https://purge.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/` 刷新 jsDelivr 缓存。
- jsDelivr 是第三方 CDN，`@downloads` 内容与 GitHub 分支一致；如发现不一致，请以 GitHub 仓库 + 校验和为准。
- 镜像不包含 `pro/`、运营文档或任何模型源文件。
