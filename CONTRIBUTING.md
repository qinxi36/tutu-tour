# 贡献指南（Contributing）

感谢你对 TutuTour 的关注！本仓库是"**小米换机的最后一块拼图**（修 iPhone 视频位置）+ 参考实现 + 经验库"，欢迎以 Issue / PR 的形式参与。

## Issue 规范

提交 Issue 前：

1. 先查 [docs/pitfalls.md](docs/pitfalls.md) 的坑表与决策树，很多症状已有对策；
2. 再搜现有 Issue，避免重复。

报告问题时请附：环境（Windows 版本、PowerShell 版本、ffmpeg/adb 版本、机型系统版本）、复现步骤、相关日志（`_兜底日志.txt` / `_重建全部日志.txt` / `_导入日志.txt` 中的脱敏片段）、你已尝试的对策。

## PR 规范

- 一个 PR 只做一件事；说明"改了什么 / 为什么 / 怎么验证"；
- 改脚本/工具时同步更新受影响的文档（AGENTS.md / skills / docs / README），保持命令一致——不一致时以 manifest.json 与源码 docstring 为准；
- 保持向后兼容的 CLI（新增参数用可选参数，不改已有参数语义）。

## 代码风格

- **Python**：PEP 8；docstring 说明用途、参数与退出码；只依赖标准库 + Pillow（如确需新依赖，先开 Issue 讨论）；
- **PowerShell**：兼容 PowerShell 5.1（不要用 7+ 独有语法）；脚本头部写清参数与用法注释。

## 示例与测试（硬性要求）

- **禁止提交任何真实照片/视频**；examples/ 与 tests/ 的素材必须用 ffmpeg 合成（如 `testsrc2` 2 秒小视频 + 纯色 JPEG）；
- 新增功能请附带最小测试用例（装配→校验闭环、HEIC EXIF 提取样例、视频 GPS 标签桥接等）；
- 本地跑测试必须让 ffmpeg 可见：`FFPEG=<ffmpeg 绝对路径> python -m pytest -q tests`（全部 53 个用例）。找不到 ffmpeg 时依赖它的用例会**判失败而不是跳过**——避免"跳过即绿"的假绿；确实只想跑纯 Python 用例时设 `TUTU_ALLOW_NO_FFMPEG=1`。

## 提交与发布

- **历史只增不改**：每个改动都是普通提交（叠加在历史后面）。不要 `git commit --amend` 已推送的提交，也不要 `git push --force`——`v1.0.0` / `v1.1.0` / `v1.2.0` 这些历史标签只作为版本存档，不再被移动；
- **提交信息**：一条写清"做了什么"，例如 `fix: heic_exif 注入时保留 mtime`、`docs: 补充视频位置标签的真机实测结论`、`test: 补 --limit 提前停止的回归用例`；
- **版本号与 tag**：只在"值得发一版"时打 tag，遵循语义化版本——修 Bug = 补丁版（`1.2.x`）、新增功能 = 小版本（`1.3.0`）、不兼容变更 = 大版本（`2.0.0`）；日常修复**不必**改版本号、不必打 tag；
- **发版时**：同步更新 `CHANGELOG.md`（顶部加新版本与要点）与 `manifest.json` 的 `version`，然后打 tag 并推送；
- **发布前自检**（全绿再推）：`compileall` 编译检查、`pytest`（全部用例）、所有 `.ps1` 的语法解析 + UTF-8 BOM 校验、`manifest.json`/`config.example.json` 的 JSON 合法性、Markdown 相对链接检查、脱敏 grep。

## 脱敏要求（硬性要求）

- 禁止出现任何个人路径（用户主目录、个人盘符目录）、设备序列号、真实照片文件名（用 `IMG_0001` 这类通用名）、GPS 坐标、具体城市住址；
- 文档示例路径统一用 `D:\iPhoneMigration\master` / `D:\iPhoneMigration\build` 或 `<masterDir>` / `<buildDir>` 占位；
- 涉及真实迁移的投稿只保留聚合统计数字与技术结论。

## 许可

- 本项目为 **MIT**；**不要合入 GPL（含 GPL-2.0/GPL-3.0/LGPL）代码**，参考思路请重新实现；
- 提交 PR 即表示你同意将你的贡献按 MIT 许可发布。
