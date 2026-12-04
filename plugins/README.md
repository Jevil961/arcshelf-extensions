# ArcShelf APK 插件 SDK · API 1

ArcShelf 2.7.0+72 起提供不预装在线来源的本地阅读宿主。漫画和小说来源作为独立 Android APK 安装，可以展示图标、单独更新、停用和卸载。用户主动添加仓库或导入本地 APK 后，才会出现对应在线来源。SDK、协议和漫画／小说示例随此开发包提供。此协议属于 ArcShelf，不直接运行 Mihon 插件 APK。

## 独立仓库

支持 GitHub `用户名/仓库名` 或自托管 HTTPS 的 `repository.json`。仓库元数据、公钥、分包索引和发布流程见 [仓库格式](../docs/repository-format.md) 与 [维护者发布手册](../docs/publishing.md)。本工程只包含 SDK、插件和公开元数据，不包含宿主私有源码与后台工程。

索引使用独立 Ed25519 发布者密钥签名，APK 继续使用各作者的 Android 证书。两者均不同于宿主的更新签名密钥。移除仓库或卸载插件不会删除已导入或已下载图书及阅读记录。

## 快速开始

需要 JDK 21、Android SDK 36、PowerShell 7，以及根目录 Gradle Wrapper。源码仓库内运行：

```powershell
$env:JAVA_HOME = '你的 JDK 路径'
$env:ANDROID_HOME = '你的 Android SDK 路径'
./scripts/build_source_plugins.ps1
```

根目录包含 `gradlew.bat`、`gradlew` 和 `gradle/wrapper`，不需要安装 Flutter 或 Python 引擎。Gradle 会下载 Android 插件、jsoup 和 Java API 兼容库。首次编译需要联网。

正式成品写入 `plugin-releases`。脚本生成独立插件作者证书，保存在用户目录 `.arcshelf/signing`，凭据由 Windows DPAPI 保护，不进入源码、APK 或服务器。请离线备份作者证书及凭据；同一包名的更新必须沿用原证书，并增加 `versionCode`。也可以使用脚本的 `-Keystore`、`-CredentialFile`、`-Alias` 参数指定自己的签名材料。不能直接发布 `build/outputs` 中的未签名包或 Android 公共 debug 证书包。

## 新建一个插件

1. 复制 `baozi`（漫画 HTML）、`kuwo`（小说 JSON API）或 `biquge`（小说 HTML）目录，修改模块名，并加入 `plugins/settings.gradle.kts`。
2. 修改 Gradle 中的 `namespace`、`applicationId`、版本和 Java 包名。使用自己的唯一包名。
3. 修改 Manifest 中的 `service`。必须导出服务并声明 `com.arcshelf.plugin.SOURCE_V1` action；不需要桌面图标。
   保留 SDK `SourcePluginProvider`，authority 必须为 `${applicationId}.arcshelf.plugin`，`exported=true`。实际请求使用此固定入口的流式跨进程接口，不启动长期后台服务。
   同时保留 SDK `PluginEntryActivity` 的 `com.arcshelf.plugin.ACTIVATE_V1` 入口。Android 15 上新装或强行停止的插件需要用户从宿主激活，之后才能绑定服务。宿主会在本次安装返回时完成激活；外部安装的插件在「已安装」中点「激活插件」。激活入口不申请额外权限、不执行网络请求，完成后立即返回宿主。
4. 修改 `src/main/assets/arcshelf-plugin.json` 中的包名、服务类、作者、来源声明及网络域名。一个 APK 支持 1–16 个来源。
5. 继承 `SourcePluginService`，实现 `executeRequest(source, method, args)`。可以用 Java 或 Kotlin；Kotlin 项目自行配置 Android Kotlin 插件并添加 Kotlin stdlib 依赖（本示例全为 Java，因此关闭了自动携带 Kotlin 运行库）。不要修改 API 1 的 Binder 描述符及数据格式。
6. 用 `-Modules 你的模块名` 构建签名包，在 APP「插件市场 → 已安装 → 导入本地 APK」测试，首次本地导入需要信任作者。

