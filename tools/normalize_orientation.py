#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""修复 EXIF 注入后图片方向颠倒的问题，并重新注入 GPS

问题原因：
  HEIC 里常带 Orientation 标签（6=顺时针90 等），而 ffmpeg 把 HEIC 转 JPEG 时
  已经把方向"转正"写进像素；此时再把 HEIC 的 Orientation 注入 JPEG，
  查看器会再转一次 → 图片方向颠倒。

修复方法：
  注入 EXIF 时把 Orientation 统一改成 1（正常），保留其余 EXIF/GPS。
  对已经注入过的 JPEG 也可以原地修正（--fix-existing）。

用法：
  python fix_orientation.py --fix-existing              # 就地修正导入目录里带 GPS 的 HEIC 来源 JPEG
  python tools/heic_exif.py ... （已集成 --normalize-orientation）
"""
import argparse
import csv
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heic_exif as hx  # noqa: E402

ORIENT_TAG = 0x0112


def find_ifd0_orientation(tiff):
    """返回 Orientation 标签值的字节偏移（entry+8），没有则 None"""
    if len(tiff) < 8:
        return None
    le = tiff[0:2] == b"II"
    endian = "<" if le else ">"
    ifd0 = struct.unpack(endian + "I", tiff[4:8])[0]
    if ifd0 < 8 or ifd0 + 2 > len(tiff):
        return None
    count = struct.unpack(endian + "H", tiff[ifd0:ifd0 + 2])[0]
    p = ifd0 + 2
    for _ in range(count):
        if p + 12 > len(tiff):
            return None
        tag, typ, cnt = struct.unpack(endian + "HHI", tiff[p:p + 8])
        if tag == ORIENT_TAG:
            return p + 8
        p += 12
    return None


def normalize_orientation(tiff):
    """把 Orientation 改成 1（就地修改并返回新的 bytes）"""
    buf = bytearray(tiff)
    off = find_ifd0_orientation(buf)
    if off is None:
        return bytes(buf), False
    le = buf[0:2] == b"II"
    endian = "<" if le else ">"
    # Orientation 是 SHORT，2 字节
    struct.pack_into(endian + "H", buf, off, 1)
    return bytes(buf), True


def strip_orientation(tiff):
    """把 Orientation 改成 1，若不存在也返回原数据"""
    return normalize_orientation(tiff)


def iter_heic_map(src_master):
    heics = {}
    for cur, _, fns in os.walk(src_master):
        folder = os.path.basename(cur)
        for fn in fns:
            if fn.lower().endswith((".heic", ".heif")):
                heics[(folder, os.path.splitext(fn)[0].upper())] = os.path.join(cur, fn)
    return heics


def main():
    ap = argparse.ArgumentParser(description="修正注入 EXIF 后的图片方向（并保留 GPS）")
    ap.add_argument("--src-master", required=True, help="iPhone 原片目录")
    ap.add_argument("--build", required=True, help="导入目录")
    ap.add_argument("--fix-existing", action="store_true", help="就地修正已注入的 JPEG（不重新读 HEIC）")
    args = ap.parse_args()

    heics = iter_heic_map(args.src_master)
    pat = re.compile(r"^(.+)_(\d{8})_(\d{6})_(.+)\.(jpe?g)$", re.IGNORECASE)
    built = {}
    for cur, _, fns in os.walk(args.build):
        folder = os.path.basename(cur)
        for fn in fns:
            m = pat.match(fn)
            if m:
                built[(folder, m.group(4).upper())] = os.path.join(cur, fn)

    fixed = skip = fail = 0
    for key, heic in heics.items():
        jpg = built.get(key)
        if not jpg:
            skip += 1
            continue
        try:
            with open(heic, "rb") as f:
                tiff = hx.extract_exif_tiff(f.read())
            if not tiff:
                skip += 1
                continue
            tiff = bytearray(tiff)
            # 方向归一化
            off = find_ifd0_orientation(bytes(tiff))
            if off is not None:
                le = tiff[0:2] == b"II"
                struct.pack_into(("<" if le else ">") + "H", tiff, off, 1)
            with open(jpg, "rb") as f:
                jb = f.read()
            with open(jpg, "wb") as f:
                f.write(hx.inject(jb, bytes(tiff)))
            fixed += 1
        except Exception as e:
            fail += 1
            print("失败:", heic, e)
    print("完成：修正/重注入 %d，跳过 %d，失败 %d" % (fixed, skip, fail))


if __name__ == "__main__":
    main()
