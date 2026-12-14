# Changelog

本项目的所有值得注意的变更都记录在本文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### 文档与事实补充

- `docs/pitfalls.md` 新增坑 17（2026-12-14 真机实测）：小米相册「按添加时间排序」按**文件路径**缓存——同一路径改 MediaStore `date_added`、删除重推、清相册进程都不刷新显示；修正已入库文件的添加顺序必须**换新文件名**重建索引（新路径新条目），再按拍摄时间升序逐个 push。AGENTS.md 决策树、docs/architecture.md、docs/reference-format.md 同步。

## [v1.3.0] - 2026-12-13

**策略调整与事实校正版**（v1.2.0 之后的一批行为调整、表述纠正与文档/主页校正）：

### HEIC 策略调整（行为变更）

- `rebuild_all.py`：**静态照片（含 HEIC/HEIF）原样复制，不再转 JPEG**——小米系统相册能直接显示 HEIC，保留原格式可省一次重编码、EXIF/GPS 原样保留、体积小 30~50%；**只有动图（实况）封面必须转 JPEG**（「JPEG + XMP + 内嵌 MP4」的格式硬约束），转换后由 `heic_exif.py batch` 注入 EXIF（保留 mtime、Orientation=1）；
- 静态照片复制时保留原扩展名大小写（CI 在 Linux 上抓到 `lower()` 导致文件名变小写的问题）；
- 测试 53 → **54 用例**（静态 HEIC 原样保留 + 动图封面转换/注入闭环）。

### 表述纠正

- `udta ©xyz`（ISO 6709）更正为**安卓通用写法**（AOSP `MediaMuxer`、华为/小米等各家相机都写这种），不再写"华为同款 / 华为相机私有"；`docs/reference-format.md` §8 补说明（最初从一段华为相机样本确认，随后在 375 个安卓原生视频上复核）；
- 删除"小米对 HEIC 兼容性不稳定"的错误说法：HEIC 是 iPhone 默认格式，小米系统相册能识别并索引；转 JPEG 的真实原因是动图封面与混合库统一格式。

### 定位补充

- 明确"**换机把个别媒体弄坏**（转换后损坏、无法播放）时，可用 7 阶段流水线重做这些文件"作为**替代方案**（前提：iPhone 原片或电脑母版还在）；已写入 README 首段 / 对照表 / FAQ Q0、英文版、AGENTS、manifest、docs/compatibility、docs/faq。

### 文档与主页校正（对照源码逐条修）

- 视频盘点归因改为 **128 修复 + 290 已带标准标签 + 162 源头无位置 + 3 历史误报**（不再笼统写"其余为源头无位置"）；
- 删掉"脚本自动重启 `Apple Mobile Device Service`"的说法：实际是连续 3 批超时后 `exit 3` 并落盘跳过清单，重启需人工/Agent 操作；
- `verify` 阶段能力如实描述：0 字节核对 + 逐个解码动图视频 + 核对 XMP 偏移（静态 JPEG 全量解码是可选工具 `audit_all.py`）；
- "逐文件字节级比对确认零改动"改为"**逐文件比对视频流 MD5** 确认画面零改动"（文件本身写入了新 atom）；
- 开发者试点命令补 `--backup-dir`（`--limit` 也会写回手机，与 Skill 的"没有备份不要跑"对齐）；
- GitHub 仓库 About 简介与 Topics 更新（补 `video-gps` / `iso6709` / `hyperos`）。

## [v1.2.0] - 2026-12-13

**工程化加固版**：按外部审计 + 复审对全仓整改，并完成真机验证收尾——让"视频位置修复"这条独家路径达到可以交给陌生人的强度，同时补齐文档里"承诺 > 代码能力"的几处。

### 视频位置工具（核心）

