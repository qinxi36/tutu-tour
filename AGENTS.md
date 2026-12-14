# AGENTS.md — TutuTour 给 AI Agent 的执行说明

> 不懂技术的用户不必读本文件：看 [README.md](README.md) 的「快速开始」即可。
> 文档与代码的命令如有出入，以 manifest.json 与源码 docstring 为准。
> 本文件是**给 AI Agent 的执行说明**；用户读者请看 [README.md](README.md)。
> 任务分两类：**① 修复视频位置信息**（首选路径，配合小米换机；见 §2.1）**② 全流程迁移 / 补回换机损坏的个别媒体**（7 阶段参考实现；小米换机可平替，见 §2）。
> 全流程目标：在 Windows 上把 iPhone 相册（含 Live Photo）无损迁移到小米手机（动态照片），保证视频零转码、时间/顺序/元数据正确。

**Skills 加载指引（按需加载，不要一次全读）：**

- 只修视频位置（小米换机迁移后；本仓库首选场景）→ 加载 `skills/fix-video-gps/SKILL.md`（盘点/试点/全量一条命令）；
- 从头到尾执行完整迁移 → 加载 `skills/migrate-iphone-to-android/SKILL.md`（总流程）；
- 执行 build 阶段（动图装配/HEIC→JPEG）→ 加载 `skills/convert-live-photo/SKILL.md`；
- 执行 check-src / verify / verify-phone 阶段 → 加载 `skills/verify-migration/SKILL.md`。

---

## 0. 环境自检（必须全部通过才可开始）

### 0.0 开工前确认（硬性，先于一切阶段，必须在数分钟内完成）

收到迁移任务后，**不得**直接开始任何耗时操作（拷贝/构建/导入/下载/安装/改动文件）。按以下顺序执行：

0. **第一轮禁止动作（硬性，违反即失败）**：**不下载任何软件、不安装任何工具、不改动任何文件**（电脑和手机都算）；**不要要求用户安装 Git**（获取代码见 §0.0.2，直接下 ZIP）。第一轮只做三件事——确认场景、只读检查环境、列出缺的工具清单——然后停下等用户同意。
1. **复述任务 + 确认场景**：用一句话说明目标，并用**大白话**确认用户属于哪种情况，**不要假设、等用户回答**：**A. 刚用「小米换机」搬完，只想补 iPhone 视频的位置信息**（走 §2.1，首选）；**B. 换机把个别照片/视频弄坏了**（转换后损坏、无法播放），需要重做这些文件（走 §2，替代方案）；**C. 不想用换机、要全流程迁移**（走 §2）。顺便用大白话说明平台差异：方案一（只补视频地点）**Windows / Mac 都能做**；方案二里"直连 iPhone 拷原片"目前只有 Windows 能做，Mac 可以先用系统「照片」App 导出原片，再从「检查原片」开始。
2. **只读环境检查 + 缺工具清单**：按下方自检表的"通用环境项"做**只读**检查（**方案一：python / ffmpeg / adb**；**方案二另加 磁盘 与 config.json——这两项方案一不需要**），把**缺哪些工具、用来做什么、怎么装**列成清单给用户（大白话、不贴命令、不贴版本号）。**真正可能需要安装的只有三样：Python 3.9+、ffmpeg、adb**——**不要出现 Git**，也**不要把 PowerShell / curl / unzip 算作待装工具**（系统自带）。**等用户明确同意后再下载安装**；安装需要管理员权限或重启时报备并再征得同意。
3. **装好后一步步教用户操作**（按 0.0.1 大白话）：怎么开手机开关（开发者选项 / USB 调试 / 允许调试）、什么时候连哪台手机（小米或苹果）、或者让用户直接告诉你照片/视频所在位置；**每步只讲一件事，等用户回复"好了"再继续**。
4. **立即停止**，等用户回复「准备好了」；
5. 用户确认后，执行下方自检表（每条都有具体命令，几分钟内出结果），并输出准备清单（务必按 0.0.1 的大白话模板，禁止术语），让用户逐项准备：

   - iPhone：iCloud「下载并保留原片」且下载完成；「传输到 Mac 或 PC = 保留原片」；自动锁定 = 永不；连电脑并解锁、点「信任」；
   - 小米：开发者选项开启「USB 调试」与「USB 调试（安全模式）」并授权；
   - 电脑：ffmpeg（含 libx265）、adb、Python 3.9+；可用磁盘 ≥ 相册体积 × 2（可分两块盘：masterDir 一份 + buildDir 一份）；`config.json`（模板 config.example.json，可协助用户填写——需用户给出两个存放路径）；
   - **设备按阶段连接，不需要同时插两台**：copy / check-src 阶段只需 iPhone；pilot / import / verify-phone 阶段只需小米。请用户先插上 iPhone（解锁、信任）后回复「准备好了」。

