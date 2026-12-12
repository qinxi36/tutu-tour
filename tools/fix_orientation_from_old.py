#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""修复 HEIC→JPEG 转换后的方向错误（以 iOS 自动模式导出的旧母版 JPG 为"正确方向"基准）

原理：
  ffmpeg 解 HEIC 时不处理 irot（HEIF 旋转），输出像素方向与 iPhone 显示方向不一致；
  而 iOS 自己在「自动」模式下导出的 JPG 是方向正确的。
  本工具对比两者"显示尺寸"（应用 EXIF Orientation 后），
  若不一致，则把旧母版的 Orientation 标签复制到新 JPEG（不重编码像素）。

用法：
  python fix_orientation_from_old.py --build <新导入目录> --old-master <旧母版> --src-master <原片目录>
"""
import argparse
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heic_exif as hx  # noqa: E402

TAG_ORIENT = 0x0112


def tiff_orientation(tiff):
    if not tiff or len(tiff) < 8:
        return None
    le = tiff[0:2] == b"II"
    e = "<" if le else ">"
    try:
        ifd0 = struct.unpack(e + "I", tiff[4:8])[0]
        count = struct.unpack(e + "H", tiff[ifd0:ifd0 + 2])[0]
        p = ifd0 + 2
        for _ in range(count):
            tag, typ, cnt = struct.unpack(e + "HHI", tiff[p:p + 8])
            if tag == TAG_ORIENT:
                return struct.unpack(e + "H", tiff[p + 8:p + 10])[0], p + 8
            p += 12
    except Exception:
        return None, None
    return None, None


def jpeg_exif_tiff(jpeg_bytes):
    pos = 2
    while pos + 4 <= len(jpeg_bytes):
        if jpeg_bytes[pos] != 0xFF:
            break
        marker = jpeg_bytes[pos + 1]
        if marker in (0xDA, 0xD9):
            break
        seglen = (jpeg_bytes[pos + 2] << 8) | jpeg_bytes[pos + 3]
        payload = jpeg_bytes[pos + 4:pos + 2 + seglen]
        if marker == 0xE1 and payload[:6] == b"Exif\x00\x00":
            return payload[6:]
        pos += 2 + seglen
    return None


def display_dims(jpeg_path):
    from PIL import Image, ImageOps
    im = Image.open(jpeg_path)
    t = ImageOps.exif_transpose(im)
    return t.size


def set_orientation(tiff, value):
    buf = bytearray(tiff)
    le = buf[0:2] == b"II"
    e = "<" if le else ">"
    ifd0 = struct.unpack(e + "I", buf[4:8])[0]
    count = struct.unpack(e + "H", buf[ifd0:ifd0 + 2])[0]
    p = ifd0 + 2
    for _ in range(count):
        tag, typ, cnt = struct.unpack(e + "HHI", buf[p:p + 8])
        if tag == TAG_ORIENT:
            struct.pack_into(e + "H", buf, p + 8, value)
            return bytes(buf), True
        p += 12
    return bytes(buf), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--old-master", required=True)
    ap.add_argument("--src-master", required=True)
    args = ap.parse_args()

    from PIL import Image, ImageOps, ImageFile
    Image.MAX_IMAGE_PIXELS = None
    ImageFile.LOAD_TRUNCATED_IMAGES = True

    # HEIC 清单（folder, base）
    heics = {}
    for cur, _, fns in os.walk(args.src_master):
        folder = os.path.basename(cur)
        for fn in fns:
            if fn.lower().endswith((".heic", ".heif")):
                heics[(folder, os.path.splitext(fn)[0].upper())] = fn
    pat = re.compile(r"^(.+)_(\d{8})_(\d{6})_(.+)\.(jpe?g)$", re.IGNORECASE)
    built = {}
    for cur, _, fns in os.walk(args.build):
        folder = os.path.basename(cur)
        for fn in fns:
            m = pat.match(fn)
            if m:
                built[(folder, m.group(4).upper())] = os.path.join(cur, fn)

    fixed = skip = fail = 0
    details = []
    for key in heics:
        np_ = built.get(key)
        oldp = os.path.join(args.old_master, key[0], key[1] + ".JPG")
        if not np_ or not os.path.exists(oldp):
            skip += 1
            continue
        try:
            new_dims = display_dims(np_)
            old_dims = display_dims(oldp)
            if new_dims == old_dims:
                skip += 1
                continue
            # 取旧母版 orientation 作为正确方向
            with open(oldp, "rb") as f:
                old_tiff = jpeg_exif_tiff(f.read())
            old_orient, _ = tiff_orientation(old_tiff)
            if not old_orient:
                log(fail)
                fail += 1
                continue
            with open(np_, "rb") as f:
                jb = f.read()
            tiff = jpeg_exif_tiff(jb)
            if not tiff:
                # 没有 EXIF：把旧母版 EXIF 注入并设好方向
                with open(np_, "wb") as f:
                    f.write(hx.inject(jb, old_tiff))
            else:
                new_tiff, ok = set_orientation(tiff, old_orient)
                if not ok:
                    fail += 1
                    continue
                with open(np_, "wb") as f:
                    f.write(hx.inject(jb, new_tiff))
            # 复验
            if display_dims(np_) == old_dims:
                fixed += 1
                details.append((key[0], key[1], old_orient, new_dims, old_dims))
            else:
                fail += 1
        except Exception as e:
            fail += 1
            print("失败:", key, e)
    print("方向修正完成：修复 %d，无需处理 %d，失败 %d" % (fixed, skip, fail))
    for d in details[:10]:
        print("  ", d)
    # 记录修复清单
    import csv
    out = os.path.join(args.build, "_方向修复清单.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Folder", "Base", "Orientation", "NewDimsBefore", "OldDims"])
        for d in details:
            w.writerow([d[0], d[1], d[2], "%dx%d" % d[3], "%dx%d" % d[4]])
    print("清单:", out)


def log(x):
    pass


if __name__ == "__main__":
    main()
