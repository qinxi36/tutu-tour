# -*- coding: utf-8 -*-
"""端到端回归（审计 T02）：rebuild_all 保留原名输出 → heic_exif batch 配对并真的注入 EXIF。

背景：
  rebuild_all.py 重建输出**保留原文件名**（IMG_0001.jpg，不带时间戳），但 heic_exif.py batch
  等工具历史上只按旧版"带时间戳"文件名正则建映射，导致 `heic_exif batch` 恒 ok=0 却退 0
  （看日志像"没东西可修"，实际是断链）。本用例固化修复后的契约：
  rebuild_all 原名输出 → heic_exif batch 找得到 → 目标 JPEG 真的被注入 HEIC 里的 EXIF。

关于 ffmpeg：
  ffmpeg 不带 HEIF/HEIC 解码器（CI 与本地实测），仓库也不放真实 HEIC 样本，测试里造不出
  可被 ffmpeg 解码的 HEIC。因此把 rebuild_all.heic_to_jpeg（真实实现只是调 ffmpeg 转 JPG）
  换成"写一个普通 JPEG"的桩；被测的是本次修复的**文件名配对链**与 EXIF 注入闭环。HEIC
  容器本身仍按真实布局构造（ftyp + meta(iinf/iloc) + Exif item），交给 heic_exif 的真实解析代码。
  本用例不依赖 ffmpeg，故不用 ffmpeg_required fixture。
"""
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOLS = str(REPO / "tools")
sys.path.insert(0, TOOLS)

import _common  # noqa: E402
import fix_orientation_from_old as fo  # noqa: E402
import heic_exif as hx  # noqa: E402
import rebuild_all as ra  # noqa: E402

# 最小可注入 JPEG（SOI + EOI）：rebuild_all 的 HEIC→JPEG 步骤用桩写出它
MINI_JPEG = b"\xff\xd8\xff\xd9"


def make_tiff(orientation=6):
    """最小 little-endian TIFF：IFD0 只含一个 Orientation(SHORT) 标签。"""
    ifd0 = 8
    buf = bytearray(b"II*\x00" + struct.pack("<I", ifd0))
    buf += struct.pack("<H", 1)                          # IFD0 条目数
    buf += struct.pack("<HHI", 0x0112, 3, 1)             # Orientation, SHORT, count=1
    buf += struct.pack("<H", orientation) + b"\x00\x00"  # 值 + 填充
    buf += struct.pack("<I", 0)                          # 无下一 IFD
    return bytes(buf)


def make_heic(tiff):
    """按真实 HEIF 布局造最小容器：ftyp + meta(iinf/infe + iloc) + Exif item。

    heic_exif.parse_meta 只解析 iinf/infe(item_type="Exif") 与 iloc(offset/length)，
    不需要可解码的 HEVC 图像数据。真实 iPhone HEIC 的 Exif item 布局 = [4 字节 tiff 偏移][TIFF]。
    """
    payload = struct.pack(">I", 4) + tiff
    ftyp = struct.pack(">I4s4sI4s4s", 24, b"ftyp", b"heic", 0, b"mif1", b"heic")

    # infe(fullbox v2)：item_id=1, protection=0, item_type="Exif", item_name=""
    infe_payload = b"\x02\x00\x00\x00" + struct.pack(">HH4s", 1, 0, b"Exif") + b"\x00"
    infe = struct.pack(">I4s", 8 + len(infe_payload), b"infe") + infe_payload
    # iinf(fullbox v0)：entry_count=1
    iinf_payload = b"\x00\x00\x00\x00" + struct.pack(">H", 1) + infe
    iinf = struct.pack(">I4s", 8 + len(iinf_payload), b"iinf") + iinf_payload

    # iloc(fullbox v0)：offset_size=4 / length_size=4 / base_offset_size=0
    iloc_box_len = 8 + 22          # box 头 8 + 定长 payload 22
    meta_len = 8 + 4 + len(iinf) + iloc_box_len
    exif_off = len(ftyp) + meta_len  # Exif item 在文件中的绝对偏移
    iloc_payload = (
        b"\x00\x00\x00\x00"        # version/flags
        + b"\x44\x00"              # offset_size=4, length_size=4, base_offset_size=0
        + struct.pack(">H", 1)     # item_count
        + struct.pack(">HH", 1, 0)  # item_id, data_reference_index
        + struct.pack(">H", 1)     # extent_count
        + struct.pack(">II", exif_off, len(payload))  # extent_offset / extent_length
    )
    iloc = struct.pack(">I4s", 8 + len(iloc_payload), b"iloc") + iloc_payload
    assert len(iloc) == iloc_box_len
    meta = (struct.pack(">I4s", 8 + 4 + len(iinf) + len(iloc), b"meta")
            + b"\x00\x00\x00\x00" + iinf + iloc)
    return ftyp + meta + payload