6. 自检**通用环境项任一不过 → 列出缺失项并停止**；设备项在其对应阶段开始前不满足 → 提示用户连接对应设备并停止（不需要两台同时在线）；全部通过才进入阶段 1。

### 0.0.1 与用户沟通：一律大白话（禁止术语）

对用户的每一句话都必须按"完全不懂技术"的水平说：

- **禁止向用户展示代码/参数类术语**：`config.json`、`masterDir`、`buildDir`、`phoneDir`、`WPD`、`libx265`、`Pillow`、`MediaStore`、阶段 id（copy/check-src 等）、命令行示例与参数一律不出现；需要时说成"配置文件""照片暂存的位置""转换工具""连接检测"等。
  **例外（必须）**：列"需要装什么"的清单时，写"**大白话用途（工具名）**"，例如「视频处理工具（ffmpeg）」「手机连接工具（adb）」「运行环境（Python）」——用户要点头同意装软件，必须知道装的是什么；但**不要贴命令行、参数、版本号**。
- **环境自检只报结论 + 用户要做什么**：例如"电脑上的转换工具已经就绪 ✅""还差一个安卓调试工具，我来处理/我告诉你怎么装"，不贴命令、不贴版本号。
- **需要用户提供的信息用大白话问，并附查看方法**：
  - 相册体积：iPhone「设置 → 通用 → iPhone 储存空间 → 照片」里能看到；
  - 存放位置：直接给建议（如"照片建议放 D 盘，需要约相册大小 ×2 的空余空间；D 盘现在还剩 XX GB，够/不够"），让用户回复"可以"或指定别的盘。
- **按下方模板输出**（可微调，但风格与信息完整度保持一致）：

**模板 1：第一轮（只发这个，不要一次把后面的设备步骤全甩出来）**

```
收到！我先跟你确认两件事，然后停下来等你。

【第一轮我先不动手】我不下载任何软件、也不改动任何文件（代码我直接下 ZIP，不用你装 Git）。

【先说结论】把 iPhone 相册搬到小米，最省事的是手机自带的「小米换机」——实测能搬绝大部分、顺序也正常；但它**不是 100% 无损**：这次实测有 iPhone 视频没地点（我能补），还有 19 个实况动图损坏（用备用流水线能补回）。

【你属于哪种情况】
A. 刚用小米换机搬完，只想补 iPhone 视频的位置；
B. 换机把某些照片/视频弄坏了（打不开、播放异常），需要重做那几个；
C. 不想用换机，要全流程迁移。

【我检查了你的电脑，还差这几样要装】
1. 视频处理工具（ffmpeg）——读写视频里的信息；
2. 手机连接工具（adb）——连着小米手机操作；
3. 运行环境（Python）——跑修复脚本。
三样都由我来装，你不用操作。**你同意我现在安装吗？**（回「可以」我就装；装之前不会动任何文件）

【请回答我】
1. 你是 A、B 还是 C？
2. 你的 iPhone 和小米分别是什么型号？

你先回我，在你回复之前我不会动任何东西。
```

**模板 2：工具装好之后（分步发，一次只讲一件事）**

```
工具装好了 ✅ 接下来我一步一步带你，一次只做一件事，做完回我一声就行。

第 1 步：小米手机 → 设置 → 我的设备 → 全部参数 → 连点「OS 版本」7 次，看到"你已处于开发者模式"就回我「好了」。
（回我之后再发第 2 步：打开「USB 调试」；第 3 步：插线并在手机上点「允许」。）

> 内部参考（**不要一次性发给用户**，按上面节奏逐步发）：
> 小米：① 连点 OS 版本 7 次打开开发者选项；② 打开「USB 调试」与「USB 调试（安全模式）」；③ 插线后在手机弹窗点「允许」。
> iPhone（只有方案二才需要）：① 照片 →「传输到 Mac 或 PC」= 保留原片；② 显示与亮度 → 自动锁定 = 永不；③ iCloud 照片 = 下载并保留原片并等下载完成；④ 连电脑、解锁、点「信任」。
> 方案二的准备清单（磁盘空间 / 照片存放位置 / 相册体积）在连好手机、确认走方案二之后再逐项问，不要提前堆给用户。
```

