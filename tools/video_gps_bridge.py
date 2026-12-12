#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""视频位置信息桥接（iPhone 私有标签 / ilst 键值 → 华为同款 udta 原子）

背景（真实设备验证）：
- iPhone 视频把 GPS 写在苹果私有标签 ``com.apple.quicktime.location.ISO6709`` 里；
- 通用标签 ``©xyz`` 有两种写法：
  ① ilst 键值形式（ffmpeg ``-metadata ©xyz=...`` 写出的那种）——**小米相册不读**；
  ② 老式 udta 短原子（华为相机写的就是这种）——**小米相册只认这种**：
     ``[size] '©xyz' 00 12 15 c7 "<ISO6709>" 00``（udta 的直接子原子）。
- 实测：两种写法并存于同一文件时相册也能显示位置；与扩展名（.mov/.mp4）无关；
  相册直接读文件，MediaStore 的 latitude/longitude 字段为空不影响显示。

本工具对目录内的视频（.mov/.mp4/.m4v，大小写不敏感）逐个分类处理：

- 已有 udta 式 ``©xyz``     → 已标准，跳过（字节完全不动，幂等）；
- 有苹果私有标签或 ilst 式 ``©xyz``、无 udta 式 → 读坐标，用 ffmpeg **流复制**
  重封装（-c copy，画面零转码），再做**字节手术**写入华为同款 udta 原子；
- 两者皆无                 → 源头本身没有位置信息，跳过。

只改"缺 udta 式标签"的视频，其它文件一个字节都不会动；文件 mtime 不变。

用法：
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg>
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --dry-run   # 只盘点不写
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --limit 3   # 先修 3 个
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --only 2023 # 只处理路径含 2023 的

