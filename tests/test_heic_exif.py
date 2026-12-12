# -*- coding: utf-8 -*-
"""heic_exif 核心函数测试：手工构造最小 TIFF / JPEG，不依赖真实 HEIC 文件。"""
import struct
import sys
from pathlib import Path

TOOLS = str(Path(__file__).resolve().parent.parent / "tools")
sys.path.insert(0, TOOLS)

import heic_exif as hx  # noqa: E402


def make_tiff(orientation=6):
    """最小 little-endian TIFF：IFD0 只含一个 Orientation(SHORT) 标签。"""
    ifd0 = 8
    buf = bytearray(b"II*\x00" + struct.pack("<I", ifd0))
    buf += struct.pack("<H", 1)                      # IFD0 条目数
    buf += struct.pack("<HHI", 0x0112, 3, 1)         # Orientation, SHORT, count=1
    buf += struct.pack("<H", orientation) + b"\x00\x00"  # 值 6（2 字节）+ 填充
    buf += struct.pack("<I", 0)                      # 无下一 IFD
    return bytes(buf)


def test_make_exif_segment():
    seg = hx.make_exif_segment(make_tiff())
    assert seg[:2] == b"\xff\xe1"
    assert seg[4:10] == b"Exif\x00\x00"
    # 段长 = 2(长度字段) + 6(Exif\0\0) + len(tiff) + 2(标记)
    assert len(seg) == 2 + 2 + 6 + len(make_tiff())


def test_inject_and_has_exif_roundtrip():
    tiff = make_tiff()
    jpg = b"\xff\xd8\xff\xd9"                        # 最小 JPEG（SOI+EOI）
    assert not hx.has_exif(jpg)
    out = hx.inject(jpg, tiff)
    assert hx.has_exif(out)
    # 注入 = SOI 后插 Exif 段，原字节完全保留
    assert out == jpg[:2] + hx.make_exif_segment(tiff) + jpg[2:]


def test_inject_preserves_other_segments():
    """注入只影响 Exif 段：无 Exif 的 JPEG 注入后，原有 APP0 段与 EOI 原样保留。"""
    tiff = make_tiff()
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    jpg = b"\xff\xd8" + app0 + b"\xff\xd9"
    out = hx.inject(jpg, tiff)
    assert hx.has_exif(out)
    assert app0 in out
    assert out.endswith(b"\xff\xd9")
    assert out[:2] == b"\xff\xd8"


def test_inject_replaces_existing_exif():
    """已有 Exif 段的 JPEG：注入时旧段被删除、新段插回 SOI 之后，其它段保留，且只有一个 Exif 段。"""
    tiff_old = make_tiff(orientation=8)
    tiff_new = make_tiff(orientation=1)
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    jpg = hx.inject(b"\xff\xd8" + app0 + b"\xff\xd9", tiff_old)  # 先造一个带旧 Exif 的 JPEG
    assert hx.has_exif(jpg)
    out = hx.inject(jpg, tiff_new)
    assert out[:2] == b"\xff\xd8"
    # 新 TIFF 在 Exif 段内、旧 TIFF 不在
    assert tiff_new in out
    assert tiff_old not in out
    # 其余段（APP0）保留，且全文件只有一个 Exif 段
    assert app0 in out
    assert out.count(b"Exif\x00\x00") == 1
    assert out.endswith(b"\xff\xd9")
