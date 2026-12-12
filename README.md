# TutuTour

**小米换机搬相册，最后一块拼图在这里。**

TutuTour（图图历险记）是一个 **AI Agent 优先** 的工具箱：把 iPhone 相册搬到小米，用手机自带的「**小米换机**」就能搞定——实测顺序不会乱、功能全覆盖；唯一的美中不足是 **iPhone 拍的视频搬过去后没有位置信息**（小米换机也解决不了）。TutuTour 一个命令把位置补回来，**画面一帧不动**。

仓库同时保留了自建的 7 阶段全流程迁移流水线，作为**参考实现 + 经验库**（MIT 许可），供不想用换机、或想研究原理的人使用。

**用法**：把本仓库交给支持读取 AGENTS.md 的 AI Agent（如 DeepSeek Harness、WorkBuddy、豆包工作），**人只做 review**。

> ⚠️ **免责声明：迁移前务必保留原片母版备份（建议两块硬盘各一份）。本项目按 MIT 协议提供，不提供任何担保，使用风险由使用者自行承担。**

---

## 先看这张图：你需不需要 TutuTour

| 你的需求 | 怎么做 | 需要 TutuTour 吗 |
|---|---|---|
| 把 iPhone 相册整体搬到小米（含实况照片，顺序不乱） | 手机自带的「**小米换机**」（新手机开机向导里就有；老手机在 `设置 → 更多设置 → 小米换机`） | **不需要**——实测 13,024 项全搬、顺序不乱、功能全覆盖 |
| **修复 iPhone 视频的位置信息**（换机后视频在相册里没有地址） | 本仓库的 `video_gps_bridge.py` | **需要——这是小米换机做不到的，也是本仓库的独家价值** |
| 不想用换机、想自建 / 研究全流程 | 本仓库的 7 阶段流水线（参考实现） | 可选 |

---

## 功能亮点

**独家能力（小米换机没有的）**

- ✅ **iPhone 视频位置修复**：换机后 iPhone 视频在相册里没有地址——因为 iPhone 把位置写在自家标签里，小米相册只认华为相机那种写法。`video_gps_bridge.py` 读取原位置、逐字节改成小米认的写法：**画面一帧不动、时间不变、文件名与扩展名都不改**（真机实测 128 个视频全部修好，逐文件字节级比对确认零改动）。

**参考实现流水线提供的能力（用小米换机也能达到）**

- ✅ **时间与顺序不乱（最影响日常体验的一点）**：文件时间 = 拍摄时间、相册「添加顺序」= 拍摄顺序，时间轴从 2010 顺排到 2026。**微信等 App 发图时，选图列表按相册顺序展示——顺序对了，要发的照片一眼就能找到；顺序乱了，翻半天都翻不到。**
- ✅ **视频零转码**：源视频为 HEVC 时直接流复制，画质与 iPhone 完全一致
- ✅ **实况照片 → 动态照片**：把封面和视频合成一个文件，小米相册原生识别、完整播放（实况照片搬到小米后就叫"动态照片"，下文简称动图）
- ✅ **方向正确**：方向直接修正到照片里，任何相册/微信都不会再显示颠倒
- ✅ **照片位置信息保留**：HEIC 转 JPEG 后，把原片里的位置信息原样补回来，小米相册照样显示地址
- ✅ **一张不少、每张完好（内容级校验）**：逐张检查照片和动态照片的视频——"文件数对上"不等于"内容对上"
- ✅ **拷得下来、拷得完（不怕中途断线）**：自动跳过卡住的文件、恢复传输速度、断点续传
- ✅ **什么来源的照片都能正确归位**：相册里混着 iPhone/iPad、华为 Mate/Pura 多机型、vivo、老卡片机拍的，还有微信图/截图/下载图——各有各的处理方式，最后都排进一条时间轴
- ✅ **随时中断、接着跑**：拷贝/构建/导入全阶段可断点续传，已完成的自动跳过
- ✅ **AI Agent 可执行**：[AGENTS.md](AGENTS.md) + [manifest.json](manifest.json) + [skills/](skills/) 三件套，Agent 可按阶段执行并自查

---

## 快速开始

**方案一（推荐）：小米换机 + 修视频位置**

