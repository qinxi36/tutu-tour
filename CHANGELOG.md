# Changelog

本项目的所有值得注意的变更都记录在本文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [v1.2.2] - 2026-12-13

**二审回归修复**（外部二审对照交接清单复审 v1.2.1 时发现的问题，均为把 `heic_exif` 串进一键流程后暴露的真问题）：

- **P0 `heic_exif.py` 覆写 JPEG 时不再破坏 mtime**：`inject`/`batch` 旧实现直接 `open(..., "wb")`，会把 `rebuild_all` 刚设好的"拍摄时间 = mtime"刷成当前时刻；而 `导入全部_按时间顺序.ps1` 对没有时间戳命名的文件按 `LastWriteTime` 排序——一跑批量注入，HEIC 来源照片的导入顺序就会乱。现在写入前后 `os.stat`/`os.utime` 保留 mtime；
- **P0 `heic_exif.py` 默认把注入的 Orientation 置 1**：ffmpeg 解码 HEIC 时旋转已烘焙进像素（见 docs/architecture.md §7），再带上原片的 6/8 会让查看器二次旋转——这正是历史上踩过 159 张的坑。确需保留原值用 `--keep-orientation`；
- **P0 `heic_exif.py batch` 失败时返回退出码 1**：旧实现只打印"失败 N"却退 0，与一键迁移的 `$LASTEXITCODE` 检查脱节（假绿）；
- **P0 `一键迁移.ps1` 的 `fix-video` 阶段对纯照片相册不再中断全流程**：`video_gps_bridge.py` 在"目录里没有视频"时按约定返回 1，旧实现会直接 throw；现在先数一遍视频，为 0 则打日志跳过（属正常，不算失败）；
- **P1 `fix_phone_video_gps.py` 三处加固**：
  - `--limit N` 修够 N 个就**停止**（旧实现只 `continue`，试点仍会把手机上剩余几百个视频全拉回电脑）；
  - `adb.pull` 纳入 `try/except`（单个文件拉取失败不再中止整批，记失败继续）；
  - 视频流 md5 **取不到即判失败**（旧写法 `if md5_before and md5_after and ...` 在 ffmpeg 出错返回空串时会静默跳过校验直接推回手机）；0 个视频时退出码 1（与 `video_gps_bridge.py` 一致）；
- **P2 小修**：`video_gps_bridge._bump_size` 对 `size == 0`（到文件尾）的盒子不再改写长度（避免把 moov 截断）；`bake_orientation` 保存 JPEG 时只在真有 EXIF 才传 `exif` 关键字（部分 Pillow 版本对 `exif=None` 抛 TypeError）；`fix_phone_video_gps.py` 删除未用 import、自动创建的临时目录用后清理；
- 测试 48 → **53 用例**（mtime 保留、Orientation=1、`--keep-orientation`、`--limit` 提前停止、md5 取不到不推、空目录退出码、`size==0` 不改写等）。

## [v1.2.1] - 2026-12-13

**真机验证收尾 + 解析边界加固**（v1.2.0 "长度头按规范写真实长度"的写法在真机上验证通过，写法不变）：

- **真机实验（REDMI Turbo 5 Max / Android 17）**：取 2 个已修复、带海拔的视频，只把 `©xyz` 内层长度头从 18 改成 26（正文与视频流一个字节不动，视频流 md5 一致）推回手机并恢复 mtime → 相册中**两个视频都正常显示地址**。结论：小米相册对声明 26 的真实长度同样可读；
- 同批检查手机里 375 个"安卓原生"视频（ftyp `isom`/`mp42`）：`©xyz` **全部 18 字节、只经纬度、不带海拔**（带海拔的 26 字节只来自 iPhone 自己的私有标签）；抽 12 个用 v1.2.0 分类，全部判为"已标准、不动"（幂等无回归）；
- 解析加固：安卓原生样本有的 `©xyz` **不带结尾 `\x00`**（原子 30 字节而非 31），解析改为按原子边界（读 `©xyz` 前 4 字节的 size）限定窗口，不再依赖结尾 `\x00` 截断；
- 测试 46 → **48 用例**（新增"原子边界不越界"与"声明 26 长度可识别"两个回归用例）。

## [v1.2.0] - 2026-12-13

**工程化加固版**：按外部审计报告对全仓做了一轮整改，重点是让"视频位置修复"这条独家路径达到可以交给陌生人的强度，并把文档里"承诺 > 代码能力"的几处补齐。

### 视频位置工具（核心）

