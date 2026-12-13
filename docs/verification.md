# 验证方法：为什么不能只看文件数

> 本项目的方法论核心：**"文件数对上" ≠ "内容对上"**。所有命令与阈值与 AGENTS.md / manifest.json 一致，如有出入以 manifest.json 与源码 docstring 为准。
> 定位提示（2026-12-13 起）：本文的实证案例来自**自建流水线（方案二）**；小米换机路径（方案一）只需做视频位置标签验证——修复文件逐个视频流 md5 比对 + 相册人工抽查，见 AGENTS.md §2.1。

## 一、实证案例（为什么必须做内容级校验）

本次真实迁移中，以下问题全部发生在"文件数看起来对"的前提下：

| 案例 | 现象 | 只有什么方法能查出来 |
|---|---|---|
| **整夹内容混写** | 两个月份文件夹第一次拷下来的内容是错的：多个 `.AAE`（应为 1KB XML 编辑记录）里装的是 JPEG/MOV 数据；一批文件大小完全相同（9 个文件都是 1006 字节）；17 个文件容器截断（mdat 声明长度 > 实际文件长度） | 结构校验 + AAE 内容检查 + 逐张 JPEG 解码；仅数文件/看大小查不出 |
| **0 字节占位** | 拷贝半成品占位：文件数对上但内容是空的 | 递归 size==0 检查 + 按文件名重算缺失 |
| **moov 索引损坏（11 帧）** | 视频"能播但只有 0.3 秒"：mdat 有数据但 sample table 只有 11-12 帧，容器时长却标 1.7-3 秒 | `ffmpeg -i x.mov -f null -` 看实际 `frame=` 数量；看时长查不出 |
| **视频位置"看起来丢了"** | 583 个视频导入后相册全部无位置信息，但文件数与字节完全一致（迁移没丢数据） | 标签级检查：苹果私有标签 vs 通用 ©xyz；仅数文件/比大小查不出 |

## 二、分层校验方法

| 层级 | 方法 | 阈值/判据 | 实测结果 |
|---|---|---|---|
| 1. 文件数 | 源端 vs 母版 vs build vs 手机端逐层比对 | 三端一致 | 13,024 / 13,024 / 13,024，151 个文件夹全对齐 |
| 2. 0 字节 | 递归 size==0 检查 | 必须 = 0 | 0 |
| 3. JPEG 完整性 | GDI+/PIL 逐张完整解码 | 0 失败 | 全部 JPEG 0 失败 |
| 4. 动图视频 | 逐个抽取内嵌 MP4 → ffmpeg 解码 → 帧数/编码/时长 | 帧数 ≥ 15 且时长 ≥ 1.0s 且编码 hevc | 665 个：663 通过 + 2 个源生短片段（0.8s/1.0s，非损坏） |
| 5. XMP 偏移 | `MicroVideoOffset` vs 文件尾视频字节数 | 必须相等 | 全部一致 |
| 6. 视频字节一致 | 源 MOV SHA-256 vs 内嵌视频 SHA-256 | 全部一致（重封装场景） | 全部一致 |
| 7. GPS 覆盖 | HEIC 来源照片逐张检查 EXIF GPS | 源有 GPS → 输出必须有 | 覆盖 92%（剩余 8% 为源头本身无数据） |
| 8. 方向比对 | 与 iOS 旧母版基准做缩略图像素比对（MSE） | 显示方向一致；烘焙后 Orientation=1 | 样本 MSE=0.0 |
| 9. 视频位置标签 | 含苹果私有位置标签的视频必须有通用 ©xyz（`video_gps_bridge.py --dry-run` 盘点） | 有私有标签者 100% 补写 ©xyz | 583 视频全部补齐 |

## 三、各阶段校验命令

```bash
# check-src：源片完整性
python tools/verify_src.py --src <masterDir> --ffmpeg <ffmpeg>

# 单个源视频帧数核对
ffmpeg -i x.mov -map 0:v:0 -f null -          # 看 frame= 数量

# verify：重建产物内容级校验
python tools/verify_all.py --out <buildDir> --ffmpeg <ffmpeg>

# 全量审计：解码 / 方向 / GPS 一致性（参数以源码 docstring 为准）
python tools/audit_all.py --build <buildDir> --src-master <masterDir> [--old-master <旧母版>]

# verify-phone：手机端核对 + 触发扫描
adb shell "find '<phoneDir>' -type f | wc -l"            # == 本地文件数
adb shell "find '<phoneDir>' -type f -size 0 | wc -l"    # == 0
adb shell "content call --uri content://media/external --method scan_volume --arg external_primary"
adb shell "am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard"
```

## 四、手机端验收清单

1. 「全部照片」文件夹存在，数量对（`find -type f | wc -l` == 本地数）；
2. 0 字节文件 = 0；
3. 时间轴按拍摄日期从早到晚分布，不是堆在"今天"；
4. 抽查 ≥ 5 个不同年份的动图，能完整播放 2-3 秒；
5. 抽查视频、动图封面（HEIC 转出）、静态 HEIC 照片、老相机照片；
6. 相册计数异常时：先触发扫描 → 仍不对 `pm clear com.miui.gallery`（仅清应用数据，不碰照片）→ 仍不对重启手机；
7. 位置不显示时：确认文件里确有 GPS（回读验证）→ 检查相册位置权限 → 等地理编码重新解析。

## 五、阈值总表

| 对象 | 检查 | 阈值 |
|---|---|---|
| 源视频 | `frame=` 数量 | ≥ 20（正常实况视频约 3 秒）；明显偏少 → 损坏，重拷 |
| 动图 | 内嵌视频解码 | 帧数 ≥ 15 且时长 ≥ 1.0s 且编码 hevc |
| 动图 XMP | MicroVideoOffset == 尾部视频字节数 | 必须相等 |
| JPEG | 完整解码 | 0 失败 |
| 0 字节 | 任意目录 | 必须为 0 |
| 文件时间 | mtime vs 文件名时间 | 误差 0 |
| GPS | HEIC 来源照片 | 源有 → 输出有 |
| 视频 GPS | 独立视频（含苹果私有位置标签者） | 必须补写 ©xyz |
| 方向 | 与旧母版像素比对 | 显示方向一致 |

> 白名单：源视频本身只有 0.8–1.0 秒的"短片段"允许通过帧数阈值，但必须人工确认非损坏（本次 2 个即属此类）。
