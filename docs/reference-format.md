# 参考格式说明（开发者用）

> 小米/安卓动态照片的文件结构与 XMP 格式参考；样本来自真实设备但已脱敏（文件名用通用 UUID 占位）。命令细节以 manifest.json 与源码 docstring 为准。

## 1. 小米动态照片文件结构

```
偏移 0x00              JPEG SOI (FF D8)
  ...                  其它 APPn 段（Exif / MPF / ICC 等，原样保留）
  XMP APP1 段          FF E1 <len> "http://ns.adobe.com/xap/1.0/\0" <xmp>
  ...
  JPEG 图像数据
  EOI (FF D9)
                        ← 从这里开始是视频（XMP 的 MicroVideoOffset 指向"视频字节数"）
  视频 MP4 数据         <-- 必须 HEVC(hvc1) + faststart + mp42
```

关系式：

```
MicroVideoOffset = 视频字节数
视频起点 = 文件大小 - MicroVideoOffset
```

## 2. XMP 格式（v1，推荐；与 MiShare/小米原生一致）

```xml
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description rdf:about=""
      xmlns:GCamera="http://ns.google.com/photos/1.0/camera/"
      GCamera:MicroVideoVersion="1"
      GCamera:MicroVideo="1"
      GCamera:MicroVideoOffset="2628886"
      GCamera:MicroVideoPresentationTimestampUs="849166">
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
```

- `MicroVideoPresentationTimestampUs`：封面帧在视频中的时间（微秒）。参考值 ≈ 视频时长的一半（实测 1.70s→849,166，2.93s→1,400,000）；
- 建议插入在 SOI 之后（第一个 APP1 XMP），并**删除旧的 XMP 段**（从 iPhone 转来的 JPG 可能自带 Apple XMP，避免重复）。

### v2（Google MotionPhoto，可选）

```xml
<rdf:Description ... GCamera:MotionPhoto="1" GCamera:MotionPhotoVersion="1"
  GCamera:MotionPhotoPresentationTimestampUs="0"
  xmlns:Container="http://ns.google.com/photos/1.0/container/"
  xmlns:Item="http://ns.google.com/photos/1.0/container/item/">
  <Container:Directory><rdf:Seq>
    <rdf:li rdf:parseType="Resource">
      <Container:Item Item:Mime="image/jpeg" Item:Semantic="Primary" Item:Length="0" Item:Padding="0"/>
    </rdf:li>
    <rdf:li rdf:parseType="Resource">
      <Container:Item Item:Mime="video/mp4" Item:Semantic="MotionPhoto" Item:Length="<视频字节数>" Item:Padding="0"/>
    </rdf:li>
  </rdf:Seq></Container:Directory>
</rdf:Description>
```

> 实测 v1 与 v2 在小米相册都能识别；**决定能不能播的核心是视频编码（HEVC）与完整性**。

## 3. 内嵌视频（MP4）要求

| 项 | 要求 | ffmpeg 参数 |
|---|---|---|
| 编码 | HEVC / hvc1（H.264 会播 0.3 秒即停） | `-c:v libx265 -tag:v hvc1` 或 `-c:v copy`（源为 HEVC） |
| 索引 | moov 前置 | `-movflags +faststart` |
| 容器品牌 | mp42 | `-brand mp42` |
| 音频 | AAC（PCM 会增大体积，mebx 数据轨可丢） | `-c:a aac -b:a 128k` 或 `-c:a copy` |
| 时长 | 与源一致（1–3 秒） | `-map 0:v:0 -map 0:a:0?` |

推荐命令（源为 HEVC 时零损失）：

```bash
ffmpeg -y -i input.mov -map 0:v:0 -map 0:a:0? \
  -c:v copy -c:a aac -b:a 128k \
  -movflags +faststart -brand mp42 -f mp4 output.mp4
```

源为 H.264 时转码：

