# 功能 APK 与界面 ZIP

来源参考见 [api-and-json.md](api-and-json.md)。本页仅在开发工具动作、主题或布局时阅读。

## 以当前代码为准

SDK 的 `docs/feature-plugins.md`、宿主的 `docs/FEATURE-PLUGINS.md` 与 `docs/UI-PACKS.md` 是详细协议。先读可用的本地副本；没有本地副本时从当前公开仓库读取。不要给插件编造宿主尚未实现的数据授权、组件或执行环境。

Feature API 1 最低宿主 build 103；标准 ZIP 的市场导入和分类元数据完整工作流使用 build 106 或更新版。Source API 1 与 Feature API 1 分开运行，旧来源插件无需改成工具插件。

## 开发功能 APK

在已核对提交的 SDK 目录执行：

```text
python scripts/new_feature_plugin.py --directory ../my-reading-tool --package org.author.readingtool --name 我的阅读工具
```

工具复制 SDK 主代码和 Gradle Wrapper，生成 `:sdk`、`:plugin`，不联网、不创建仓库、不签名、不覆盖现有目录。检查并替换作者、许可、应用标签、动作和说明；自带 `text.trim` 是最小示例，不代表作者需求已实现。

关键位置：

- `plugin/src/main/assets/arcshelf-feature.json`，`kind: feature`、独立包名和服务。
- `ToolsService` 继承 `FeaturePluginService`，实现 `executeAction(action, parameters, context, progress)`。
- Provider authority 为 `${applicationId}.arcshelf.feature`，服务 action 为 `com.arcshelf.plugin.FEATURE_V1`；不能复用来源 authority 和描述文件。

宿主按字段声明自动生成表单。支持文字、多行文字、数字、布尔和枚举；当前每动作最多 16 个字段、每插件 64 个动作。先用已有字段和结果容器实现功能，再决定是否确需宿主扩展。

按动作索取必要授权：`selection.read` 是用户主动提供的文字，`work.read` 是当前作品／章节信息，`files.read` 是用户明确选择的临时只读文件，`notes.write` 把结果作为宿主笔记保存。`network` 仅为声明，Android 控制独立 APK 的真实权限，不能声称宿主沙箱能阻止所有网络行为。没有全库扫描、宿主原始数据库、账号或 Cookie 授权。

支持任务进度、排队、取消与 10–300 秒时限；循环和耗时处理要检查 `progress.checkCancelled()`。文件输入和导出上限 1 MiB，文字与总结果另有宿主边界；以详细协议为准，不静默截断后宣称完整。临时 URI 任务结束撤销，不保存 URI 当长期文件地址。

构建 `gradlew.bat :plugin:assembleRelease` 后仍需作者自己的长期证书签名，未签名输出不能直接发布。作者证书与主 APP 不同，也不强制官方证书。真实安装、信任、启用、动作授权、结果和导出都验证后再生成市场资料：

```text
python scripts/feature_market_tool.py --apk MyTool.apk --repo AUTHOR/REPO --tag v1.0.0 --id my-tool --apksigner /path/to/apksigner --output arcshelf-plugin.v2.json
```

Windows 传 Build Tools 的 `apksigner.bat`。工具读取实际 APK 包名、版本、证书、大小和哈希，不上传。已有市场文件需合并，不能覆盖其他作者条目。功能项使用市场 v2 的 `kind: feature`、`category: tools`、`capabilities: [feature_actions]`，直接指向作者 Release APK；不强行套入来源 APK 的签名索引。公开完整回读后才推进入口。

## 制作界面 ZIP

从 **设置 → 外观 → 界面包与主题 → 制作界面包** 导出 iPhone／Google 模板 ZIP。编辑后直接压缩即可，不要求改成 `.arcshelf-ui`；旧后缀与单 JSON 继续兼容。当前没有可视化拖拽编辑器，不能告诉作者已经有一键可视化设计工具。

清单位于 ZIP 根目录 `manifest.json`，可选覆盖文件列入 `layers`。例如 `{"layers":["layers/layout.json"]}` 按声明顺序覆盖；不能把外层文件夹一起压入。使用系统 `zipfile`／标准压缩工具即可生成，打包前校验 JSON、引用和大小。

当前边界：

- ZIP 压缩前后均 ≤512 KiB，一个清单和最多 16 个 JSON 图层；允许空 `layers/` 目录项。不带图片、字体、脚本、可执行文件、额外说明文件或任意路径。
- 根模板 `iphone`／`google`，`template_revision: 1`；`extends` 指向已安装父包，最多 8 层。对象按键合并，数组和布局树整体替换。
- 首页与详情支持 `column`、`row`、`card`、`text`、`gap`、`slot`、`action`。原生必要槽位必须保留，长书目／章节列表仍懒加载；其他页面目前使用原生分区排序，不能声称 ZIP 可以重写每一页任意控件。
- 功能按钮使用 `{"type":"action","label":"文字工具","action":"org.author.readingtool/text.trim"}`。只打开对应表单，不自动安装、信任、授权或执行插件；预览不执行。
- 稳定 ID、作者、许可、版本、最低宿主明确填写；更新递增版本，同 ID 同版本不可换内容。兼容父包缺失、更新失败与撤销，避免破坏现有界面。

导入宿主预览、安装并应用后再验证：浅深色、大字体、窄屏、横屏、原生槽位的真实操作、按钮缺插件时的提示。ZIP 不能实现的新功能由功能 APK 或宿主贡献实现，不在包里塞 Web UI 或动态 Flutter。

市场使用 v2 的 `kind: theme`、`category: appearance`、`app_theme`／`interface_layout` 等实际能力，版本与清单一致；`download_url` 指向作者固定版本 Release 的 ZIP，按完整文件计算大小与 SHA-256。继承第一方模板的许可与第三方声明需遵守，不能把宿主的非商用代码改标为 MIT。