1. 用小米手机自带的「**小米换机**」把 iPhone 相册搬过去（实测：13,024 项全到、顺序不乱）；
2. 小米手机用数据线连电脑：设置 → 更多设置 → 开发者选项 → 打开「USB 调试」，插线后手机弹窗点「允许」；
3. 把这句发给你的 AI 助手：

   ```
   请访问 https://github.com/qinxi36/tutu-tour，阅读仓库里的 AGENTS.md 和 manifest.json，然后帮我修复小米手机相册里 iPhone 视频的位置信息：先只读盘点哪些视频缺位置、给我看清单和数量，等我确认后再动手。修复要求：画面零改动、时间不变、按拍摄顺序处理、文件名不改。
   ```

4. Agent 会先**盘点并停下等你确认**，确认后才修复；你只需插线、解锁、授权，其余交给它。

**方案二：不想用换机，全流程交给 Agent（参考实现）**

1. 打开你的 AI 助手，**直接复制下面这句话发给它**：

   ```
   请访问 https://github.com/qinxi36/tutu-tour，阅读仓库里的 AGENTS.md 和 manifest.json，然后按其中的 7 个阶段帮我把 iPhone 相册（含实况照片）迁移到小米手机。每个阶段先自检、满足通过判据后再进入下一阶段；需要我操作或确认的地方，先停下来列出清单，等我回复。
   ```

2. Agent 会先**复述任务 + 给你「准备清单」**，然后停下等你；
3. 按「迁移前」清单（见下一节）完成设备设置（iPhone / 小米 / 电脑磁盘），回一句「**准备好了**」——它自检通过（几分钟出结果）并问清原片存放位置后，才开始执行；
4. 你只需要在「试点」阶段（先传 10 张让你验收）确认动态照片能播，其余交给 Agent。

