#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""把方向烘焙进像素（以旧母版 iOS 转换为基准，内容比对选旋转方向）

思路：
  1. 对 HEIC 来源的 JPEG/动图封面，与旧母版（iOS 自动模式导出的 JPG）比较
  2. 候选旋转：0° / 90°CW / 90°CCW / 180°，取缩略图最相似的那个
  3. 像素旋转后重新编码 JPEG（quality 95），EXIF 用 HEIC 的（GPS 等），Orientation 强制 1
  4. 动图：重建为 新封面 + 原 XMP + 原视频

用法：
  python bake_orientation.py --build <导入目录> --old-master <旧母版> --src-master <原片> [--only folder/base] [--limit N] [--preview-dir <dir>]
"""
import argparse
import io
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heic_exif as hx  # noqa: E402
import assemble_motion as am  # noqa: E402
from _common import extract_base_key  # noqa: E402

from PIL import Image, ImageOps, ImageFile  # noqa: E402
Image.MAX_IMAGE_PIXELS = None
ImageFile.LOAD_TRUNCATED_IMAGES = True

ROTATIONS = [("0", None), ("90CW", Image.ROTATE_270), ("90CCW", Image.ROTATE_90), ("180", Image.ROTATE_180)]


def thumb(img, n=64):
    g = img.convert("L").resize((n, n))
    return list(g.getdata())


def mse(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) / len(a)


def pick_best_rotation(ours, ref):
    """ours/ref 都是 PIL Image；返回 (name, method, score)"""
    rt = thumb(ref)
    best = None
    for name, method in ROTATIONS:
        cand = ours if method is None else ours.transpose(method)
        s = mse(thumb(cand, 64), rt)
        if best is None or s < best[2]:
            best = (name, method, s)
    return best


def jpeg_cover_and_video(data):
    """拆出动图（或普通 JPEG）的 cover 与视频尾部"""
    txt = data[:300000].decode("utf-8", "replace")
    m = re.search(r'MicroVideoOffset="(\d+)"', txt)
    if m:
        vlen = int(m.group(1))
        return data[:len(data) - vlen], data[len(data) - vlen:], True
    return data, b"", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--old-master", required=True)
    ap.add_argument("--src-master", required=True)
    ap.add_argument("--only", default="", help="folder/base 只处理一个")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--preview-dir", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    # HEIC 清单
    heics = {}
    for cur, _, fns in os.walk(args.src_master):
        folder = os.path.basename(cur)
        for fn in fns:
            if fn.lower().endswith((".heic", ".heif")) and not os.path.splitext(fn)[0].startswith("IMG_E"):
                heics[(folder, os.path.splitext(fn)[0].upper())] = os.path.join(cur, fn)
    built = {}
    for cur, _, fns in os.walk(args.build):
        folder = os.path.basename(cur)
        for fn in fns:
            if not fn.lower().endswith((".jpg", ".jpeg")):
                continue
            built[(folder, extract_base_key(fn))] = (os.path.join(cur, fn), fn)

    preview = args.preview_dir
    if preview:
        os.makedirs(preview, exist_ok=True)

    items = []
    for key, hp in heics.items():
        if key not in built:
            continue
        if args.only and args.only.upper() != (key[0] + "/" + key[1]).upper():
            continue
        oldp = os.path.join(args.old_master, key[0], key[1] + ".JPG")
        if not os.path.exists(oldp):
            continue
        items.append((key, hp, built[key][0], oldp))
    if args.limit:
        items = items[:args.limit]

    changed = 0
    errors = []
    report = []
    for idx, (key, heic, jpg, oldp) in enumerate(items, 1):
        try:
            # 基准图：旧母版（应用它自己的 orientation）
            ref = ImageOps.exif_transpose(Image.open(oldp)).convert("RGB")
            with open(jpg, "rb") as f:
                data = f.read()
            cover, video, is_motion = jpeg_cover_and_video(data)
            ours = Image.open(io.BytesIO(cover))
            ours = ImageOps.exif_transpose(ours).convert("RGB")
            best = pick_best_rotation(ours, ref)
            # 先按"当前显示"（已应用 EXIF orientation）的图，再按最佳旋转 => 得到正确画面
            rotated = ours if best[1] is None else ours.transpose(best[1])
            # 若已是正确方向且尺寸/内容匹配，rotated==ours
            # 编码为 JPEG，EXIF 来自 HEIC（Orientation=1）
            with open(heic, "rb") as f:
                tiff = hx.extract_exif_tiff(f.read())
            # Orientation 统一置 1：像素已烘焙转正，避免查看器二次旋转
            tiff, _ = hx.set_orientation(tiff, 1)
            buf = io.BytesIO()
            save_kwargs = {"format": "JPEG", "quality": 95, "subsampling": 0}
            if tiff:
                # 只有真的有 EXIF 时才传 exif 关键字（部分 Pillow 版本对 exif=None 会抛 TypeError）
                save_kwargs["exif"] = b"Exif\x00\x00" + tiff
            rotated.save(buf, **save_kwargs)
            new_cover = buf.getvalue()
            # 如果原文件是动图：在 cover 后追加 XMP 与视频
            if is_motion:
                segs, tail = am.split_jpeg(new_cover)
                # 从旧 XMP 里取时间戳
                m = re.search(r'MicroVideoPresentationTimestampUs="(\d+)"', data[:300000].decode("utf-8", "replace"))
                ts = m.group(1) if m else "0"
                seg = am.xmp_segment(len(video), "V1", ts)
                out = bytearray(b"\xff\xd8") + seg
                for s in segs:
                    out += s
                out += tail
                out += video
                new_file = bytes(out)
            else:
                new_file = new_cover
            if not args.dry_run:
                # 覆盖写回会刷新 mtime：先存原值，写完原样复原（拍摄时间由 rebuild_all 用 os.utime 设定）
                st = os.stat(jpg)
                with open(jpg, "wb") as f:
                    f.write(new_file)
                os.utime(jpg, (st.st_atime, st.st_mtime))
            changed += 1
            report.append((key[0], key[1], best[0], round(best[2], 1), is_motion))
            if preview:
                # 保存对比图：旧母版 vs 新封面
                ref.thumbnail((480, 480))
                prev = rotated.copy(); prev.thumbnail((480, 480))
                canvas = Image.new("RGB", (ref.width + prev.width + 10, max(ref.height, prev.height)), "white")
                canvas.paste(ref, (0, 0)); canvas.paste(prev, (ref.width + 10, 0))
                canvas.save(os.path.join(preview, "%s_%s_%s.jpg" % (key[0], key[1], best[0])))
            if idx % 50 == 0:
                print("...", idx, "/", len(items), flush=True)
        except Exception as e:
            errors.append((key, str(e)[:120]))

    print("完成：处理 %d，失败 %d" % (changed, len(errors)))
    for e in errors[:10]:
        print("  失败:", e)
    if report:
        import csv
        out = os.path.join(args.build, "_方向烘焙清单.csv")
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Folder", "Base", "Rotation", "MSE", "Motion"])
            w.writerows(report)
        print("清单:", out)


if __name__ == "__main__":
    main()