| 检查项 | 命令 | 期望 |
|---|---|---|
| PowerShell | `$PSVersionTable.PSVersion.Major` | ≥ 5（**仅方案二 / Windows 需要；方案一（修视频位置）不需要**） |
| ffmpeg | `ffmpeg -version`（PATH 不可用则用 config.json 的 ffmpeg 绝对路径） | 含 `libx265`（`ffmpeg -encoders \| findstr libx265`） |
| Python | `python --version`（PATH 不可用则用 config.json 的 python 绝对路径） | ≥ 3.9 |
| adb | `adb devices`（PATH 不可用则用 config.json 的 adb 绝对路径） | copy 前：命令可执行即可；pilot/import 前：出现 `<serial>\tdevice` |
| 磁盘 | `Get-PSDrive -PSProvider FileSystem \| Select Name,Free` | masterDir 与 buildDir 所在磁盘剩余之和 ≥ 相册体积 × 2（相册体积未知时先问用户，或 iPhone「设置→通用→iPhone 储存空间」查看；105 GB 相册实测约占 210 GB） |
| config.json | `Test-Path config.json` | 存在且键齐全（缺失则协助用户创建后再继续自检） |
| iPhone | `Get-PnpDevice -Class WPD -PresentOnly \| Where-Object { $_.FriendlyName -match 'iPhone\|iPad' }` | **copy 阶段前**：有输出（已连接；「已解锁」无法用命令行验证，需人工确认） |
| iPhone 设置 | 人工确认 | 「照片 → 传输到 Mac 或 PC」= **保留原片**；「自动锁定」= **永不**；iCloud 照片 =「下载并保留原片」且下载完成 |
| 小米 | `adb devices` | **pilot/import 阶段前**：设备在线，且已开启「USB 调试」与「USB 调试（安全模式）」并授权 |

**通用环境项（ffmpeg / Python / adb / 磁盘 / config.json；方案二另加 PowerShell）任一不满足 → 停止，输出缺失项，不要继续。方案一（修视频位置）只需要 Python 3.9+ / ffmpeg / adb，Windows、macOS 均可，且不需要 PowerShell。设备项在其对应阶段开始前不满足 → 停止并提示用户连接对应设备（不需要两台同时在线）。**

### 0.0.2 获取仓库代码（**不需要 Git**，不要把 Git 列进安装清单）

用户是非开发用户时，**不要默认 `git clone`**，更不要因为本机没有 Git 就要求安装。按顺序选最省事的方式：

1. **直接下载源码压缩包**（推荐，系统自带工具即可）：

   - Windows（PowerShell 系统自带，无需安装任何东西）：
     ```powershell
     Invoke-WebRequest -Uri 'https://github.com/qinxi36/tutu-tour/archive/refs/heads/main.zip' -OutFile "$env:TEMP\tutu-tour.zip"
     Expand-Archive -LiteralPath "$env:TEMP\tutu-tour.zip" -DestinationPath "$env:TEMP\tutu-tour" -Force
     ```
   - macOS（curl + unzip 系统自带）：
     ```bash
     curl -L -o /tmp/tutu-tour.zip https://github.com/qinxi36/tutu-tour/archive/refs/heads/main.zip
     unzip -q -o /tmp/tutu-tour.zip -d /tmp/tutu-tour
     ```
2. **当前环境连不上 GitHub 时**：不要反复重试、也不要让用户装代理/VPN，直接用大白话引导：
   「在浏览器打开 https://github.com/qinxi36/tutu-tour ，点绿色的 `Code` → `Download ZIP`，解压后把那个文件夹的路径发给我（或直接把文件夹拖给我）」。
3. 拿到目录后，后续命令把 `<repo>` 替换成解压出来的 `tutu-tour-main` 目录；只读读取 AGENTS.md / skills / tools，**不改动仓库文件**（除非用户明确要求）。
4. **不要用 git 相关命令**（clone / fetch / pull）；要最新版就重新下载 ZIP 覆盖。

> 安装清单里**永远不要出现 Git**；真正可能需要装的只有 Python 3.9+、ffmpeg（含 libx265）、adb 三样。

---

## 1. 输入：config.json

读取 `config.json`（由用户填写，模板见 [config.example.json](config.example.json)）。键：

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

阶段 id 与 manifest.json 一致：copy / check-src / build / verify / pilot / import / verify-phone。（manifest.json 另有一条独立的 `fix-video` 快速路径，见 §2.1，不在这 7 个阶段里。）