> 参考耗时（方案二）：100 GB 相册全程约 2~4 小时（拷原片约 1 小时 40 分 + 转换约 25 分钟 + 导入约 1 小时）。
> 遇到问题：把 Agent 的报错信息发到 [GitHub Issues](https://github.com/qinxi36/tutu-tour/issues)。

有自定义需求（比如想让文件名统一成某种格式）？直接在对话里跟 Agent 说——它能按你的要求调整执行。

---

## 迁移前：你只需要亲手做这几件事（方案二专用）

流水线绝大部分由 Agent / 脚本代劳，但下面这些**只能在设备上由你亲手操作**（除第 1 条下载原片可能要等一阵，其余各 1 分钟；务必在开始前做完）。**两台设备不需要同时插上**：先插 iPhone（拷贝阶段用），导入阶段再插小米。

**iPhone（拷贝开始前）**

1. **照片先全部下载到手机**：`设置 → 你的名字 → iCloud → 照片`，如果选的是「优化 iPhone 储存空间」，请改成「**下载并保留原片**」，并等相册底部的下载进度走完——否则拷出来的只是缩略图/低清版；
2. `设置 → 照片 → 传输到 Mac 或 PC` = **保留原片**（默认的「自动」会转码并截断实况视频，见下文「踩过的坑」）；
3. `设置 → 显示与亮度 → 自动锁定` = **永不**（拷贝期间防止锁屏断开连接）；
4. 连接电脑并保持**解锁**，弹出「信任此电脑」时点**信任**。

**小米（导入前）**

5. `设置 → 我的设备 → 全部参数`，连点「OS 版本」7 次打开开发者选项；
6. `设置 → 更多设置 → 开发者选项`，开启 **USB 调试** 和 **USB 调试（安全模式）**；插线后手机弹窗点「允许」。

**电脑（Agent 会先自检，缺什么它会告诉你）**

7. 电脑软件不用你装——Agent 会先自检，缺什么它会告诉你怎么补（ffmpeg / adb / Python 3.9+，通常几分钟）；电脑可用磁盘 **≥ 相册体积的 2 倍**（可分两块盘：masterDir 一份 + buildDir 一份；本次 105 GB 相册约占 210 GB）。

**试点确认（只导入 10 个之后，流水线的硬性关卡）**

8. 试点 10 张会推到手机相册的「Pilot」文件夹——在相册里确认动态照片能**完整播放**、方向对、时间对；确认后 Agent 会删掉试点文件夹再全量导入。

---

## 实测效果

一次真实迁移（iPhone 18 Pro（iOS 26）+ iPad（iOS 26）→ REDMI Turbo 5 Max（HyperOS），Windows 11 + PowerShell 5.1 + adb）：

| 指标 | 数值 |
|---|---|
| 源相册 | 151 个月份文件夹、13,760 个源文件 / 105 GB |
| 迁移结果 | **13,024 个相册项 / 104 GB**，缺失 0、0 字节文件 0 |
| 动态照片（实况→动图） | 665 个，HEVC 原视频**零损封装**，无二次转码 |
| 静态照片 | 11,776 张（HEIC→JPEG + JPG 原样） |
| 独立视频 | 583 个（原片直传） |
| 来源兼容 | 十余种机型混库（iPhone/iPad + 华为 Mate/Pura 多机型 + vivo + 2010 年老相机）：自带拍摄信息的按**拍摄时间**归位；没有拍摄信息的微信图/截图/下载图用**文件时间**兜底归位，尽量保持原有顺序 |
| 位置信息 | **92%** 照片带 GPS（其余为源头本身无数据） |
| 时间 / 顺序 | 文件时间 = 拍摄时间；相册"添加顺序" = 拍摄顺序，时间轴从 2010 排到 2026（微信发图选图列表顺序不乱） |
| 内容级校验 | 逐张 JPEG 解码 0 失败；665 个动图逐个解码通过（含 2 个源生短片段） |
| 全量导入耗时 | 63.9 分钟（按拍摄顺序逐个导入，0 失败） |

> 源文件 13,760 → 相册项 13,024 的差额：实况照片的"封面 + 视频"两个文件合成一个动态照片；`.AAE` 编辑记录与 `IMG_E*`/`IMG_O*` 编辑与衍生版本不导入。**原始照片一张未少。**

> 2026-12-13 补充实测（小米换机路径）：同一相册经「小米换机」迁移到新机——**13,024 项全到、时间轴与顺序不乱、功能全覆盖**；唯一缺失是 iPhone 视频的位置信息（583 个视频中 128 个可修复，已用 `video_gps_bridge.py` 全部修好并经真机确认显示地址；其余为源头本身无位置信息）。结论：**换机平替全流程，本仓库只需负责视频位置这一块。**

---

## 踩过的坑（16 个，全部来自真实迁移）

> 这些坑来自**方案二（自建流水线）**的真实迁移。如果你用小米换机搬相册，绝大多数坑不会遇到——**只剩第 16 条「视频没有地址」**，用方案一修复即可。每个坑的对策都已内建进脚本；**它们的共同点：都能让迁移"看起来成功、其实失败"。** 详细排查见 [docs/pitfalls.md](docs/pitfalls.md)。

**拷贝阶段**

| 现象 | 根因 | 对策 |
|---|---|---|
| 拷贝到一半整轮卡死 | `CopyHere` 对个别文件无超时阻塞 | 分小批（10 个）+ 子进程硬超时 + 自动跳过重试 |
| 速度从 30MB/s 掉到 0.5MB/s | Apple MTP 驱动长时间传输后劣化 | 自动重启 `Apple Mobile Device Service` |
| 文件数对上了但内容是空的 | 0 字节半成品占位 | 删 0 字节 + 按文件名重算缺失 |
| 整个文件夹内容混写（AAE 里装 JPEG） | 劣化状态下 Shell 写入混乱 | 整夹清空重拷 + 内容级校验 |
| 电脑上看不到 iPhone 照片 | 锁屏后 MTP 关闭 | 解锁 + 自动锁定设「永不」 |
| 拷出来的照片模糊/只有小图 | iCloud「优化储存」只给了缩略图 | 改「下载并保留原片」并等下载完成 |

**转换阶段**

| 现象 | 根因 | 对策 |
|---|---|---|
| 动图"动一下就卡"（播 0.3 秒即停） | ①视频是 H.264 ②视频被截断 ③moov 在尾 | 保持/转 HEVC + 「保留原片」+ faststart |
| 实况视频只有 0.36 秒（11-12 帧） | iOS「传输 = 自动」转码并截断 | 改「保留原片」后重拷 |
| 相册里**没有地址** | HEIC→JPEG 丢 EXIF/GPS | `heic_exif.py` 从原片注入恢复 |
| 视频在相册里**没有地址**（照片却有） | 苹果把视频位置写在自家标签里，小米只认华为同款写法 | `video_gps_bridge.py` 补上华为同款位置标签（画面零改动） |
| HEIC 转出 512×512 小图 | `ffmpeg -map 0:v:0` 取到缩略图流 | **不要加 `-map`** |
| 照片 90°/180° 颠倒 | EXIF Orientation 二次旋转 | 以旧母版为基准把方向**烘焙进像素**，Orientation=1 |

**导入阶段**

| 现象 | 根因 | 对策 |
|---|---|---|
| 相册时间轴截断/计数不对 | 相册索引缓存与 MediaStore 不一致 | `pm clear com.miui.gallery` 重建索引 |
| 添加顺序 ≠ 拍摄顺序（微信选图乱序） | 批量拷贝导致插入顺序乱 | 按拍摄时间排序后**逐个 push** + `touch -t` |
| 相册不显示新文件 | MediaStore 未扫描 | `content call scan_volume` + `MEDIA_MOUNTED` 广播 |
| adb 起不来（adb.log 权限错误） | TEMP 目录权限 | 把 `$env:TEMP` 指到可写目录再启动 adb |

---

## 工作原理

**核心原理只有一段**（本仓库独家价值的部分）：视频里的位置信息有三种写法——iPhone 写"苹果私有标签"，电脑工具默认写"标准键值"，而小米相册**只认华为相机那种"老式短标签"**。`video_gps_bridge.py` 把前两种读出来、逐字节写成第三种：视频画面数据一个字节不动，只改一处标签，小米相册立刻显示地址（实测与文件扩展名无关）。字节级细节见 [docs/reference-format.md](docs/reference-format.md) 第 8 节。

**以下是方案二（自建流水线）的原理**——把 iPhone 里"两个文件的实况照片"装配成小米能识别的"单文件动态照片"，并按拍摄顺序一个不漏地送进相册——**每一步做完都当场校验，错了立刻停下来**。

**七阶段流水线**

```
copy ──▶ check-src ──▶ build ──▶ verify ──▶ pilot ──▶ import ──▶ verify-phone
拷原片    验原片       重建转换    内容级校验   试点 10 个   全量导入    手机端核对
```

| 阶段 | 做什么 | 防什么错 |
|---|---|---|
| 1 copy | 从 iPhone 按月份把原片拷到电脑（分包 + 超时 + 断点续跑） | MTP 卡死、速度劣化、0 字节占位 |
| 2 check-src | 逐文件验原片：0 字节 / 视频帧数 / 文件头 | iOS「自动」模式截断的坏视频 |
| 3 build | 实况对 → 单文件动态照片；HEIC → JPEG；**保持原文件名** + 时间戳 | HEVC/faststart/XMP 不合规、小图、丢 EXIF |
| 4 verify | 逐张解码 JPEG、逐个解码动图视频、核对 XMP 偏移 | "文件数对上了但内容是坏的" |
| 5 pilot | 只推 10 个到手机，**人工确认**后再继续 | 全量推完才发现播不了 |
| 6 import | 按拍摄时间逐个 adb push + touch，断点续跑 | 顺序乱、中途失败 |
| 7 verify-phone | 手机端数量 / 0 字节核对 + 触发媒体扫描 | 相册不显示、索引缓存问题 |

**背景：为什么实况照片需要"装配"**

实况照片与动态照片是两种既定格式：iPhone 的实况照片由**两个文件**组成（封面 + MOV 视频），小米动态照片则是**一个文件**（JPEG + XMP 标记 + 内嵌 MP4）。build 阶段负责按规范将前者装配为后者，视频保持 HEVC 零转码：

```
iPhone 实况照片 = 两个文件                    小米/安卓动态照片 = 一个文件
┌───────────────────────────┐                ┌─────────────────────────────┐
│ IMG_0001.JPG / .HEIC  封面 │                │ IMG_0001.jpg                │
│ IMG_0001.MOV  约 3 秒视频  │  ── 装配 ──▶   │  ├─ [JPEG 图像数据]          │
│   （H.264 或 HEVC + PCM）  │                │  ├─ [XMP MicroVideo 标记]   │
│ IMG_0001.AAE  编辑记录     │                │  │   MicroVideoOffset       │
└───────────────────────────┘                │  └─ [MP4 视频字节，HEVC]     │
                                              └─────────────────────────────┘
```

格式细节（XMP v1/v2、四条硬性要求、关键 ffmpeg 命令）见 [docs/architecture.md](docs/architecture.md)；7 阶段的机器可读定义见 [manifest.json](manifest.json)。

---

## 兼容性

| 场景 | 状态 |
|---|---|
| iPhone 18 Pro（iOS 26）→ REDMI Turbo 5 Max（HyperOS） | ✅ 实测通过（13,024 项全部通过） |
| iPad（iOS 26）→ REDMI Turbo 5 Max（HyperOS） | ✅ 实测通过 |
| iPhone → 三星 / Google 等其它安卓 | 🟡 理论支持（基于 XMP v1/v2 规范），待社区实测 |
| 华为图库小技巧 / 华为/小米照片转 iPhone 分享 | 写作中，见 [docs/experience/](docs/experience/) |

完整矩阵与前提条件见 [docs/compatibility.md](docs/compatibility.md)。

---

## 验证方法

**"文件数对上" ≠ "内容对上"。** 本次迁移中真实出现过的：整夹内容混写（AAE 里装 JPEG）、0 字节占位、moov 索引损坏（视频只剩 11 帧）——这些问题只有内容级校验才查得出来。

分层校验方法（文件数 / 0 字节 / JPEG 解码 / 动态照片帧数与编码 / XMP 偏移 / GPS 覆盖 / 视频位置标签 / 方向比对）与阈值表见 [docs/verification.md](docs/verification.md)。

---

## 目录结构

```
tutu-tour/
├─ README.md                  ← 本文（中文主文档，末尾附 English 摘要）
├─ README.en.md               ← 完整英文版
├─ AGENTS.md                  ← 给 AI Agent 的执行说明（人类看 README）
├─ manifest.json              ← 机器可读流水线（步骤/命令/校验/失败处理）
├─ config.example.json        ← 路径与参数配置模板
├─ LICENSE                    ← MIT
├─ CHANGELOG.md
├─ CONTRIBUTING.md
├─ ROADMAP.md
├─ docs/
│  ├─ architecture.md         ← 格式原理：两文件 vs 单文件字节结构、XMP v1/v2
│  ├─ pitfalls.md             ← 踩坑时间线 + 坑表 + 故障决策树（核心资产）
│  ├─ compatibility.md        ← 兼容矩阵
│  ├─ verification.md         ← 分层校验方法与阈值
│  ├─ faq.md                  ← FAQ + 已知限制
│  ├─ reference-format.md     ← 小米动图格式参考（开发者用）
│  └─ experience/             ← 经验分享板块（作者实战经验库，陆续补充）
├─ skills/
│  ├─ migrate-iphone-to-android/SKILL.md   ← 总流程 skill
│  ├─ convert-live-photo/SKILL.md          ← 转换 skill
│  └─ verify-migration/SKILL.md            ← 校验 skill
├─ 一键迁移.ps1               ← 一条命令跑全流程（Agent 或手动使用）
├─ scripts/                   ← PowerShell（MTP 拷贝 / adb 导入）
├─ tools/                     ← Python（装配 / 重建 / 校验 / EXIF / 方向 / 视频位置）
├─ examples/                  ← ffmpeg 合成样本（不含任何真实照片）
├─ tests/
└─ .github/workflows/
```

---

## 经验分享板块

[docs/experience/](docs/experience/) 收录作者的真实实战经验（与迁移工具本身解耦）：

- **华为图库小技巧**（写作中）
- **华为/小米照片转 iPhone 分享**（写作中）

内容由作者陆续补充，欢迎通过 Issue 提出想看的主题。

---

## FAQ 精选

**Q0：我已经用小米换机搬完了，还需要这个仓库吗？**
需要，只为了修视频位置：换机能把相册整个搬过去（实测顺序不乱），但 iPhone 视频的位置信息会丢——用「方案一」的流程修一下即可，视频画面一帧不动。其余功能（拷贝/转换/顺序）换机已覆盖。

**Q1：我的实况照片很多，会不会大量重编码？**
不会。源视频是 HEVC 时直接**流复制**（零损失）；只有 H.264 源（老机型/兼容模式）才需要转 HEVC。

**Q2：我的原片是 HEIC，为什么迁移后变成 JPEG 了？**
小米对 HEIC 兼容性不稳定，会统一转成 JPEG（画质肉眼无差），照片的地址、拍摄时间等信息会从原片补回来。

**Q3：很多照片在小米相册里没有位置信息？**
分三类：① HEIC→JPEG 转换丢失 → 流水线会自动从原片补回；② 源文件本身没有 GPS（老相机/截图/下载图）→ 无法恢复，属正常；③ iPhone 视频：位置写在苹果私有标签里，小米相册只认华为同款写法 → `video_gps_bridge.py` 自动补上（换机搬过来的视频同样适用）。

**Q4：导入完发现顺序不对怎么办？**
删除手机目标文件夹，重新执行 import 阶段（脚本按拍摄时间排序逐个 push，断点续跑）。不要用文件夹批量拷贝。

**Q5：以后新增照片怎么增量迁移？**
重跑 copy（自动跳过已存在）→ build（覆盖同名）→ import（自动跳过已推送），新照片会按拍摄时间插入正确位置。

**Q6：出问题了找谁？**
把 Agent 的报错信息发到 [GitHub Issues](https://github.com/qinxi36/tutu-tour/issues)，作者会跟进。

更多见 [docs/faq.md](docs/faq.md)。

---

> 注：文中命令如有出入，以 manifest.json 与源码 docstring 为准。

## License 与免责声明

- 本仓库代码与文档采用 **MIT** 许可，详见 [LICENSE](LICENSE)。
- 本仓库不打包任何第三方二进制，不包含任何 GPL 代码。
- **迁移前务必保留原片母版备份。** 本项目为参考实现与经验分享，作者不对任何数据损失负责。

---

## English Summary

**TutuTour** is an **AI-Agent-first** toolkit for iPhone → Xiaomi photo migration. **Move the album with Xiaomi's built-in "Mi Mover" (实测: 13,024 items, order intact) — the one thing it can't do is restore the location info of iPhone videos.** That is TutuTour's unique value: `video_gps_bridge.py` rewrites the location tag into the Huawei-style form the Xiaomi gallery actually reads, with **zero pixel change** (byte-level verified on 128 real videos). The repository also keeps the self-built 7-stage full-migration pipeline as a **reference implementation + field-notes library** (MIT).

- **The one feature Mi Mover lacks**: iPhone writes video GPS in an Apple-private tag; ffmpeg's keyed `©xyz` form is also ignored; Xiaomi gallery only reads the legacy Huawei-style udta atom (`[size]'©xyz' 00 12 15 c7 "<ISO6709>" 00`). The bridge performs stream-copy remux + byte surgery — video stream md5 verified identical, mtime preserved, extension irrelevant (.mov/.mp4 both display).
- **Reference pipeline (use Mi Mover instead if you prefer)**: capture-ordered timeline (2010 → 2026) so chat apps like WeChat list photos in order; zero video re-encoding (HEVC passthrough); Live Photo → Motion Photo assembly; EXIF/GPS recovery for photos; orientation baked into pixels; MTP-degradation-proof copy; content-level verification; idempotent stages; executable by AI Agents via AGENTS.md + skills.
- **Verified at scale**: 151 monthly folders, 13,760 source files / 105 GB → **13,024 gallery items / 104 GB**, 0 missing, 0 zero-byte files; 665 Live Photos became Motion Photos with zero re-encoding; 11,776 still photos; 583 videos. Later: a Mi Mover transfer of the same library arrived intact with order preserved — only iPhone video locations were missing; 128 fixable videos repaired and confirmed on-device.
- **Pitfalls we hit (16 in total, all from the reference pipeline)**: iOS "Transfer to Mac or PC = Automatic" truncates Live Photo videos (206 truncated to 0.36 s); Xiaomi Motion Photos require HEVC (hvc1) + faststart; HEIC→JPEG drops EXIF/GPS; iPhone videos carry GPS in a form the gallery ignores (pitfall 16 — the only one you'll hit with Mi Mover); orientation double-rotation; MTP hangs and degradation; gallery index cache drift; and more — the countermeasure for each is built into the scripts.
- **How to use it**: hand this repo to an AI Agent that reads AGENTS.md — e.g. **DeepSeek Harness, WorkBuddy, Doubao Work** — and let it follow [AGENTS.md](AGENTS.md). Path A (recommended): Mi Mover for the migration + this repo for video locations. Path B: the full 7-stage pipeline, human only does the checklist and confirms the 10-file pilot.
- **License**: MIT. **Back up your originals before migrating.**

Full English documentation: [README.en.md](README.en.md).
