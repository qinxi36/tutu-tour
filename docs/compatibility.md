# 兼容性矩阵

> 实测结论来自真实迁移；其余为基于 XMP v1/v2 规范的理论推断。欢迎社区实测后提交更新（见 CONTRIBUTING.md）。
> 定位提示（2026-12-13 起）：迁移相册推荐「**小米换机**」（实测覆盖绝大部分、顺序正常，但非 100% 无损）；本仓库负责 ① 修复 iPhone 视频位置信息（独家）② 换机损坏个别媒体时用 7 阶段流水线补回（本次实测 19 个动图），见 README 方案一与 docs/reference-format.md §8。

## 实测结论（2026-12）

| 源 | 目标 | 状态 | 说明 |
|---|---|---|---|
| iPhone 18 Pro（iOS 26） | REDMI Turbo 5 Max（HyperOS） | ✅ **实测通过** | 13,024 项全绿：665 动图可播、时间/顺序/GPS/方向全保留 |
| iPad（iOS 26） | REDMI Turbo 5 Max（HyperOS） | ✅ **实测通过** | 部分封面与照片来源 |
| iPhone 相册（小米换机路径） | REDMI Turbo 5 Max（HyperOS） | ✅ **实测通过（2026-12-13）** | 13,024 项主体到位、顺序正常；实测两处缺口：① iPhone 视频位置信息（583 视频中 128 个已用 `video_gps_bridge.py` 修复）② 19 个实况动图损坏（用 7 阶段流水线补回） |

### 小米换机 vs 本仓库（实测对照）

| 能力 | 小米换机 | 本仓库 |
|---|---|---|
| 相册整体迁移（含实况照片、顺序不乱） | ✅ | ✅（7 阶段流水线，参考实现） |
| iPhone 视频位置信息 | ❌ | ✅（video_gps_bridge.py，独家） |
| 个别媒体被换机处理坏（损坏/无法播放） | ❌（需要重搬） | ✅ 可用 7 阶段流水线单独重做这些文件（替代方案，需原片/母版） |
| 照片 EXIF/GPS、时间戳 | ✅ | ✅ |

### 照片来源兼容性（实测）

本次迁移的相册是**跨十余种机型的混合库**，全部正确处理：

| 来源 | 处理情况 |
|---|---|
| iPhone / iPad（主源） | 原片 HEIC/JPG + 实况 MOV；动图装配、EXIF/GPS、方向全保留 |
| 华为多机型（Mate / Pura 系列等） | 照片原片正常迁移，GPS/EXIF 保留；华为**动图**封装不同，不在此范围（见 docs/experience/huawei-gallery-tips.md） |
| vivo 等其它安卓机型 | EXIF 齐全，时间/排序正常 |
| 2010 年前后的老卡片机 | 无 GPS 硬件，拍摄时间保留，排序靠 EXIF/文件时间 |
| 微信图 / 下载图 / 截图（无相机 EXIF） | 数百个文件用文件 mtime 兜底排序，正确归位 |
| PNG 截图 / DNG RAW | 原样保留；小米相册对 DNG 显示支持有限（原片仍在电脑端备份） |

## 理论支持（待社区实测）

| 源 | 目标 | 状态 | 依据 |
|---|---|---|---|
| iPhone / iOS 任意机型 | 三星 Galaxy 系列 | 🟡 理论支持，待实测 | XMP v1/v2 为 Google 系规范，三星相册支持 Motion Photo |
| iPhone / iOS 任意机型 | Google Pixel 系列 | 🟡 理论支持，待实测 | v2（MotionPhoto）即 Google 原生格式 |
| iPhone / iOS 任意机型 | 其它安卓（MIUI/HyperOS 以外） | 🟡 理论支持，待实测 | 取决于厂商相册对 XMP v1/v2 与 HEVC 内嵌视频的支持 |

理论支持的适用前提（必须同时满足）：

1. 目标相册识别 XMP `GCamera:MicroVideo`（v1）或 `GCamera:MotionPhoto`（v2）；
2. 目标播放器能解码 **HEVC（hvc1）** 内嵌视频；
3. 内嵌 MP4 为 faststart + mp42（见 docs/architecture.md 四条硬性要求）。

## 不支持的场景（已知限制）

| 场景 | 原因 |
|---|---|
| 华为动图 → 小米（华为格式为单文件但封装不同） | 华为 Motion Photo 封装与 XMP v1/v2 不一致，本项目不覆盖；经验见 docs/experience/huawei-gallery-tips.md |
| iOS 编辑版实况（`IMG_E*`）的编辑关系 | 依赖 iOS 内部元数据，跨系统无法保留；按"保动态"策略只导入原图对 |
| macOS 上的 MTP 拷贝段 | 拷贝依赖 Windows Shell MTP + PowerShell；macOS 可用「照片」App 导出原片后从 build 阶段开始（规划见 ROADMAP.md） |

## 待补充

- 华为图库小技巧：见 [huawei-gallery-tips.md](experience/huawei-gallery-tips.md)（写作中）；
- 华为/小米照片转 iPhone 分享：见 [huawei-xiaomi-to-iphone-sharing.md](experience/huawei-xiaomi-to-iphone-sharing.md)（写作中）；
- 三星 / Google 实测矩阵：欢迎按 CONTRIBUTING.md 提交实测报告。