> 也提供一键入口：`powershell -File 一键迁移.ps1 -Phase <阶段id|all>`（config.json 驱动）。其 `-Phase all` 的顺序是 check → copy → check-src → **build（`rebuild_all` 后自动跑 `heic_exif.py batch`：注入母版 EXIF/GPS，保留 mtime，并把 Orientation 置 1）** → **fix-video（对 build 目录跑 `video_gps_bridge.py`；纯照片相册自动跳过）** → verify → pilot → import → verify-phone；只想修视频位置时单独跑 `-Phase fix-video`，只想快速重建时跑 `-Phase build`（跳过 fix-video 可省掉逐个视频重封装的耗时）。注意：其一键自检仅为基础检查，**完整自检以本文件 §0 为准**；`-SkipPilotConfirm` 会跳过试点人工确认，**除非用户明确授权，否则不得使用**。

| # | 阶段 | 命令 | 通过判据 | 失败处理 |
|---|---|---|---|---|
| 1 | **copy** | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/兜底复制.ps1 -Dest <masterDir>` | 母版文件数 ≥ 源端且 > 0；0 字节文件 = 0 | 重跑（断点续跑）；连续 3 次失败 → 重启 `Apple Mobile Device Service` 后重跑 |
| 2 | **check-src** | `python tools/verify_src.py --src <masterDir> --ffmpeg <ffmpeg>` | 文件数 > 0；0 字节 = 0；视频帧数 ≥ 20（播放时长 ≥ 1s，短于 1s 的源片段除外）；JPEG/HEIC 头合法 | 读 `_坏片清单.csv` → 回 copy 阶段单文件重拷 |
| 3 | **build** | `python tools/rebuild_all.py --src <masterDir> --out <buildDir> --ffmpeg <ffmpeg> [--time-csv <timeCsv>]` | 退出码 0；`_重建完成.txt` 存在；**月份文件夹数 ≥ 1 且 动图+照片+视频 总数 > 0**；失败清单为空 | 读 `_重建失败清单.csv` 单文件重试（支持 `--only`） |
| 4 | **verify** | `python tools/verify_all.py --out <buildDir> --ffmpeg <ffmpeg>` | **总文件数 > 0**；动图 100% 通过（HEVC / 帧数 ≥ 15 / 时长 ≥ 1s / XMP 偏移一致）；0 字节 = 0 | 对异常文件重跑 build（`--only <folder>/<base>`） |
| 5 | **pilot** | `powershell -File scripts/导入试点.ps1 -SrcDir <buildDir> -RemoteDir <phoneDir>/Pilot -Count 10 -Adb <adb>` | **adb 设备在线**；推送成功数 == 试点数；**端侧 `find '<phoneDir>/Pilot' -type f \| wc -l` == 试点数**；人工确认动态照片能播、方向/时间正确 | 不动手机数据，回到 check-src/build/verify 排查，勿继续全量 |
| 6 | **import** | `powershell -File scripts/导入全部_按时间顺序.ps1 -ImportRoot <buildDir> -RemoteRoot <phoneDir> -Adb <adb> -Flat` | **adb 设备在线**；手机端 `find ... -type f \| wc -l` == 本地文件数；推送失败 = 0 | 重跑（断点续跑，`_导入状态.csv` 去重） |
| 7 | **verify-phone** | 见下方命令组 | 文件数一致且 > 0；0 字节 == 0；MediaStore 已扫描 | 删除 0 字节文件后按时间顺序重推缺失文件 |

> **平台**：copy / check-src 的"直连 iPhone 拷原片"依赖 Windows 系统 MTP；macOS 可先用系统「照片」App 把原片导出到硬盘（「文件 → 导出 → 导出未修改的原片」），再从 check-src 阶段开始。

> build 之后、pilot 之前（或全量导入后发现视频无位置信息时）：`python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg>`（幂等；可先 `--dry-run` 盘点）。只给"缺安卓通用 udta 式 ©xyz"的独立视频补标签（流复制零转码 + 字节手术、mtime 不变）；已标准/无位置信息的视频一个字节不动。修改过 buildDir 的视频后需重新 import 该文件并触发扫描。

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

**自定义需求**：用户可能直接提出额外要求（如统一的文件命名格式）。此类需求优先于默认行为——先与用户确认具体格式，再调整 build 阶段执行。

---

### 2.1 视频位置修复（小米换机后的主要缺口；独立于 7 阶段的快速路径）

**场景**：用户已用「小米换机」完成迁移，只要求修复 iPhone 视频的位置信息（典型现象：照片有地址、视频没有）。这是本仓库的**首选路径**——小米换机覆盖绝大部分迁移（实测顺序正常），但并非 100% 无损：主要缺口是视频位置（本节修复），另偶发个别动图损坏（本次实测 19 个，用 §2 的 7 阶段流程重做补回）。

流程（同样适用 §0.0 的"先停下等确认"与 0.0.1 的大白话沟通）：

1. **只读盘点（先于一切写入）**：`adb shell "find <视频目录> -type f \( -iname '*.mp4' -o -iname '*.mov' \)"` 拿视频清单 → 逐个文件**内容分类**（已有安卓通用 udta 式 ©xyz / 缺但可修 / 源头无位置信息），分类标准与 `tools/video_gps_bridge.py` 的 `classify()` 一致（把文件拉到电脑后用 `--dry-run` 跑即可）→ 把分类数量与清单给用户，**停下等确认**；
2. **试点（用户确认后）**：先处理 2-3 个（PC 端目录：`video_gps_bridge.py --limit 3`；手机端文件：`adb pull` → `video_gps_bridge.fix_file()` → `adb push` 回原路径）→ 用户在相册「详情」确认这 2-3 个视频显示位置后，再全量；
3. **全量**：其余文件同样处理。手机端替换铁律：按拍摄时间（文件 mtime）升序**逐个** `adb push` 覆盖 + `touch -t` 恢复 mtime + 逐文件 `MEDIA_SCANNER_SCAN_FILE` 广播；文件名与扩展名**不改**（.mov 与 .mp4 实测都能显示位置）；
4. **核对**：手机端视频文件数不变；媒体库视频表行数不变且无重复 `_data`（`content query --uri content://media/external/video/media | grep -c '^Row:'`）；抽查 2-3 个不同年份视频人工确认；
5. **无损性**：每个修复文件做视频流 md5 比对（`ffmpeg -v error -i x -map 0:v:0 -c:v copy -f md5 -`，修复前后一致 = 画面一个字节没动）；源文件在电脑端保留备份。

