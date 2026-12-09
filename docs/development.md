# 开发入门

## 环境与工程

- JDK 21。
- Android SDK Platform 36 和 Build Tools 36.0.0，设置 `JAVA_HOME`、`ANDROID_HOME`。
- Windows 正式签名脚本需要 PowerShell 7；仓库工具需要 Python 3.11+ 和 `requirements-tools.txt`。
- Gradle Wrapper 已包含在根目录。首次编译需要下载 Android Gradle Plugin、jsoup 和 desugaring 库；不需要 Flutter。

```text
gradlew / gradlew.bat      独立 Gradle Wrapper
plugins/sdk               API 1 的流式 IPC 与可选宿主验证
plugins/shared            HTML 示例共用的网络与解析辅助
plugins/baozi             漫画 HTML 示例
plugins/kuwo              小说 JSON API 示例
plugins/biquge            HTML 小说分页参考，未上架
scripts                   签名构建、元数据校验与索引工具
tests                     仓库信任、更新与完整性回归
repository.json           首次信任描述
index.*.json              按宿主包名签名的插件索引
```

## 创建插件

1. 按数据类型复制一个示例目录，加入 `plugins/settings.gradle.kts`。
2. 修改模块名、Java 包、Gradle `namespace` 和 `applicationId`，不要沿用示例包名发布自己的项目。
3. 修改 `arcshelf-plugin.json`：作者、名称、说明、来源 ID、HTTPS 域名和实际支持的能力。
4. 保留 SDK Provider、激活 Activity 和 SOURCE_V1 服务 action。宿主证书限制由插件作者自行选择，默认不启用。
5. 实现 `executeRequest(source, method, args)`，完整接口见 [API 1](../plugins/README.md)。
6. 生成自己的图标。APK 内 PNG 限 32–256 像素、32 KiB、8 位、非交错单帧。
7. 增加 `versionCode` 和 `versionName`，在 ArcShelf 导入你签名的 APK 测试。

`discover` 是可选能力，没有发现接口时不要声明它。没有下一页时返回空数组；目录与正文分页由插件完整处理，失败必须报错。来源、作品和章节 ID 应保持稳定，避免更新后书签失效。

### 分类书库

宿主 build 106 起保留来源描述中的可选 `filter_options`，直接渲染分类和作品列表。键支持 `genre`、`status`、`region`、`sort`，值为实际支持的中文选项数组，例如 `"filter_options":{"genre":["科幻","冒险"],"status":["连载中","已完结"]}`。每项最多 256 个不重复、非空且不超过 64 字的选项，总描述不超过 64 KiB；相应插件的 `min_host_build` 应设为 106 或更新版本。

`discover` 收到对应的所选文字，未选择时为空值；作者映射到源站真实参数，翻页时保留所有条件。不支持的选项应明确报错。`discover_views` 也必须对应真实列表，不能把同一接口伪装成“热门／更新”等不同榜单。旧插件无此字段仍能浏览和搜索，API 1、来源与作品 ID 不变。

## 编译与检查

```bash
python -m pip install -r requirements-tools.txt
python -m unittest discover -s tests -v
python scripts/check_project.py
python scripts/plugin_repository_tool.py verify .
./gradlew -p plugins :sdk:testDebugUnitTest :sdk:assembleRelease :baozi:assembleDebug :baozi:assembleRelease :kuwo:assembleRelease :biquge:assembleRelease lint --console=plain
```

Windows 将 `./gradlew` 换成 `./gradlew.bat`。`build/outputs` 中的未签名 APK 仅供开发，不是市场成品；公共 Android debug 证书也不能作为正式作者证书。

## Windows 正式签名

```powershell
./scripts/build_source_plugins.ps1 -Modules baozi,kuwo
```

脚本首次创建独立的插件作者证书，保存在 Windows 用户目录 `.arcshelf/signing`，口令由 DPAPI 保护。成品与校验记录写入被 git 忽略的 `plugin-releases/`。可用 `-Keystore`、`-CredentialFile`、`-Alias` 指定你已有的插件证书。

不要覆盖发布过的相同版本；必须增加版本号并保留原证书。签名材料不能放入项目或上传 PR。DPAPI 文件通常不能在另一台电脑直接解密，换机前应安排独立加密备份。

Linux/macOS 作者可以自行使用 Android Build Tools 的 `zipalign` 与 `apksigner`，但同样必须校验 API 24–27、28–32、33–36 的证书一致性，并提供大小和 SHA-256。请使用自己的插件签名，不使用宿主证书。

## 手机联调

在支持 API 1 的 ArcShelf 中打开「插件市场 → 已安装 → 导入本地 APK」，核对作者并由系统安装。通过本地导入测试不要求先公开上架。

插件在自己的 UID 运行，宿主不传账户令牌或离线文件。默认 SDK 不限制调用宿主的包名或证书；自签名宿主、第三方兼容宿主和正式 ArcShelf 均可按 API 1 调用，也不要求使用 ArcShelf 的签名材料。正式插件同样可以采用这个默认策略。

作者需要限定调用方时，可覆盖 `requiresHostCertificateVerification()` 返回 `true`，并在 `isTrustedHost(name, certificateSha256)` 中填写自己的包名和证书允许列表。两者要配合使用：仅开启校验而未提供允许列表时，所有调用方都会被拒绝。受 Android 包可见性限制，启用此策略后应在 Manifest 的 `<queries>` 中声明允许的宿主包名，并测试最低及最新 Android 版本。完整示例见 [API 1 的宿主访问策略](../plugins/README.md#宿主访问策略)。

至少验证搜索、完整目录、第一／中间／末章、漫画图片顺序、小说长章与分页、网络失败、取消和重试。静态构建成功不能替代手机实测。完成后按[贡献指南](../CONTRIBUTING.md)提交 PR。
