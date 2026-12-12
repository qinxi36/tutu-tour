#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""生成合成示例样本（全部由 ffmpeg 的 testsrc2/color 滤镜合成，不含任何真实照片）

输出到 examples\samples\：
  cover.jpg            640x480 测试图案 JPEG（静态封面）
  live_src.mov         H.264 + AAC 的 2 秒模拟实况视频
  live_src_hevc.mov    HEVC(hvc1) + AAC 的 2 秒模拟实况视频（ffmpeg 无 libx265 时跳过）
  sample_motion.jpg    用 tools/assemble_motion.py 装配的单文件动态照片
  sample_photo.jpg     纯色 JPEG（普通照片示例）

用法：
  python examples/make_samples.py [--ffmpeg /path/to/ffmpeg]

ffmpeg 查找顺序：--ffmpeg 参数 > 环境变量 FFPEG > PATH 中的 ffmpeg。
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SAMPLES = os.path.join(HERE, "samples")
TOOL = os.path.join(REPO, "tools", "assemble_motion.py")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("命令失败: %s\n%s" % (" ".join(cmd), r.stderr.decode("utf-8", "replace")[:800]))


def has_libx265(ffmpeg):
    r = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True)
    return b"libx265" in (r.stdout or r.stderr)


def main():
    ap = argparse.ArgumentParser(description="生成合成示例样本（ffmpeg 滤镜合成，无真实照片）")
    ap.add_argument("--ffmpeg", default=os.environ.get("FFPEG") or "ffmpeg",
                    help="ffmpeg 可执行文件；缺省取环境变量 FFPEG 或 PATH 中的 ffmpeg")
    args = ap.parse_args()
    ffmpeg = args.ffmpeg
    os.makedirs(SAMPLES, exist_ok=True)

    def report(name, path):
        if os.path.exists(path):
            size = os.path.getsize(path)
            print("OK   %-20s %s (%d 字节)" % (name, os.path.relpath(path, REPO), size))
            return size
        print("SKIP %-20s 未生成" % name)
        return None

    # 1) 封面 JPEG（testsrc2 第 1 帧）
    cover = os.path.join(SAMPLES, "cover.jpg")
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc2=s=640x480:r=30:d=1",
         "-frames:v", "1", "-q:v", "3", cover])
    report("cover.jpg", cover)

    # 2) H.264 模拟实况视频（2 秒，带 AAC 音轨）
    live = os.path.join(SAMPLES, "live_src.mov")
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc2=s=640x480:r=30:d=2",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", live])
    report("live_src.mov", live)

    # 3) HEVC 模拟实况视频（hvc1；无 libx265 则跳过）
    live_hevc = os.path.join(SAMPLES, "live_src_hevc.mov")
    hevc_ok = has_libx265(ffmpeg)
    if hevc_ok:
        run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "testsrc2=s=640x480:r=30:d=2",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
             "-c:v", "libx265", "-tag:v", "hvc1", "-preset", "ultrafast", "-crf", "28",
             "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "128k", live_hevc])
    else:
        print("SKIP live_src_hevc.mov（ffmpeg 未编译 libx265，跳过 HEVC 样本）")
    report("live_src_hevc.mov", live_hevc)

    # 4) 动态照片样本：优先用 HEVC 视频零损封装；无 libx265 时装配必然转码失败，跳过并说明
    motion = os.path.join(SAMPLES, "sample_motion.jpg")
    if os.path.exists(live_hevc):
        video_for_motion = live_hevc
    elif hevc_ok:
        # HEVC 源缺失但编码器可用：退化为 live_src.mov，装配时自动转 HEVC
        video_for_motion = live
    else:
        video_for_motion = None
        print("SKIP sample_motion.jpg（无 libx265：装配要求 HEVC，H.264 转码也会失败）")
    if video_for_motion:
        run([sys.executable, TOOL,
             "--jpeg", cover, "--video", video_for_motion, "--out", motion,
             "--mode", "COPY", "--variant", "V1", "--time-us", "1000000",
             "--ffmpeg", ffmpeg])
    report("sample_motion.jpg", motion)

    # 5) 普通照片样本（纯色）
    photo = os.path.join(SAMPLES, "sample_photo.jpg")
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=orange:s=640x480:d=1",
         "-frames:v", "1", "-q:v", "3", photo])
    report("sample_photo.jpg", photo)

    print("生成完成（目录: %s）" % os.path.relpath(SAMPLES, REPO))


if __name__ == "__main__":
    main()
