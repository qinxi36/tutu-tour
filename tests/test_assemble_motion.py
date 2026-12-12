# -*- coding: utf-8 -*-
"""装配工具闭环测试：最小 JPEG + ffmpeg 合成视频 -> assemble -> verify_all 校验。

不依赖任何真实照片；JPEG 用 Pillow 现场生成（Pillow 缺失时退回内嵌 base64 常量）。
"""
import base64
import io
import re
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = str(Path(__file__).resolve().parent.parent / "tools")
sys.path.insert(0, TOOLS)

import assemble_motion as am  # noqa: E402
import verify_all as va  # noqa: E402

# 兜底：1x1 红色 JPEG（Pillow 不可用时的替代品）
MINI_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
    "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAA"
    "AAAAAAAAAAAAAf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AVN//2Q=="
)


def make_jpeg():
    """生成 1x1 红色 JPEG 字节；优先 Pillow，缺失时用内嵌常量。"""
    try:
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (1, 1), (200, 30, 30)).save(buf, "JPEG", quality=90)
        return buf.getvalue()
    except ImportError:
        return base64.b64decode(MINI_JPEG_B64)


def has_libx265(ffmpeg):
    r = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True)
    return b"libx265" in (r.stdout or r.stderr)


def make_h264_mp4(ffmpeg, path, seconds=1):
    """ffmpeg testsrc2 合成 1 秒 H.264 + AAC 的 mp4。"""
    subprocess.run(
        [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc2=s=64x64:r=30:d=%d" % seconds,
         "-f", "lavfi", "-i", "sine=frequency=440:duration=%d" % seconds,
         "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", str(path)],
        check=True,
    )


def test_assemble_then_verify_all(ffmpeg_required, tmp_path):
    """合成 JPEG + 视频 -> assemble（H.264 自动转 HEVC）-> verify_all.probe 校验通过。"""
    ffmpeg = ffmpeg_required
    if not has_libx265(ffmpeg):
        pytest.skip("ffmpeg 未编译 libx265，COPY 模式无法转 HEVC")

    jpeg_path = tmp_path / "cover.jpg"
    jpeg_path.write_bytes(make_jpeg())
    video_path = tmp_path / "clip.mp4"
    make_h264_mp4(ffmpeg, video_path)
    out_path = tmp_path / "motion.jpg"

    size, vlen = am.assemble(ffmpeg, str(jpeg_path), str(video_path), str(out_path),
                             variant="V1", mode="COPY", time_us="500000")
    data = out_path.read_bytes()
    assert size == len(data)

    # 输出以 JPEG SOI 开头
    assert data[:2] == b"\xff\xd8"
    # XMP 含 MicroVideoOffset
    head = data[:200000].decode("utf-8", "replace")
    m = re.search(r'MicroVideoOffset="(\d+)"', head)
    assert m is not None
    offset = int(m.group(1))

    # offset 值 == 视频字节数；视频区段（文件尾部追加的 MP4）以 ftyp box 开头
    assert offset == vlen
    voff = size - vlen
    assert voff > 0
    assert data[voff + 4:voff + 8] == b"ftyp"

    # 用 verify_all 的核心函数对产物校验：HEVC、帧数、时长
    codec, dur, frames = va.probe(ffmpeg, data[voff:])
    assert codec.lower() == "hevc"
    assert frames >= 15
    assert dur >= 1.0


def test_assemble_raw_mode_no_ffmpeg(tmp_path):
    """RAW 模式不调用 ffmpeg：直接把视频字节追加在 JPEG 之后。"""
    jpeg_path = tmp_path / "cover.jpg"
    jpeg_path.write_bytes(make_jpeg())
    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"x" * 64)

    out_path = tmp_path / "raw.jpg"
    size, vlen = am.assemble("ffmpeg-does-not-exist", str(jpeg_path), str(video_path),
                             str(out_path), variant="V1", mode="RAW")
    data = out_path.read_bytes()
    assert data[:2] == b"\xff\xd8"
    assert b"MicroVideoOffset" in data[:200000]
    assert vlen == 76
    assert data[-76:] == video_path.read_bytes()
