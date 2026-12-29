# ModelCheck — 发布产物分支（downloads）

本分支只存放 ModelCheck 免费版的发布产物，供 jsDelivr CDN 镜像使用；源码、文档与 Issue 请前往 `main` 分支。

## 文件

| 文件 | 说明 |
|---|---|
| `modelcheck-free-v0.1.0.zip` | 免费版 v0.1.0 完整包（MIT，零依赖，Python 3.9+） |
| `SHA256SUMS.txt` | 上述 zip 的 SHA-256 校验和 |

## 下载地址（镜像）

- jsDelivr：`https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/modelcheck-free-v0.1.0.zip`
- 备用域名：`fastly.jsdelivr.net` / `gcore.jsdelivr.net` / `testingcf.jsdelivr.net`（替换 `cdn.jsdelivr.net`）
- 校验和：`https://cdn.jsdelivr.net/gh/Baiyuxwd/modelcheck@downloads/SHA256SUMS.txt`

## 校验

```
sha256sum -c SHA256SUMS.txt        # macOS / Linux
certutil -hashfile modelcheck-free-v0.1.0.zip SHA256   # Windows
```

主仓库：https://github.com/Baiyuxwd/modelcheck
