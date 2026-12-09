<p align="center"><img src="docs/assets/banner.svg" alt="ArcShelf Extensions — 让喜欢的故事，有更多入口" width="860"></p>

<p align="center">
  <a href="https://github.com/Jevil961/arcshelf-extensions/actions/workflows/validate.yml"><img src="https://github.com/Jevil961/arcshelf-extensions/actions/workflows/validate.yml/badge.svg" alt="仓库检查"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6d67d8" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/ArcShelf-API%201-698cda" alt="ArcShelf API 1">
  <img src="https://img.shields.io/badge/Android-7.0%2B-488e80" alt="Android 7.0 及以上">
</p>

ArcShelf 的漫画与小说插件仓库，也是开发者 SDK。内容来源使用独立 APK／JSON，界面使用原生主题配置，均由用户按需选择。

APP 从本地阅读开始，不预装在线来源。喜欢哪个来源，由你自己选择。

## 插件市场

在 ArcShelf 3.0.7+81 或更新版本进入 **插件 → 插件市场**，直接浏览、搜索、查看详情并选择安装。APP 根据作者的 GitHub 标签和展示资料自动发现插件，不预装或自动启用任何来源。APK 与 JSON 均由各自作者发布和维护。

## 界面主题

从配色到排版：重组首页与详情、调整封面与列表、切换导航样式。提供两套可直接导入的布局示例，以及创建、校验和自主发布工具。需要支持界面 API 1 的 ArcShelf 3.2.0+85；不会自动安装主题。

[界面主题开发与示例 →](docs/appearance.md)

## 添加到 ArcShelf