插件只可申请 INTERNET、ACCESS_NETWORK_STATE。市场目前接受纯 Java/Kotlin、minSdk 24、targetSdk 36、非调试签名 APK，最大 32 MB。不能增加读取主程序目录、联系人、短信、安装器、无障碍或悬浮窗权限。网络地址必须 HTTPS，并列在来源 `allowed_hosts`；不允许 localhost、私网地址、任意 URL 作为作品 ID。

## 插件图标

在 `src/main/assets/arcshelf-plugin-icon.png` 放置自己的 PNG，并在描述文件声明 `"icon": "assets/arcshelf-plugin-icon.png"`。PNG 不超过 32 KiB，宽高各 32–256 像素、8 位、非交错、单帧，推荐透明背景的 128×128 或 256×256。不要填写外部图片 URL。旧的无图标插件仍可使用，宿主以名称首字和固定配色显示占位图。

系统安装器的图标由 Android Manifest 决定。示例将同一份 PNG 放进 `src/main/res/drawable/plugin_icon.png`，通过 `android:icon="@drawable/plugin_icon"` 引用，所以市场、已安装列表和系统安装提示使用同一个标识。

后台从已验证签名的 APK 中提取 PNG，检查文件大小、像素、CRC 与解压上限，将图标字节和 SHA-256 一起纳入市场签名。客户端直接显示已校验的数据，无需额外请求网站图标。更换图标后照常递增插件版本、沿用作者证书再发布。

示例带有可编辑的 `icon.svg`。附带的 `scripts/generate_source_plugin_icons.py` 可以重新生成三款示例图标，仅修改图标时需要 Python/Pillow；构建已有 SDK 和插件不需要安装它们。

## 来源描述

```json
{
  "api_version": 1,
  "package_name": "com.example.myplugin",
  "name": "我的来源插件",
  "author": "作者名",
  "description": "提供漫画与小说来源",
  "service": "com.example.myplugin.MyService",
  "min_host_build": 66,
  "icon": "assets/arcshelf-plugin-icon.png",
  "sources": [{
    "id": "my_source", "name": "我的来源", "content_type": "comic",
    "base_url": "https://example.com", "referer": "https://example.com/",
    "allowed_hosts": ["example.com"],
    "capabilities": ["search", "discover", "work", "chapter"],
    "discover_views": ["updates", "popular"]
  }]
}
```

来源 ID 在插件内必须唯一且固定。ArcShelf 将包名与来源 ID 组合成稳定命名空间；不要因站点换域而修改这两个值，否则原阅读记录无法自动关联。作品和章节 ID 同样必须稳定，不应嵌入易变的域名。

## 四个接口

`search` 参数 `{query,page}`；`discover` 参数 `{view,page,genre,status,region,sort}`。页码从 1 开始。返回作品 JSON 数组；无下一页时返回空数组，不能重复第一页。没有分页的源必须在 page > 1 时返回空数组。

```json
[{"work_id":"42","title":"作品名","author":"作者","cover":"https://example.com/42.jpg","description":"简介","tags":[],"chapters":[]}]
```

`work` 参数 `{work_id}`，返回同一作品的详情与**全部章节目录**：

```json
{"work_id":"42","title":"作品名","cover":"https://example.com/42.jpg","chapter_count":2,"chapters":[{"chapter_id":"42__1","title":"第一章","index":0},{"chapter_id":"42__2","title":"第二章","index":1}]}
```

`chapter` 参数 `{chapter_id}`。漫画返回：

```json
{"chapter_id":"42__1","content_type":"comic","assets":[{"url":"https://example.com/page1.jpg","sort":0,"fallback_urls":[]}]}
```

小说返回：

```json
{"chapter_id":"42__1","content_type":"novel","text":"完整正文\n\n第二段……"}
```

