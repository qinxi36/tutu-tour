#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""校验重建后的导入目录（内容级）

- 文件总数 / 0 字节
- 动图：XMP 偏移、内嵌视频可解码、编码 HEVC、帧数、时长
- 输出 _最终校验.csv 与 _校验完成.txt
退出码：0=全部通过；1=存在异常

用法：python verify_all.py --out D:\iPhoneMigration\build [--ffmpeg ffmpeg] [--min-frames 15] [--min-dur 1.0]
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile


def probe(ffmpeg, data):
    fd, tmp = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        r = subprocess.run([ffmpeg, "-hide_banner", "-i", tmp], capture_output=True)
        txt = r.stderr.decode("utf-8", "replace")
        codec = ""
        m = re.search(r"Video:\s*(\w+)", txt)
        if m:
            codec = m.group(1)
        dur = 0.0
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", txt)
        if m:
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        r2 = subprocess.run([ffmpeg, "-hide_banner", "-i", tmp, "-map", "0:v:0", "-f", "null", "-"],
                            capture_output=True)
        nums = re.findall(r"frame=\s*(\d+)", r2.stderr.decode("utf-8", "replace"))
        return codec, dur, (int(nums[-1]) if nums else 0)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(description="校验小米导入目录")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--min-frames", type=int, default=15)
    ap.add_argument("--min-dur", type=float, default=1.0)
    args = ap.parse_args()

    files = []
    for cur, _, fns in os.walk(args.out):
        for fn in fns:
            if not fn.startswith("_"):
                files.append(os.path.join(cur, fn))
    total = len(files)
    zero = sum(1 for f in files if os.path.getsize(f) == 0)
    print("总文件: %d，0 字节: %d" % (total, zero), flush=True)
    if total == 0:
        print("错误：目录为空（总文件 0），视为失败", flush=True)
        sys.exit(1)

    motion, static, videos = [], 0, 0
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext in (".jpg", ".jpeg", ".heic", ".png", ".dng"):
            with open(f, "rb") as fh:
                head = fh.read(200000)
            if b"MicroVideoOffset" in head or b"MotionPhoto" in head:
                motion.append(f)
            else:
                static += 1
        elif ext in (".mov", ".mp4"):
            videos += 1
    print("动图: %d，静态照片: %d，独立视频: %d" % (len(motion), static, videos), flush=True)

    ok, bad = 0, []
    for i, f in enumerate(motion, 1):
        try:
            with open(f, "rb") as fh:
                head = fh.read(200000)
            m = re.search(r'MicroVideoOffset="(\d+)"', head.decode("utf-8", "replace"))
            if not m:
                bad.append((f, "无 MicroVideoOffset"))
                continue
            vlen = int(m.group(1))
            size = os.path.getsize(f)
            voff = size - vlen
            if voff <= 0:
                bad.append((f, "偏移非法"))
                continue
            with open(f, "rb") as fh:
                fh.seek(voff)
                data = fh.read(vlen)
            codec, dur, frames = probe(args.ffmpeg, data)
            if codec.lower() == "hevc" and frames >= args.min_frames and dur >= args.min_dur:
                ok += 1
            else:
                bad.append((f, "codec=%s frames=%d dur=%.2f" % (codec, frames, dur)))
        except Exception as e:
            bad.append((f, str(e)))
        if i % 100 == 0:
            print("... 动图校验 %d/%d 通过 %d" % (i, len(motion), ok), flush=True)

    print("动图校验完成：通过 %d，异常 %d" % (ok, len(bad)), flush=True)
    with open(os.path.join(args.out, "_最终校验.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["File", "Issue"])
        w.writerows(bad)
    with open(os.path.join(args.out, "_校验完成.txt"), "w", encoding="utf-8") as fh:
        fh.write("总数 %d 0字节 %d 动图 %d 静态 %d 视频 %d 动图通过 %d 异常 %d\n" % (
            total, zero, len(motion), static, videos, ok, len(bad)))
    print("结果: %s" % os.path.join(args.out, "_校验完成.txt"))
    sys.exit(1 if (bad or zero) else 0)


if __name__ == "__main__":
    main()
