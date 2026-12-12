# Changelog

本项目的所有值得注意的变更都记录在本文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [v1.1.0] - 2026-12-13

**定位调整**：迁移相册推荐使用小米自带「**小米换机**」（真机实测：13,024 项全到、顺序不乱、功能全覆盖）；本仓库的独家价值聚焦为**修复 iPhone 视频的位置信息**——这是小米换机唯一做不到的事。7 阶段全流程流水线保留为**参考实现**（可用小米换机平替），文档全文已注明。

- `video_gps_bridge.py`：位置标签桥接重写为**字节手术**——小米相册只认华为相机的老式 udta 短原子（`[size]'©xyz' 00 12 15 c7 "<ISO6709>" 00`）；苹果私有标签与 ffmpeg 的 ilst 键值形式都不读。真机验证（REDMI Turbo 5 Max / Android 17）：128 个视频修复、逐文件视频流 md5 一致（零转码）、相册确认显示位置；并实测确认该机型 MediaScanner 不从视频提取位置、`content update` 无效、"修文件是唯一途径"；
- 测试 18 → **22 用例**（udta 原子结构、无 udta 时新建、stco/co64 偏移修正、流 md5、幂等跳过等）；
- 文档全文整改（中英双 README「需不需要 TutuTour / 双方案快速开始」、AGENTS.md §2.1 视频位置修复快速路径与双路径话术模板、faq / pitfalls / compatibility / reference-format 同步）；
- 真机实测数据补录：小米换机迁移结果、602 视频盘点分类（128 修复 / 290 已标准 / 162 源头无位置 / 3 误报）。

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
