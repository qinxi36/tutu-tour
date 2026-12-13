---
name: fix-video-gps
description: 当用户已用「小米换机」把 iPhone 相册搬到小米手机、只要求修复 iPhone 视频的位置信息（相册里照片有地址、视频没有）时使用；手机端按"盘点 → 试点 → 全量"六步执行，不展开 7 阶段流水线。
---

# 修视频位置（小米换机后的唯一缺口）

> 命令与 AGENTS.md / manifest.json 保持一致；如有出入，以 manifest.json 与源码 docstring 为准。
> 本 skill 只做一件事：把 iPhone 视频的位置标签改写成小米相册**只认**的 udta 短原子 `©xyz`。迁移相册本身推荐「小米换机」，7 阶段流水线只是参考实现（见 [AGENTS.md](../../AGENTS.md) §2）。

## 适用场景

- 人类已用小米换机完成迁移，相册里**照片有位置、视频没有**；
- 只要求修视频位置，不跑全流程（这是本仓库的首选路径）；
- 修复必须无损：画面零转码、mtime 不变、文件名不变。

不适用（走别的入口）：

- buildDir（电脑端）里的视频补标签 → `python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg>`；
- 视频已有位置但相册不显示 → 先触发扫描、再 `pm clear com.miui.gallery`（见 AGENTS.md §5 决策树）。

## 前置条件

- **电脑缺工具时**：先列清单征得人类同意再安装（第一轮不下载、不安装、不改动任何文件，见 AGENTS.md §0.0）；
- 小米手机已连电脑：开启「USB 调试」与「USB 调试（安全模式）」并授权，`adb devices` 出现 `<serial>\tdevice`；
- adb 可用；电脑上有可写的**备份目录**（建议与相册同盘、留足被修视频体积的空间）；
- 已按 AGENTS.md §0.0 与人类确认走"小米换机 + 只修视频位置"，并按 §0.0.1 用**大白话**沟通（不出现 adb / ffmpeg / ©xyz / MediaStore 等术语）；
- 人类在试点确认前，只允许只读盘点与 2-3 个试点，禁止全量。

## 输入 / 输出

| | 内容 |
|---|---|
| 输入 | 手机视频目录（如 `/sdcard/DCIM/Camera/全部照片`）、电脑端备份目录 |
| 输出 | 分类清单（已有标准 udta 式 / 缺但可修 / 源头无位置 / 疑似随机字节误报）、备份目录里的原文件、手机端修复后的视频 |
| 保持不变 | 文件名、扩展名（.mov 与 .mp4 实测都能显示）、视频流与音轨字节、文件 mtime |

## 坐标写法：三种，小米只读第三种

| 写法 | 结构 | 小米相册是否读 |
|---|---|---|
| ① 苹果私有标签 | keyed metadata `com.apple.quicktime.location.ISO6709` | 不读 |
| ② ilst 键值 `©xyz` | `meta/ilst` 内的键值项（`ffmpeg -metadata ©xyz=` 写出的形态） | 不读（规范形式但相册忽略） |
| ③ udta 短原子 `©xyz` | `udta` 的直接子原子：`[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00` | **只认这种** |

- `<len:2>`：2 字节大端长度，值 = 紧跟其后的 ISO6709 字符串字节数——**只写经纬度 18 字节，带海拔 26 字节**；
- `15 c7`：语言码 eng，从真实华为拍摄视频里提取的固定写法；
- 小米相册实测对长度头偏宽容（历史上长度头写错也能显示），但工具按规范写**真实长度**；
- 只加 `-metadata ©xyz=...` 不够：那是写法②，相册不读，必须做字节手术（写法③）。

## 命令（CLI 已固定，不要改参数名）

```bash
# 1) 只读盘点：不写手机、不写电脑，只输出分类清单
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --scan

# 2) 试点 2-3 个：写回手机前先把原文件存进备份目录，供人类在相册确认
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --limit 3 --backup-dir <备份目录>

# 3) 全量：必须显式给出 --apply（破坏性开关）
python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --apply --backup-dir <备份目录>
```

> **`--apply` 是破坏性开关**：它才允许全量写回手机，必须由人类明确确认后显式给出；**没有备份不要跑**。
> 脚本边界：只调 `adb` 与 `tools/video_gps_bridge.py` 的 `classify()` / `fix_file()`，**不复制字节手术逻辑**（长度头、udta 构造、moov/stco 偏移修正只有一份实现）。
> 电脑端 buildDir 场景仍用 `python tools/video_gps_bridge.py --root <buildDir> --ffmpeg <ffmpeg>`（幂等，可先 `--dry-run`）。

## 执行流程（6 步，硬性顺序）

1. **只读盘点**：`--scan` 得到分类清单 → 用大白话给人类看（"能修 X 个、已经是好的 Y 个、本来就没位置 Z 个"）→ **停下等人类确认**，不得先写一个字节；
2. **试点 2-3 个**：`--limit 3 --backup-dir <备份目录>`；请人类到相册「详情」确认这 2-3 个视频**显示位置**且能正常播放；
3. **全量**：人类确认后才 `--apply --backup-dir <备份目录>`。脚本内部铁律：按文件 mtime（拍摄时间）**升序逐个** `adb push` 覆盖 → `touch -t` 恢复 mtime → 逐文件触发媒体扫描；文件名与扩展名**不改**；不是按文件夹批量拷贝；
4. **核对数量**：手机端视频文件数不变；媒体库视频表行数不变且无重复 `_data`（`content query --uri content://media/external/video/media | grep -c '^Row:'`）；抽查 2-3 个不同年份的视频人工确认；
5. **无损性（每个修复文件都要做）**：`ffmpeg -v error -i x -map 0:v:0 -c:v copy -f md5 -`，修复前后输出一致 = 画面一个字节没动；不一致 → 从备份目录回滚该文件；
6. **收尾**：向人类输出"修了 N 个 / 无需修 M 个 / 源头无位置 K 个"与人工验收项清单。

## 验收标准

- [ ] 盘点清单 100% 处理：可修者全部有标准 udta 式 `©xyz`，源头无位置者已向人类说明；
- [ ] 每个修复文件的视频流 md5 修复前后一致（零转码）；
- [ ] 手机端视频数不变、无重复 `_data`；mtime 与文件名未变；
- [ ] 人类在相册确认 2-3 个（试点）与抽查视频的位置显示。

## 故障处理

| 症状 | 对策 |
|---|---|
| 修完相册仍不显示位置 | 先触发扫描（`content call ... scan_volume` + `MEDIA_MOUNTED` 广播）→ `pm clear com.miui.gallery` 后重启相册 → 重启手机触发全量重扫 |
| 试点视频在新机相册显示位置，但播放异常 | 从备份目录回滚该文件，核对它是否被误判"缺标签"而重封装；重跑 `--scan` 复核分类 |
| 手机端视频数变多 / 出现重复 | 检查备份目录是否落在相册目录内、是否把 `.gpsfix` 临时文件当成视频盘点；先回滚再重跑 |
| 源头本来就没有位置信息 | 无需修复：向人类说明"这个视频拍摄时没有记录位置"，不算失败 |
| 全量跑到一半断线 | 幂等：已有标准 udta 的视频会被判"已标准"跳过；重跑同一命令即可续跑 |

更多格式细节见 [docs/reference-format.md](../../docs/reference-format.md) 的「视频位置信息（GPS）标签」一节；症状排查见 [docs/pitfalls.md](../../docs/pitfalls.md)（坑 16）。
