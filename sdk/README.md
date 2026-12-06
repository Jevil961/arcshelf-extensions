# ArcShelf APK 插件开发入口

这是应用内「开发资源」对应的稳定入口。SDK 源码位于 [plugins/sdk](../plugins/sdk)，示例和发布流程与主应用独立维护。

- [SDK Java 接口与服务](../plugins/sdk/src/main/java/com/arcshelf/plugin/sdk)
- [漫画示例 Baozi](../plugins/baozi)
- [小说示例 Kuwo](../plugins/kuwo)
- [最小小说示例 Biquge](../plugins/biquge)
- [仓库说明与开发文档](../README.md)
- [提交插件与审核规范](../CONTRIBUTING.md)

当前使用 ArcShelf API 1。插件是单独的 Android APK，通过独立服务提供描述、搜索、发现、详情、目录与章节内容；不把外部 dex 或原生库直接加载到主应用。插件名称、图标、内容类型、稳定来源 ID 和允许访问的公开主机需要在描述文件中声明。

默认 SDK 不强制官方 ArcShelf 证书。开发者可以自行选择宿主身份策略；主应用仍会要求用户确认插件作者，并校验 APK 的版本、整包哈希和作者证书。自己的包名和签名应保持延续，更新时增加版本号。

ArcShelf 开源版的可选示例仓库为 `Jevil961/arcshelf-community`；首次安装不添加仓库或插件。现成 Mihon / Komikku APK 使用不同接口，不能作为 ArcShelf API 1 插件直接运行。
