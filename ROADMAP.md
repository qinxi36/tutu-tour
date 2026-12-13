# 路线图（Roadmap）

> 按优先级与依赖排序；欢迎在 Issue 里投票或认领。

## ✅ v1.2 已完成（2026-12-13）

- **视频工具加固**：`tools/video_gps_bridge.py` 按规范写**真实长度头**（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`，`<len:2>` = ISO6709 字符串字节数，仅经纬度 18 / 带海拔 26）、分类只遍历 `moov`（不再误扫 `mdat`）、回写改流式（`moov` 读入内存改 + `mdat` 分块拷贝）、`--report` 改用标准 CSV；手机端流程封装为 `tools/fix_phone_video_gps.py`（`--scan` / `--limit` / `--apply`，只调 adb 与 `classify()` / `fix_file()`，不复制字节手术逻辑）；
- **脚本断点续跑**：`scripts/导入全部_按时间顺序.ps1` 状态落盘改 `-Append` 并补写余数；`scripts/兜底复制.ps1` 在 `exit 3` 前落盘失败清单、达到批次上限时显式告警、退出前清理临时文件；
- **工具断链修复**：`tools/_common.py` 统一新旧文件名的 base 归一（`extract_base_key`），`heic_exif` / `audit_all` / `bake_orientation` 等不再因文件名格式变化空转；`heic_exif.py batch` 已自动串入 `一键迁移.ps1` 的 build（单独跑 `rebuild_all` 时需自行补 EXIF）；
- **Skill 与 manifest 补齐**：新增 `skills/fix-video-gps/SKILL.md`（盘点 → 试点 → 全量 → 视频流 md5 核对），`manifest.json` 升到 1.2.0（新增 `fix-video` 阶段，`artifacts` 补 `tools/fix_phone_video_gps.py`、`tools/_common.py`、`docs/reference-format.md`、`docs/experience/`）。

## ✅ v1.1 已完成（2026-12-13）

- **定位调整**：迁移相册推荐「小米换机」（实测覆盖绝大部分、顺序正常；非 100% 无损，本次 19 个实况动图损坏用 7 阶段流水线补回）；独家价值聚焦为修复 iPhone 视频位置（video_gps_bridge.py 安卓通用 udta 字节手术，真机修复 128 个）；
- 测试 18 → 22 用例；文档全文整改（中英 README 双方案、AGENTS.md §2.1 快速路径）。

## ✅ v1.0 已完成（2026-12-12）

- 7 阶段流水线（copy / check-src / build / verify / pilot / import / verify-phone）+ manifest.json；
- 抗 MTP 劣化拷贝、动图装配（HEVC 零损；HEIC 封面转 JPEG）、静态 HEIC 原样保留、EXIF/GPS 恢复、方向烘焙、按拍摄顺序导入、内容级校验；
- AGENTS.md + 3 个 skills + 中英双 README + 全套文档。

## 📚 经验库（写作中）

> 工具解决"怎么搬"，这里收录作者关于"日常怎么管、怎么分享"的一线经验，与迁移工具本身解耦、陆续补充。

- [华为图库小技巧](docs/experience/huawei-gallery-tips.md)：云同步 / 图库功能 / 动图差异 / 搜索识图 / 排序兜底；
- [华为/小米照片转 iPhone 分享](docs/experience/huawei-xiaomi-to-iphone-sharing.md)：传照片方式对比 / 批量导出原片 / 跨品牌动图取舍。

两篇当前为占位大纲（已标「写作中」）；想催更或点题，欢迎开 Issue。

## 🔜 规划中（按优先级）

1. **视频位置修复的跨机型验证**：把 udta 式 ©xyz 修复扩展到三星 / 华为新机型等更多安卓目标的实测（当前在 REDMI Turbo 5 Max / Android 17 真机通过）；
2. **macOS 支持（参考实现路径）**：让拷贝段之外的流水线在 macOS 原生可用（Python 工具本身已跨平台；拷贝段目前依赖 Windows Shell MTP）；
3. **增量迁移增强（参考实现路径）**：识别"新增/删除/编辑"三态，支持更细粒度的增量 diff；
4. **GUI 前端（可选）**：为不习惯命令行的用户提供只读向导式界面；优先级低——本项目的定位是 AI Agent 优先。

## 不会做

- 不打包第三方二进制（ffmpeg/adb 由用户提供或按文档安装）；
- 不引入 GPL 代码；
- 不支持 iOS 编辑关系（`IMG_E*` 编辑版）的跨系统保留（受限于 iOS 内部元数据）。