```bash
ffmpeg -y -i input.mov -map 0:v:0 -map 0:a:0? \
  -c:v libx265 -preset medium -crf 20 -pix_fmt yuv420p -tag:v hvc1 \
  -c:a aac -b:a 128k -movflags +faststart -brand mp42 -f mp4 output.mp4
```

## 4. HEIC 转 JPEG 的正确姿势

```bash
# ✅ 正确：默认流选择 = 主图 tile grid
ffmpeg -y -i IMG_0001.HEIC -q:v 2 IMG_0001.jpg     # 输出 3024x4032 正常大图

# ❌ 错误：-map 0:v:0 会选中 HEIC 内的缩略图流
ffmpeg -y -i IMG_0001.HEIC -map 0:v:0 -q:v 2 out.jpg  # 输出 512x512 小图
```

原因：iPhone HEIC 里包含"主图 tile grid + 320×240 缩略图"多个流，`-map 0:v:0` 指向的并非主图。

## 5. 微信/导入类照片的常见特征

- 无 EXIF（Model/DateTimeOriginal 都缺）→ 排序只能靠文件 mtime，务必统一设置；
- 可能是 0 字节/截断 → 必须内容校验。

## 6. 小米端媒体库排序依据

- 相册时间轴：优先 `DATE_TAKEN`（EXIF；MediaStore 实际列名是 `datetaken`，不是 `date_taken`），无 EXIF 时回退文件修改时间；
- "最近添加"：`date_added`（插入顺序）→ 因此**按拍摄时间顺序逐个 push** 才能保证"添加顺序 = 拍摄顺序"；
- 坑 17：相册的「添加时间」按**文件路径**缓存——同一路径改 `date_added`、删除重推都不刷新；修正已入库文件的顺序必须**换新文件名**重建索引（详见 docs/pitfalls.md 坑 17）；
- 设置文件 mtime 可辅助排序：`adb shell touch -t YYYYMMDDHHMM.SS 文件`。

## 7. 参考文件样本（从 iPhone 用 MiShare 导出的两个可播动图，已脱敏）

| 文件 | 图片 | 视频 | 时间戳 |
|---|---|---|---|
| `<UUID-样本-A>.jpg` | 5712×4284 | HEVC hvc1 1920×1440 29.66fps 15Mbps AAC | 1,400,000µs |
| `<UUID-样本-B>.jpg` | 3024×4032 | HEVC hvc1 1920×1440 20fps 12Mbps AAC | 849,166µs |

两者 XMP 均为 v1 `MicroVideo`，文件布局均为 `JPEG + MP4(ftyp/moov/mdat)`，可直接作为格式对照（样本未随仓库分发，需自备）。

## 8. 视频位置信息（GPS）标签

视频位置有三种写法，**小米相册只认第三种**（真实设备实测）：

| 写法 | 结构 | 谁在用 / 小米相册是否读 |
|---|---|---|
| ① 苹果私有标签 | keyed metadata `com.apple.quicktime.location.ISO6709` | iPhone 录像写入；安卓不读 |
| ② ilst 键值 `©xyz` | meta/ilst 内的键值项（ffmpeg `-metadata ©xyz=` 写出的形态） | 规范形式，但**小米相册不读** |
| ③ udta 短原子 `©xyz` | `udta` 的直接子原子：`[size] '©xyz' <len:2> 15 c7 "<ISO6709>" 00` | **安卓通用写法（AOSP MediaMuxer、华为/小米等相机都写这种）；小米相册只认这种** |

> `<len:2>` 是 2 字节大端长度，值 = 紧跟其后的 ISO 6709 字符串字节数：只写经纬度
> `+31.1234+121.5678/` 为 **18**；带海拔 `+36.0668+120.4239+028.727/` 为 **26**。
> `15 c7` 是 QuickTime 的 5-bit 压缩 ISO-639-2 语言码（`eng`）。末尾 `\x00` 不计入长度。
>
> 这一写法是**安卓通用**的，不是某一家厂商的私有格式：AOSP 的 `MediaMuxer` 与华为、小米等各家相机
> 在写视频位置时都用这个老式 `udta` 短原子。本项目最早是从一段**华为相机拍的视频**里确认的，随后在
> 手机里 375 个安卓原生视频（抽检 20 个，含小米相机实拍）上复核：全部同一种写法、正文 18 字节
> 「只经纬度」——iPhone 那套带海拔的 26 字节写法在安卓侧从未出现。