`source` 字段由宿主重写为稳定来源 ID。完整目录分页、正文分页、顺序和去重由插件负责。不能把目录预览、付费预览、广告、验证码或失败的后续分页当成完整内容。请求失败直接抛异常，用户可以重试或换源；不要吞掉错误后返回部分结果。

## IPC 与生命周期

宿主通过 `ContentResolver.openTypedAssetFileDescriptor` 调用 `content://插件包名.arcshelf.plugin/request`，MIME 为 `application/vnd.arcshelf.source+json`。Bundle 的 `request` 字段是不超过 16 KiB 的 JSON：`{api:1,request_id,source,method,args}`；SDK 立即返回带文件描述符的流，随后在工作线程写入 UTF-8 JSON `{ok:true,data:...}` 或 `{ok:false,error:...}`。返回值最多 8 MiB；目录正文不会占用 Binder 的 1 MiB 事务缓冲区。取消通过 Android `CancellationSignal` 传递。

SDK 还保留服务端固定 Binder 协议 `com.arcshelf.plugin.ISourcePlugin.v1`：事务 1 为 execute(requestJson) → ParcelFileDescriptor，事务 2 为单向 cancel(request_id)。宿主当前使用 Provider 流式入口，避免依赖第三方系统的后台服务启动行为。两个入口共用解析器、可选的宿主访问策略及容量限制，取消操作按调用 UID 隔离。

插件最多同时处理 4 个任务、排队 16 个任务。宿主在约 40 秒后取消超时任务并关闭管道，插件的空闲工作线程可在 20 秒后回收。HTTP 自身仍要设置连接/读取超时，检查线程中断并关闭连接。插件在自己的 UID 和进程中运行，不能访问宿主内部账号、离线书库或阅读记录。宿主只传搜索词与作品/章节编号，不传账号令牌。

## 宿主访问策略

默认不限制调用宿主的包名或签名证书。任何实现 API 1 的应用均可调用插件，无需 ArcShelf 证书；此策略同时适用于调试和正式插件。默认策略不查询调用方的安装信息，第三方宿主无需被预先写入插件的 `<queries>`。

如果插件作者需要限制调用方，可自行启用证书校验，并配置自己的允许列表：

```java
@Override protected boolean requiresHostCertificateVerification() { return true; }

@Override protected boolean isTrustedHost(String packageName, String certificateSha256) {
    return "org.example.reader".equals(packageName)
        && "填写该宿主实际的64位小写SHA256证书指纹".equals(certificateSha256);
}
```

启用校验后，需在插件 Manifest 的 `<queries>` 中声明允许的宿主包名，并在 Android 24、28 和最新版本测试。未实现 `isTrustedHost()` 的允许列表时默认全部拒绝。迁移旧的自定义 SDK 时，若要保留原有 `isTrustedHost()` 限制，也需显式开启 `requiresHostCertificateVerification()`。

这项开关只决定哪些宿主可以调用插件接口。插件 APK 仍由作者长期持有的证书签名，安装和更新仍校验作者身份、包名、散列及仓库签名。

## 发布和管理

本仓库通过 GitHub PR 接收代码，由 `@Jevil961` 审核与实测。合并不会自动上架。作者保管 Android 证书并提供签名 APK；维护者验证实际附件后更新独立 Ed25519 仓库索引，用户再主动安装。

- [贡献与审核](../CONTRIBUTING.md)
- [作者开发和签名](../docs/development.md)
- [维护者发布与续签](../docs/publishing.md)
- [仓库格式与信任](../docs/repository-format.md)

`baozi` 与 `kuwo` 提供可选的签名示例 APK，直接在手机请求公开来源。酷我没有发现接口，只声明搜索、详情和章节能力。`biquge` 是 HTML 小说分页参考，因原站不稳定而未上架。卸载或撤销插件不会删除离线图书和阅读记录。
