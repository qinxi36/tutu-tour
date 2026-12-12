# AGENTS.md — TutuTour 给 AI Agent 的执行说明

> 不懂技术的用户不必读本文件：看 [README.md](README.md) 的「快速开始」即可。
> 文档与代码的命令如有出入，以 manifest.json 与源码 docstring 为准。
> 本文件是**给 AI Agent 的执行说明**；人类读者请看 [README.md](README.md)。
> 目标：在 Windows 上把 iPhone 相册（含 Live Photo）无损迁移到小米手机（动态照片），保证视频零转码、时间/顺序/元数据正确。

**Skills 加载指引（按需加载，不要一次全读）：**

- 从头到尾执行完整迁移 → 加载 `skills/migrate-iphone-to-android/SKILL.md`（总流程）；
- 执行 build 阶段（动图装配/HEIC→JPEG）→ 加载 `skills/convert-live-photo/SKILL.md`；
- 执行 check-src / verify / verify-phone 阶段 → 加载 `skills/verify-migration/SKILL.md`。

---

## 0. 环境自检（必须全部通过才可开始）

### 0.0 开工前确认（硬性，先于一切阶段，必须在数分钟内完成）

收到迁移任务后，**不得**直接开始任何耗时操作（拷贝/构建/导入）。按以下顺序执行：

1. **复述任务**：用一句话说明目标（iPhone 相册 → 小米相册无损迁移）与 7 个阶段；
2. **输出准备清单**（务必按 0.0.1 的大白话模板，禁止术语），让人类逐项准备：

   - iPhone：iCloud「下载并保留原片」且下载完成；「传输到 Mac 或 PC = 保留原片」；自动锁定 = 永不；连电脑并解锁、点「信任」；
   - 小米：开发者选项开启「USB 调试」与「USB 调试（安全模式）」并授权；
   - 电脑：ffmpeg（含 libx265）、adb、Python 3.9+；可用磁盘 ≥ 相册体积 × 2（可分两块盘：masterDir 一份 + buildDir 一份）；`config.json`（模板 config.example.json，可协助人类填写——需人类给出两个存放路径）；
   - **设备按阶段连接，不需要同时插两台**：copy / check-src 阶段只需 iPhone；pilot / import / verify-phone 阶段只需小米。请人类先插上 iPhone（解锁、信任）后回复「准备好了」。

3. **立即停止**，等待人类确认；
4. 人类确认后，执行下方自检表（每条都有具体命令，几分钟内出结果）；
5. 自检**通用环境项任一不过 → 列出缺失项并停止**；设备项在其对应阶段开始前不满足 → 提示人类连接对应设备并停止（不需要两台同时在线）；全部通过才进入阶段 1。

### 0.0.1 与人类沟通：一律大白话（禁止术语）

对人类的每一句话都必须按"完全不懂技术"的水平说：

- **禁止向人类展示内部名词**：`config.json`、`masterDir`、`buildDir`、`phoneDir`、`WPD`、`adb`、`ffmpeg`、`libx265`、`Python`、`Pillow`、`MediaStore`、阶段 id（copy/check-src 等）一律不出现；需要时说成"配置文件""照片暂存的位置""转换工具""连接检测"等。
- **环境自检只报结论 + 用户要做什么**：例如"电脑上的转换工具已经就绪 ✅""还差一个安卓调试工具，我来处理/我告诉你怎么装"，不贴命令、不贴版本号。
- **需要用户提供的信息用大白话问，并附查看方法**：
  - 相册体积：iPhone「设置 → 通用 → iPhone 储存空间 → 照片」里能看到；
  - 存放位置：直接给建议（如"照片建议放 D 盘，需要约相册大小 ×2 的空余空间；D 盘现在还剩 XX GB，够/不够"），让用户回复"可以"或指定别的盘。
- **按下方模板输出**（可微调，但风格与信息完整度保持一致）：