实测结论（REDMI Turbo 5 Max / Android 17 / 相册按文件显示位置）：

- 文件同时存在②③两种写法也能正常显示（③ 起作用）；
- 与扩展名无关（.mov 与 .mp4 都能显示）；
- 相册**直接读文件**，MediaStore 的 latitude/longitude 字段为空不影响显示；
- 该机型 MediaScanner 不会从视频提取位置（扫描后 lat/long 仍为 NULL），
  且 `content update` 命令在该 ROM 上无效——**修文件是唯一有效途径**；
- 长度头与正文对不上时（v1.1.0 曾把长度写死成 18，而带海拔坐标正文是 26），
  小米相册**仍然能显示位置**——这说明它对该字段偏宽容。v1.2.0 起工具按规范写
  **真实长度**；同时解析侧改为"以第一个 `\x00` 截断后整体校验 ISO 6709"，所以
  旧版本写出的文件会被正确判为"已标准"，不会被二次重封装。
- **2026-12-13 真机实验（闭环）**：取 2 个已修复、带海拔的视频，只把 ©xyz 的
  内层长度头从 18 改成 26（正文与视频流一个字节不动，视频流 md5 一致），推回手机
  并恢复 mtime → 相册里**两个视频都正常显示地址**。结论：**声明 26 的真实长度
  同样可读**，v1.2.0 的写法保留。
- 同批检查了手机里 375 个"安卓原生"视频（ftyp `isom`/`mp42`，非 iPhone 拍摄）：
  它们的 ©xyz **全部是 18 字节、只经纬度、不带海拔**，其中 12 个用 v1.2.0 分类
  全部判为"已标准、不动"（幂等无回归）。有的原生原子**不带结尾 `\x00`**（原子
  30 字节而非 31），所以解析按"©xyz 前 4 字节的 size"限定窗口，不依赖结尾 `\x00`。

桥接命令（流复制零转码 + 字节手术，已标准/无位置文件自动跳过，幂等）：

```bash
python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg> [--dry-run]
```

手机端（小米换机迁移完、视频已经在手机相册里）用封装脚本，盘点/试点/全量三档：

```bash
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <手机视频目录> --scan
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --limit 3 --backup-dir <备份目录>
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --apply --backup-dir <备份目录>
```

底层等价操作（供参考/复刻）：

1. 流复制重封装：`ffmpeg -y -i in.mov -map 0:v -map 0:a? -map 0:s? -map_chapters 0 -c copy -map_metadata 0 -movflags +use_metadata_tags+faststart out.mov`
   （显式 map 音频/字幕/章节轨，避免多音轨或剪辑软件导出的视频静默丢轨；iPhone 的 `mebx` 数据轨不 map，按约定丢弃）
2. 字节手术：把 `[size]'©xyz'<len:2>15 c7"<ISO6709>"00` 追加进 `udta`（无 udta 则新建），同步修正 moov/udta 尺寸与全部 stco/co64 偏移。见 `video_gps_bridge.build_udta_xyz_atom()` / `inject_udta_file()`。
   实现约束（v1.2.0）：只解析顶层 `moov`（绝不扫 `mdat`，避免视频载荷里的随机字节误报）；box 遍历支持 `size == 1`（64 位扩展长度）与 `size == 0`（至文件尾）；写回是流式的——只有 `moov` 进内存、`mdat` 按块拷贝后原子替换，峰值内存与文件体积无关。

注意：**只加 ffmpeg 的 `-metadata ©xyz=...` 不够**——那是 ilst 键值形式（写法②），小米相册不读。
