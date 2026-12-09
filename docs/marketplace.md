# 自主发布到插件市场

ArcShelf 3.0.7+81 起提供 GitHub 自动发现。作者在自己的公开仓库维护插件，用户直接浏览介绍、选择安装和更新，无需向 ArcShelf 投稿、创建上架申请或等待维护者审核。

## 发布步骤

1. 使用独立包名和稳定来源 ID 开发 APK，或准备宿主可兼容的 JSON 规则文件。先在手机中完成搜索、完整目录、正文分页和离线测试。
2. APK 使用自己的 Android 证书签名，上传到自己的 GitHub Release。沿用 API 1 的签名仓库描述与索引；仓库发布者密钥也由作者自己保管，不需要 ArcShelf 官方证书。JSON 上传固定版本文件并记录精确字节数和 SHA-256。
3. 在仓库根目录放置 `arcshelf-plugin.json`，按下面模板填写图标、简介、说明、许可和安装信息。一个仓库可以展示 1–16 个插件。
4. 在 GitHub 仓库 About → Topics 添加 **arcshelf-plugin**。仓库应为公开、未归档且非 Fork；以独立仓库发布。发现读取默认分支，不要求分支名必须是 main。
5. 在 APP 打开插件市场刷新。GitHub 搜索收录有延迟，网络、接口访问频率和资料格式也影响发现；尚未被收录时用户仍可手动添加仓库或本地导入。

市场只读取文件，不执行作者仓库中的脚本。作者自己发布、维护和纠错。插件收录不带“官方审核”承诺；不要使用他人的品牌、作者身份或未经授权的图书内容。插件资料中的许可仅说明插件代码或规则，不授予第三方作品版权。

## APK 展示资料

复制 [APK 模板](../templates/market-apk.json) 并填写真实字段。根目录的市场文件与 APK 内的 `assets/arcshelf-plugin.json` 是两个不同文件：前者负责介绍与发现，后者声明运行接口。

- `market_version` 为 1，`plugins` 是插件条目数组。
- 每个条目有稳定 `id`、`kind`（apk/json）、`name`、`summary`（最多 160 字）、`description`（最多 12000 字，纯文本）、`author`、`license`、`version_name`、递增 `version_code`、`min_host_build` 和 `content_types`（comic/novel）。
- `repository_url` 指向本作者仓库的 raw.githubusercontent.com 描述文件。`package_name` 对应签名索引的插件包名。版本必须与已签名索引一致。
- 图标可用 `icon_base64` 和 `icon_sha256`，沿用有界 PNG 规范：32–256 像素、最多 32 KiB。没有图标时使用宿主默认图标。
- `screenshots` 是 0–4 个本仓库的固定 PNG/JPEG 地址，建议使用 raw 地址；每张最多 2 MiB。详情页才下载截图。
- README 中写出插件名称、功能和说明，便于 GitHub 按关键词搜索。

已有签名仓库可以生成首次资料：

```text
python scripts/market_manifest_tool.py apk --repo 你的用户名/你的仓库 --directory .
python scripts/market_manifest_tool.py verify --repo 你的用户名/你的仓库 --directory .
```

生成工具不会覆盖已有文件。更新时编辑原条目，保留 id、包名、作者证书与仓库公钥，增加版本，再发布新的签名索引和市场资料。更换官方宿主证书不是插件发布条件。

## JSON 展示资料

复制 [JSON 模板](../templates/market-json.json)。以 APK 相同的展示字段填写，安装字段改为 `download_url`、`file_size`、`file_sha256`。下载地址必须属于自己的仓库；使用固定 Release tag，避免同版本文件变化。

工具可根据实际文件生成长度和散列。`--metadata` 指向模板中单个 plugins 条目的 JSON 文件：

```text
python scripts/market_manifest_tool.py json --repo 你的用户名/你的仓库 --file rules.json --metadata entry.json --directory .
```

APP 下载后先核对字节数和散列，再显示来源选择。无法兼容的规则不可导入；不允许覆盖另一个插件占用的来源 ID。同一插件低版本或同版本不同内容会被拒绝。更新由用户发起，不静默安装规则；卸载保留本地图书和进度。

## 无需中心发布者

自动发现直接查询 GitHub 标签。作者无需提交 PR，也无需把 APK、私钥或账号交给本仓库维护者。APK 仍沿用各作者自己的签名索引；JSON 使用作者仓库 HTTPS 与版本文件完整性验证。索引签名只用于证明文件来自固定发布者，不代表人工审查。

GitHub 网络失败会明确提示，可显示已缓存的资料；安装仍重新读取并验证文件。发现列表分页、缓存和有界并发，不需要用户登录或为 APP 配置 GitHub token。

参考：[GitHub 仓库搜索接口](https://docs.github.com/en/rest/search/search#search-repositories)、[Magpie 插件发现](https://usemagpie.ai/docs/zh/plugins#发布与上架)。

## 界面主题与 v2 市场

界面主题使用独立 `arcshelf-plugin.v2.json`，类别 `appearance`，最低宿主 3.2.0+85。新宿主优先读取 v2，文件不存在时再读取 v1。多类型仓库请在 v2 同时列出仍对新宿主提供的来源插件；旧客户端继续读取原 v1 文件。不要把主题条目放进 v1，以免破坏旧客户端发现。完整的原生布局树、模板和发布命令见 [界面主题开发](appearance.md)。
