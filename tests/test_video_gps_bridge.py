# -*- coding: utf-8 -*-
"""video_gps_bridge 测试：合成 iPhone/华为风格视频，验证桥接行为。

已实测验证（真实设备）：
- ffmpeg ``-movflags +use_metadata_tags -metadata com.apple.quicktime.location.ISO6709=<值>``
  可写出苹果私有标签（模拟 iPhone 视频）；
- ffmpeg ``-metadata ©xyz=<值>`` 写的是 ilst 键值形式——**小米相册不读**；
- 小米相册只读**华为同款 udta 短原子**：``[size]'©xyz' 00 12 15 c7 "<ISO6709>" 00``。
"""
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

import video_gps_bridge as vgb

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "video_gps_bridge.py"
ISO = "+31.1234+121.5678/"
UTF8_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}


def run_ff(ffmpeg, args, check=True):
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error"] + args,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[:400])
    return r


def make_base(ffmpeg, out):
    """2 秒 testsrc2 合成视频（H.264 小尺寸）。"""
    run_ff(ffmpeg, ["-f", "lavfi", "-i", "testsrc2=size=64x64:rate=10", "-t", "2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)])
    return out


def make_apple(ffmpeg, base, out, value=ISO):
    """模拟 iPhone 视频：GPS 只写在苹果私有标签里。"""
    run_ff(ffmpeg, ["-i", str(base), "-c", "copy", "-movflags", "+use_metadata_tags",
                    "-metadata", "com.apple.quicktime.location.ISO6709=" + value,
                    str(out)])


def make_ilst_xyz(ffmpeg, base, out, value=ISO):
    """模拟仅有 ilst 键值 ©xyz 的文件（ffmpeg 写法，小米相册不读）。"""
    run_ff(ffmpeg, ["-i", str(base), "-c", "copy", "-movflags", "+use_metadata_tags",
                    "-metadata", "\u00a9xyz=" + value, str(out)])


def make_udta_xyz(ffmpeg, base, out, value=ISO):
    """模拟华为视频：带华为同款 udta ©xyz 原子。"""
    data = base.read_bytes()
    Path(out).write_bytes(vgb.add_udta_xyz(data, value))
    return Path(out)


def frame_count(ffmpeg, p):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(p),
                        "-map", "0:v:0", "-f", "null", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    m = re.search(rb"frame=\s*(\d+)", r.stderr)
    return int(m.group(1)) if m else -1


def stream_md5(ffmpeg, p):
    r = subprocess.run([ffmpeg, "-v", "error", "-i", str(p), "-map", "0:v:0",
                        "-c:v", "copy", "-f", "md5", "-"], capture_output=True)
    return r.stdout.decode("ascii", "replace").strip().split("=")[-1].strip()


def udta_children(p):
    """返回 moov 的直接子盒子里的 udta 载荷（不存在返回 None）。"""
    data = p.read_bytes()
    for typ, s, e in vgb.walk_boxes(data, 0, len(data)):
        if typ == b"moov":
            for t2, s2, e2 in vgb.walk_boxes(data, s + 8, e):
                if t2 == b"udta":
                    return data[s2 + 8:e2]
            return None
    return None


@pytest.fixture()
def base(ffmpeg_required, tmp_path):
    return make_base(ffmpeg_required, tmp_path / "base.mp4")


def test_classify_apple_mov(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple.mov"
    make_apple(ffmpeg_required, base, apple)
    status, iso = vgb.classify(apple)
    assert status == "fix"
    assert iso == ISO


def test_classify_udta_form_skips(ffmpeg_required, base, tmp_path):
    huawei = tmp_path / "huawei.mp4"
    make_udta_xyz(ffmpeg_required, base, huawei)
    status, iso = vgb.classify(huawei)
    assert status == "skip-xyz"
    assert iso is None


def test_classify_ilst_only_needs_fix(ffmpeg_required, base, tmp_path):
    ilst = tmp_path / "ilst_only.mp4"
    make_ilst_xyz(ffmpeg_required, base, ilst)
    status, iso = vgb.classify(ilst)
    assert status == "fix"
    assert iso == ISO


def test_classify_no_gps(base, tmp_path):
    status, iso = vgb.classify(base)
    assert status == "skip-none"


def test_has_udta_xyz_unit(base, tmp_path):
    # udta 式：©xyz 后紧跟 00 12 15 c7
    assert vgb.has_udta_xyz(vgb.build_udta_xyz_atom(ISO))
    # ilst 式（data 盒子头 00 00 00 14）不是 udta 式
    ilst_like = vgb.XYZ_ATOM + b"\x00\x00\x00\x14data\x00\x00\x00\x01\x00\x00" \
        + ISO.encode("ascii")
    assert not vgb.has_udta_xyz(ilst_like)


def test_extract_with_altitude(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple_alt.mov"
    make_apple(ffmpeg_required, base, apple, "+36.0668+120.4239+028.727/")
    status, iso = vgb.classify(apple)
    assert status == "fix"
    assert iso == "+36.0668+120.4239+028.727/"


def test_fix_writes_udta_xyz_keeps_video_and_mtime(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple.mov"
    make_apple(ffmpeg_required, base, apple)
    mtime_before = apple.stat().st_mtime
    md5_before = stream_md5(ffmpeg_required, apple)
    result, iso = vgb.fix_file(ffmpeg_required, apple)
    assert result == "fixed"
    assert iso == ISO
    data = apple.read_bytes()
    assert vgb.has_udta_xyz(data)              # 华为同款 udta 原子已写
    assert vgb.HUAWEI_PREFIX in data
    assert ISO.encode("ascii") in data
    assert vgb.APPLE_KEY in data               # 原苹果标签保留
    udta = udta_children(apple)
    assert udta is not None and vgb.XYZ_ATOM in udta and ISO.encode("ascii") in udta
    assert frame_count(ffmpeg_required, apple) >= 19      # 视频仍可解码
    assert stream_md5(ffmpeg_required, apple) == md5_before  # 视频流字节未动
    assert abs(apple.stat().st_mtime - mtime_before) < 0.001


def test_add_udta_xyz_adjusts_offsets_and_decodes(ffmpeg_required, base, tmp_path):
    new_data = vgb.add_udta_xyz(base.read_bytes(), ISO)
    out = tmp_path / "surgery.mp4"
    out.write_bytes(new_data)
    udta = udta_children(out)
    assert udta is not None
    assert vgb.XYZ_ATOM in udta and vgb.HUAWEI_PREFIX in udta
    assert ISO.encode("ascii") in udta
    # stco 偏移仍在文件范围内
    moov = None
    for typ, s, e in vgb.walk_boxes(new_data, 0, len(new_data)):
        if typ == b"moov":
            moov = (s, e)
    assert moov is not None
    ok = True
    for typ, s, e in vgb.walk_boxes(new_data, moov[0] + 8, moov[1]):
        if typ == b"stco":
            n = int.from_bytes(new_data[s + 12:s + 16], "big")
            for i in range(n):
                off = int.from_bytes(new_data[s + 16 + i * 4:s + 20 + i * 4], "big")
                if not (0 < off < len(new_data)):
                    ok = False
    assert ok
    assert stream_md5(ffmpeg_required, out) == stream_md5(ffmpeg_required, base)
    assert frame_count(ffmpeg_required, out) >= 19


def test_add_udta_xyz_creates_udta_when_missing(ffmpeg_required, base, tmp_path):
    # 先去掉原 udta（ffmpeg 会写 encoder 标签的 udta）
    data = bytearray(base.read_bytes())
    for typ, s, e in vgb.walk_boxes(data, 0, len(data)):
        if typ == b"moov":
            moov_s, moov_e = s, e
    del_pos = None
    for typ, s, e in vgb.walk_boxes(data, moov_s + 8, moov_e):
        if typ == b"udta":
            del_pos = (s, e)
            break
    assert del_pos is not None
    udta_s, udta_e = del_pos
    delta = udta_e - udta_s
    data[moov_s:moov_s + 4] = (int.from_bytes(data[moov_s:moov_s + 4], "big") - delta) \
        .to_bytes(4, "big")
    del data[udta_s:udta_e]
    # 补回 chunk 偏移（> udta_s 的 -= delta）
    def rec(s, e):
        p = s
        while p + 8 <= e:
            size = int.from_bytes(data[p:p + 4], "big")
            typ = bytes(data[p + 4:p + 8])
            if size < 8 or p + size > e:
                break
            if typ == b"stco":
                n = int.from_bytes(data[p + 12:p + 16], "big")
                for i in range(n):
                    pos = p + 16 + i * 4
                    off = int.from_bytes(data[pos:pos + 4], "big")
                    if off > udta_s:
                        data[pos:pos + 4] = (off - delta).to_bytes(4, "big")
            elif typ in (b"trak", b"mdia", b"minf", b"stbl"):
                rec(p + 8, p + size)
            p += size
    rec(moov_s + 8, moov_s + int.from_bytes(data[moov_s:moov_s + 4], "big"))
    stripped = tmp_path / "no_udta.mp4"
    stripped.write_bytes(bytes(data))
    assert udta_children(stripped) is None
    # 再手术：应新建 udta 盒子
    fixed = vgb.add_udta_xyz(stripped.read_bytes(), ISO)
    out = tmp_path / "re_udta.mp4"
    out.write_bytes(fixed)
    udta = udta_children(out)
    assert udta is not None and ISO.encode("ascii") in udta
    assert stream_md5(ffmpeg_required, out) == stream_md5(ffmpeg_required, base)
    assert frame_count(ffmpeg_required, out) >= 19


def test_fix_skips_udta_file_bytes_unchanged(ffmpeg_required, base, tmp_path):
    huawei = tmp_path / "huawei.mp4"
    make_udta_xyz(ffmpeg_required, base, huawei)
    before = huawei.read_bytes()
    result, _ = vgb.fix_file(ffmpeg_required, huawei)
    assert result == "skip-xyz"
    assert huawei.read_bytes() == before


def test_fix_skips_no_gps_bytes_unchanged(ffmpeg_required, base):
    before = base.read_bytes()
    result, _ = vgb.fix_file(ffmpeg_required, base)
    assert result == "skip-none"
    assert base.read_bytes() == before


def test_main_dry_run_reports_fixable_without_writing(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple.mov"
    make_apple(ffmpeg_required, base, apple)
    before = apple.read_bytes()
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--ffmpeg", ffmpeg_required, "--dry-run"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=UTF8_ENV)
    assert r.returncode == 0
    assert "待修复" in r.stdout.decode("utf-8", "replace")
    assert apple.read_bytes() == before


def test_main_empty_dir_exit_1(ffmpeg_required, tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--ffmpeg", ffmpeg_required],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=UTF8_ENV)
    assert r.returncode == 1
    assert "未找到任何视频文件" in r.stdout.decode("utf-8", "replace")