- 长度头改为**动态计算**：`©xyz` 的内层 2 字节长度 = ISO 6709 字符串字节数（只经纬度 18、带海拔 26）。v1.1.0 曾把长度写死成 18，带海拔坐标（真机库里 45/128 个视频都是这种）写出的长度头与正文不符——实测小米相册对该字段偏宽容仍能显示，但新版本按规范写**真实长度**；
- 解析侧改为容忍"长度头写错"的历史文件（以第一个 `\x00` 截断后整体校验 ISO 6709），**旧版本修过的文件会被判为"已标准"、不再二次重封装**（幂等性修复）；
- **只解析顶层 `moov`，绝不扫 `mdat`**：旧版全文件分块扫会把视频载荷里的随机字节当成 `©xyz`（实测踩过 3 例误报）；
- box 遍历支持 `size == 1`（64 位扩展长度）与 `size == 0`（至文件尾），4GB 以上 4K 视频容器不再直接失败；
- 写回改为**流式**：只有 `moov` 进内存、`mdat` 按块拷贝到临时文件后原子替换，峰值内存与文件体积无关（旧版整文件读入 + 多次拷贝 ≈ 3× 文件大小）；
- 重封装显式 `-map 0:v -map 0:a? -map 0:s? -map_chapters 0`，不再静默丢第 2 条音轨/字幕/章节（`mebx` 数据轨仍按约定丢弃）；
- `--report` 改用标准库 `csv.writer`（路径含逗号/引号不再写出坏 CSV）；临时文件改为点开头并且扫描端跳过点/下划线开头的文件与目录（崩溃残留不会被当成源视频再修一次）。

### 手机端一键修复

- 新增 `tools/fix_phone_video_gps.py`：封装 `adb pull → 分类 → fix_file → 视频流 md5 前后比对 → push → touch -t → 逐文件媒体扫描 → 远端大小核对`，三档命令 `--scan`（只读盘点）/ `--limit N`（试点）/ `--apply`（全量），`--backup-dir` 写回前备份原文件；只做搬运与编排，格式逻辑全部调用 `video_gps_bridge`；
- 新增 `skills/fix-video-gps/SKILL.md`（Agent 按需加载）；`manifest.json` 增加独立 `fix-video` 步骤与相应 artifacts，未新增并行定义结构。

### 方案二断链与脚本 Bug

- 新增 `tools/_common.py` 的 `extract_base_key()`：`rebuild_all` 已改成保留原文件名，但 `heic_exif` / `audit_all` / `bake_orientation` / `normalize_orientation` / `fix_orientation_from_old` 仍只匹配旧版带时间戳文件名，导致 `heic_exif batch` 永远 `ok=0` 却退出码 0（"照片位置会自动补回"实际没发生）；现在统一按原名映射，并按 `bake_orientation` 覆盖写回前后恢复 `mtime`；
- `heic_exif` 新增 `set_orientation(tiff, value=1)`，`bake_orientation` 直接调用（消除方向双重旋转）；`fix_orientation_from_old` 修 `return None` 导致的解包 `TypeError`；`normalize_orientation` 删掉空壳参数 `--fix-existing`；`verify_src` 的 HEIC/HEIF 与 DNG 分支从"恒真"改为真实文件头校验；
- 删死代码：`assemble_motion.segment_to_jpeg`、`bake_orientation.strip_current_orientation`、`fix_orientation_from_old.log`（连同它的调用点）；
- `一键迁移.ps1`：build 阶段串入 `heic_exif.py batch`（此前只在文档里承诺）；新增独立 `fix-video` 阶段调 `video_gps_bridge.py`（已纳入 `all`）；`verify-phone` 的 0 字节计数从"只打印"改为参与判定；
- `scripts/导入全部_按时间顺序.ps1`：`Export-Csv` 补 `-Append` 且按"文件存在且非空"决定是否追加、循环结束补写余数（旧版每 50 条覆写一次，断点续跑状态只剩最后一批）；`continue` 分支不再跳过落盘判定；`find` 命令补引号；失败或与端侧计数不一致时 `exit 1`；
- `scripts/兜底复制.ps1`：连续 3 次超时 `exit 3` 前先把本轮卡死清单落盘（旧版直接退出，下次重跑重新踩同样的卡死文件）；`-ChildFileTimeoutSec` 参数真正生效（旧版硬编码 45）；批次上限按队列规模动态计算并输出明确告警；结束后清理 `_chunk_*` 临时文件（出错时保留）。

### 文档与口径

