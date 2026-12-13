#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""从 iPhone 原片目录重建小米导入目录（全部重新生成）

- 实况对（JPG/HEIC + MOV/MP4，同 base）= 单文件动态照片（HEVC 视频，能 copy 就 copy）；
  **封面必须是 JPEG**（小米动图格式硬约束），所以 HEIC 封面会转成 JPEG
- 静态照片 = 原样复制（**HEIC/HEIF 保持原格式，不再强制转 JPEG**：小米系统相册能直接显示 HEIC，
  保留原格式可省一次重编码、EXIF/GPS 原样保留）
- 独立视频 = 原样复制
- 排除 IMG_E*（编辑版）、*.AAE
- 保持原文件名；文件 mtime = 拍摄时间（可用 --time-csv 按 CSV 修正时间）

用法：
    python tools\rebuild_all.py --src D:\iPhoneMigration\master --out D:\iPhoneMigration\build --time-csv time.csv --ffmpeg ffmpeg [--limit N] [--heic-only] [--only 202401_a/IMG_0001]
"""
import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble_motion as am  # noqa: E402

IMG_EXT = (".heic", ".heif", ".jpg", ".jpeg", ".png", ".dng")
VID_EXT = (".mov", ".mp4")


def count_frames(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path, "-map", "0:v:0", "-f", "null", "-"],
                       capture_output=True)
    nums = re.findall(r"frame=\s*(\d+)", r.stderr.decode("utf-8", "replace"))
    return int(nums[-1]) if nums else 0


def probe_duration(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr.decode("utf-8", "replace"))
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def heic_to_jpeg(ffmpeg, src, dst):
    # 关键：不要加 -map，否则会选中 HEIC 内 320x240 缩略图流
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-q:v", "2", dst],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[:300])


def load_times(path):
    times = {}
    if path and os.path.exists(path):
        with open(path, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                dt = None
                if r.get("Date"):
                    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y:%m:%d %H:%M:%S"):
                        try:
                            dt = datetime.strptime(r["Date"], fmt)
                            break
                        except Exception:
                            continue
                times[(r.get("Folder", ""), r.get("Base", ""))] = dt
    return times


def main():
    ap = argparse.ArgumentParser(description="从 iPhone 原片重建小米导入目录")
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--time-csv", default="", help="可选：Folder,Base,Date 拍摄时间映射表（用于修正文件 mtime）")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--heic-only", action="store_true", help="只重建 HEIC 相关项（修复用）")
    ap.add_argument("--only", default="", help="只处理指定 folder/base")
    args = ap.parse_args()

    ffmpeg = args.ffmpeg
    src_root, out_root = args.src, args.out
    log_path = os.path.join(out_root, "_重建全部日志.txt")
    os.makedirs(out_root, exist_ok=True)
    if os.path.exists(log_path):
        os.remove(log_path)

    def log(msg):
        line = "[%s] %s" % (datetime.now().strftime("%H:%M:%S"), msg)
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    times = load_times(args.time_csv)
    folders = sorted([d for d in os.listdir(src_root)
                      if os.path.isdir(os.path.join(src_root, d)) and re.match(r"^\d{6}_", d)])
    if not folders:
        log("错误：源目录中没有 ^\\d{6}_ 开头的月份文件夹（如 202401_a），请确认 --src 指向 iPhone 原片目录")
        sys.exit(1)
    if args.limit:
        folders = folders[:args.limit]
    only = args.only.strip()
    stats = {"motion": 0, "photo": 0, "video": 0, "fail": 0}
    fails = []
    log("开始重建：%d 个文件夹（源=%s 输出=%s）" % (len(folders), src_root, out_root))

    for fi, folder in enumerate(folders, 1):
        sdir = os.path.join(src_root, folder)
        odir = os.path.join(out_root, folder)
        os.makedirs(odir, exist_ok=True)
        images, videos = {}, {}
        for fn in os.listdir(sdir):
            if not os.path.isfile(os.path.join(sdir, fn)):
                continue
            base, ext = os.path.splitext(fn)
            ext = ext.lower()
            if base.startswith("IMG_E") or base.startswith("IMG_O"):
                continue
            if ext in IMG_EXT:
                images[base] = fn
            elif ext in VID_EXT:
                videos[base] = fn

        def name_for(base, ext):
            dt = times.get((folder, base))
            if dt is None:
                try:
                    src_name = images.get(base) or videos.get(base)
                    dt = datetime.fromtimestamp(os.path.getmtime(os.path.join(sdir, src_name)))
                except Exception:
                    dt = None
            if dt is None:
                dt = datetime(2000, 1, 1)
            return base + ext, dt

        pairs = [b for b in images if b in videos]
        only_images = [b for b in images if b not in videos]
        only_videos = [b for b in videos if b not in images]

        for base in pairs:
            if only and only != folder + "/" + base:
                continue
            if args.heic_only and not images[base].lower().endswith((".heic", ".heif")):
                continue
            try:
                img_src = os.path.join(sdir, images[base])
                vid_src = os.path.join(sdir, videos[base])
                out_name, dt = name_for(base, ".jpg")
                out_path = os.path.join(odir, out_name)
                fd, tmp_jpg = tempfile.mkstemp(suffix=".jpg"); os.close(fd)
                try:
                    if images[base].lower().endswith((".jpg", ".jpeg")):
                        shutil.copyfile(img_src, tmp_jpg)
                    else:
                        heic_to_jpeg(ffmpeg, img_src, tmp_jpg)
                    with open(tmp_jpg, "rb") as f:
                        jdata = f.read()
                finally:
                    try: os.remove(tmp_jpg)
                    except OSError: pass
                segs, tail = am.split_jpeg(jdata)
                eoi = tail.find(b"\xff\xd9")
                if eoi >= 0:
                    tail = tail[:eoi + 2]
                fd, tmp_mp4 = tempfile.mkstemp(suffix=".mp4"); os.close(fd)
                try:
                    am.run_ffmpeg(ffmpeg, vid_src, tmp_mp4, "COPY")
                    frames = count_frames(ffmpeg, tmp_mp4)
                    dur = probe_duration(ffmpeg, tmp_mp4)
                    with open(tmp_mp4, "rb") as f:
                        video = f.read()
                finally:
                    try: os.remove(tmp_mp4)
                    except OSError: pass
                if frames < 15:
                    raise RuntimeError("视频帧数过少(%d)：源视频可能被截断/索引损坏，请重拷" % frames)
                ts = int(max(0.0, dur / 2.0) * 1000000)
                seg = am.xmp_segment(len(video), "V1", str(ts))
                buf = bytearray(b"\xff\xd8") + seg
                for s in segs:
                    buf += s
                buf += tail
                buf += video
                with open(out_path, "wb") as f:
                    f.write(buf)
                os.utime(out_path, (dt.timestamp(), dt.timestamp()))
                stats["motion"] += 1
            except Exception as e:
                stats["fail"] += 1
                fails.append((folder, base, "motion: " + str(e)))
                log("失败(动图) %s\\%s: %s" % (folder, base, e))

        for base in only_images:
            if only and only != folder + "/" + base:
                continue
            if args.heic_only and not images[base].lower().endswith((".heic", ".heif")):
                continue
            try:
                src = os.path.join(sdir, images[base])
                # 静态照片**原样复制**（含 HEIC/HEIF）：小米系统相册能直接显示 HEIC，
                # 硬性要求只有"动图封面必须 JPEG"（见上面的 pairs 分支）。保留 HEIC 可省一次重编码、
                # EXIF/GPS 原样保留，也就不需要 heic_exif 再注入。
                # 扩展名保持原样（含大小写）：文件名一个字都不改。
                out_name, dt = name_for(base, os.path.splitext(images[base])[1])
                out_path = os.path.join(odir, out_name)
                shutil.copyfile(src, out_path)
                os.utime(out_path, (dt.timestamp(), dt.timestamp()))
                stats["photo"] += 1
            except Exception as e:
                stats["fail"] += 1
                fails.append((folder, base, "photo: " + str(e)))
                log("失败(照片) %s\\%s: %s" % (folder, base, e))

        for base in only_videos:
            if only and only != folder + "/" + base:
                continue
            if args.heic_only:
                continue
            try:
                src = os.path.join(sdir, videos[base])
                ext = os.path.splitext(videos[base])[1].lower()
                out_name, dt = name_for(base, ext)
                out_path = os.path.join(odir, out_name)
                shutil.copyfile(src, out_path)
                os.utime(out_path, (dt.timestamp(), dt.timestamp()))
                stats["video"] += 1
            except Exception as e:
                stats["fail"] += 1
                fails.append((folder, base, "video: " + str(e)))
                log("失败(视频) %s\\%s: %s" % (folder, base, e))

        if fi % 10 == 0 or fi == len(folders):
            log("进度 %d/%d %s：动图%d 照片%d 视频%d 失败%d" % (
                fi, len(folders), folder, stats["motion"], stats["photo"], stats["video"], stats["fail"]))

    log("重建完成：动图 %d，照片 %d，视频 %d，失败 %d" % (
        stats["motion"], stats["photo"], stats["video"], stats["fail"]))
    total = stats["motion"] + stats["photo"] + stats["video"]
    if total == 0:
        log("错误：重建结果为空（0 个文件），视为失败")
    if fails:
        with open(os.path.join(out_root, "_重建失败清单.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Folder", "Base", "Error"])
            w.writerows(fails)
    with open(os.path.join(out_root, "_重建完成.txt"), "w", encoding="utf-8") as f:
        f.write("完成于 %s\n动图 %d 照片 %d 视频 %d 失败 %d\n" % (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            stats["motion"], stats["photo"], stats["video"], stats["fail"]))
    sys.exit(1 if (stats["fail"] or total == 0) else 0)


if __name__ == "__main__":
    main()