> **写入格式（小米相册唯一认可的写法）**：`udta` 直接子原子 `©xyz`，结构 `[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`；`<len:2>` 为 2 字节大端长度，值 = 紧跟其后的 ISO6709 字符串字节数（只写经纬度 18 字节，带海拔 26 字节）。小米相册实测对长度头偏宽容：写错（声明 18 / 正文 26）能显示；2026-12-13 真机实验把 2 个带海拔视频改成**声明 26（正文 26）**后**同样正常显示地址**。工具按规范写**真实长度**。
>
> 手机端流程已封装为 `python tools/fix_phone_video_gps.py`（`--scan` 只读盘点 → `--limit 3` 试点 → `--apply` 全量；`--backup-dir` 写回前备份），细节见 [skills/fix-video-gps/SKILL.md](skills/fix-video-gps/SKILL.md)。

真机实测（2026-12-13，REDMI Turbo 5 Max / Android 17）：小米换机迁移后 583 个视频盘点 → **128 个修复**（45 缺标签 + 82 仅 ilst 键值式 + 1 个标签在文件尾；另有 3 个为随机字节误报、290 个已是 udta 式、162 个源头无位置；合计 128 + 290 + 162 + 3 = 583），全部按上述铁律完成，用户确认相册显示位置。此外，7 阶段流水线本身已在真机 **105 GB / 13,024 项**相册上完整跑通验证；本次还用它**无损补回了小米换机损坏的 19 个实况动图**。

该机型的三个事实（决定了"修文件是唯一途径"）：
- MediaScanner 不从视频提取位置（全新扫描 lat/long 仍 NULL）；
- `content update` 命令在该 ROM 上无效（连 settings 表都改不动）；
- 相册**直接读文件**显示位置，媒体库 lat/long 字段不用管。

---

## 3. 硬性约束（违反任何一条即视为失败）

