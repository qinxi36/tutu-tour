#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""校验 iPhone 原片母版（拷贝阶段之后跑）

检查：
1. 0 字节文件
2. 视频（MOV/MP4）能否解码、帧数是否过少（被 iOS「自动」模式截断的典型症状：11-12 帧）
3. 图片文件头是否合法（JPEG FFD8 / PNG / HEIC ftyp / DNG TIFF 字节序）
输出 _坏片清单.csv；退出码 0=通过，1=有问题

用法：python verify_src.py --src D:\iPhoneMigration\master [--ffmpeg ffmpeg] [--min-frames 20]
"""
import argparse
import csv
import os
import re
import subprocess
import sys

IMG_EXT = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".dng")
VID_EXT = (".mov", ".mp4")


def video_frames(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path, "-map", "0:v:0", "-f", "null", "-"],
                       capture_output=True)
    nums = re.findall(r"frame=\s*(\d+)", r.stderr.decode("utf-8", "replace"))
    return int(nums[-1]) if nums else 0


def video_duration(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr.decode("utf-8", "replace"))
    return (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else 0.0


def image_ok(path, ext):
    try:
        with open(path, "rb") as f:
            head = f.read(32)
        if len(head) < 8:
            return False, "文件过短"
        if ext in (".jpg", ".jpeg"):
            return (head[0:2] == b"\xff\xd8"), "不是 JPEG 头"
        if ext == ".png":
            return (head[0:8] == b"\x89PNG\r\n\x1a\n"), "不是 PNG 头"
        if ext in (".heic", ".heif"):
            # ISO BMFF 容器：偏移 4-8 必须是 ftyp box 类型
            ok = head[4:8] == b"ftyp"
            return ok, "" if ok else "不是 HEIC/HEIF 头（缺 ftyp）"
        if ext == ".dng":
            # DNG 是 TIFF 容器：只看字节序标记 II(小端) / MM(大端)
            ok = head[0:2] in (b"II", b"MM")
            return ok, "" if ok else "不是 DNG/TIFF 头（缺字节序标记）"
        return False, "未知图片扩展名"
    except Exception as e:
        return False, str(e)


def main():
    ap = argparse.ArgumentParser(description="校验 iPhone 原片母版")
    ap.add_argument("--src", required=True)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--min-frames", type=int, default=20)
    args = ap.parse_args()

    bad = []
    total = 0
    for cur, _, fns in os.walk(args.src):
        for fn in fns:
            if fn.startswith("_"):
                continue
            p = os.path.join(cur, fn)
            ext = os.path.splitext(fn)[1].lower()
            total += 1
            if os.path.getsize(p) == 0:
                bad.append((p, "0 字节"))
                continue
            if ext in VID_EXT:
                frames = video_frames(args.ffmpeg, p)
                dur = video_duration(args.ffmpeg, p)
                if dur >= 1.0 and frames < args.min_frames:
                    bad.append((p, "视频帧数过少 frames=%d dur=%.2f（疑似被截断/索引损坏，需重拷）" % (frames, dur)))
            elif ext in IMG_EXT:
                ok, why = image_ok(p, ext)
                if not ok:
                    bad.append((p, why))
    out_csv = os.path.join(args.src, "_坏片清单.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["File", "Issue"])
        w.writerows(bad)
    print("检查 %d 个文件，异常 %d 个（明细 %s）" % (total, len(bad), out_csv))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
