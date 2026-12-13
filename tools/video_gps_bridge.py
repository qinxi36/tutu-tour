#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""视频位置信息桥接（iPhone 私有标签 / ilst 键值 → 安卓通用 udta 原子）

背景（真实设备验证）：
- iPhone 视频把 GPS 写在苹果私有标签 ``com.apple.quicktime.location.ISO6709`` 里；
- 通用标签 ``©xyz`` 有两种写法：
  ① ilst 键值形式（ffmpeg ``-metadata ©xyz=...`` 写出的那种）——**小米相册不读**；
  ② 老式 udta 短原子（安卓相机（AOSP MediaMuxer / 华为、小米等）写的就是这种）——**小米相册只认这种**：
     ``[size] '©xyz' <len:2> 15 c7 "<ISO6709>" 00``（udta 的直接子原子），
     其中 ``len`` 是 ISO 6709 字符串的字节数：只经纬度 = 18，带海拔 = 26。
     历史版本把 len 写死成 18，实测小米相册对长度头偏宽容（45 个长度头不符的
     文件仍正常显示位置），但本工具按规范写真实长度。
- 实测：两种写法并存于同一文件时相册也能显示位置；与扩展名（.mov/.mp4）无关；
  相册直接读文件，MediaStore 的 latitude/longitude 字段为空不影响显示。

本工具对目录内的视频（.mov/.mp4/.m4v，大小写不敏感）逐个分类处理：

- 已有 udta 式 ``©xyz``     → 已标准，跳过（字节完全不动，幂等）；
- 有苹果私有标签或 ilst 式 ``©xyz``、无 udta 式 → 读坐标，用 ffmpeg **流复制**
  重封装（-c copy，画面零转码），再做**字节手术**写入安卓通用 udta 原子；
- 两者皆无                 → 源头本身没有位置信息，跳过。

实现要点（v1.2.0 加固）：
- 只解析顶层 ``moov`` 盒子，绝不扫 ``mdat``（旧版全文件扫会撞上视频载荷里的
  随机字节误报，实测踩过 3 例）；
- box 遍历支持 ``size == 1``（64 位扩展长度）与 ``size == 0``（至文件尾），
  4GB 以上 4K 视频不再是坑；
- 写回是流式的：只有 ``moov`` 进内存，``mdat`` 按块拷贝到临时文件后原子替换，
  峰值内存与文件大小无关（旧版整文件读入 + 2 次拷贝 ≈ 3× 文件大小）；
- 接受"长度头写错的 udta ©xyz"（以第一个 ``\x00`` 截断后按 ISO 6709 校验），
  旧版本自己写过的文件也能正确判为"已标准"，不会二次重封装。

用法：
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg>
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --dry-run   # 只盘点不写
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --limit 3   # 先修 3 个
    python video_gps_bridge.py --root <dir> --ffmpeg <ffmpeg> --only 2023 # 只处理路径含 2023 的

