---
name: verify-migration
description: 当需要对 iPhone 迁移的源片（masterDir）、重建产物（buildDir）或手机端结果做内容级校验与验收判定时使用。
---

# 迁移校验与验收判定

> 命令与 AGENTS.md / manifest.json 保持一致；如有出入，以 manifest.json 与源码 docstring 为准。

## 适用场景

- check-src 阶段：源片完整性（0 字节 / 视频帧数 / 文件头）；
- verify 阶段：重建产物内容级校验（动图逐个解码 / XMP 偏移 / JPEG 解码）；
- verify-phone 阶段：手机端数量核对 + 触发媒体扫描；
- 事后全量审计：解码 / 方向 / GPS 一致性。

## 前置条件

- ffmpeg 含 libx265；adb 可用（verify-phone）；
- 对应阶段的上游已通过（校验对象存在）。

## 输入 / 输出

| | 内容 |
|---|---|
| 输入 | `<masterDir>`、`<buildDir>` 或手机 `<phoneDir>` |
| 输出 | 校验报告：`_坏片清单.csv`（check-src）、`_最终校验.csv`（verify）、审计报告（audit_all）；判定结论 |

## 命令

```bash
# 源片校验（check-src 阶段）
python tools/verify_src.py --src <masterDir> --ffmpeg <ffmpeg>

# 重建产物校验（verify 阶段）
python tools/verify_all.py --out <buildDir> --ffmpeg <ffmpeg>

# 视频位置标签盘点（有苹果私有标签的视频必须已补通用 ©xyz）
python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg> --dry-run

# 全量审计：解码 / 方向 / GPS 一致性（参数以源码 docstring 为准）
python tools/audit_all.py --build <buildDir> --src-master <masterDir> [--old-master <旧母版>]

# 手机端核对（verify-phone 阶段）
adb shell "find '<phoneDir>' -type f | wc -l"            # == 本地文件数
adb shell "find '<phoneDir>' -type f -size 0 | wc -l"    # == 0
adb shell "content call --uri content://media/external --method scan_volume --arg external_primary"
adb shell "am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard"
```

## 阈值与判定

| 对象 | 检查 | 阈值 |
|---|---|---|
| 源视频 | `ffmpeg -i x.mov -map 0:v:0 -f null -` 的 `frame=` | 时长 ≥ 1.0s 的视频帧数必须 ≥ 20（正常实况视频约 3 秒）；时长 < 1.0s 的源片段豁免；明显偏少 → 判定损坏，回 copy 重拷 |
| 动图 | 解出尾部视频解码 | 帧数 ≥ 15 且时长 ≥ 1.0s 且编码 hevc |
| 动图 XMP | `MicroVideoOffset` vs 文件尾视频字节数 | 必须相等 |
| JPEG | GDI+/PIL 完整解码 | 0 失败 |
| 0 字节 | 递归 size == 0 | 必须为 0 |
| 文件时间 | mtime vs 拍摄时间 | 误差 0 |
| GPS | HEIC 来源照片 | 源 HEIC 有 GPS → 输出必须有 |
| 视频 GPS | 独立视频 | 必须有**华为同款 udta 短原子 `©xyz`**（`[size]'©xyz' <len:2> 15 c7 "<坐标>" 00`，`<len:2>` = 坐标字符串字节数：只经纬度 18、带海拔 26）；仅 ilst 键值形式小米相册不读 |
| 方向 | 与 iOS 旧母版基准像素比对 | 显示方向一致（烘焙后 Orientation=1） |

**判定规则**：任一阈值不满足 → 该阶段不通过，按失败处理回退；"短片段"白名单仅限**源视频本身时长 < 1.0s** 的片段（豁免帧数阈值），且必须人工确认非损坏。

**铁律：文件数对上 ≠ 内容对上。** 只数文件无法发现：整夹内容混写（AAE 里装 JPEG）、0 字节占位、moov 索引损坏（视频只剩 11 帧）。必须做内容级校验。完整方法与实证案例见 [docs/verification.md](../../docs/verification.md)。

## 验收标准

- check-src：`_坏片清单.csv` 为空；0 字节 = 0；
- verify：动图异常 = 0（或仅白名单短片段）；JPEG 解码 0 失败；视频位置标签盘点无"待修复"（有苹果私有标签者已补 ©xyz）；
- verify-phone：文件数三端一致；0 字节 = 0；MediaStore 已触发扫描。

## 故障处理

按 [docs/pitfalls.md](../../docs/pitfalls.md) 的决策树排查；手机相册计数不对/时间轴截断时，先触发扫描，仍不对则 `pm clear com.miui.gallery` 重建索引（不碰照片文件）。
