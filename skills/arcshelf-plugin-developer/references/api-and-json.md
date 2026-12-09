# API 1 和 JSON 规则

这是已实现接口的摘要；修改 SDK 或宿主后重新核对源码，不能猜字段。详细源文件位于扩展工程 `plugins/README.md`、`plugins/sdk/src/main/java/com/arcshelf/plugin/sdk/`；宿主 `lib/core/rules/rule_source.dart`、`json_rule_provider.dart` 和 `docs/JSON-PLUGINS.md`。

## APK

当前可复现工具链：JDK 21、Gradle 9.3.1、AGP 9.0.1、Android SDK／Build Tools 36、Java 17 target，minSdk 24。生成器固定一个已核对 SDK 提交，可显式换成重新核对过的提交。不要默默追踪未知分支。

APK 内的 `assets/arcshelf-plugin.json`：

```json
{
  "api_version": 1,
  "package_name": "org.author.readerplugin",
  "name": "作者的插件",
  "author": "作者",
  "description": "实际能力介绍",
  "service": "org.author.readerplugin.ReaderService",
  "min_host_build": 81,
  "sources": [{
    "id": "reader", "name": "作者的来源", "content_type": "novel",
    "base_url": "https://reader.example.com", "referer": "https://reader.example.com/",
    "allowed_hosts": ["reader.example.com"],
    "capabilities": ["search", "work", "chapter"], "discover_views": []
  }]
}
```

一个 APK 1–16 个来源。来源 ID `[a-z][a-z0-9_-]{0,31}` 固定；包名和作品／章节 ID 不随换域改变。只添加实际需要的站点和 CDN 主机，不使用笼统顶级域名。允许的可选权限只有 INTERNET、ACCESS_NETWORK_STATE。

### 分类与筛选

宿主 build 106 起，来源项可声明 `"filter_options":{"genre":["科幻","恋爱"],"status":["连载中","已完结"],"region":["国漫","日本"]}`，并保留真实的 `discover_views`。允许的键为 `genre`、`status`、`region`、`sort`；每项最多 256 个不重复、非空且不超过 64 字的选项，总描述仍受 64 KiB 限制。相应插件设置 `min_host_build: 106` 或更新版本。

宿主在 `discover` 中传入所选文字，全部为 null／空值；插件把文字映射为源站真实参数，后续页保留条件。Android `JSONObject.NULL` 与空值需统一处理，不把它当成字面量 `"null"`。不支持的选择明确失败，不静默丢弃。旧插件不声明分类仍兼容；新字段需同步检查发布工具的描述校验器。

Manifest 必须包含：

- `SourcePluginProvider`，authority `${applicationId}.arcshelf.plugin`，`exported=true`。
- `PluginEntryActivity`，导出、NoDisplay，action `com.arcshelf.plugin.ACTIVATE_V1` 与 DEFAULT category；用于安装／强停后的显式激活。
- 作者服务继承 `SourcePluginService`，导出并声明 `com.arcshelf.plugin.SOURCE_V1`。

SDK 处理流式 Provider／Binder、请求 ID、调用 UID 隔离与取消。只实现：

```java
@Override protected Object executeRequest(String source, String method, JSONObject args) throws Exception {
    // 分派到各来源和接口；未知 source/method 抛出清晰异常。
}
```

方法与返回值：

| 方法 | 参数 | 返回 |
| --- | --- | --- |
| `search` | `{query,page}`，page 从 1 起 | 作品数组；最终返回 `[]`，不重复第一页 |
| `discover`，可选 | `{view,page,genre,status,region,sort}` | 作品数组；不支持就不声明能力 |
| `work` | `{work_id}` | 作品对象与完整 `chapters`，不能只给预览目录 |
| `chapter` | `{chapter_id}` | 整章小说文字或有序漫画图片 |

```json
{"work_id":"book42","title":"作品名","author":"作者","cover":"https://reader.example.com/cover.jpg","description":"简介","tags":[],"chapter_count":2,"chapters":[{"chapter_id":"book42__1","title":"第一章","index":0},{"chapter_id":"book42__2","title":"第二章","index":1}]}
```

```json
{"chapter_id":"book42__1","content_type":"novel","text":"第一段\n\n第二段"}
```

```json
{"chapter_id":"book42__1","content_type":"comic","assets":[{"url":"https://reader.example.com/page1.jpg","sort":0,"fallback_urls":[]}]}
```

请求 JSON 上限 16 KiB，响应 8 MiB；SDK 4 个并行执行、16 个排队，宿主约 40 秒超时。HTTP 要单独设更短的连接／读取超时、响应上限，检查中断。并发请求使用各自局部状态；按已知章节列表识别跨章链接，设置分页上限和访问集合，错误不能变成静默截断。

插件 PNG 可选：`assets/arcshelf-plugin-icon.png`，32–256 px、8 位、非交错、单帧、≤32 KiB；描述加入相同 `icon` 路径，安装器 drawable 使用同一图。没有自有图标时宿主显示占位图，不盗用其他插件图标。

## JSON

原生格式由宿主解释，不是可任意执行代码的 APK：

```json
{
  "arcshelf_source": 1, "id": "author_reader", "name": "作者的来源",
  "base_url": "https://reader.example.com", "content_type": "novel",
  "search_url": "/search?q={{key}}&page={{page}}",
  "search": {"bookList":".book","name":".title@text","bookUrl":"a@href","coverUrl":"img@src","author":".author@text"},
  "info": {"name":"h1@text","author":".author@text","tocUrl":"#toc@href"},
  "toc": {"chapterList":".chapter","chapterName":"text","chapterUrl":"href","nextTocUrl":"#next-toc@href"},
  "content": {"content":"#content@html","nextContentUrl":"#next-content@href"},
  "headers": {}
}
```

示例域名和选择器仅示意，必须用目标页面替换和实测。漫画正文常用 `.pages img@src`。可选 `explore_url`／`explore`；不要给没有发现页的网站伪造发现结果。

- 可接受阅读 3.x 和异次元的部分字段；CSS、XPath、JSONPath、`||` 回退、`&&` 合并、UTF-8 GET／POST、`{{key}}`／`{{page}}` 和受限 Rhino ES6 转换。
- `java.getString`、`getStringList`、Base64 和空日志是已有子集；没有 `java.ajax`、任意 Java 类、WebView、外部 jsLib、跨请求状态或本机文件接口。导入时有兼容警告就解决或明确说明，不虚报完整兼容。
- JSON ≤8 MiB。宿主目前目录 ≤100 页／20000 章，单章 ≤50 页、小说 ≤4 MiB、漫画 ≤3000 张图；循环、缺页、空内容和网络失败必须报错。限制是失败边界，不是截断后返回成功的理由。
- 稳定原始 `id` 保持不变；没有 id 时内部身份依赖格式与 base_url，换域应先处理迁移。JSON 更新提升市场版本号，不能同版本换内容哈希。

## 实测验收

在实际宿主通过用户主动导入测试，而不只直接请求网站：搜索命中、下一页和终点；封面；完整目录计数／顺序／去重；首中末章与多页章；超时、取消和恢复；安装激活；停用不删离线；插件升级保留原身份。仅能用公开样本时说明范围，不声称保证上游从未删节。