退出码：0 = 正常（无失败）；1 = 存在修复/解析失败，或未找到任何视频文件。
"""
import argparse
import csv
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

APPLE_KEY = b"com.apple.quicktime.location.ISO6709"
XYZ_ATOM = b"\xa9xyz"
# QuickTime udta ©xyz 的语言码：5-bit 压缩 ISO-639-2 "eng" = 0x15C7
LANGUAGE_ENG = 0x15C7
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
# ISO 6709：组1=纬度，组2=经度，组3=可选海拔，结尾可选 "/"
ISO6709_RE = re.compile(
    rb"([+-]\d{1,3}(?:\.\d+)?)([+-]\d{1,3}(?:\.\d+)?)([+-]\d+(?:\.\d+)?)?/?")
CHUNK = 4 * 1024 * 1024
# 已知的字节手术临时文件后缀（崩溃残留会被 _collect_videos 跳过，这里负责清理）
TMP_SUFFIXES = (".gpsfix", ".gpsfinal")
CONTAINER_TYPES = (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf")


# ---------------- ISO BMFF 盒子遍历 ----------------

def iter_boxes(buf, start, end):
    """迭代 [start,end) 内的直接子盒子，产出 (type, abs_start, abs_end, header_size)。

    完整支持 ISO BMFF 的三种长度编码：
    - size >= 8          → 普通 32 位长度，header 8 字节；
    - size == 1          → 64 位扩展长度（紧跟 8 字节大端），header 16 字节；
    - size == 0          → 盒子一直延伸到父容器末尾。
    遇到明显越界/非法长度立即停止迭代（不抛异常，便于对可疑文件做降级处理）。
    """
    p = start
    while p + 8 <= end:
        size = int.from_bytes(buf[p:p + 4], "big")
        typ = bytes(buf[p + 4:p + 8])
        hdr = 8
        if size == 1:
            if p + 16 > end:
                break
            size = int.from_bytes(buf[p + 8:p + 16], "big")
            hdr = 16
        elif size == 0:
            size = end - p
        if size < hdr or p + size > end:
            break
        yield typ, p, p + size, hdr
        p += size


def walk_boxes(buf, start, end):
    """兼容旧接口：产出 (type, abs_start, abs_end)。内部实现走 iter_boxes。"""
    for typ, s, e, _hdr in iter_boxes(buf, start, end):
        yield typ, s, e


def _bump_size(buf, box_start, header_size, delta):
    """把 box 的 size 字段加上 delta（支持 8 字节头与 64 位扩展长度头）。

    ``size == 0`` 表示"盒子一直到文件尾"，不能被加 delta 改成有限长度（会截断 moov），
    这种盒子保持原样。
    """
    if header_size == 8:
        old = int.from_bytes(buf[box_start:box_start + 4], "big")
        if old == 0:
            return
        buf[box_start:box_start + 4] = (old + delta).to_bytes(4, "big")
    else:
        old = int.from_bytes(buf[box_start + 8:box_start + 16], "big")
        if old == 0:
            return
        buf[box_start + 8:box_start + 16] = (old + delta).to_bytes(8, "big")


# ---------------- ISO 6709 解析 ----------------

def _validate_iso(raw):
    """把字节文本校验成合法 ISO 6709（纬度/经度范围检查）；非法返回 None。"""
    if not raw:
        return None
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        return None
    m = ISO6709_RE.fullmatch(raw)
    if not m:
        return None
    try:
        lat, lon = float(m.group(1)), float(m.group(2))
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return text


def _xyz_text_at(buf, pos, limit=None):
    """``pos`` 处紧跟 ©xyz 载荷（len:2 + lang:2 + text[+\\x00]）时返回 ISO 6709 文本。

    不信任长度头（历史版本写死 18，带海拔坐标会有 8 字节缺口），改为以第一个
    ``\\x00`` 截断后整体校验；这样"长度头写错但正文完整"的文件也能被正确识别。
    ``limit`` 给出原子末尾时不会越界读到下一个兄弟原子——安卓原生样本有的**不带**
    结尾 ``\\x00``（原子尺寸 30 而不是 31），只能靠原子边界兜底。
    """
    end = len(buf) if limit is None else min(len(buf), limit)
    if pos + 4 > end:
        return None
    raw = bytes(buf[pos + 4:min(end, pos + 4 + 96)])
    nul = raw.find(b"\x00")
    if nul >= 0:
        raw = raw[:nul]
    return _validate_iso(raw)


def has_udta_xyz(data):
    """给定字节中是否存在安卓通用 udta 式 ©xyz（小米相册只认这种）。

    逐个 ``©xyz`` 出现位置往前读 4 字节的原子尺寸，据此限定解析窗口——安卓原生
    样本有的不带结尾 ``\\x00``，只能靠原子边界判断正文到哪里结束。
    """
    start = 0
    while True:
        i = data.find(XYZ_ATOM, start)
        if i < 0:
            return False
        limit = None
        if i >= 4:
            atom_start = i - 4
            size = int.from_bytes(data[atom_start:i], "big")
            if 8 <= size and atom_start + size <= len(data):
                limit = atom_start + size
        if _xyz_text_at(data, i + len(XYZ_ATOM), limit):
            return True
        start = i + len(XYZ_ATOM)


def _moov_header_size(moov):
    """顶层 box 的长度编码：size == 1 表示 64 位扩展长度（头 16 字节）。"""
    return 16 if len(moov) >= 8 and int.from_bytes(moov[0:4], "big") == 1 else 8


def _udta_xyz_iso(moov):
    """解析 moov -> udta -> ©xyz，返回 ISO 6709 文本；没有则 None。"""
    for typ, s, e, hdr in iter_boxes(moov, _moov_header_size(moov), len(moov)):
        if typ != b"udta":
            continue
        for t2, s2, e2, h2 in iter_boxes(moov, s + hdr, e):
            if t2 != XYZ_ATOM:
                continue
            iso = _xyz_text_at(moov, s2 + h2, e2)
            if iso:
                return iso
    return None


def _extract_iso6709(moov):
    """从苹果私有标签或 ilst 式 ©xyz 中读取坐标文本；失败返回 None。

    只在 moov 内搜索（moov 体积小、结构确定），不会碰到 mdat 的随机字节。
    """
    for key in (APPLE_KEY, XYZ_ATOM):
        start = 0
        while True:
            i = moov.find(key, start)
            if i < 0:
                break
            j = i + len(key)
            m = ISO6709_RE.search(moov[j:j + 512])
            if m:
                iso = _validate_iso(m.group(0))
                if iso:
                    return iso
            start = j
    # 兜底：data 原子头附近的坐标（部分工具的写法差异）
    for m in ISO6709_RE.finditer(moov):
        if b"data" in moov[max(0, m.start() - 24):m.start()]:
            iso = _validate_iso(m.group(0))
            if iso:
                return iso
    return None


# ---------------- 读取 moov ----------------

def _read_moov(path):
    """只读出顶层 moov 盒子，返回 (文件内绝对偏移, moov 字节)；失败抛 ValueError。

    通过 seek 跳读顶层盒子头，不把 mdat 读进内存。
    """
    total = os.path.getsize(path)
    with open(path, "rb") as f:
        pos = 0
        while pos + 8 <= total:
            f.seek(pos)
            head = f.read(16)
            if len(head) < 8:
                break
            size = int.from_bytes(head[0:4], "big")
            typ = head[4:8]
            if size == 1:
                if len(head) < 16:
                    break
                size = int.from_bytes(head[8:16], "big")
            elif size == 0:
                size = total - pos
            if size < 8 or pos + size > total:
                break
            if typ == b"moov":
                f.seek(pos)
                return pos, f.read(size)
            pos += size
    raise ValueError("不是有效的 MP4/MOV：找不到 moov 盒子")


# ---------------- 字节手术：写入安卓通用 udta ©xyz 原子 ----------------

def build_udta_xyz_atom(iso):
    """构造安卓通用原子：``[size] '©xyz' <len:2> 15 c7 "<iso>" 00``。

    ``len`` 动态取 ISO 6709 字符串的字节数（只经纬度 18，带海拔 26），
    末尾 ``\\x00`` 按 QuickTime 惯例不长度里（真实华为样本即如此）。
    """
    raw = iso.encode("ascii")
    payload = struct.pack(">HH", len(raw), LANGUAGE_ENG) + raw + b"\x00"
    return struct.pack(">I", 8 + len(payload)) + XYZ_ATOM + payload


def _patch_chunk_offsets(buf, start, end, delta, insert_at):
    """把 [start,end) 内所有 stco/co64 条目：文件偏移 > insert_at 的 += delta。"""
    for typ, s, e, hdr in iter_boxes(buf, start, end):
        if typ in (b"stco", b"co64"):
            n = int.from_bytes(buf[s + hdr + 4:s + hdr + 8], "big")
            width = 4 if typ == b"stco" else 8
            base = s + hdr + 8
            for i in range(n):
                p = base + i * width
                if p + width > len(buf):
                    break
                off = int.from_bytes(buf[p:p + width], "big")
                if off > insert_at:
                    buf[p:p + width] = (off + delta).to_bytes(width, "big")
        elif typ in CONTAINER_TYPES:
            _patch_chunk_offsets(buf, s + hdr, e, delta, insert_at)


def _moov_with_udta(moov, iso):
    """在 moov 里插入 udta ©xyz，返回 (新 moov 字节, 插入点在 moov 内的相对偏移)。"""
    atom = build_udta_xyz_atom(iso)
    buf = bytearray(moov)
    moov_hdr = _moov_header_size(buf)
    udta = None
    for typ, s, e, hdr in iter_boxes(buf, moov_hdr, len(buf)):
        if typ == b"udta":
            udta = (s, e, hdr)
            break
    if udta:
        s, e, hdr = udta
        insert_rel = e
        buf[insert_rel:insert_rel] = atom
        _bump_size(buf, s, hdr, len(atom))
        _bump_size(buf, 0, moov_hdr, len(atom))
    else:
        new_udta = struct.pack(">I", 8 + len(atom)) + b"udta" + atom
        insert_rel = len(buf)
        buf.extend(new_udta)
        _bump_size(buf, 0, moov_hdr, len(new_udta))
    return bytes(buf), insert_rel


def add_udta_xyz(data, iso):
    """给 MP4/MOV 字节流加安卓通用 udta ©xyz 原子（内存版，供测试与小文件用）。

    命令行路径走的是 ``inject_udta_file()`` 的流式实现，峰值内存与文件体积无关。
    """
    moov = None
    for typ, s, e, _hdr in iter_boxes(data, 0, len(data)):
        if typ == b"moov":
            moov = (s, e)
            break
    if moov is None:
        raise ValueError("不是有效的 MP4/MOV：找不到 moov 盒子")
    moov_s, moov_e = moov
    new_moov, insert_rel = _moov_with_udta(data[moov_s:moov_e], iso)
    delta = len(new_moov) - (moov_e - moov_s)
    patched = bytearray(new_moov)
    _patch_chunk_offsets(patched, 0, len(patched), delta, moov_s + insert_rel)
    return data[:moov_s] + bytes(patched) + data[moov_e:]


def _copy_range(fin, fout, start, end):
    """把 fin 的 [start,end) 区间按块拷到 fout（不整体进内存）。"""
    fin.seek(start)
    left = end - start
    while left > 0:
        block = fin.read(min(CHUNK, left))
        if not block:
            raise OSError("源文件在 %d 处意外结束" % (end - left))
        fout.write(block)
        left -= len(block)


def inject_udta_file(src, dst, iso):
    """把 src 的 moov 改写后写到 dst：只把 moov 读进内存，mdat 分块拷贝。"""
    moov_pos, moov = _read_moov(src)
    new_moov, insert_rel = _moov_with_udta(moov, iso)
    delta = len(new_moov) - len(moov)
    buf = bytearray(new_moov)
    _patch_chunk_offsets(buf, 0, len(buf), delta, moov_pos + insert_rel)
    total = os.path.getsize(src)
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        _copy_range(fin, fout, 0, moov_pos)
        fout.write(buf)
        _copy_range(fin, fout, moov_pos + len(moov), total)


# ---------------- 分类与修复 ----------------

def classify(path):
    """返回 (status, iso6709)。

    status:
      "skip-xyz"  → 已有 udta 式 ©xyz（小米相册可读），无需处理
      "skip-none" → 任何位置标签都没有（源头无位置信息）
      "fix"       → 有苹果私有标签或 ilst 式 ©xyz、无 udta 式；iso6709 为坐标
      "fail"      → 文件不是有效 MP4/MOV，或标签解析不出合法坐标
    """
    try:
        _pos, moov = _read_moov(path)
    except (OSError, ValueError):
        return "fail", None
    if _udta_xyz_iso(moov):
        return "skip-xyz", None
    if APPLE_KEY not in moov and XYZ_ATOM not in moov:
        return "skip-none", None
    iso = _extract_iso6709(moov)
    return ("fix", iso) if iso else ("fail", None)


def _temp_paths(src):
    """返回 (转封装临时文件, 手术输出临时文件)；文件名以点开头，不会被当成源视频。"""
    src = Path(src)
    return (src.with_name("." + src.name + TMP_SUFFIXES[0] + src.suffix),
            src.with_name("." + src.name + TMP_SUFFIXES[1] + src.suffix))


def _unlink_quiet(p):
    try:
        Path(p).unlink()
    except OSError:
        pass


def fix_file(ffmpeg, src):
    """给缺 udta 式 ©xyz 的视频补写位置标签（流复制 + 字节手术，零转码）。

    返回 (result, detail)：result 为 "fixed" / "skip-xyz" / "skip-none" /
    "fail"；修复失败抛 RuntimeError。
    """
    src = Path(src)
    status, iso = classify(src)
    if status != "fix":
        return status, iso
    tmp_remux, tmp_final = _temp_paths(src)
    _unlink_quiet(tmp_remux)
    _unlink_quiet(tmp_final)
    mtime = src.stat().st_mtime
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
            "-map", "0:v", "-map", "0:a?", "-map", "0:s?", "-map_chapters", "0",
            "-c", "copy", "-map_metadata", "0",
            "-movflags", "+use_metadata_tags+faststart", str(tmp_remux)]
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not tmp_remux.exists() or tmp_remux.stat().st_size == 0:
        _unlink_quiet(tmp_remux)
        raise RuntimeError("ffmpeg 失败: " + r.stderr.decode("utf-8", "replace")[:400])
    try:
        inject_udta_file(tmp_remux, tmp_final, iso)
        check, _ = classify(tmp_final)
        if check != "skip-xyz":
            raise RuntimeError("输出未通过 udta ©xyz 校验（status=%s），已放弃替换原文件"
                               % check)
    except (OSError, ValueError, RuntimeError) as e:
        _unlink_quiet(tmp_remux)
        _unlink_quiet(tmp_final)
        raise RuntimeError("字节手术失败: %s" % e)
    os.replace(str(tmp_final), str(src))
    _unlink_quiet(tmp_remux)
    os.utime(str(src), (mtime, mtime))
    return "fixed", iso


def _collect_videos(root):
    """递归收集待处理视频；跳过 ``_``/``.`` 开头的文件与目录（含手术临时文件）。"""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "_")))
        for name in sorted(filenames):
            if name.startswith(("_", ".")):
                continue
            if name.lower().endswith(VIDEO_EXTS):
                out.append(os.path.join(dirpath, name))
    return out


def main():
    ap = argparse.ArgumentParser(description="视频位置信息桥接（苹果私有标签/ilst → 安卓通用 udta ©xyz）")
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
        with open(args.report, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["path", "status", "iso6709"])
            writer.writerows(rows)
        print("报告已写入 " + args.report)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
