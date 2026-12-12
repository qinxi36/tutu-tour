# FAQ 与已知限制

> 由一次真实迁移的用户问答沉淀；命令细节以 manifest.json 与源码 docstring 为准。

## FAQ

**Q1：我的 iPhone 相册里实况照片很多，会不会大量重编码？**
不会。只要源视频是 HEVC，就是**流复制**（零损失）；只有 H.264 源视频（老机型/兼容模式）才需要转 HEVC。

**Q2：视频转 HEVC 会不会变模糊？**
用 `-crf 20~23 -preset medium` 画质肉眼无差、体积更小；但严格"无损"要求下应优先保留原片（「传输 = 保留原片」），此时可直接复制流。

**Q3：照片为什么变成 JPEG 了？我的原片是 HEIC。**
小米对 HEIC 兼容性不稳定，统一转 JPEG（`-q:v 2`）最稳，且**不要加 `-map`**（否则取到缩略图流输出小图）。若你不需要跨平台兼容，也可以保留 HEIC。

**Q4：很多照片在小米相册里没有地址/位置信息？**
分两类：① HEIC→JPEG 转换丢失 EXIF/GPS → 用 `tools/heic_exif.py batch` 从原片注入即可修复；② 源文件本身就没有 GPS（老相机/截图/微信图/下载图）→ 无法恢复。数据已写入但相册仍不显示时，检查相册的位置权限，重启相册等地理编码重新解析。

**Q5：为什么 iPhone 拍的视频在小米相册里没有位置信息，华为拍的就有？**
视频的位置信息存在文件内的元数据标签里，写法有三种：iPhone 写苹果私有标签（`com.apple.quicktime.location.ISO6709`），ffmpeg 写的是 ilst 键值 `©xyz`——这两种小米相册都不读；华为相机写的是**老式 udta 短原子**（`'©xyz' 00 12 15 c7 "<坐标>"`），小米相册只认这种。数据没有丢（坐标完整在文件里），只是写法不同。用 `python tools/video_gps_bridge.py --root <导入目录> --ffmpeg <ffmpeg>` 即可修复——流复制零转码 + 字节手术写入华为同款原子（视频流 md5 逐文件比对一致），已标准/无位置信息的文件自动跳过，可重复运行。实测与扩展名无关（.mov/.mp4 均可），相册直接读文件、不需要改相册数据库。

**Q6：可以不要"全部照片"单文件夹、按月份分吗？**
可以，import 时去掉 `-Flat` 参数即可按源文件夹分；但本次经验证明单文件夹更不容易乱，也方便核对。

**Q7：导入完发现顺序还是不对怎么办？**
删除手机目标文件夹 → 重新执行 import 阶段（脚本按拍摄时间排序逐个 push、断点续跑）。顺序取决于 push 顺序，不要用文件夹批量拷贝。

**Q8：照片方向是倒的/转了 90°？**
根因是"ffmpeg 烘焙旋转 + EXIF Orientation 写回"的二次旋转。用 `tools/bake_orientation.py` 以 iOS 旧母版为基准把方向烘焙进像素、Orientation 设为 1（原理见 docs/architecture.md「方向处理」）。

**Q9：以后新增照片怎么增量迁移？**
iPhone 重新连电脑跑 copy（自动跳过已存在）→ build（覆盖同名）→ import（自动跳过已推送），新照片会按拍摄时间插入正确位置。

**Q10：小米相册里照片数量对不上/时间轴停在某天？**
先确认手机端文件数与 0 字节（verify-phone 阶段命令）。数据都在时是相册 App 索引缓存问题：`pm clear com.miui.gallery`（仅清相册应用数据，不碰照片文件）→ 重启相册重建索引。

## 已知限制

1. **仅 Windows（拷贝段）**：MTP 拷贝依赖 Windows Shell MTP + PowerShell；macOS 请用「照片」App 导出原片后从 build 阶段开始（macOS 支持在 ROADMAP 中）。
2. **动态照片封面时间戳**：本方案用"时长一半"近似（与 MiShare/小米官方转换一致）；若某张封面帧偏差，可手工改 `MicroVideoPresentationTimestampUs`。
3. **HEIC→JPEG 会丢 EXIF**：ffmpeg 不保留；本方案用 `heic_exif.py` 从原片注入修复（实测 GPS 覆盖 92%，其余为源头无数据）。
4. **编辑版（IMG_E\*）不导入**：编辑关系依赖 iOS 内部元数据，跨系统无法保留；已按"保动态"策略只导入原图对（`*.AAE` 同样不导入）。
5. **超大批量（> 5 万文件）**：MTP 段可能需多轮重启 Apple 服务，建议分批（按年份）执行。
6. **华为动图不在此范围**：华为 Motion Photo 封装与 XMP v1/v2 不同，本项目不转换华为动图；相关经验见 docs/experience/huawei-gallery-tips.md。
