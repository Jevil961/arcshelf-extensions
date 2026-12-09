# 界面主题扩展

主题应能改变界面的组织方式。ArcShelf 3.2.0+85 提供声明式界面 API 1：作者可以重排首页与作品详情，选择书库／书架的列表或封面网格、发现页头图、导航形式与顺序，并提供明暗配色和小说纸张配色。

这是原生 Flutter 组件的布局协议。主题文件是 JSON，宿主负责渲染和处理阅读、收藏、导入、章节、下载等操作；不执行主题携带的 Dart、JavaScript、HTML 或原生代码。现有内容来源 APK 继续使用 Source API 1，两者不混用。

## iPhone／Google 界面 ZIP

新的界面包基于 iPhone／Google 模板，支持父包继承、按顺序叠加 JSON 图层、原生布局与功能动作入口。宿主 build 106 起默认导出标准 `.zip`，直接导入和市场安装无需改名，旧 `.arcshelf-ui` 继续兼容。入口为 **设置 → 外观 → 界面包与主题 → 制作界面包**。

解压后编辑根目录 `manifest.json`，按清单保留 `layers/` 中的图层，压缩回 ZIP。清单与压缩前后总大小不超过 512 KiB；不携带图片、字体、脚本或可执行代码。详细格式、必要原生槽位、版本与撤销规则见宿主的 [界面包 API](https://github.com/Jevil961/arcshelf-community/blob/main/docs/UI-PACKS.md)。本页以下两个旧 JSON 主题与工具继续可用；`theme_extension_tool.py` 针对旧主题 JSON，不能当成界面 ZIP 编辑器。

## 从可用示例开始

两个示例具有不同排版，均可直接导入宿主预览：

- [纸墨书房](../templates/appearance/paper-ink.json)：列表书房、标准底栏、继续阅读优先，详情封面与信息并排。
- [留白画廊](../templates/appearance/quiet-gallery.json)：双列封面、悬浮导航、搜索优先，详情封面居中与大圆角信息卡。

示例不附带图书或在线来源，不会自动安装。作者修改自己的稳定 ID、名称、署名与许可，再调整布局。

```text
python scripts/theme_extension_tool.py new --directory ../my-theme --id my-studio --name 我的书房 --author YourName --license MIT
python scripts/theme_extension_tool.py verify --directory ../my-theme
```

工具拒绝覆盖已有文件；更新请直接修改原文件并递增 `version_code` 与 `version_name`。在 APP 的 **阅读与外观 → 主题与阅读外观** 导入文件或粘贴 JSON，先查看浅色、深色与整页布局，再安装、启用。安装本身不会自动替用户启用。

## 文件结构

根对象使用 `arcshelf_theme: 1`，包含 `id`、`name`、`author`、`description`、`license`、`version_name`、递增整数 `version_code`、`min_host_build`，以及必需的 `light`、`dark` 色板。每个色板有 `seed`、`background`、`surface`、`text` 四个不透明 `#RRGGBB` 颜色。

可选 `reader` 同时提供 `light` 与 `dark`，每套包含 `background`、`text`、`title`、`secondary`。小说阅读器选择 **扩展主题** 后才应用这些配色；原有护眼黄、夜间等选择保持独立。移除主题后自动回退为护眼黄，不修改阅读位置。

单文件最多 128 KiB。正文／标题与背景对比至少 4.5，辅助文字至少 3；应用浅色背景亮度至少 0.5，深色至多 0.2。未知字段、透明颜色、尺寸越界、不支持的组件和低对比配色会被拒绝。

## `ui` 界面配置

| 字段 | 可用值与作用 |
| --- | --- |
| `navigation` | `floating` 悬浮底栏、`bar` 标准底栏、`rail` 宽屏侧栏；窄屏侧栏回退到底栏 |
| `navigation_order` | `local`、`shelf`、`discover`、`plugins`、`settings` 的完整排列；不允许隐藏功能入口 |
| `collection_view` | `grid` 或 `list`；用于本地书库、书架、发现作品流 |
| `columns` | 2–6，手机窄屏会自动减少列数以保留可读宽度 |
| `cover_ratio` | 0.6–1.2，封面宽高比 |
| `radius` / `spacing` | 圆角 0–32，间距 8–28；共享卡片与支持的组件使用这些设计参数 |
| `text_scale` | 0.9–1.2，布局文字和列表卡片标题的字号系数；不会修改小说字号或系统无障碍设置 |
| `discovery_hero` | `cover` 大封面、`compact` 精简标题区、`none` 标准工具栏 |
| `home` | 首页布局树 |
| `detail` | 作品详情布局树 |

布局树支持六种组件：

```json
{
  "type": "column",
  "padding": 20,
  "gap": 18,
  "children": [
    {"type": "text", "text": "我的阅读空间", "size": 34, "weight": "bold"},
    {"type": "row", "gap": 12, "children": [
      {"type": "slot", "name": "summary"},
      {"type": "slot", "name": "import"}
    ]},
    {"type": "slot", "name": "search"},
    {"type": "slot", "name": "filters"},
    {"type": "card", "padding": 18, "radius": 16, "child":
      {"type": "slot", "name": "continue"}},
    {"type": "slot", "name": "books"}
  ]
}
```

- `column`／`row`：`children`、`gap`、`padding`。横排在窄屏或大字体下自动改为纵排。
- `card`：`child`、`padding`、`radius`、`tone`（`surface`／`accent`／`muted`）。
- `text`：静态文字 `text`、`size`（10–48）、`weight`（`regular`／`medium`／`bold`）、`tone`。
- `gap`：空白 `size`（0–64）。
- `slot`：宿主提供的真实功能组件，使用下表的 `name`。

| 页面 | 功能组件 | 必须保留 |
| --- | --- | --- |
| `home` | `import` 导入与进度、`search` 搜索排序、`filters` 类型筛选、`continue` 继续阅读、`summary` 数量、`books` 图书流 | import、search、filters、books |
| `detail` | `poster` 封面、`title` 标题作者进度、`routes` 来源切换、`description` 简介与完整性提示、`chapters` 目录排序与章节流 | title、routes、description、chapters |

根节点必须为 `column`。每页最多 64 个节点、8 层，每个组合最多 16 个子组件；同一 slot 不能重复。`books` 与 `chapters` 是按需渲染的长列表，只能放在纵向布局中，不能包进卡片或横排。收藏、返回和阅读／下载操作保留在宿主操作栏中，主题不能重写它们的业务行为。

当前 API 没有开放任意 Flutter Widget 注入、第三方字体／脚本、小说分页算法或整套设置页布局。不要宣称任意 APK 可替换全部 UI。新增宿主组件应先扩展协议、提升最低宿主版本，再由主题声明使用。

## 自主发布到 GitHub

1. 将主题放入自己的独立公开仓库。首次安装最低宿主版本为 `85`，后续使用新组件时同步提高。
2. 在文件稳定后生成市场描述。主题与描述中的 ID、名称、作者、许可、版本和能力必须一致。

```text
python scripts/theme_extension_tool.py market --directory ../my-theme --repo YourName/my-theme --summary 重新布置你的阅读空间
python scripts/market_manifest_tool.py verify --directory ../my-theme --repo YourName/my-theme --market-file arcshelf-plugin.v2.json
```

3. 同时提交 `theme.json` 与 `arcshelf-plugin.v2.json`，README 介绍特点、适配版本和使用许可，在 About → Topics 添加 `arcshelf-plugin`。可以按已有[自主发布流程](marketplace.md)推送；不需要中央审核或官方证书。
4. 用户在插件市场浏览介绍、下载经长度和 SHA-256 验证的文件、预览并安装，在主题管理中启用。市场安装记录绑定 `owner/repository#id`，其他发布者或本地文件不会悄悄覆盖它。

首次生成工具不覆盖市场文件。发布更新时递增版本、重新计算当前文件精确长度和 SHA-256，更新原条目；不要删除 ID、回退版本或替换同版本字节。多个发布任务应分别使用独立分支／工作目录，推送前获取最新 HEAD，普通推送出现冲突时重新合并校验，不强推。主题文件和元数据在一次提交中更新，GitHub Action 可使用 `concurrency` 串行化同一主题的发布。

**版本兼容：** 新宿主先读 `arcshelf-plugin.v2.json`，不存在时读取旧 `arcshelf-plugin.json`。如果作者同时发布来源插件，v2 文件须包含仍希望向新客户端展示的所有条目；来源条目填写 `category: content`、`capabilities: [content_source]`。保留旧 v1 文件供旧客户端使用，不把主题塞进旧格式。v2 中主题填写 `kind: theme`、`category: appearance`，能力为 `app_theme`，按实际增加 `reader_theme`、`interface_layout`。

主题文件只有声明数据，不需要 Android 签名或发布者私钥。GitHub 仓库 HTTPS、版本、文件散列与作者归属检查不等于人工审核；仍须确认作者、许可和介绍。独立作者自行选择合法许可，SDK 的 MIT 不会自动改变宿主的非商用许可。

## 扩展平台规划

| 类别 | 当前状态 |
| --- | --- |
| 内容来源 `content` | 已实现 APK Source API 1、网络与本地 JSON |
| 界面外观 `appearance` | 已实现配色、原生布局树、支持页面与阅读纸张 |
| 文件格式 `format` | 待实现独立接口，目前由宿主解析导入 |
| 阅读工具 `reader` | 待实现朗读、词典等独立接口 |
| 书库服务 `library` | 待实现元数据、备份等独立接口 |

未实现的类别不能作为可安装能力发布；市场不会把来源 APK 的网络接口冒充为系统或阅读控制接口。