```
收到！我先说清楚我要做什么、你要做什么，然后停下来等你。

【我做什么】把 iPhone 相册（包括实况照片）原样搬进小米手机：画质不变、时间顺序不乱、实况照片变成小米能播的动态照片。我会分 7 步做，每步做完都会检查，没问题才继续。

【你要做的只有几件事】
iPhone 上：
1. 设置 → 照片 → 「传输到 Mac 或 PC」选「保留原片」；
2. 设置 → 显示与亮度 → 「自动锁定」选「永不」；
3. 设置 → 你的名字 → iCloud → 照片：选「下载并保留原片」，等照片全部下载完；
4. 设置 → 通用 → iPhone 储存空间 → 照片：看一眼照片占多少 G，告诉我；
5. 用数据线把 iPhone 连上电脑，解锁，手机上点「信任」。

小米手机：等我把 iPhone 的照片都搬到电脑后，再插小米（不需要两台同时插）。到时我会再提醒你开两个开关。

【请回答我 3 个小问题】
1. 你 iPhone 的照片总共占多少 G？
2. 照片放电脑哪个盘可以？（建议 D 盘，需要约照片大小 2 倍的空余空间；不够的话插个移动硬盘也行）
3. 你的 iPhone 和小米分别是什么型号？

【一个可选项】如果你想先确认这套流程靠不靠谱，我可以先用仓库自带的示例照片把前 4 步完整演练一遍（完全不碰你的任何照片），跑完把每步检查结果给你看。要演练就回「先演练」，直接开始就回「准备好了」。

你先准备，好了回复我「准备好了」。在你回复之前，我不会动任何东西。
```

| 检查项 | 命令 | 期望 |
|---|---|---|
| PowerShell | `$PSVersionTable.PSVersion.Major` | ≥ 5 |
| ffmpeg | `ffmpeg -version`（PATH 不可用则用 config.json 的 ffmpeg 绝对路径） | 含 `libx265`（`ffmpeg -encoders \| findstr libx265`） |
| Python | `python --version`（PATH 不可用则用 config.json 的 python 绝对路径） | ≥ 3.9 |
| adb | `adb devices`（PATH 不可用则用 config.json 的 adb 绝对路径） | copy 前：命令可执行即可；pilot/import 前：出现 `<serial>\tdevice` |
| 磁盘 | `Get-PSDrive -PSProvider FileSystem \| Select Name,Free` | masterDir 与 buildDir 所在磁盘剩余之和 ≥ 相册体积 × 2（相册体积未知时先问人类，或 iPhone「设置→通用→iPhone 储存空间」查看；105 GB 相册实测约占 210 GB） |
| config.json | `Test-Path config.json` | 存在且键齐全（缺失则协助人类创建后再继续自检） |
| iPhone | `Get-PnpDevice -Class WPD -PresentOnly \| Where-Object { $_.FriendlyName -match 'iPhone\|iPad' }` | **copy 阶段前**：有输出（已连接；「已解锁」无法用命令行验证，需人工确认） |
| iPhone 设置 | 人工确认 | 「照片 → 传输到 Mac 或 PC」= **保留原片**；「自动锁定」= **永不**；iCloud 照片 =「下载并保留原片」且下载完成 |
| 小米 | `adb devices` | **pilot/import 阶段前**：设备在线，且已开启「USB 调试」与「USB 调试（安全模式）」并授权 |

**通用环境项（PowerShell/ffmpeg/Python/adb/磁盘/config.json）任一不满足 → 停止，输出缺失项，不要继续。设备项在其对应阶段开始前不满足 → 停止并提示人类连接对应设备（不需要两台同时在线）。**

---

## 1. 输入：config.json

读取 `config.json`（由人类填写，模板见 [config.example.json](config.example.json)）。键：

| 键 | 含义 | 示例 |
|---|---|---|
| `masterDir` | iPhone 原片落盘目录（按月份文件夹） | `D:\\iPhoneMigration\\master` |
| `buildDir` | 小米导入目录（重建产物） | `D:\\iPhoneMigration\\build` |
| `phoneDir` | 手机目标目录 | `/sdcard/DCIM/Camera/全部照片` |
| `timeCsv` | 可选：拍摄时间映射表（Folder,Base,Date，用于修正文件 mtime） | `time.csv` |
| `adb` | adb 可执行文件或 PATH 名 | `adb` |
| `ffmpeg` | ffmpeg 可执行文件或 PATH 名 | `ffmpeg` |
| `python` | python 可执行文件或 PATH 名 | `python` |

```json
{
  "masterDir": "D:\\iPhoneMigration\\master",
  "buildDir": "D:\\iPhoneMigration\\build",
  "phoneDir": "/sdcard/DCIM/Camera/全部照片",
  "timeCsv": "time.csv",
  "adb": "adb",
  "ffmpeg": "ffmpeg",
  "python": "python"
}
```

> 键名与默认值以 config.example.json 为准；下文 `<masterDir>` 等占位符均替换为 config.json 中的实际值。

---

## 2. 流水线（7 个阶段，可单独重跑，全部幂等）

