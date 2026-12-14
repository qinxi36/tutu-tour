# 格式原理：Live Photo → Motion Photo（开发者参考）

> 本文是**格式层面的参考资料**：XMP/HEIF 相关规范与实测经验值。流水线的运行方式见 README「工作原理」；命令细节与 AGENTS.md / manifest.json 保持一致，如有出入以 manifest.json 与源码 docstring 为准。
> 定位提示（2026-12-13 起）：本文服务于**自建流水线（方案二）**；如果你用小米换机迁移，只需关心视频位置标签——见 [reference-format.md](reference-format.md) §8 与 `tools/video_gps_bridge.py`。

## 1. 两种格式的字节结构

### iPhone 实况照片 = 两个文件

```
IMG_0001.JPG / .HEIC   封面（静态图）
IMG_0001.MOV           约 3 秒视频（H.264 或 HEVC）+ PCM 音频 + mebx 元数据轨
IMG_0001.AAE           编辑记录（若被编辑过，XML/plist）
```

### 小米/安卓动态照片 = 一个文件

```
偏移 0x00              JPEG SOI (FF D8)
  ...                  其它 APPn 段（Exif / MPF / ICC 等，原样保留）
  XMP APP1 段          FF E1 <len> "http://ns.adobe.com/xap/1.0/\0" <xmp>
  ...                  JPEG 图像数据
  EOI (FF D9)
                        ← 从这里开始是视频（XMP 的 MicroVideoOffset = 视频字节数）
  视频 MP4 数据         ← 必须 HEVC(hvc1) + faststart + mp42
```

关键关系式：

```
MicroVideoOffset = 视频字节数
视频起点 = 文件大小 - MicroVideoOffset
```

小米相册播放逻辑：读 XMP 拿到视频长度与封面时间戳 → 从文件末尾倒推视频起点 → 播放这段 MP4。

### 装配图（本项目做的事）

```
IMG_0001.JPG/.HEIC 封面          ┐
IMG_0001.MOV（HEVC 原流零损）     ├─▶ 封面原字节 + 插入 XMP(v1) + 追加 MP4(HEVC+faststart)
IMG_0001.AAE 编辑记录（不导入）   ┘     = 单文件动态照片
```

## 2. XMP 标记：v1（推荐）与 v2

### v1：GCamera MicroVideo（与 MiShare/小米原生一致）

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

- `MicroVideoOffset`：尾部视频的字节数；
- `MicroVideoPresentationTimestampUs`：封面帧在视频中的时间（微秒），**≈ 视频时长的一半**（实测 1.70s → 849,166；2.93s → 1,400,000）；
- 建议插在 SOI 之后（第一个 APP1 XMP），并**删除旧的 XMP 段**（iPhone 转来的 JPG 可能自带 Apple XMP，避免重复）。

### v2：Google MotionPhoto（容器目录式，可选）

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

> 实测 v1 与 v2 在小米相册都能识别；**决定能不能播的核心是视频编码（HEVC）与完整性**。本项目默认写 v1。

## 3. 四条硬性要求

| # | 要求 | 说明 |
|---|---|---|
| 1 | 内嵌视频必须是 **HEVC（hvc1）** | 实测 H.264 的动图在小米上只播 0.3 秒；换 HEVC 立即正常 |
| 2 | MP4 必须 **faststart**（moov 前置） | `-movflags +faststart`；索引在文件尾时播放器读不到时长/帧表 |
| 3 | XMP 用 v1 `GCamera:MicroVideo` | v2 也可识别，但 v1 与 MiShare/小米原生一致 |
| 4 | `MicroVideoPresentationTimestampUs` ≈ **视频时长一半** | 参考：1.70s→849,166，2.93s→1,400,000 |

音频：AAC 正常；原始 PCM 音频与 mebx 数据轨可以去掉（重封装为 AAC）。

## 4. 关键 ffmpeg 命令

```bash
# 实况对 → 干净 MP4（源 HEVC 视频流零损复制）
ffmpeg -y -i input.mov -map 0:v:0 -map 0:a:0? -c:v copy -c:a aac -b:a 128k \
  -movflags +faststart -brand mp42 -f mp4 out.mp4

# 源为 H.264 时转 HEVC（老机型/兼容模式）
ffmpeg -y -i input.mov -map 0:v:0 -map 0:a:0? \
  -c:v libx265 -preset medium -crf 20 -pix_fmt yuv420p -tag:v hvc1 \
  -c:a aac -b:a 128k -movflags +faststart -brand mp42 -f mp4 out.mp4
```

## 5. HEIC → JPEG 的正确姿势

> **当前策略（`rebuild_all.py`）**：
> - **动图（实况照片）封面：转 JPEG**——小米动图格式是「JPEG + XMP + 内嵌 MP4」，封面只能是 JPEG，这是格式硬约束；
> - **静态 HEIC 照片：原样复制，不转**——HEIC 是 iPhone 默认格式，小米系统相册能识别并索引（真机相册里原有的 HEIC 就能直接显示）。
>   不转的好处是零重编码、EXIF/GPS 原样保留（也就不需要 `heic_exif` 注入）、体积小 30~50%；代价是 HEIC 在部分旧应用与 Windows 上需要额外支持。
>   需要统一 JPEG 的可在自定义步骤里转（本仓库默认不转）。

