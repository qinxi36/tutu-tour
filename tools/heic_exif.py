#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""HEIC EXIF 提取 + 注入 JPEG（修复 HEIC→JPEG 转换丢失 GPS/EXIF 的问题）

用法：
  python heic_exif.py extract <file.heic>                 # 打印 EXIF/GPS 摘要
  python heic_exif.py inject <src.heic> <dst.jpg>         # 把 HEIC 的 EXIF 注入 JPEG（保留 JPEG 其它内容）
  python heic_exif.py batch --src-master <dir> --build <dir>   # 批量修复（按 base 名匹配）

约定（v1.2.0 起，接进一键迁移后必须遵守）：
  - **覆写 JPEG 时保留原文件 mtime**：build 产物的 mtime = 拍摄时间，导入脚本按它排序；
    旧实现直接 `open(..., "wb")` 会把 mtime 刷成当前时刻，导致导入顺序被打乱。
  - **默认把注入的 EXIF Orientation 置 1**：ffmpeg 解码 HEIC 时旋转已烘焙进像素
    （见 docs/architecture.md §7），再带上原片的 6/8 会让查看器二次旋转（历史踩过 159 张）；
    确需保留原值用 `--keep-orientation`。
  - `batch` 有失败时返回退出码 1（供一键迁移的 `$LASTEXITCODE` 判定）。

原理：
  HEIF 容器里 EXIF 是一个独立 item；meta→iinf 列出 item 类型，meta→iloc 给出 offset/length。
  Exif item 数据 = [4字节 tiff 偏移][...][TIFF EXIF 数据]。
  把 TIFF 数据封装成 JPEG 的 APP1 "Exif\0\0" 段插到 SOI 之后即可。
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import extract_base_key  # noqa: E402

# ---------- HEIF 容器解析 ----------

CONTAINERS = {"meta": 4, "iprp": 0, "ipco": 0, "iinf": 0, "iref": 0, "dinf": 0}


def boxes(data, start, end):
    pos = start
    while pos + 8 <= end:
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8].decode("latin1", "replace")
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < 8 or pos + size > end:
            break
        yield typ, pos, size, hdr
        pos += size


def find_box(data, start, end, typ):
    for t, pos, size, hdr in boxes(data, start, end):
        if t == typ:
            return pos, size, hdr
    return None


def parse_meta(data):
    top = find_box(data, 0, len(data), "meta")
    if not top:
        raise ValueError("没有 meta box")
    mpos, msize, mhdr = top
    meta_start = mpos + mhdr + 4  # meta 是 fullbox，跳过 4 字节 version/flags
    meta_end = mpos + msize

    # iinf -> infe：item_id, item_type
    items = {}
    iinf = find_box(data, meta_start, meta_end, "iinf")
    if iinf:
        ipos, isize, ihdr = iinf
        ver = data[ipos + 8]
        p = ipos + ihdr + 4
        if ver == 0:
            count = struct.unpack(">H", data[p:p + 2])[0]
            p += 2
        else:
            count = struct.unpack(">I", data[p:p + 4])[0]
            p += 4
        end_iinf = ipos + isize
        for t, bpos, bsize, bhdr in boxes(data, p, end_iinf):
            if t != "infe":
                continue
            v = data[bpos + 8]
            q = bpos + bhdr + 4
            if v == 2:
                item_id = struct.unpack(">H", data[q:q + 2])[0]
                q += 2
                q += 2  # protection
                item_type = data[q:q + 4].decode("latin1", "replace")
                items[item_id] = item_type
            elif v == 3:
                item_id = struct.unpack(">I", data[q:q + 4])[0]
                q += 4
                q += 2
                item_type = data[q:q + 4].decode("latin1", "replace")
                items[item_id] = item_type

    # iloc -> offset/length
    locs = {}
    iloc = find_box(data, meta_start, meta_end, "iloc")
    if iloc:
        ipos, isize, ihdr = iloc
        ver = data[ipos + 8]
        p = ipos + ihdr + 4          # 跳过 box header + version/flags
        offset_size = data[p] >> 4
        length_size = data[p] & 0x0F
        base_offset_size = data[p + 1] >> 4
        index_size = data[p + 1] & 0x0F if ver in (1, 2) else 0
        p += 2
        if ver < 2:
            count = struct.unpack(">H", data[p:p + 2])[0]
            p += 2
        else:
            count = struct.unpack(">I", data[p:p + 4])[0]
            p += 4

        def read_uint(size):
            nonlocal p
            if size == 0:
                return 0
            v = int.from_bytes(data[p:p + size], "big")
            p += size
            return v

        for _ in range(count):
            if ver < 2:
                item_id = struct.unpack(">H", data[p:p + 2])[0]
                p += 2
            else:
                item_id = struct.unpack(">I", data[p:p + 4])[0]
                p += 4
            construction = 0
            if ver in (1, 2):
                construction = struct.unpack(">H", data[p:p + 2])[0]
                p += 2
            p += 2  # data_reference_index
            base_offset = read_uint(base_offset_size)
            extents_count = struct.unpack(">H", data[p:p + 2])[0]
            p += 2
            extents = []
            for _e in range(extents_count):
                if ver in (1, 2) and index_size:
                    p += index_size  # extent_index
                ext_offset = read_uint(offset_size)
                ext_len = read_uint(length_size)
                extents.append((base_offset + ext_offset, ext_len, construction))
            locs[item_id] = extents

    return items, locs


