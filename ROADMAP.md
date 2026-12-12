# 路线图（Roadmap）

> 按优先级与依赖排序；欢迎在 Issue 里投票或认领。

## ✅ v1.0 已完成（2026-12-12）

- 7 阶段流水线（copy / check-src / build / verify / pilot / import / verify-phone）+ manifest.json；
- 抗 MTP 劣化拷贝、动图装配（HEVC 零损）、HEIC→JPEG、EXIF/GPS 恢复、方向烘焙、按拍摄顺序导入、内容级校验；
- AGENTS.md + 3 个 skills + 中英双 README + 全套文档。

## 🔄 进行中

- **经验分享**：docs/experience/（华为图库小技巧 huawei-gallery-tips.md、华为/小米照片转 iPhone 分享 huawei-xiaomi-to-iphone-sharing.md，作者陆续补充）。

## 🔜 规划中（按优先级）

1. **macOS 支持**：让拷贝段之外的流水线在 macOS 原生可用（Python 工具本身已跨平台；拷贝段目前依赖 Windows Shell MTP）。
2. **三星 / Google 实测矩阵**：补充 iPhone → 三星/Google 的社区实测报告，把 docs/compatibility.md 的"理论支持"升级为"实测通过"。
3. **MCP server 包装**：把流水线包装成 MCP server，让更多 Agent 形态（Claude Desktop 等）直接调用阶段命令。
4. **增量迁移增强**：识别"新增/删除/编辑"三态，支持 iPhone 端删除同步与更细粒度的增量 diff。
5. **GUI 前端（可选）**：为不习惯命令行的用户提供只读向导式界面；优先级低——本项目的定位是 AI Agent 优先。

## 不会做

- 不打包第三方二进制（ffmpeg/adb 由用户提供或按文档安装）；
- 不引入 GPL 代码；
- 不支持 iOS 编辑关系（`IMG_E*` 编辑版）的跨系统保留（受限于 iOS 内部元数据）。
