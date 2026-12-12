# examples — 合成示例样本

本目录所有样本均由 ffmpeg 的 `testsrc2` / `color` 滤镜**现场合成**，不包含任何真实照片或视频，
可安全发布、演示与跑测试。

## 生成

```powershell
python examples\make_samples.py                    # 使用 PATH 中的 ffmpeg
python examples\make_samples.py --ffmpeg C:\path\to\ffmpeg.exe
```

ffmpeg 查找顺序：`--ffmpeg` 参数 → 环境变量 `FFPEG` → PATH 中的 `ffmpeg`。
若 ffmpeg 未编译 `libx265`，HEVC 样本与动态照片样本会自动跳过（其余样本照常生成）。

## 生成物（examples\samples\）

| 文件 | 内容 | 用途 |
|---|---|---|
| `cover.jpg` | 640×480 testsrc2 测试图案 | 静态封面（装配动图用） |
| `live_src.mov` | 2 秒 H.264 + AAC 模拟实况视频 | 转 HEVC 路径演示 |
| `live_src_hevc.mov` | 2 秒 HEVC(hvc1) + AAC 模拟实况视频 | 零损封装路径演示（需 libx265） |
| `sample_motion.jpg` | cover + live_src_hevc 装配的单文件动态照片（MicroVideo v1） | 最终产物样例 |
| `sample_photo.jpg` | 640×480 纯色 JPEG | 普通照片样例 |

## 使用（装配 → 校验闭环）

```powershell
# 1) 用样本装配一张动态照片
python tools\assemble_motion.py --jpeg examples\samples\cover.jpg --video examples\samples\live_src_hevc.mov --out out_motion.jpg --mode COPY --variant V1 --time-us 1000000

# 2) 内容级校验（把 out_motion.jpg 放到任意目录后对该目录校验）
python tools\verify_all.py --out <含 out_motion.jpg 的目录>
```

两个命令均以退出码 0 结束，即代表「装配 → 校验」闭环通过。
tests\ 下的 pytest 用例也会用同样的合成方式现场生成素材，不依赖本目录。