def extract_exif_tiff(data):
    items, locs = parse_meta(data)
    exif_ids = [i for i, t in items.items() if t == "Exif"]
    if not exif_ids:
        return None
    item_id = exif_ids[0]
    start, length = locs[item_id][0][0], locs[item_id][0][1]
    payload = data[start:start + length]
    # 尝试三种布局：
    #  a) [4字节偏移]["Exif\0\0"][TIFF]
    #  b) [4字节偏移][TIFF]
    #  c) 直接扫描 TIFF 头
    tiff_off = struct.unpack(">I", payload[0:4])[0] if len(payload) >= 4 else 0
    candidates = []
    if payload[tiff_off:tiff_off + 2] in (b"II", b"MM"):
        candidates.append(payload[tiff_off:])
    if payload[4:8] == b"Exif":
        candidates.append(payload[10:])
    for sig in (b"II*\x00", b"MM\x00*"):
        idx = payload.find(sig)
        if idx >= 0:
            candidates.append(payload[idx:])
    for c in candidates:
        if c[:2] in (b"II", b"MM") and len(c) > 8:
            return c
    return None


# ---------- TIFF EXIF 修改 ----------

TAG_ORIENT = 0x0112


def set_orientation(tiff, value=1):
    """把 TIFF IFD0 里的 Orientation(0x0112) 改成 value，返回 (新 bytes, 是否找到标签)。

    tiff 为空/过短时原样返回 (tiff, False)，调用方可直接调用而不必先判空。
    （原实现只存在于 fix_orientation_from_old.py，多个工具各抄一份；现上移到这里统一维护。）
    """
    if not tiff or len(tiff) < 8:
        return tiff, False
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


# ---------- JPEG 注入 ----------


def has_exif(jpeg_bytes):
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
            return True
        pos += 2 + seglen
    return False


def make_exif_segment(tiff):
    payload = b"Exif\x00\x00" + tiff
    if len(payload) + 2 > 65533:
        raise ValueError("EXIF 太大")
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def inject(jpeg_bytes, tiff):
    if jpeg_bytes[:2] != b"\xff\xd8":
        raise ValueError("不是 JPEG")
    seg = make_exif_segment(tiff)
    if has_exif(jpeg_bytes):
        # 已有 EXIF：删除旧段，把新段插回 SOI 之后（其它段原样保留）
        out = bytearray(b"\xff\xd8" + seg)
        pos = 2
        n = len(jpeg_bytes)
        while pos < n:
            if jpeg_bytes[pos] != 0xFF:
                out += jpeg_bytes[pos:]
                break
            if pos + 1 >= n:
                break
            marker = jpeg_bytes[pos + 1]
            if marker in (0xDA, 0xD9):
                out += jpeg_bytes[pos:]
                break
            if pos + 4 > n:
                out += jpeg_bytes[pos:]
                break
            seglen = (jpeg_bytes[pos + 2] << 8) | jpeg_bytes[pos + 3]
            payload = jpeg_bytes[pos + 4:pos + 2 + seglen]
            if not (marker == 0xE1 and payload[:6] == b"Exif\x00\x00"):
                out += jpeg_bytes[pos:pos + 2 + seglen]
            pos += 2 + seglen
        return bytes(out)
    return jpeg_bytes[:2] + seg + jpeg_bytes[2:]


# ---------- 命令行 ----------


