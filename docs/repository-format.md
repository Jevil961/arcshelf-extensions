# 仓库格式与信任

ArcShelf API 1 使用静态 HTTPS 文件分发插件元数据，APK 作为 GitHub Release 附件保存。不需要后端解析服务，也不需要用户提交 GitHub 令牌。

## 首次信任描述

`repository.json` 包含 `repository_version: 1`、名称、主页、`key_id`、32 字节 Ed25519 公钥的 Base64，以及 `indexes`。索引按宿主包名分别绑定：

| 宿主包名 | 索引 |
| --- | --- |
| `com.arcshelf.preview` | `index.preview.json` |
| `com.arcshelf.arcshelfapp` | `index.production.json` |

APP 会把 `owner/repository` 展开为 `https://raw.githubusercontent.com/owner/repository/main/repository.json`，也接受自托管 HTTPS 描述地址。首次添加时用户核对公钥 SHA-256，之后固定该发布者。描述文件本身不能证明发布者可信，必须从可信渠道核对指纹。

## 签名索引

以下字段按键排序、紧凑 UTF-8 JSON 编码，再加上上下文前缀 `ARCSHELF-APK-REPOSITORY-V1` 和一个 NUL 字节，用 Ed25519 签名：

```text
repository_version, sequence, host_package, issued_at, expires_at, plugins
```

`signature_alg` 固定为 `ed25519`，`key_id` 必须匹配描述文件，`signature` 为 64 字节签名的 Base64。`sequence` 必须单调递增，同一序号不能改变内容。时间为 UTC Unix 秒；有效期不超过 90 天，工具默认签发 89 天。允许签发时间有不超过五分钟的时钟偏差。

索引最多 128 个插件，整个 JSON 不超过 2 MiB。插件项包含包名、版本、作者证书 SHA-256、APK SHA-256、精确字节大小、HTTPS 下载地址、API 描述与状态；PNG 图标字节及散列可纳入签名。APK 上限 32 MiB。

| 状态 | 含义 |
| --- | --- |
| `ready` | 可供用户主动安装和在线调用 |
| `disabled` | 暂停提供与在线访问 |
| `revoked` | 撤销该插件的在线信任 |

撤销和停用都通过新的、更高序号的签名索引发布，不删除设备上的离线图书。被离线设备缓存的旧信任只能在刷新或过期后改变，撤销不是远程即时抹除。

## 下载与缓存

宿主使用独立、不附带账户凭据的网络请求获取仓库，支持 ETag。先验证签名、宿主绑定、有效期和序号，再展示插件。下载 APK 后还需校验大小、散列、作者证书、包名、版本和描述，最后由 Android 系统安装器确认。

索引不承载 Dart、JavaScript、原生库、Cookie、账户令牌或秘密规则。可执行实现只存在于作者签名 APK 中，由用户明确安装。

## 维护命令

```bash
python scripts/plugin_repository_tool.py verify .
python scripts/plugin_repository_tool.py verify . --require-assets
python scripts/plugin_repository_tool.py stage . --apk plugin-releases/MyPlugin.apk --proof plugin-releases/MyPlugin.apk.json --download-url https://github.com/OWNER/REPO/releases/download/TAG/MyPlugin.apk
python scripts/plugin_repository_tool.py status . --package com.example.plugin --status disabled
```

`stage` 和 `status` 只修改待发布元数据，之后必须重新签名。校验记录是构建辅助证据，不能替代对 APK 的独立 Android 签名核验。签名、上传和回读步骤见[发布手册](publishing.md)。
