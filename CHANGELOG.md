# Changelog

本项目的所有值得注意的变更都记录在本文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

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
