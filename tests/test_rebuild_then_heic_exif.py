# -*- coding: utf-8 -*-
"""端到端回归（审计 T02 + HEIC 策略调整）：rebuild_all 原名输出 → heic_exif batch 配对注入。

背景与契约：
1. `rebuild_all.py` 重建输出**保留原文件名**（IMG_0001.jpg，不带时间戳）——历史上 heic_exif 等工具
   只按旧版"带时间戳"文件名正则建映射，导致 `heic_exif batch` 恒 ok=0 却退 0（断链）。
2. v1.2.x 起 HEIC 策略：**只有动图（实况）封面必须转 JPEG**（小米动图格式是 JPEG+XMP+MP4）；
   **静态 HEIC 照片原样保留**（小米系统相册能直接显示，保留可省一次重编码、EXIF/GPS 原样）。

关于 ffmpeg：
  本机/CI 的 ffmpeg 不带 HEIF 解码器，测试里造不出可被 ffmpeg 解码的 HEIC。因此把
  rebuild_all.heic_to_jpeg（真实实现只是调 ffmpeg 转 JPG）换成"写一个普通 JPEG"的桩；
  被测的是**配对链**（原名匹配）与 **EXIF 注入闭环**。HEIC 容器本身仍按真实布局构造，
  交给 heic_exif 的真实解析代码。动图装配路径需要真实 ffmpeg（probe/帧数），用 ffmpeg_required。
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
    """按真实 HEIF 布局造最小容器：ftyp + meta(iinf/infe + iloc) + Exif item。"""
    payload = struct.pack(">I", 4) + tiff
    ftyp = struct.pack(">I4s4sI4s4s", 24, b"ftyp", b"heic", 0, b"mif1", b"heic")

    infe_payload = b"\x02\x00\x00\x00" + struct.pack(">HH4s", 1, 0, b"Exif") + b"\x00"
    infe = struct.pack(">I4s", 8 + len(infe_payload), b"infe") + infe_payload
    iinf_payload = b"\x00\x00\x00\x00" + struct.pack(">H", 1) + infe
    iinf = struct.pack(">I4s", 8 + len(iinf_payload), b"iinf") + iinf_payload

    iloc_box_len = 8 + 22
    meta_len = 8 + 4 + len(iinf) + iloc_box_len
    exif_off = len(ftyp) + meta_len
    iloc_payload = (
        b"\x00\x00\x00\x00"
        + b"\x44\x00"
        + struct.pack(">H", 1)
        + struct.pack(">HH", 1, 0)
        + struct.pack(">H", 1)
        + struct.pack(">II", exif_off, len(payload))
    )
    iloc = struct.pack(">I4s", 8 + len(iloc_payload), b"iloc") + iloc_payload
    assert len(iloc) == iloc_box_len
    meta = (struct.pack(">I4s", 8 + 4 + len(iinf) + len(iloc), b"meta")
            + b"\x00\x00\x00\x00" + iinf + iloc)
    return ftyp + meta + payload


def make_mov(ffmpeg, out, seconds=2):
    """合成一段 HEVC 实况视频（≥15 帧，满足动图装配要求）。"""
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                        "-f", "lavfi", "-i", "testsrc2=size=64x64:rate=10",
                        "-t", str(seconds), "-c:v", "libx265", "-pix_fmt", "yuv420p",
                        "-tag:v", "hvc1", "-an", str(out)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        pytest.skip("ffmpeg 不支持 libx265：" + r.stderr.decode("utf-8", "replace")[:200])
    return Path(out)


def test_extract_base_key_normalizes_new_and_old_naming():
    """rebuild_all 原名输出与旧时间戳命名都归一成同一个 base 键。"""
    assert _common.extract_base_key("IMG_0001.jpg") == "IMG_0001"
    assert _common.extract_base_key("IMG_0001.JPG") == "IMG_0001"
    assert _common.extract_base_key("IMG_0001_20240101_120000_IMG_0001.jpg") == "IMG_0001"
    assert _common.extract_base_key(str(Path("202401_a") / "IMG_0002.jpg")) == "IMG_0002"


def test_static_heic_is_kept_as_is(tmp_path, monkeypatch):
    """静态 HEIC 照片原样保留（不转 JPEG）：字节一致、文件名/扩展名不变、mtime = 拍摄时间。"""
    tiff = make_tiff(orientation=6)
    src = tmp_path / "master"
    build = tmp_path / "build"
    (src / "202401_a").mkdir(parents=True)
    heic = src / "202401_a" / "IMG_0001.HEIC"
    original = make_heic(tiff)
    heic.write_bytes(original)
    mtime = 1704100800
    os.utime(heic, (mtime, mtime))

    monkeypatch.setattr(sys, "argv", ["rebuild_all.py", "--src", str(src),
                                      "--out", str(build), "--ffmpeg", "ffmpeg-not-needed"])
    with pytest.raises(SystemExit) as ei:
        ra.main()
    assert ei.value.code == 0

    out_dir = build / "202401_a"
    # 文件名与扩展名必须**逐字符**保留（含大小写）——Linux/CI 区分大小写，这里显式断言实际文件名
    assert [p.name for p in out_dir.iterdir()] == ["IMG_0001.HEIC"]
    assert not (out_dir / "IMG_0001.jpg").exists()          # 不再生成 JPEG
    out = out_dir / "IMG_0001.HEIC"
    assert out.is_file() and out.read_bytes() == original    # 原样复制、零重编码
    assert out.stat().st_mtime == pytest.approx(mtime, abs=2)

    # heic_exif batch 此时无事可做：没有对应 JPEG，跑完退出码仍为 0（不制造假绿/假红）
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "heic_exif.py"),
                        "batch", "--src-master", str(src), "--build", str(build)],
                       capture_output=True, env=env)
    assert r.returncode == 0
    assert "注入 0" in r.stdout.decode("utf-8", "replace")


def test_motion_cover_heic_converted_and_exif_injected(tmp_path, monkeypatch, ffmpeg_required):
    """动图（HEIC 封面 + MOV）：封面必须转 JPEG → heic_exif batch 注入 EXIF（mtime 保留、Orientation=1）。"""
    tiff = make_tiff(orientation=6)
    src = tmp_path / "master"
    build = tmp_path / "build"
    month = src / "202401_a"
    month.mkdir(parents=True)
    heic = month / "IMG_0001.HEIC"
    heic.write_bytes(make_heic(tiff))
    mov = make_mov(ffmpeg_required, month / "IMG_0001.MOV")
    mtime = 1704100800
    for p in (heic, mov):
        os.utime(p, (mtime, mtime))

    # 桩：ffmpeg 无 HEIF 解码器，封面转换直接产出最小 JPEG
    monkeypatch.setattr(ra, "heic_to_jpeg",
                        lambda ffmpeg, s, d: Path(d).write_bytes(MINI_JPEG))
    monkeypatch.setattr(sys, "argv", ["rebuild_all.py", "--src", str(src),
                                      "--out", str(build), "--ffmpeg", ffmpeg_required])
    with pytest.raises(SystemExit) as ei:
        ra.main()
    assert ei.value.code == 0

    out_jpg = build / "202401_a" / "IMG_0001.jpg"
    assert out_jpg.is_file()
    assert b"MicroVideoOffset" in out_jpg.read_bytes()[:200000]   # 装配成动图
    assert out_jpg.stat().st_mtime == pytest.approx(mtime, abs=2)
    assert not hx.has_exif(out_jpg.read_bytes())

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "heic_exif.py"),
                        "batch", "--src-master", str(src), "--build", str(build)],
                       capture_output=True, env=env)
    out = r.stdout.decode("utf-8", "replace")
    assert r.returncode == 0, out
    m = re.search(r"注入 (\d+)", out)
    assert m is not None and int(m.group(1)) >= 1, out
    assert "未找到对应 JPEG 0" in out
    injected = out_jpg.read_bytes()
    assert hx.has_exif(injected)
    assert out_jpg.stat().st_mtime == pytest.approx(mtime, abs=2)   # 注入后 mtime 不变
    assert fo.tiff_orientation(fo.jpeg_exif_tiff(injected))[0] == 1  # Orientation 置 1

def test_batch_keep_orientation_flag(tmp_path):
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