1. **视频必须是 HEVC**。H.264 动图在小米上只播 0.3 秒。源视频是 HEVC → `-c:v copy`；H.264 → `-c:v libx265 -preset medium -crf 20 -pix_fmt yuv420p -tag:v hvc1`。
2. **MP4 必须 faststart（moov 前置）**：`-movflags +faststart`。
3. **XMP 必须含 `MicroVideoOffset`（= 视频字节数）且时间戳 ≈ 时长一半**：`MicroVideoPresentationTimestampUs = round(duration * 1e6 / 2)`。
4. **音频**：AAC → copy；PCM/其它 → `-c:a aac -b:a 128k`（mebx 数据轨可丢）。
5. **HEIC→JPEG 不要加 `-map`**（否则取到 320×240 缩略图流，输出 512×512 小图）。**转换范围**：只有**动图封面必须转 JPEG**（小米动图格式硬约束）；**静态 HEIC 原样复制、不转**（小米相册能直接显示，零重编码、EXIF 原样保留、体积小）。
6. **文件 mtime 必须 = 拍摄时间**；文件名保持原样。
7. **导入顺序**：先按文件名时间全局升序排序，再**逐个** `adb push` + `touch -t`；禁止文件夹批量拷贝。
8. **不要删除 iPhone 上的任何文件**（全部只读）。
9. 编辑版 `IMG_E*`、`IMG_O*`（编辑/衍生产物）、`*.AAE` 不导入（iOS 编辑关系无法跨系统保留，按"保动态"策略只导入原图对）。
10. **独立视频的位置信息必须写成安卓通用 udta 短原子 `©xyz`**（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`，udta 直接子原子；`<len:2>` 为 2 字节大端长度 = ISO6709 字符串字节数——只写经纬度 18 字节、带海拔 26 字节；小米相册实测对长度头偏宽容（声明 18 / 正文 26 能显示；2026-12-13 真机验证**声明 26 / 正文 26 同样能显示地址**），工具按规范写**真实长度**）。小米相册**只认这种**：苹果私有标签 `com.apple.quicktime.location.ISO6709` 与 ffmpeg 的 ilst 键值 `©xyz` 都不读；相册直接读文件，MediaStore 的 lat/long 与扫描不参与。build 后跑 `video_gps_bridge.py`（流复制 + 字节手术，幂等，只改缺 udta 式标签的视频）。

---

## 4. 校验阈值

| 对象 | 检查 | 阈值 |
|---|---|---|
| 源视频 | `ffmpeg -i x.mov -map 0:v:0 -f null -` 的 `frame=` | 时长 ≥ 1.0s 的视频帧数必须 ≥ 20（正常实况视频约 3 秒）；时长 < 1.0s 的源片段豁免；明显偏少 → 判定损坏，回 copy 重拷 |
| 动图 | 解出尾部视频后同上 | 帧数 ≥ 15 且时长 ≥ 1.0s 且编码 hevc |
| 动图 XMP | `MicroVideoOffset` vs 文件尾视频字节数 | 必须相等 |
| JPEG | GDI+/PIL 完整解码 | 无异常 |
| 文件时间 | 文件 mtime vs 拍摄时间 | 误差 0（本地时区） |
| GPS | 动图封面（HEIC 转出） | 源 HEIC 有 GPS 则封面 JPEG 必须有（heic_exif 注入）；静态 HEIC 不转换、GPS 原样 |
| 视频 GPS | 独立视频 | 必须有**安卓通用 udta 短原子 `©xyz`**（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`；`<len:2>` = ISO6709 字符串字节数，仅经纬度 18 / 带海拔 26；仅 ilst 键值形式小米不读，video_gps_bridge.py 补齐） |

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
├─ 是否按时间顺序逐个 push？ 否 → 删除手机端目标文件夹，重跑 import（勿批拷）
└─ 已按顺序重推、date_added 也正确但相册仍乱 → 相册按路径缓存「添加时间」：换新文件名重建索引（坑 17，见 docs/pitfalls.md）

照片显示异常（小图/花屏/方向颠倒）
├─ 是否为 HEIC 转换产物？ 是 → 检查是否误加 -map（小图）→ 重新转换
├─ 方向颠倒 → 用 bake_orientation 以旧母版为基准烘焙像素，Orientation=1
└─ 检查源文件是否 0 字节/截断

视频在相册没有位置信息
├─ 缺安卓通用 udta 式 ©xyz（有苹果私有标签或仅 ilst 键值 ©xyz）？ → video_gps_bridge.py 补写（流复制 + 字节手术）→ 重推该文件 + 触发扫描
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
- [ ] 视频位置修复路径（§2.1）：盘点清单 100% 处理——可修者全部有安卓通用 udta 式 ©xyz（`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00`，`<len:2>` = ISO6709 字节数），源头无位置者已向用户说明；**修复文件视频流 md5 逐一比对一致**（`ffmpeg -v error -i x -map 0:v:0 -c:v copy -f md5 -`，修复前后相同）
- [ ] 收工前向用户输出：各阶段统计数字、异常清单（可为空）、人工验收项清单
