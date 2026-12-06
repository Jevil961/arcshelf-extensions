# 维护者发布手册

第三方作者使用 [自主发布流程](marketplace.md)，无需本仓库维护者审核或上架。本文仅说明维护者发布本仓库示例 APK 的工具与验收流程；PR、Issue 和插件资料不能授予本仓库发布权限。

## 审核一份提交

1. 检查 PR 中的包名、来源 ID、域名、权限、依赖、网络超时和作者声明的宿主访问策略。默认不限制宿主证书；启用允许列表的插件需验证其实际行为。
2. 确认 CI 成功，在隔离测试设备运行插件；验证全部目录、漫画图片顺序、小说短章／长章／分页／末章，不执行投稿代码于生产服务器。
3. 确认站点条款和访问限制，不能绕过账号、付费、验证码或访问控制。
4. 固定构建提交和实际 APK 散列。作者保管自己的 Android 私钥；维护者不接收作者私钥，不用宿主证书签插件。
5. 独立检查 APK 包名、版本、非调试属性、权限和作者证书，核对三个 Android API 范围。更新必须沿用原证书并递增 `versionCode`。

## 准备签名 APK

Windows 作者可用 `scripts/build_source_plugins.ps1` 生成成品及 `.apk.json` 校验记录。其他平台作者自行用 `zipalign` / `apksigner`，同样提供校验记录。

作者也可使用 MT 等工具自行签名，不需要官方证书。客户端本地导入遵循 Android 安装验证，不要求同时启用 v1/v2/v3；本仓库面向 Android 7.0 及以上分发，审核时须验证以下三个 API 范围均可安装。签名格式与作者身份是两件事，后续升级仍须保持作者证书。

```bash
apksigner verify --verbose --print-certs --min-sdk-version 24 --max-sdk-version 27 MyPlugin.apk
apksigner verify --verbose --print-certs --min-sdk-version 28 --max-sdk-version 32 MyPlugin.apk
apksigner verify --verbose --print-certs --min-sdk-version 33 --max-sdk-version 36 MyPlugin.apk
```

三个范围的作者证书必须相同，记录中包含 `package_name`、`version_code`、`version_name`、`signer_sha256`、`apk_sha256`、`apk_size` 和 `api_ranges`。不能只相信投稿者提供的记录，必须独立执行验证。

在 GitHub 创建 **draft Release**，确定唯一 tag 和附件名；已发布相同版本的 APK 不替换。将审核后的 APK 暂存到索引：

```bash
python scripts/plugin_repository_tool.py stage . --apk plugin-releases/MyPlugin.apk --proof plugin-releases/MyPlugin.apk.json --download-url https://github.com/Jevil961/arcshelf-extensions/releases/download/TAG/MyPlugin.apk
```

该命令将固定文件复制到 git 忽略的 `release-assets/`，更新各宿主索引的待签名条目，并拒绝作者证书变化或版本倒退。

## 签名索引

现有发布者的公钥指纹见首页。私钥位于仓库外的 Windows DPAPI 文件，不能自动创建新密钥来替换现有身份。

```powershell
python scripts/plugin_repository_tool.py sign . --key-dpapi "$env:USERPROFILE/.arcshelf/signing/arcshelf-community-repository.dpapi"
python scripts/plugin_repository_tool.py verify . --require-assets
```

工具默认使用递增序号、89 天有效期。签名覆盖全部插件元数据；增加、更新、停用、撤销或续期都需要新签名。APK 作者证书和仓库 Ed25519 发布者密钥是两套独立材料，也都不同于宿主的更新密钥。

`--create-key` 只适用于建立你自己全新的仓库，不能给已有仓库换钥。丢失发布者私钥时先恢复备份，不要让用户忽略指纹变化。

## 发布与验收

1. 把 APK、SHA-256 清单和校验记录作为 draft Release 附件上传；不要将 APK 提交到源码树。
2. 检查上传附件的完整字节及散列，核对对应的源代码提交，再发布 Release。
3. 提交并推送 `repository.json`、`repository.community.json` 与四份已签名索引。旧描述保留旧宿主列表，社区版使用独立描述。发布时短暂的「Release 已存在、索引尚未更新」窗口不会自动安装插件。
4. 通过匿名 HTTPS 完整下载 `repository.json`、索引及每个新 APK，重新检查签名、大小、SHA-256 和 Android 三个 API 范围的证书。只查 HEAD 或 API 返回大小不够。
5. 用实际 ArcShelf 添加／刷新仓库，确认插件显示、安装、停用、更新和离线保留正常后，再对外宣布可用。

GitHub 的 `main` 分支和 Release 是两种发布对象，不能宣称它们跨请求原子更新。已发布 APK 不覆盖，索引使用更高序号更新即可。需要紧急停用时运行 `status ... --status revoked`，签名并提交新索引。

## 定期维护

在索引过期前续签并推送。`validate.yml` 的定期检查会在有效期不足 14 天时失败，提醒维护者处理；离线阅读不依赖仓库在线。

`refresh-index.yml` 是可选的、仅维护者手动触发的续签工作流。初始仓库**没有配置发布私钥或 Actions secret**，默认不执行签名。只有维护者明确决定托管独立仓库发布者密钥后，才能配置 `ARCSHELF_REPOSITORY_SEED`；不上传 Android keystore、宿主更新密钥或服务器环境文件，也不让 PR 接触该 secret。

更保守的日常方式是在可信电脑本地续签，再由维护者提交。这也是本仓库首次发布采用的方式。
