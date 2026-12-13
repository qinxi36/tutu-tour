---
name: convert-live-photo
description: 当需要把 iPhone 实况照片（JPG/HEIC 封面 + MOV 视频）转换成小米/安卓动态照片单文件（单文件装配或全量批量重建）时使用。
---

# 实况照片 → 动态照片转换

> 命令与 AGENTS.md / manifest.json 保持一致；如有出入，以 manifest.json 与源码 docstring 为准。

## 适用场景

- 单文件：把一对实况照片（封面 + MOV）装配成一个动态照片；
- 批量：重建整个导入目录（`rebuild_all.py`），含动图装配、HEIC→JPEG、时间戳；
- 修复：HEIC→JPEG 之后补回 EXIF/GPS（`heic_exif.py`）。

## 前置条件

- ffmpeg 含 libx265（`ffmpeg -encoders | findstr libx265`）；
- Python ≥ 3.9；
- 源文件已通过 check-src 校验（见 `verify-migration` skill）。

## 输入 / 输出

| | 内容 |
|---|---|
| 输入 | `<masterDir>` 里的实况对（`IMG_0001.JPG`/`.HEIC` + `IMG_0001.MOV`）、静态照片（HEIC/JPG）、视频 |
| 输出 | `<buildDir>` 里的小米可导入文件：动态照片单文件（JPEG+XMP+MP4）、静态照片（**HEIC 原样保留、JPG 原样**；只有动图封面必须转 JPEG）、视频；文件名与原片一致，mtime = 拍摄时间 |

## 命令

### 单文件装配（assemble_motion.py）

```bash
python tools/assemble_motion.py --jpeg IMG_0001.jpg --video IMG_0001.MOV --out IMG_0001_motion.jpg \
    --variant V1 --mode COPY --ffmpeg <ffmpeg>
# 参数以源码 docstring / --help 为准（--mode RAW 时跳过 ffmpeg，直接使用现成 MP4 字节）
```

### 批量重建（rebuild_all.py，build 阶段）

```bash
python tools/rebuild_all.py --src <masterDir> --out <buildDir> --ffmpeg <ffmpeg> [--time-csv <timeCsv>]
```

### HEIC EXIF/GPS 恢复（heic_exif.py）

```bash
python tools/heic_exif.py extract IMG_0001.HEIC                    # 查看型号/时间/GPS
python tools/heic_exif.py inject IMG_0001.HEIC out.jpg             # 单文件注入
python tools/heic_exif.py batch --src-master <masterDir> --build <buildDir>   # 批量修复
```

## 4 条硬性要求（违反任何一条，动图"播一下就卡"）

| # | 要求 | ffmpeg 落实 |
|---|---|---|
| 1 | 内嵌视频必须是 **HEVC（hvc1）** | 源为 HEVC → `-c:v copy`；H.264 → `-c:v libx265 -preset medium -crf 20 -pix_fmt yuv420p -tag:v hvc1` |
| 2 | MP4 必须 **faststart**（moov 前置） | `-movflags +faststart` |
| 3 | XMP 用 **v1 `GCamera:MicroVideo`**，`MicroVideoOffset` = 视频字节数 | 装配时写入；插入 SOI 后第一个 APP1 XMP，删除旧 XMP 段 |
| 4 | `MicroVideoPresentationTimestampUs` ≈ **视频时长一半** | `round(duration * 1e6 / 2)` |

音频：AAC 直接复制；PCM/其它 → `-c:a aac -b:a 128k`；mebx 数据轨可去掉。

## HEIC→JPEG 铁律

```bash
# ✅ 正确：不加 -map，默认选中主图 tile grid
ffmpeg -y -i IMG_0001.HEIC -q:v 2 IMG_0001.jpg     # 3024×4032 正常大图

# ❌ 错误：-map 0:v:0 会选中 HEIC 内的缩略图流
ffmpeg -y -i IMG_0001.HEIC -map 0:v:0 -q:v 2 out.jpg   # 512×512 小图
```

转换后 EXIF/GPS 丢失是正常现象，必须用 `heic_exif.py` 从原片注入；方向问题见 [docs/architecture.md](../../docs/architecture.md)「方向处理」。

## 验收标准

- 退出码 0；`_重建完成.txt` 存在；`_重建失败清单.csv` 为空；
- 抽样：动图 XMP offset == 尾部视频字节数；编码 hevc；帧数 ≥ 15、时长 ≥ 1s；
- HEIC 来源 JPEG：尺寸为主图分辨率（非 512×512）；源有 GPS 则输出有 GPS。

## 故障处理

按 [docs/pitfalls.md](../../docs/pitfalls.md) 的动图决策树排查（offset → 编码 → 帧数 → moov）；HEIC 转出小图先查是否误加 `-map`。重建失败的单个文件用 `rebuild_all.py --only <folder>/<base>` 重试。
