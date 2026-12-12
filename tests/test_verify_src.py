# -*- coding: utf-8 -*-
"""verify_src 逻辑测试：0 字节文件被标记、ffmpeg 合成的正常 mov 通过。"""
import subprocess
import sys
from pathlib import Path

TOOLS = str(Path(__file__).resolve().parent.parent / "tools")
sys.path.insert(0, TOOLS)

import verify_src as vs  # noqa: E402


def test_zero_byte_jpg_flagged(tmp_path):
    bad = tmp_path / "zero.jpg"
    bad.write_bytes(b"")
    ok, why = vs.image_ok(str(bad), ".jpg")
    assert not ok
    assert why == "文件过短"


def test_bad_jpeg_header_flagged(tmp_path):
    bad = tmp_path / "fake.jpg"
    bad.write_bytes(b"GIF89a-not-a-jpeg-at-all")
    ok, why = vs.image_ok(str(bad), ".jpg")
    assert not ok
    assert why == "不是 JPEG 头"


def test_normal_mov_passes(ffmpeg_required, tmp_path):
    ffmpeg = ffmpeg_required
    mov = tmp_path / "ok.mov"
    subprocess.run(
        [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc2=s=64x64:r=30:d=1",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
         "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", str(mov)],
        check=True,
    )
    frames = vs.video_frames(ffmpeg, str(mov))
    dur = vs.video_duration(ffmpeg, str(mov))
    assert frames >= 20          # 30fps * 1s，应远高于 min-frames=20 阈值
    assert dur >= 1.0
