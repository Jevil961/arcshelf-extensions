# 第三方组件

本仓库的 MIT License 适用于 ArcShelf 原创代码。下列组件各自保留原许可证与版权声明；图书、封面和来源网站不属于代码许可证授权范围。

| 组件 | 用途 | 许可证与上游 |
| --- | --- | --- |
| Gradle Wrapper | 获取并启动构建工具 | [Gradle Apache 2.0](https://github.com/gradle/gradle/blob/master/LICENSE)；Wrapper 脚本包含原始声明 |
| jsoup | 漫画和 HTML 小说示例解析 | [jsoup MIT](https://jsoup.org/license) |
| desugar_jdk_libs | 旧 Android Java API 兼容 | [Apache 2.0](https://github.com/google/desugar_jdk_libs/blob/master/LICENSE) |
| cryptography | 仓库 Ed25519 签名与验证工具 | [上游许可证](https://github.com/pyca/cryptography/blob/main/LICENSE) |

Android SDK、Android Gradle Plugin 和 GitHub Actions 在构建时从各自上游获取。本仓库不包含 Android SDK 或这些 Action 的副本。新增依赖请在 PR 中说明用途和许可证，并更新此文件。