def test_extract_base_key_normalizes_new_and_old_naming():
    """rebuild_all 原名输出与旧时间戳命名都归一成同一个 base 键。"""
    assert _common.extract_base_key("IMG_0001.jpg") == "IMG_0001"
    assert _common.extract_base_key("IMG_0001.JPG") == "IMG_0001"
    # 旧命名：<前缀>_<YYYYMMDD>_<HHMMSS>_<真正的 base>.jpg
    assert _common.extract_base_key("IMG_0001_20240101_120000_IMG_0001.jpg") == "IMG_0001"
    assert _common.extract_base_key(str(Path("202401_a") / "IMG_0002.jpg")) == "IMG_0002"


def test_rebuild_original_name_then_heic_exif_batch(tmp_path, monkeypatch):
    """核心验收：rebuild_all 输出原名 JPEG → heic_exif batch 注入成功（ok>0）且 EXIF 真的变了。"""
    tiff = make_tiff(orientation=6)
    src = tmp_path / "master"
    build = tmp_path / "build"
    month = src / "202401_a"
    month.mkdir(parents=True)
    heic = month / "IMG_0001.HEIC"
    heic.write_bytes(make_heic(tiff))
    mtime = 1704100800  # 固定值，避免依赖本机时钟
    os.utime(heic, (mtime, mtime))

    # 桩：真实 heic_to_jpeg 只调 ffmpeg 转 JPG；本机 ffmpeg 无 HEIF 解码器，这里直接写普通 JPEG
    monkeypatch.setattr(ra, "heic_to_jpeg",
                        lambda ffmpeg, s, d: Path(d).write_bytes(MINI_JPEG))
    monkeypatch.setattr(sys, "argv", ["rebuild_all.py", "--src", str(src),
                                      "--out", str(build), "--ffmpeg", "ffmpeg-not-needed"])
    with pytest.raises(SystemExit) as ei:
        ra.main()
    assert ei.value.code == 0

    out_jpg = build / "202401_a" / "IMG_0001.jpg"
    assert out_jpg.is_file()
    assert out_jpg.stat().st_mtime == pytest.approx(mtime, abs=2)  # 约束 6：mtime = 拍摄时间
    assert not hx.has_exif(out_jpg.read_bytes())                    # 重建产物还没有 EXIF

    # 走真实 CLI（退出码 + 汇总行都是对外契约）
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "heic_exif.py"),
                        "batch", "--src-master", str(src), "--build", str(build)],
                       capture_output=True, env=env)
    out = r.stdout.decode("utf-8", "replace")
    assert r.returncode == 0, out
    m = re.search(r"注入 (\d+)", out)
    assert m is not None, out
    assert int(m.group(1)) >= 1, out            # 修复前恒为 0（原名 JPEG 配不上）
    assert "未找到对应 JPEG 0" in out            # 确实配到了，不是"没东西可修"

    injected = out_jpg.read_bytes()
    assert hx.has_exif(injected)
    # 1) mtime 必须仍是拍摄时间（heic_exif 覆写 JPEG 时保留 mtime；否则导入顺序会被打乱）
    assert out_jpg.stat().st_mtime == pytest.approx(mtime, abs=2)
    # 2) Orientation 必须被置 1（ffmpeg 已把旋转烘焙进像素；保留 6/8 会二次旋转）
    assert fo.tiff_orientation(fo.jpeg_exif_tiff(injected))[0] == 1
    expected_tiff, _ = hx.set_orientation(tiff, 1)
    assert fo.jpeg_exif_tiff(injected) == expected_tiff


def test_batch_keep_orientation_flag(tmp_path, monkeypatch):
    """--keep-orientation 时保留原片 Orientation（给确认像素未烘焙的场景用）。"""
    tiff = make_tiff(orientation=6)
    src = tmp_path / "master"
    build = tmp_path / "build"
    (src / "202401_a").mkdir(parents=True)
    (src / "202401_a" / "IMG_0001.HEIC").write_bytes(make_heic(tiff))
    (build / "202401_a").mkdir(parents=True)
    jpg = build / "202401_a" / "IMG_0001.jpg"
    jpg.write_bytes(MINI_JPEG)

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "heic_exif.py"),
                        "batch", "--src-master", str(src), "--build", str(build),
                        "--keep-orientation"],
                       capture_output=True, env=env)
    assert r.returncode == 0
    assert fo.tiff_orientation(fo.jpeg_exif_tiff(jpg.read_bytes()))[0] == 6
