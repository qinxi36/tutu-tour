---
name: migrate-iphone-to-android
description: 当用户要按 7 阶段流水线把 iPhone 相册（含实况照片 Live Photo）完整迁移到安卓（小米）手机时使用；若用户已用小米换机迁移、只要求修复 iPhone 视频位置信息，改用 AGENTS.md §2.1 的快速路径。
---

# 总流程：iPhone 相册 → 安卓（小米）无损迁移（参考实现）

> 命令与 AGENTS.md / manifest.json 保持一致；如有出入，以 manifest.json 与源码 docstring 为准。
> **先看这行**：迁移相册首选「**小米换机**」（实测顺序不乱、功能全覆盖，本 skill 的 7 阶段是参考实现备选）；本仓库的独家价值 = 修复 iPhone 视频位置（小米换机做不到），对应快速路径见 AGENTS.md §2.1 与 `tools/video_gps_bridge.py`。用户已用换机搬完、只要求修视频位置时，**不要**走本 skill，直接按 §2.1 执行。

## 适用场景

- 整个 iPhone 相册（含实况照片）迁移到小米手机，需要"动态照片"原生可播；
- 要求：视频零转码（源为 HEVC）、EXIF/GPS 保留、方向正确、相册添加顺序 = 拍摄顺序；
- 由 AI Agent 自动执行，用户只做 review。

## 前置条件

0. **第一轮不下载、不安装、不改动任何文件**：先按 AGENTS.md §0.0 确认场景（A 只补视频位置 / B 重做被换机弄坏的文件 / C 全流程）、只读检查环境、列缺工具清单，等用户同意后再安装；
1. 读完 [AGENTS.md](../../AGENTS.md) 的「0. 环境自检」，全部通过；
2. `config.json` 已由用户填写（masterDir / buildDir / phoneDir / timeCsv / adb / ffmpeg / python）；
3. iPhone：「传输到 Mac 或 PC = **保留原片**」、解锁、自动锁定 = 永不、iCloud 照片已「下载并保留原片」（copy 阶段前连接即可）；
4. 小米：「USB 调试」与「USB 调试（安全模式）」开启并授权（pilot/import 阶段前连接即可，无需与 iPhone 同时在线）；
5. 电脑可用磁盘 ≥ 相册体积 × 2（可分两块盘：masterDir 一份 + buildDir 一份；105 GB 相册实测约占 210 GB）。

## 输入 / 输出

| | 内容 |
|---|---|
| 输入 | `<masterDir>`（iPhone 原片，按月份文件夹）；`config.json` |
| 输出 | `<buildDir>`（重建产物：动图单文件 + 照片 + 视频）；手机 `<phoneDir>` 最终结果；各阶段报告文件 |
| 中间报告 | `_坏片清单.csv`、`_重建完成.txt`、`_重建失败清单.csv`、`_最终校验.csv`、`_导入状态.csv`、`_导入完成.txt` |

## 执行：按 manifest.json 的 7 个阶段

| 阶段 | 命令 | 通过判据 |
|---|---|---|
| 1 copy | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/兜底复制.ps1 -Dest <masterDir>` | 文件数 ≥ 源端；0 字节 = 0 |
| 2 check-src | `python tools/verify_src.py --src <masterDir> --ffmpeg <ffmpeg>` | 0 字节 = 0；视频帧数 ≥ 20；文件头合法 |
| 3 build | `python tools/rebuild_all.py --src <masterDir> --out <buildDir> --ffmpeg <ffmpeg> [--time-csv <timeCsv>]` | 退出码 0；`_重建完成.txt` 存在 |
| 4 verify | `python tools/verify_all.py --out <buildDir> --ffmpeg <ffmpeg>` | 动图全过（HEVC/帧数 ≥ 15/时长 ≥ 1s/XMP 一致）；0 字节 = 0 |
| 5 pilot | `powershell -File scripts/导入试点.ps1 -SrcDir <buildDir> -RemoteDir <phoneDir>/Pilot -Count 10 -Adb <adb>` | 手机端数量 = 试点数；**人工确认动图能播** |
| 6 import | `powershell -File scripts/导入全部_按时间顺序.ps1 -ImportRoot <buildDir> -RemoteRoot <phoneDir> -Adb <adb> -Flat` | 手机端 `find -type f \| wc -l` == 本地文件数 |
| 7 verify-phone | `adb shell find` 数量核对 + `content call ... scan_volume` + `MEDIA_MOUNTED` 广播 | 文件数一致；0 字节 = 0；MediaStore 已扫描 |

阶段规则：

- **严格按顺序执行**：上一阶段通过判据未满足，不得进入下一阶段；
- **pilot 是硬性关卡**：试点未经人工确认，禁止全量 import；
- 每阶段执行前按需加载对应 skill：build → `convert-live-photo`；check-src/verify/verify-phone → `verify-migration`；
- 所有阶段幂等，可安全重跑（详见 AGENTS.md「幂等与续跑」）。

## 验收标准（全绿才可收工）

- [ ] 母版 / build / 手机三端文件数一致；0 字节 = 0
- [ ] 动图数 = 源实况对数；verify 异常 = 0（或仅短片段白名单）
- [ ] 人工抽查 ≥ 5 个不同年份动图完整播放；时间轴按拍摄日期分布
- [ ] 向用户输出各阶段统计数字与人工验收项清单

## 故障处理

遇到任何症状，先查 [docs/pitfalls.md](../../docs/pitfalls.md) 的「症状→根因→对策」表与故障决策树；仍无法定位时，输出：症状、已排除项、相关阶段日志，再请求用户介入。