- **长度头按规范写真实长度**：`©xyz` 内层 2 字节长度 = ISO 6709 字符串字节数（只经纬度 18、带海拔 26）。解析侧容忍"长度头写错"的历史文件（以第一个 `\x00` 截断后整体校验），已修复文件不会被二次重封装；并按 `©xyz` 前 4 字节的 size 限定解析窗口（安卓原生样本有的不带结尾 `\x00`）；
- **只解析 `moov`、不扫 `mdat`**（旧版全文件扫描会把视频载荷里的随机字节当成位置标签，实测踩过 3 例误报）；box 遍历支持 `size == 1`（64 位扩展长度）与 `size == 0`（到文件尾），且 `size == 0` 的盒子不会被改写长度；
- 写回流式化：只有 `moov` 进内存、`mdat` 按块拷贝到临时文件后原子替换（峰值内存与文件体积无关）；重封装显式保留音轨/字幕/章节（`-map 0:v -map 0:a? -map 0:s? -map_chapters 0`）；报表改用 `csv.writer`；临时文件改点开头并从扫描中排除；
- **真机验证（REDMI Turbo 5 Max / Android 17）**：42 个已修复视频的长度头统一为 26（其中 40 个在手机上原地只改 2 字节，文件大小/mtime/正文均不变），相册全部正常显示地址；另确认手机里 375 个安卓原生视频的 `©xyz` **全部 18 字节、只经纬度、不带海拔**（带海拔只来自 iPhone 私有标签）。

### 手机端一键修复

- 新增 `tools/fix_phone_video_gps.py`（`--scan` 只读盘点 / `--limit N` 试点 / `--apply` 全量，`--backup-dir` 写回前备份）：只做 adb 搬运与编排，格式逻辑全部复用 `video_gps_bridge`；`--limit` 修够即停、`adb pull` 失败不中断整批、视频流 md5 取不到即判失败、0 个视频退 1；
- 新增 `skills/fix-video-gps/SKILL.md`；`manifest.json` 增加独立 `fix-video` 步骤与 artifacts。

### 方案二断链与脚本 Bug

- 新增 `tools/_common.py::extract_base_key`：`rebuild_all` 改为保留原文件名后，5 个工具仍按旧版带时间戳命名匹配，导致 `heic_exif batch` 恒 `ok=0` 却退出码 0（"照片位置自动补回"实际没发生）；统一按原名映射；
- `heic_exif`：新增 `set_orientation` 并**默认把注入的 Orientation 置 1**（ffmpeg 已把旋转烘焙进像素，带 6/8 会二次旋转）、覆写 JPEG **保留 mtime**（导入顺序依赖它）、`batch` 失败退 1；`bake_orientation` 改为只在真有 EXIF 时传 `exif` 关键字；
- 修 `fix_orientation_from_old` 解包 `TypeError`、`normalize_orientation` 空壳参数、`verify_src` 的 HEIC/HEIF 与 DNG 恒真校验；删 3 处死代码；
- `一键迁移.ps1`：build 阶段串入 `heic_exif batch`；新增独立 `fix-video` 阶段（纯照片相册自动跳过）；`verify-phone` 的 0 字节计数参与判定；
- `导入全部_按时间顺序.ps1`：状态文件按"存在且非空"决定 `-Append`、循环结束补写余数、`continue` 不再跳过落盘、`find` 补引号、失败或端侧计数不符 `exit 1`；
- `兜底复制.ps1`：`exit 3` 前先落盘卡死清单、`-ChildFileTimeoutSec` 生效、批次上限动态计算并告警、清理 `_chunk_*` 临时文件。

### 文档与口径

- 修正 `602` → **583**（128 修复 + 290 已标准 + 162 源头无位置 + 3 误报 = 583，与 `665 + 11,776 + 583 = 13,024` 自洽）；
- 中英 README 加语言切换与 CI/License/Python 徽章、删中文版末尾英文摘要、修英文版 4 处小错；两篇「写作中」经验文章从首页撤下、改由 `ROADMAP.md` 承接；
- `docs/reference-format.md` 第 8 节重写长度头语义与实测结论，同步 `faq / pitfalls / AGENTS.md / verify-migration skill`；`CONTRIBUTING.md` 补「提交与发布」流程。