在 [ArcShelf 社区版](https://github.com/Jevil961/arcshelf-community/releases/latest) 中进入 **插件 → 插件仓库**，点击 **添加 ArcShelf 仓库**，核对发布者并确认。支持仓库功能的旧版 ArcShelf 也可以手动添加：

```text
Jevil961/arcshelf-extensions
```

也可以粘贴完整地址：社区版使用 [repository.community.json](https://raw.githubusercontent.com/Jevil961/arcshelf-extensions/main/repository.community.json)，旧宿主使用 [repository.json](https://raw.githubusercontent.com/Jevil961/arcshelf-extensions/main/repository.json)。较早的社区版若无法通过简写添加，请直接使用社区版地址。确认发布者后，回到 APK 扩展，选择需要的插件并由 Android 系统完成安装。首次添加时请核对公钥 SHA-256：

```text
b2f1a045ff3c2bd9776da57d9c5dffd67095e087099ae74bf775cdb78014e5e2
```

移除仓库、停用或卸载插件，会停止相关在线访问，已下载图书和阅读记录会保留。[使用说明与常见问题 →](docs/usage.md)

> 本仓库发布插件和 SDK，宿主 APP 通过独立渠道提供。旧版 APP 没有仓库入口时，需要先安装支持此功能的版本。ArcShelf 自有 API 1 与 Mihon 接口不同，不能直接安装 Mihon 扩展后在 ArcShelf 使用。

## 首批插件

| 插件 | 内容 | 能力 | 状态 |
| --- | --- | --- | --- |
| <img src="plugins/baozi/src/main/assets/arcshelf-plugin-icon.png" width="36" alt="包子漫画"> **包子漫画** | 漫画 | 25 种题材、地区与状态组合筛选、分页书库、搜索与阅读 | 可选安装 · 1.0.7，需宿主 build 106 |
| <img src="plugins/kuwo/src/main/assets/arcshelf-plugin-icon.png" width="36" alt="酷我小说"> **酷我小说** | 小说 | 搜索、目录、文字章节 | 可选安装 · 1.0.2 |
| <img src="plugins/biquge/src/main/assets/arcshelf-plugin-icon.png" width="36" alt="HTML 小说示例"> **HTML 小说示例** | 小说 | HTML 解析、目录与正文分页参考 | 仅供开发 · 未上架 |

已签名 APK 和校验信息在 [Releases](https://github.com/Jevil961/arcshelf-extensions/releases)。网页可访问不代表每个作品都能完整阅读；上游变化、网络、登录和付费限制仍会影响插件。发现问题时请[提交来源故障](https://github.com/Jevil961/arcshelf-extensions/issues/new?template=source-bug.yml)，不要上传账号或 Cookie。

## 开发一个插件

想让 AI 帮你完成开发，可以使用本仓库的 [ArcShelf 插件开发 Skill](skills/arcshelf-plugin-developer/SKILL.md)。将整个 `skills/arcshelf-plugin-developer` 文件夹放到 AI 工具支持的 Skills 目录；Codex 可使用用户目录下的 `.codex/skills`。其他 AI 也可以直接读取入口和其中链接的参考，按实际工程继续实现。

```text
使用 $arcshelf-plugin-developer，为我提供的网站开发可分类浏览的漫画插件。
请自行核对 SDK，完成真实适配、分页、完整目录和宿主验证，使用我自己的证书打包。
只交付本机产物；需要发布时我会明确提供目标仓库。
```

Skill 按需区分来源 APK、网络 JSON、功能 APK 和界面 ZIP，提供取证、生成器、调试与验收流程。生成骨架不代表开发完成；APK 安装、启用和使用均需实际验证。[AI 开发过程与任务示例](skills/arcshelf-plugin-developer/references/ai-workflow.md)。

准备 **JDK 21、Android SDK 36 / Build Tools 36.0.0**。无需 Flutter、Python 引擎或 ArcShelf 后台。

```bash
# Linux / macOS：编译 SDK 和示例，输出未签名的开发产物
./gradlew -p plugins :sdk:assembleRelease :baozi:assembleRelease :kuwo:assembleRelease
```

```powershell
# Windows / PowerShell 7：构建并使用你自己的插件证书签名
./scripts/build_source_plugins.ps1 -Modules baozi,kuwo
```

从漫画 HTML、小说 JSON API 或 HTML 小说示例开始，实现 `search`、`discover`、`work`、`chapter` 四类接口。使用自己的包名、来源 ID、图标和作者证书；测试时可以从 APP 导入本地 APK。

SDK 默认不限制宿主包名或证书，自签名和第三方兼容宿主也可接入。作者需要限定调用方时，可以自行开启[宿主证书允许列表](plugins/README.md#宿主访问策略)。插件 APK 和仓库索引的签名校验继续保留。

插件作者可用自己的证书、MT 或 `apksigner` 签名，不需要官方 ArcShelf 证书。客户端不要求同时具备 v1/v2/v3，实际安装遵循目标 Android 系统的验证要求；发布到本仓库的插件另需通过 Android 7.0 及以上各 API 范围的兼容检查。后续升级须保留同一作者证书。

- [开发入门](docs/development.md) — 工程结构、编译、签名和联调
- [API 1 完整协议](plugins/README.md) — 数据格式、分页、IPC、取消与容量限制
- [仓库格式](docs/repository-format.md) — 描述文件、签名索引与首次信任
- [贡献指南](CONTRIBUTING.md) — 新来源、修复与提交要求

## 作者自主发布

自己的 GitHub 仓库 → 发布 APK 或 JSON → 填写展示资料 → 添加 **arcshelf-plugin** 标签 → APP 自动发现 → 用户查看介绍并安装。

ArcShelf 3.0.7+81 起无需向本仓库投稿或等待上架审核。作者维护自己的插件、版本和发布材料；市场收录显示作者仓库，不冒用人工审核标识。[发布指南与模板 →](docs/marketplace.md)

本仓库的 SDK、示例和工具仍接受代码贡献；修改这些工程文件可提 PR。工程代码合并与第三方插件市场发现相互独立。

签名密钥不放在 PR 工作流中。Android 作者证书、仓库发布者密钥、宿主更新密钥各自独立。[维护者发布手册 →](docs/publishing.md)

## 项目边界

本仓库公开插件 SDK、示例源码和仓库工具，不包含宿主私有源码、账号后台、服务器数据或签名私钥。GitHub 托管源码、签名索引与 Release APK；章节和图片仍由手机上的插件向来源网站请求。

原创代码采用 [MIT License](LICENSE)。第三方图书、图片、商标及服务不随此许可证授权。插件不得绕过付费、登录、验证码或访问控制。安全问题请按 [SECURITY.md](SECURITY.md) 私下报告。



## 功能 APK

`plugins/reading-tools` 提供可独立安装的阅读工具：摘录笔记、文字统计、清理、替换、目录提取、逐行去重、Markdown / EPUB 导出、系统朗读、TXT 提取、文件校验和图片信息。当前版本 1.0.3，无需网络和书源，要求 ArcShelf build 103。安装后从 **插件 → 功能插件** 启用并打开。接口与发布见 [功能扩展 API 1](docs/feature-plugins.md)。