阶段 id 与 manifest.json 一致：copy / check-src / build / verify / pilot / import / verify-phone。

> 也提供一键入口：`powershell -File 一键迁移.ps1 -Phase <阶段id|all>`（config.json 驱动）。注意：其一键自检仅为基础检查，**完整自检以本文件 §0 为准**；`-SkipPilotConfirm` 会跳过试点人工确认，**除非人类明确授权，否则不得使用**。

| # | 阶段 | 命令 | 通过判据 | 失败处理 |
|---|---|---|---|---|
| 1 | **copy** | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/兜底复制.ps1 -Dest <masterDir>` | 母版文件数 ≥ 源端且 > 0；0 字节文件 = 0 | 重跑（断点续跑）；连续 3 次失败 → 重启 `Apple Mobile Device Service` 后重跑 |
| 2 | **check-src** | `python tools/verify_src.py --src <masterDir> --ffmpeg <ffmpeg>` | 文件数 > 0；0 字节 = 0；视频帧数 ≥ 20（播放时长 ≥ 1s，短于 1s 的源片段除外）；JPEG/HEIC 头合法 | 读 `_坏片清单.csv` → 回 copy 阶段单文件重拷 |
| 3 | **build** | `python tools/rebuild_all.py --src <masterDir> --out <buildDir> --ffmpeg <ffmpeg> [--time-csv <timeCsv>]` | 退出码 0；`_重建完成.txt` 存在；**月份文件夹数 ≥ 1 且 动图+照片+视频 总数 > 0**；失败清单为空 | 读 `_重建失败清单.csv` 单文件重试（支持 `--only`） |
| 4 | **verify** | `python tools/verify_all.py --out <buildDir> --ffmpeg <ffmpeg>` | **总文件数 > 0**；动图 100% 通过（HEVC / 帧数 ≥ 15 / 时长 ≥ 1s / XMP 偏移一致）；0 字节 = 0 | 对异常文件重跑 build（`--only <folder>/<base>`） |
| 5 | **pilot** | `powershell -File scripts/导入试点.ps1 -SrcDir <buildDir> -RemoteDir <phoneDir>/Pilot -Count 10 -Adb <adb>` | **adb 设备在线**；推送成功数 == 试点数；**端侧 `find '<phoneDir>/Pilot' -type f \| wc -l` == 试点数**；人工确认动态照片能播、方向/时间正确 | 不动手机数据，回到 check-src/build/verify 排查，勿继续全量 |
| 6 | **import** | `powershell -File scripts/导入全部_按时间顺序.ps1 -ImportRoot <buildDir> -RemoteRoot <phoneDir> -Adb <adb> -Flat` | **adb 设备在线**；手机端 `find ... -type f \| wc -l` == 本地文件数；推送失败 = 0 | 重跑（断点续跑，`_导入状态.csv` 去重） |
| 7 | **verify-phone** | 见下方命令组 | 文件数一致且 > 0；0 字节 == 0；MediaStore 已扫描 | 删除 0 字节文件后按时间顺序重推缺失文件 |

> build 之后、pilot 之前（或全量导入后发现视频无位置信息时）：`python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg>`（幂等；可先 `--dry-run` 盘点）。只给"缺华为同款 udta 式 ©xyz"的独立视频补标签（流复制零转码 + 字节手术、mtime 不变）；已标准/无位置信息的视频一个字节不动。修改过 buildDir 的视频后需重新 import 该文件并触发扫描。

**防假绿三重判定**：每个阶段的通过 = ① 退出码为 0 ② 报告内容符合上表 ③ 端侧实际数量符合上表。三者任一不符即视为该阶段失败（如：build 报告"0 个文件夹"、verify 报告"总文件 0"、pilot 在设备离线时"已推送 N 个"——一律判失败）。

**verify-phone 命令组：**

```powershell
# 数量核对（先确认试点文件夹已删除）
adb shell "rm -rf '<phoneDir>/Pilot'"                # 试点残留清理（若存在）
adb shell "find '<phoneDir>' -type f | wc -l"        # 应 == 本地 buildDir 文件数
adb shell "find '<phoneDir>' -type f -size 0 | wc -l" # 应为 0