```bash
# ✅ 正确：默认流选择 = 主图 tile grid
ffmpeg -y -i IMG_0001.HEIC -q:v 2 IMG_0001.jpg     # 3024×4032 正常大图

# ❌ 错误：-map 0:v:0 会选中 HEIC 内的缩略图流
ffmpeg -y -i IMG_0001.HEIC -map 0:v:0 -q:v 2 out.jpg   # 512×512 小图
```

原因：iPhone HEIC 里包含"主图 tile grid + 320×240 缩略图"多个流，`-map 0:v:0` 指向的并非主图。

## 6. EXIF/GPS 恢复（HEIC 容器解析）

ffmpeg 转 HEIC→JPEG 时**不保留 EXIF**（GPS/型号/拍摄时间全丢）。`tools/heic_exif.py` 的做法：

1. 按 ISO/IEC 23008-12 解析 HEIF 容器：`iinf` 找到 item 列表，`iloc` 定位 Exif item 字节范围；
2. 提取 EXIF TIFF（兼容三种布局：`[4 字节偏移][Exif\0\0][TIFF]`）；
3. 注入 JPEG 的 APP1 段，**不动 JPEG 其它段与动图尾部视频**。

判定"缺失"属于哪类：

| 情况 | 判断方法 | 处理 |
|---|---|---|
| 转换丢失 | 源 HEIC `extract` 能看到 GPS，但输出 JPEG 没有 | ✅ 用 `inject/batch` 修复 |
| 源头没有 | 源文件（HEIC/JPG）本身没有 GPS（老相机/截图/下载图） | ❌ 无法恢复 |

> 视频（MOV/MP4）的位置信息在容器 metadata 里，小米相册一般不显示，属正常现象。

## 7. 方向处理（为什么最后要"烘焙进像素"）

问题链条：

1. ffmpeg 解码 HEIC 时已把旋转**烘焙进像素**（HEIF 的 irot 不被 EXIF 感知）；
2. 此时再注入 HEIC 原片的 EXIF Orientation（=6/8），查看器会**二次旋转**；
3. 更糟的是：6/8 标签长宽相同，**无法用尺寸验证方向对错**；部分照片是 180° 颠倒（长宽也不变），完全查不出来；
4. 小米相册对 EXIF Orientation 的处理不可靠（有时读有时不读）。

最终方案（`tools/bake_orientation.py`）：

1. 以 iOS「自动模式」导出的旧母版 JPG 为基准（方向由 iOS 自己转换，最可靠）；
2. 对每张照片尝试 0°/90°CW/90°CCW/180° 四个候选，用**缩略图像素比对**（MSE 最小）选方向；
3. 按最佳方向旋转像素 → 重编码 JPEG（quality 95）→ EXIF 用 HEIC 原片的（保留 GPS 等），**Orientation 强制设为 1**；
4. 动图重新封装：新封面 + 原 XMP + **原视频（不重编码）**。

> v1.2.0 起 `heic_exif.py` 的 `inject` / `batch` **默认也把 Orientation 置 1**（命令行 `--keep-orientation` 可保留原值），并且覆写 JPEG 时**保留原 mtime**——它被串进 `一键迁移.ps1` 的 build 阶段后，必须与"mtime = 拍摄时间、像素已烘焙转正"这两条约定保持一致。

实测效果：即使播放器忽略 EXIF，像素方向依然正确（样本比对 MSE=0.0）。

## 8. 小米端排序依据

- 相册时间轴：优先 **DATE_TAKEN**（EXIF 拍摄时间；MediaStore 实际列名是 `datetaken`，不是 `date_taken`），无 EXIF 时回退文件修改时间；
- "最近添加"：**date_added**（插入顺序）→ 因此必须**按拍摄时间顺序逐个 push**，才能保证"添加顺序 = 拍摄顺序"；禁止文件夹批量拷贝；
- 坑 17：相册的「添加时间」按**文件路径**缓存——同一路径改 `date_added`、删除重推都不刷新显示；修正已入库文件的顺序必须**换新文件名**重建索引（详见 docs/pitfalls.md 坑 17）；
- 辅助：`adb shell touch -t YYYYMMDDHHMM.SS <文件>` 把文件 mtime 设为拍摄时间，帮助无 EXIF 的文件（截图/老相机）排序。

```bash
# MediaStore 查询（注意列名）
adb shell "content query --uri content://media/external/images/media --projection _display_name:datetaken"
adb shell "content query --uri content://media/external/images/media --projection _id"
```

## 9. 规范与参考

转换内核为本仓库自研实现（MIT）；未复制任何 GPL 项目代码。XMP 规范参考：`http://ns.google.com/photos/1.0/camera/`、`http://ns.google.com/photos/1.0/container/`；HEIF 规范参考：ISO/IEC 23008-12。