### 测试

- 测试 **22 → 53 用例**：长度头/误报/64 位容器/流式等价/CSV 转义/临时文件、原子边界、声明 26 可识别、`heic_exif` 保留 mtime 与 Orientation=1、`rebuild_all → heic_exif` 端到端、手机端脚本的假 adb 编排（盘点不写手机 / `--limit` 提前停 / md5 取不到不推 / 空目录退 1）等；CI 增加 `.ps1` UTF-8 BOM 校验。

## [v1.1.0] - 2026-12-13

**定位调整**：迁移相册推荐使用小米自带「**小米换机**」（真机实测：13,024 项全到、顺序不乱、功能全覆盖）；本仓库的独家价值聚焦为**修复 iPhone 视频的位置信息**——这是小米换机唯一做不到的事。7 阶段全流程流水线保留为**参考实现**（可用小米换机平替），文档全文已注明。

- `video_gps_bridge.py`：位置标签桥接重写为**字节手术**——小米相册只认安卓通用的老式 udta 短原子（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`，`<len:2>` = 坐标字节数：18 / 26）；苹果私有标签与 ffmpeg 的 ilst 键值形式都不读。真机验证（REDMI Turbo 5 Max / Android 17）：128 个视频修复、逐文件视频流 md5 一致（零转码）、相册确认显示位置；并实测确认该机型 MediaScanner 不从视频提取位置、`content update` 无效、"修文件是唯一途径"；
- 测试 18 → **22 用例**（udta 原子结构、无 udta 时新建、stco/co64 偏移修正、流 md5、幂等跳过等）；
- 文档全文整改（中英双 README「需不需要 TutuTour / 双方案快速开始」、AGENTS.md §2.1 视频位置修复快速路径与双路径话术模板、faq / pitfalls / compatibility / reference-format 同步）；
- 真机实测数据补录：小米换机迁移结果、583 视频盘点分类（128 修复 / 290 已标准 / 162 源头无位置 / 3 误报）。

## [v1.0.0] - 2026-12-12

初版开源。来自一次真实全量迁移（13,024 项 / 104 GB，全绿验收）的沉淀：

- 151 个月份文件夹、13,760 个源文件完整迁移为 13,024 个相册项（665 动态照片 + 11,776 照片 + 583 视频）；
- 视频零转码（HEVC 原流封装）、EXIF/GPS 恢复（92% 覆盖）、视频位置标签桥接（安卓通用 udta 短原子写法——小米相册只认这种，流复制 + 字节手术）、方向烘焙进像素、添加顺序 = 拍摄顺序；
- 内容级校验全绿：逐张 JPEG 解码 0 失败、动图逐个解码通过、XMP 偏移全部一致。

### 包含内容

- 7 阶段流水线：copy / check-src / build / verify / pilot / import / verify-phone（manifest.json）；
- PowerShell 脚本：抗 MTP 劣化拷贝、试点导入、按时间顺序全量导入、源片校验、HEIC 转换修复（scripts/）；
- Python 工具：动图装配、全量重建、源片/产物校验、HEIC EXIF 提取注入、视频位置标签桥接（video_gps_bridge.py）、方向烘焙与审计（tools/）；
- 给 AI Agent 的执行说明（AGENTS.md）+ 3 个 skills；
- 防假绿加固：build/verify 空结果即失败、pilot/import 校验设备在线与推送结果与端侧文件数、全量导入逐文件 touch -t、pytest 缺 ffmpeg 判失败而非跳过、AGENTS.md「开工前确认」关卡与三重判定；
- 文档：architecture / pitfalls / compatibility / verification / faq / reference-format + 经验分享板块；
- 中英双 README、MIT 许可、贡献指南与路线图。