# 触发媒体扫描
adb shell "content call --uri content://media/external --method scan_volume --arg external_primary"
adb shell "am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard"
```

> 版本前提：`content call scan_volume` 需 Android 11+；`MEDIA_MOUNTED` 广播在 Android 8+ 可能被系统忽略，以 scan_volume 为准。中文目录名（如「全部照片」）经 Windows 控制台传给 adb 可能出现乱码——乱码时改用英文目录名或在 UTF-8 环境下执行。

**试点是硬性关卡**：pilot 阶段未经人工确认通过，禁止进入 import。
**试点收尾（必做）**：人工确认通过后、import 之前，必须删除手机端试点文件夹：`adb shell "rm -rf '<phoneDir>/Pilot'"`（否则 verify-phone 递归计数会多出 10 个试点文件，导致"文件数一致"必然失败）。

**自定义需求**：人类可能直接提出额外要求（如统一的文件命名格式）。此类需求优先于默认行为——先与人类确认具体格式，再调整 build 阶段执行。

---

## 3. 硬性约束（违反任何一条即视为失败）

1. **视频必须是 HEVC**。H.264 动图在小米上只播 0.3 秒。源视频是 HEVC → `-c:v copy`；H.264 → `-c:v libx265 -preset medium -crf 20 -pix_fmt yuv420p -tag:v hvc1`。
2. **MP4 必须 faststart（moov 前置）**：`-movflags +faststart`。
3. **XMP 必须含 `MicroVideoOffset`（= 视频字节数）且时间戳 ≈ 时长一半**：`MicroVideoPresentationTimestampUs = round(duration * 1e6 / 2)`。
4. **音频**：AAC → copy；PCM/其它 → `-c:a aac -b:a 128k`（mebx 数据轨可丢）。
5. **HEIC→JPEG 不要加 `-map`**（否则取到 320×240 缩略图流，输出 512×512 小图）。
6. **文件 mtime 必须 = 拍摄时间**；文件名保持原样。
7. **导入顺序**：先按文件名时间全局升序排序，再**逐个** `adb push` + `touch -t`；禁止文件夹批量拷贝。
8. **不要删除 iPhone 上的任何文件**（全部只读）。
9. 编辑版 `IMG_E*`、`IMG_O*`（编辑/衍生产物）、`*.AAE` 不导入（iOS 编辑关系无法跨系统保留，按"保动态"策略只导入原图对）。
10. **独立视频的位置信息必须写成华为同款 udta 短原子 `©xyz`**（`[size]'©xyz' 00 12 15 c7 "<ISO6709>" 00`，udta 直接子原子）。小米相册**只认这种**：苹果私有标签 `com.apple.quicktime.location.ISO6709` 与 ffmpeg 的 ilst 键值 `©xyz` 都不读；相册直接读文件，MediaStore 的 lat/long 与扫描不参与。build 后跑 `video_gps_bridge.py`（流复制 + 字节手术，幂等，只改缺 udta 式标签的视频）。

---

## 4. 校验阈值

| 对象 | 检查 | 阈值 |
|---|---|---|
| 源视频 | `ffmpeg -i x.mov -map 0:v:0 -f null -` 的 `frame=` | 时长 ≥ 1.0s 的视频帧数必须 ≥ 20（正常实况视频约 3 秒）；时长 < 1.0s 的源片段豁免；明显偏少 → 判定损坏，回 copy 重拷 |
| 动图 | 解出尾部视频后同上 | 帧数 ≥ 15 且时长 ≥ 1.0s 且编码 hevc |
| 动图 XMP | `MicroVideoOffset` vs 文件尾视频字节数 | 必须相等 |
| JPEG | GDI+/PIL 完整解码 | 无异常 |
| 文件时间 | 文件 mtime vs 拍摄时间 | 误差 0（本地时区） |
| GPS | HEIC 来源照片 | 源 HEIC 有 GPS 则输出 JPEG 必须有（heic_exif 注入） |
| 视频 GPS | 独立视频 | 必须有**华为同款 udta 短原子 `©xyz`**（`'©xyz' 00 12 15 c7 "<坐标>"`；仅 ilst 键值形式小米不读，video_gps_bridge.py 补齐） |

> 阈值对照：**源视频 ≥ 20 帧**（check-src）；**动图内嵌视频 ≥ 15 帧且时长 ≥ 1.0s**（build 内部与 verify 同标准）；短于 1.0s 的源片段豁免帧数阈值但需人工确认非损坏。

---

## 5. 故障决策树

```
动图在小米上播一下就卡
├─ XMP offset == 文件尾部视频字节数？ 否 → 重建动图
├─ 视频编码是 hevc？ 否 → 转 HEVC（约束 1）
├─ 视频帧数 < 20？ 是 → 源视频被截断/索引损坏 → 回 iPhone 重拷（确认「传输=保留原片」）
├─ moov 在 mdat 之后？ 是 → -movflags +faststart
└─ 以上都正常仍卡 → 对照 MiShare/小米原生动图（v1 XMP + HEVC + mp42）逐项比对