def summarize(tiff):
    try:
        from PIL import Image, ImageFile
        import io
        ImageFile.LOAD_TRUNCATED_IMAGES = True
        seg = make_exif_segment(tiff)
        # 最小 JPEG：造一个 1x1 图片带 EXIF
        try:
            from PIL import Image as PILImage
            im = PILImage.new("RGB", (1, 1))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", exif=b"Exif\x00\x00" + tiff)
            im2 = PILImage.open(io.BytesIO(buf.getvalue()))
            ex = im2.getexif()
            gps = ex.get_ifd(0x8825)
            model = ex.get(0x0110, "")
            dt = ex.get(0x0132, "")
            return {"model": model, "datetime": dt, "gps": dict(gps) if gps else {}}
        except Exception:
            return {"model": "", "datetime": "", "gps": {}}
    except Exception:
        return {"model": "", "datetime": "", "gps": {}}


def _overwrite_keep_mtime(path, data):
    """覆写文件但保留原 mtime（build 产物 mtime = 拍摄时间，导入顺序依赖它）。"""
    st = os.stat(path)
    with open(path, "wb") as f:
        f.write(data)
    os.utime(path, (st.st_atime, st.st_mtime))


def main():
    ap = argparse.ArgumentParser(description="HEIC EXIF 提取/注入工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("extract")
    p1.add_argument("heic")
    p2 = sub.add_parser("inject")
    p2.add_argument("heic")
    p2.add_argument("jpg")
    p2.add_argument("--backup", action="store_true")
    p2.add_argument("--keep-orientation", action="store_true",
                    help="保留 HEIC 原片的 EXIF Orientation（默认置 1，避免二次旋转）")
    p3 = sub.add_parser("batch")
    p3.add_argument("--src-master", required=True)
    p3.add_argument("--build", required=True)
    p3.add_argument("--keep-orientation", action="store_true",
                    help="保留 HEIC 原片的 EXIF Orientation（默认置 1，避免二次旋转）")
    args = ap.parse_args()

    if args.cmd == "extract":
        with open(args.heic, "rb") as f:
            data = f.read()
        tiff = extract_exif_tiff(data)
        if not tiff:
            print("没有 EXIF")
            sys.exit(1)
        info = summarize(tiff)
        print("Model:", info["model"])
        print("DateTime:", info["datetime"])
        print("GPS:", info["gps"] if info["gps"] else "无")
        return 0

    if args.cmd == "inject":
        with open(args.heic, "rb") as f:
            data = f.read()
        tiff = extract_exif_tiff(data)
        if not tiff:
            print("HEIC 没有 EXIF")
            sys.exit(1)
        if not args.keep_orientation:
            tiff, _ = set_orientation(tiff, 1)
        with open(args.jpg, "rb") as f:
            jpg = f.read()
        if args.backup:
            with open(args.jpg + ".bak", "wb") as f:
                f.write(jpg)
        new = inject(jpg, tiff)
        _overwrite_keep_mtime(args.jpg, new)
        print("已注入 EXIF:", len(tiff), "字节 TIFF ->", args.jpg)
        return 0

    # batch
    heics = {}
    for cur, _, fns in os.walk(args.src_master):
        for fn in fns:
            if fn.lower().endswith((".heic", ".heif")):
                base = os.path.splitext(fn)[0]
                heics.setdefault((os.path.basename(cur), base.upper()), os.path.join(cur, fn))
    built = {}
    for cur, _, fns in os.walk(args.build):
        for fn in fns:
            if not fn.lower().endswith((".jpg", ".jpeg")):
                continue
            folder = os.path.basename(cur)
            # rebuild_all 输出保留原名（IMG_0001.jpg）；旧时间戳命名的存量目录也兼容
            built.setdefault((folder, extract_base_key(fn)), os.path.join(cur, fn))
    ok = skip = miss = fail = 0
    for key, heic in heics.items():
        jpg = built.get(key)
        if not jpg:
            miss += 1
            continue
        try:
            with open(heic, "rb") as f:
                data = f.read()
            tiff = extract_exif_tiff(data)
            if not tiff:
                skip += 1
                continue
            if not args.keep_orientation:
                # ffmpeg 已把旋转烘焙进像素；保留 6/8 会让查看器二次旋转
                tiff, _ = set_orientation(tiff, 1)
            with open(jpg, "rb") as f:
                jb = f.read()
            if has_exif(jb) and b"GPS" in jb[:200000]:
                skip += 1
                continue
            _overwrite_keep_mtime(jpg, inject(jb, tiff))
            ok += 1
        except Exception as e:
            fail += 1
            print("失败:", heic, "->", jpg, e)
    print("批量完成：注入 %d，跳过 %d，未找到对应 JPEG %d，失败 %d" % (ok, skip, miss, fail))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
