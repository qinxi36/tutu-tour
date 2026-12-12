#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""全量审计：JPEG 可解码性 / EXIF 方向 / GPS 覆盖 / 与旧母版方向一致性

用法：
  python audit_all.py --build <导入目录> --src-master <原片目录> [--old-master <旧母版>]

--old-master 可选：不提供时跳过"与旧母版方向一致性"检查。
结果写入 <导入目录>\_全量审计.json。
"""
import argparse
import json
import os
import re
from collections import Counter

from PIL import Image, ImageOps, ImageFile
Image.MAX_IMAGE_PIXELS = None
ImageFile.LOAD_TRUNCATED_IMAGES = True

PAT = re.compile(r"^(.+)_(\d{8})_(\d{6})_(.+)\.(jpe?g)$", re.I)


def jpeg_meta(p):
    im = Image.open(p)
    dims = im.size
    ex = im.getexif() if hasattr(im, "getexif") else None
    orient = ex.get(0x0112) if ex else None
    gps = bool(ex.get_ifd(0x8825)) if ex else False
    dto = None
    if ex:
        dto = ex.get(0x9003) or ex.get(0x0132)
    disp = ImageOps.exif_transpose(im).size
    im.close()
    return {"dims": dims, "orient": orient, "gps": gps, "dto": dto, "disp": disp}


def main():
    ap = argparse.ArgumentParser(description="全量审计导入目录")
    ap.add_argument("--build", required=True, help="导入目录（重建产物）")
    ap.add_argument("--src-master", required=True, help="iPhone 原片目录")
    ap.add_argument("--old-master", default="", help="可选：旧母版目录，缺省跳过方向一致性检查")
    args = ap.parse_args()
    build, src_master, old_master = args.build, args.src_master, args.old_master

    # HEIC 来源清单
    heics = {}
    for cur, _, fns in os.walk(src_master):
        folder = os.path.basename(cur)
        for fn in fns:
            if fn.lower().endswith((".heic", ".heif")):
                heics[(folder, os.path.splitext(fn)[0].upper())] = fn

    stats = Counter()
    problems = []
    gps_total = gps_yes = 0
    orient_mismatch = []
    for cur, _, fns in os.walk(build):
        folder = os.path.basename(cur)
        for fn in fns:
            if not fn.lower().endswith((".jpg", ".jpeg")):
                continue
            p = os.path.join(cur, fn)
            stats["jpg"] += 1
            try:
                m = jpeg_meta(p)
                stats["decode_ok"] += 1
                gps_total += 1
                if m["gps"]:
                    gps_yes += 1
                    stats["gps"] += 1
                # 与旧母版方向一致性检查（只对 HEIC 来源；未提供 --old-master 则跳过）
                if old_master:
                    mm = PAT.match(fn)
                    if mm:
                        key = (folder, mm.group(4).upper())
                        if key in heics:
                            stats["heic_derived"] += 1
                            oldp = os.path.join(old_master, folder, mm.group(4).upper() + ".JPG")
                            if os.path.exists(oldp):
                                try:
                                    om = jpeg_meta(oldp)
                                    if om["disp"] != m["disp"]:
                                        orient_mismatch.append((folder, fn, m["disp"], om["disp"]))
                                except Exception:
                                    pass
            except Exception as e:
                problems.append((p, "DECODE_FAIL: " + str(e)[:60]))
    result = {
        "jpg_total": stats["jpg"],
        "decode_ok": stats["decode_ok"],
        "decode_fail": stats["jpg"] - stats["decode_ok"],
        "heic_derived": stats["heic_derived"],
        "orientation_mismatch": len(orient_mismatch),
        "gps_yes": gps_yes,
        "gps_total": gps_total,
        "gps_pct": round(gps_yes * 100.0 / max(1, gps_total), 1),
        "problems": problems[:20],
        "orientation_mismatch_examples": orient_mismatch[:20],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    with open(os.path.join(build, "_全量审计.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