相册时间乱 / 顺序不对
├─ 文件 mtime 是否 = 拍摄时间？ 否 → 批量 touch -t
└─ 是否按时间顺序逐个 push？ 否 → 删除手机端目标文件夹，重跑 import（勿批拷）

照片显示异常（小图/花屏/方向颠倒）
├─ 是否为 HEIC 转换产物？ 是 → 检查是否误加 -map（小图）→ 重新转换
├─ 方向颠倒 → 用 bake_orientation 以旧母版为基准烘焙像素，Orientation=1
└─ 检查源文件是否 0 字节/截断

视频在相册没有位置信息
├─ 缺华为同款 udta 式 ©xyz（有苹果私有标签或仅 ilst 键值 ©xyz）？ → video_gps_bridge.py 补写（流复制 + 字节手术）→ 重推该文件 + 触发扫描
├─ 已有 udta 式 ©xyz 但不显示 → 触发扫描 → pm clear com.miui.gallery → 重启相册
└─ 任何位置标签都没有 → 源头本身没有位置信息，属正常

MTP 拷贝卡死/变慢
├─ 速度 < 1MB/s → 重启 Apple Mobile Device Service
├─ CopyHere 卡住 > 60s → kill 子进程，跳过该文件，稍后单文件重试
└─ 文件夹枚举为空 → iPhone 锁屏，请用户解锁并设自动锁定=永不

手机相册不显示新文件/计数不对/时间轴截断
├─ 先跑 verify-phone 的扫描命令（scan_volume + MEDIA_MOUNTED）
├─ 仍不对 → pm clear com.miui.gallery（仅清相册应用数据，不碰照片文件）后重启相册
└─ 仍不对 → 重启手机触发 MediaProvider 全量重扫（数据在电脑端有备份，无丢失风险）

adb 起不来（cannot open ... adb.log: Permission denied）
└─ TEMP 目录权限问题 → 把 $env:TEMP/$env:TMP 指到可写目录再启动 adb
```

---

## 6. 幂等与续跑

- copy：已存在且完整（帧数/大小对）自动跳过；
- build：同名输出覆盖；
- import：`_导入状态.csv` 记录已推送远端路径，跳过；
- verify / check-src：只读，可任意重跑；
- 所有阶段可安全重跑；日志文件：`_兜底日志.txt` / `_重建全部日志.txt` / `_导入日志.txt`。

---

## 7. 输出物

| 位置 | 内容 |
|---|---|
| `<masterDir>` | iPhone 原片（HEIC/JPG/MOV/MP4，按月份文件夹） |
| `<buildDir>` | 小米可导入目录（动图单文件 + 照片 + 视频，文件名与原片一致） |
| `<masterDir>\_copy_failed.csv` / `_兜底日志.txt` | copy 跳过清单与日志 |
| `<masterDir>\_坏片清单.csv` | check-src 报告 |
| `<buildDir>\_重建完成.txt` / `_重建失败清单.csv` | build 报告 |
| `<buildDir>\_最终校验.csv` / `_校验完成.txt` | verify 报告 |
| `<buildDir>\_导入完成.txt` / `_导入状态.csv` / `_导入日志.txt` | import 结果、断点状态与日志 |
| 手机 `<phoneDir>` | 最终导入结果（默认单文件夹） |

---

## 8. 完成标准（全绿才可收工）

- [ ] 母版文件数 ≥ 源端文件数且 > 0；0 字节 = 0
- [ ] build 目录：动图数 = 源实况对数；照片数 = 源"无配对视频"的照片数；视频数 = 源"无配对封面"的视频数（总数 = 源文件数 − 被排除的 AAE/IMG_E*/IMG_O* − 实况合并掉的数量）
- [ ] verify：动图异常 = 0（或仅"短于 1.0s 源片段"白名单）；XMP 偏移全部一致
- [ ] 手机端文件数 = 本地文件数且 > 0；0 字节 = 0
- [ ] 人工抽查：≥ 5 个不同年份动图能完整播放；时间轴按拍摄日期从早到晚分布
- [ ] 收工前向人类输出：各阶段统计数字、异常清单（可为空）、人工验收项清单