退出码：0 = 正常（无失败）；1 = 存在修复/解析失败，或未找到任何视频文件。
"""
import argparse
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

APPLE_KEY = b"com.apple.quicktime.location.ISO6709"
XYZ_ATOM = b"\xa9xyz"
# 华为相机 udta ©xyz 原子的固定 4 字节前缀（真实设备样本提取；小米相册据此识别）
HUAWEI_PREFIX = b"\x00\x12\x15\xc7"
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
# ISO 6709：组1=纬度，组2=经度，组3=可选海拔，结尾可选 "/"
ISO6709_RE = re.compile(
    rb"([+-]\d{1,3}(?:\.\d+)?)([+-]\d{1,3}(?:\.\d+)?)([+-]\d+(?:\.\d+)?)?/?")
CHUNK = 4 * 1024 * 1024
OVERLAP = 128


def _iter_chunks(path):
    """按块读取文件，块间保留 OVERLAP 字节重叠，避免目标串跨块边界漏检。"""
    with open(path, "rb") as f:
        carry = b""
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            yield carry + block
            carry = block[-OVERLAP:]


def _match_iso(seg):
    """在字节片段中匹配合法 ISO 6709 坐标（纬度/经度范围校验）。"""
    m = ISO6709_RE.search(seg)
    if not m:
        return None
    try:
        lat, lon = float(m.group(1)), float(m.group(2))
    except ValueError:
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return m.group(0).decode("ascii")
    return None


def has_udta_xyz(data):
    """是否存在华为同款 udta 式 ©xyz 原子（小米相册只认这种）。"""
    for m in re.finditer(re.escape(XYZ_ATOM), data):
        if data[m.end():m.end() + 4] == HUAWEI_PREFIX:
            return True
    return False


def _extract_iso6709(path):
    """从苹果私有标签或 ilst 式 ©xyz 中读取坐标文本；失败返回 None。"""
    # 第一优先：紧跟苹果标签字符串之后的窗口（name 原子后即 data 原子）
    for block in _iter_chunks(path):
        for m in re.finditer(re.escape(APPLE_KEY), block):
            iso = _match_iso(block[m.end():m.end() + 400])
            if iso:
                return iso
    # 其次：ilst 式 ©xyz 键值附近的窗口
    for block in _iter_chunks(path):
        for m in re.finditer(re.escape(XYZ_ATOM), block):
            iso = _match_iso(block[m.end():m.end() + 200])
            if iso:
                return iso
    # 兜底：全文件找 data 原子头（"data" 前 16 字节内）后的坐标
    for block in _iter_chunks(path):
        for m in ISO6709_RE.finditer(block):
            if b"data" in block[max(0, m.start() - 16):m.start()]:
                iso = _match_iso(block[m.start():m.start() + 64])
                if iso:
                    return iso
    return None


def classify(path):
    """返回 (status, iso6709)。

    status:
      "skip-xyz"  → 已有 udta 式 ©xyz（小米相册可读），无需处理
      "skip-none" → 任何位置标签都没有（源头无位置信息）
      "fix"       → 有苹果私有标签或 ilst 式 ©xyz、无 udta 式；iso6709 为坐标
      "fail"      → 有标签但解析不出合法坐标（异常文件）
    """
    has_udta = False
    has_any = False
    for block in _iter_chunks(path):
        if not has_udta and has_udta_xyz(block):
            has_udta = True
        if not has_any and (XYZ_ATOM in block or APPLE_KEY in block):
            has_any = True
        if has_udta and has_any:
            break
    if has_udta:
        return "skip-xyz", None
    if not has_any:
        return "skip-none", None
    iso = _extract_iso6709(path)
    return ("fix", iso) if iso else ("fail", None)


# ---------------- 字节手术：写入华为同款 udta ©xyz 原子 ----------------

def walk_boxes(data, start, end):
    """迭代 [start,end) 内的直接子盒子，产出 (type, abs_start, abs_end)。"""
    p = start
    while p + 8 <= end:
        size = int.from_bytes(data[p:p + 4], "big")
        typ = data[p + 4:p + 8]
        if size < 8 or p + size > end:
            break
        yield typ, p, p + size
        p += size


def build_udta_xyz_atom(iso):
    """构造华为同款原子：``[size] '©xyz' 00 12 15 c7 "<iso>" 00``"""
    payload = HUAWEI_PREFIX + iso.encode("ascii") + b"\x00"
    return struct.pack(">I", 8 + len(payload)) + XYZ_ATOM + payload


def _patch_chunk_offsets(data, moov_s, moov_e, delta, insert_at):
    """moov 内所有 stco/co64 的条目：文件偏移 > insert_at 的 += delta。"""

    def rec(s, e):
        p = s
        while p + 8 <= e:
            size = int.from_bytes(data[p:p + 4], "big")
            typ = bytes(data[p + 4:p + 8])
            if size < 8 or p + size > e:
                break
            if typ in (b"stco", b"co64"):
                n = int.from_bytes(data[p + 12:p + 16], "big")
                w = 4 if typ == b"stco" else 8
                for i in range(n):
                    off_pos = p + 16 + i * w
                    off = int.from_bytes(data[off_pos:off_pos + w], "big")
                    if off > insert_at:
                        data[off_pos:off_pos + w] = (off + delta).to_bytes(w, "big")
            elif typ in (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"):
                rec(p + 8, p + size)
            p += size

    rec(moov_s, moov_e)


def add_udta_xyz(data, iso):
    """给 MP4/MOV 加华为同款 udta ©xyz 原子（视频流字节不动，仅调整 moov）。"""
    buf = bytearray(data)
    moov = None
    for typ, s, e in walk_boxes(buf, 0, len(buf)):
        if typ == b"moov":
            moov = (s, e)
            break
    if moov is None:
        raise ValueError("不是有效的 MP4/MOV：找不到 moov 盒子")
    moov_s, moov_e = moov
    atom = build_udta_xyz_atom(iso)
    udta = None
    for typ, s, e in walk_boxes(buf, moov_s + 8, moov_e):
        if typ == b"udta":
            udta = (s, e)
            break
    if udta:
        s, e = udta
        insert_at = e
        delta = len(atom)
        buf[s:e] = (int.from_bytes(buf[s:s + 4], "big") + delta).to_bytes(4, "big") \
            + buf[s + 4:e] + atom
    else:
        insert_at = moov_e
        new_udta = struct.pack(">I", 8 + len(atom)) + b"udta" + atom
        delta = len(new_udta)
        buf[moov_e:moov_e] = new_udta
    buf[moov_s:moov_s + 4] = (int.from_bytes(buf[moov_s:moov_s + 4], "big") + delta) \
        .to_bytes(4, "big")
    new_moov_e = moov_s + int.from_bytes(buf[moov_s:moov_s + 4], "big")
    _patch_chunk_offsets(buf, moov_s, new_moov_e, delta, insert_at)
    return bytes(buf)


def fix_file(ffmpeg, src):
    """给缺 udta 式 ©xyz 的视频补写位置标签（流复制 + 字节手术，零转码）。

    返回 (result, detail)：result 为 "fixed" / "skip-xyz" / "skip-none" /
    "fail"；修复失败抛 RuntimeError。
    """
    src = Path(src)
    status, iso = classify(src)
    if status != "fix":
        return status, iso
    tmp = src.with_name("." + src.name + ".gpsfix" + src.suffix)
    if tmp.exists():
        tmp.unlink()
    mtime = src.stat().st_mtime
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
            "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
            "-map_metadata", "0",
            "-movflags", "+use_metadata_tags+faststart", str(tmp)]
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise RuntimeError("ffmpeg 失败: " + r.stderr.decode("utf-8", "replace")[:400])
    try:
        new = add_udta_xyz(tmp.read_bytes(), iso)
    except ValueError as e:
        tmp.unlink()
        raise RuntimeError("字节手术失败: %s" % e)
    if not has_udta_xyz(new) or iso.encode("ascii") not in new:
        tmp.unlink()
        raise RuntimeError("输出缺少华为同款 udta ©xyz 原子，已放弃替换原文件")
    tmp.write_bytes(new)
    os.replace(tmp, src)
    os.utime(src, (mtime, mtime))
    return "fixed", iso


def _collect_videos(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.startswith("_"):
                continue
            if name.lower().endswith(VIDEO_EXTS):
                out.append(os.path.join(dirpath, name))
    return out


def main():
    ap = argparse.ArgumentParser(description="视频位置信息桥接（苹果私有标签/ilst → 华为同款 udta ©xyz）")
    ap.add_argument("--root", required=True, help="视频所在目录（递归）")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg 可执行文件或 PATH 名")
    ap.add_argument("--dry-run", action="store_true", help="只盘点不写文件")
    ap.add_argument("--only", default=None, help="只处理路径中包含该子串的文件")
    ap.add_argument("--limit", type=int, default=0, help="最多修复 N 个（0 = 不限；先试点建议 3）")
    ap.add_argument("--report", default=None, help="可选：CSV 报告输出路径")
    args = ap.parse_args()

    videos = _collect_videos(args.root)
    if not videos:
        print("未找到任何视频文件（.mov/.mp4/.m4v）：目录不对或为空，判定失败。")
        return 1
    if args.only:
        videos = [v for v in videos if args.only in v]
        if not videos:
            print("--only 过滤后没有匹配的视频文件。")
            return 1

    remaining = args.limit if args.limit > 0 else None
    fixed = skipped_xyz = skipped_none = pending = failed = 0
    rows = []
    for i, v in enumerate(videos, 1):
        try:
            status, iso = classify(v)
        except OSError as e:
            status, iso = "fail", str(e)
        if status == "fix" and not args.dry_run and (remaining is None or remaining > 0):
            if remaining is not None:
                remaining -= 1
            try:
                _, iso = fix_file(args.ffmpeg, v)
                status = "fixed"
            except RuntimeError as e:
                status, iso = "fail", str(e)[:200]
        if status == "fixed":
            fixed += 1
        elif status == "skip-xyz":
            skipped_xyz += 1
        elif status == "skip-none":
            skipped_none += 1
        elif status == "fix":
            pending += 1
        else:
            failed += 1
        rows.append((v, status, iso or ""))
        tag = {"fixed": "已修复", "fix": "待修复", "skip-xyz": "已标准",
               "skip-none": "无位置", "fail": "失败"}.get(status, status)
        print("[%d/%d] %-6s %s" % (i, len(videos), tag, os.path.basename(v)))
        if status in ("fixed", "fix") and iso:
            print("        坐标 " + iso)

    mode = "盘点（--dry-run，未写文件）" if args.dry_run else "就地修复"
    print("-" * 60)
    print("%s：共 %d 个视频；已修复 %d；待修复 %d；已标准跳过 %d；无位置跳过 %d；失败 %d"
          % (mode, len(videos), fixed, pending, skipped_xyz, skipped_none, failed))
    if args.report:
        with open(args.report, "w", encoding="utf-8-sig") as f:
            f.write("path,status,iso6709\n")
            for path, status, iso in rows:
                f.write('"%s","%s","%s"\n' % (path, status, iso))
        print("报告已写入 " + args.report)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
