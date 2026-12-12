# 路线图（Roadmap）

> 按优先级与依赖排序；欢迎在 Issue 里投票或认领。

## ✅ v1.1 已完成（2026-12-13）

- **定位调整**：迁移相册推荐「小米换机」（实测顺序不乱、功能全覆盖）；独家价值聚焦为修复 iPhone 视频位置（video_gps_bridge.py 华为同款 udta 字节手术，真机修复 128 个）；
- 测试 18 → 22 用例；文档全文整改（中英 README 双方案、AGENTS.md §2.1 快速路径）。

## ✅ v1.0 已完成（2026-12-12）

- 7 阶段流水线（copy / check-src / build / verify / pilot / import / verify-phone）+ manifest.json；
- 抗 MTP 劣化拷贝、动图装配（HEVC 零损）、HEIC→JPEG、EXIF/GPS 恢复、方向烘焙、按拍摄顺序导入、内容级校验；
- AGENTS.md + 3 个 skills + 中英双 README + 全套文档。

## 🔄 进行中

- **经验分享**：docs/experience/（华为图库小技巧 huawei-gallery-tips.md、华为/小米照片转 iPhone 分享 huawei-xiaomi-to-iphone-sharing.md，作者陆续补充）。

## 🔜 规划中（按优先级）

1. **视频位置修复的跨机型验证**：把 udta 式 ©xyz 修复扩展到三星 / 华为新机型等更多安卓目标的实测（当前在 REDMI Turbo 5 Max / Android 17 真机通过）；
2. **macOS 支持（参考实现路径）**：让拷贝段之外的流水线在 macOS 原生可用（Python 工具本身已跨平台；拷贝段目前依赖 Windows Shell MTP）；
3. **增量迁移增强（参考实现路径）**：识别"新增/删除/编辑"三态，支持更细粒度的增量 diff；
4. **GUI 前端（可选）**：为不习惯命令行的用户提供只读向导式界面；优先级低——本项目的定位是 AI Agent 优先。

## 不会做

- 不打包第三方二进制（ffmpeg/adb 由用户提供或按文档安装）；
- 不引入 GPL 代码；
- 不支持 iOS 编辑关系（`IMG_E*` 编辑版）的跨系统保留（受限于 iOS 内部元数据）。