- 修正 `602` 这个算错的口径：真机视频盘点应为 **583**（128 修复 + 290 已标准 + 162 源头无位置 + 3 误报 = 583），与 `665 + 11,776 + 583 = 13,024` 自洽；
- 中英 README 补首屏语言切换与 CI/License/Python 徽章、删掉中文 README 末尾冗长的英文摘要、修正英文版 4 处小错（`pitfall #1` 无对应编号、漏译 `video location tags`、目录树互斥标注等）；
- 两篇「写作中」的经验文章从 README 首页撤下、改由 `ROADMAP.md` 承接（文件保留）；
- `docs/reference-format.md` 第 8 节补齐长度头语义、长度头宽容实测、新脚本与实现约束，并同步 `faq / pitfalls / AGENTS.md / verify-migration skill` 里的旧前缀写法。

### 测试

- 测试 **22 → 46 用例**：视频工具新增"长度头 = 正文长度（18/26）"、"mdat 植入 `©xyz` 不误判"、"长度头写错的历史文件不二次处理"、"64 位/至文件尾 box"、流式与内存写入逐字节一致、CSV 转义、临时文件跳过等回归用例；新增 `fix_phone_video_gps` 用假 adb 验证"盘点不写手机 / --limit 只处理 N 个 / 已标准文件逐字节不动 / 备份原始文件"；新增 `rebuild_all → heic_exif batch` 端到端联调用例。

## [v1.1.0] - 2026-12-13

**定位调整**：迁移相册推荐使用小米自带「**小米换机**」（真机实测：13,024 项全到、顺序不乱、功能全覆盖）；本仓库的独家价值聚焦为**修复 iPhone 视频的位置信息**——这是小米换机唯一做不到的事。7 阶段全流程流水线保留为**参考实现**（可用小米换机平替），文档全文已注明。

- `video_gps_bridge.py`：位置标签桥接重写为**字节手术**——小米相册只认华为相机的老式 udta 短原子（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`，`<len:2>` = 坐标字节数：18 / 26）；苹果私有标签与 ffmpeg 的 ilst 键值形式都不读。真机验证（REDMI Turbo 5 Max / Android 17）：128 个视频修复、逐文件视频流 md5 一致（零转码）、相册确认显示位置；并实测确认该机型 MediaScanner 不从视频提取位置、`content update` 无效、"修文件是唯一途径"；
- 测试 18 → **22 用例**（udta 原子结构、无 udta 时新建、stco/co64 偏移修正、流 md5、幂等跳过等）；
- 文档全文整改（中英双 README「需不需要 TutuTour / 双方案快速开始」、AGENTS.md §2.1 视频位置修复快速路径与双路径话术模板、faq / pitfalls / compatibility / reference-format 同步）；
- 真机实测数据补录：小米换机迁移结果、583 视频盘点分类（128 修复 / 290 已标准 / 162 源头无位置 / 3 误报）。

## [v1.0.0] - 2026-12-12

初版开源。来自一次真实全量迁移（13,024 项 / 104 GB，全绿验收）的沉淀：

- 151 个月份文件夹、13,760 个源文件完整迁移为 13,024 个相册项（665 动态照片 + 11,776 照片 + 583 视频）；
- 视频零转码（HEVC 原流封装）、EXIF/GPS 恢复（92% 覆盖）、视频位置标签桥接（华为同款 udta 短原子写法——小米相册只认这种，流复制 + 字节手术）、方向烘焙进像素、添加顺序 = 拍摄顺序；
- 内容级校验全绿：逐张 JPEG 解码 0 失败、动图逐个解码通过、XMP 偏移全部一致。

### 包含内容

- 7 阶段流水线：copy / check-src / build / verify / pilot / import / verify-phone（manifest.json）；
- PowerShell 脚本：抗 MTP 劣化拷贝、试点导入、按时间顺序全量导入、源片校验、HEIC 转换修复（scripts/）；
- Python 工具：动图装配、全量重建、源片/产物校验、HEIC EXIF 提取注入、视频位置标签桥接（video_gps_bridge.py）、方向烘焙与审计（tools/）；
- 给 AI Agent 的执行说明（AGENTS.md）+ 3 个 skills；
- 防假绿加固：build/verify 空结果即失败、pilot/import 校验设备在线与推送结果与端侧文件数、全量导入逐文件 touch -t、pytest 缺 ffmpeg 判失败而非跳过、AGENTS.md「开工前确认」关卡与三重判定；
- 文档：architecture / pitfalls / compatibility / verification / faq / reference-format + 经验分享板块；
- 中英双 README、MIT 许可、贡献指南与路线图。
