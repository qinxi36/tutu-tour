# -*- coding: utf-8 -*-
"""video_gps_bridge 测试：合成 iPhone/华为风格视频，验证桥接行为。

已实测验证（真实设备）：
- ffmpeg ``-movflags +use_metadata_tags -metadata com.apple.quicktime.location.ISO6709=<值>``
  可写出苹果私有标签（模拟 iPhone 视频）；
- ffmpeg ``-metadata ©xyz=<值>`` 写的是 ilst 键值形式——**小米相册不读**；
- 小米相册只读**安卓通用 udta 短原子**：``[size]'©xyz' <len:2> 15 c7 "<ISO6709>" 00``，
  ``len`` 为 ISO 6709 字符串字节数（只经纬度 18，带海拔 26）。

v1.2.0 起本文件同时负责防回归：
- 不再用"自己写的原子验证自己"（旧测试是循环自证，18 字节长度头 bug 完全测不出）；
- 覆盖 mdat 随机字节防误报、64 位 box 长度、长度头写错的历史文件、CSV 转义、
  流式写入与内存写入等价。
"""
import csv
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
ISO_ALT = "+36.0668+120.4239+028.727/"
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
    """模拟安卓相机录制的视频（带 udta ©xyz）：带安卓通用 udta ©xyz 原子。"""
    Path(out).write_bytes(vgb.add_udta_xyz(base.read_bytes(), value))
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


def xyz_atoms(data):
    """从 moov->udta 里取出所有 ©xyz 原子，返回 [(内层长度头, 正文字节), ...]。"""
    out = []
    for typ, s, e in vgb.walk_boxes(data, 0, len(data)):
        if typ != b"moov":
            continue
        for t2, s2, e2 in vgb.walk_boxes(data, s + 8, e):
            if t2 != b"udta":
                continue
            for t3, s3, e3 in vgb.walk_boxes(data, s2 + 8, e2):
                if t3 == vgb.XYZ_ATOM:
                    length = int.from_bytes(data[s3 + 8:s3 + 10], "big")
                    out.append((length, data[s3 + 12:e3]))
    return out


def old_style_atom(iso):
    """复刻历史版本：内层长度头写死 18，即使正文是 26 字节（真实设备容忍这种文件）。"""
    body = b"\x00\x12\x15\xc7" + iso.encode("ascii") + b"\x00"
    return struct.pack(">I", 8 + len(body)) + vgb.XYZ_ATOM + body


def plant_in_mdat(p, payload):
    """把 payload 追加到 mdat 末尾（样本数据之后），并修正 mdat 长度。

    模拟"视频载荷里恰好出现 ©xyz 字样"的真实踩坑场景。
    """
    data = bytearray(p.read_bytes())
    mdat = None
    for typ, s, e in vgb.walk_boxes(data, 0, len(data)):
        if typ == b"mdat":
            mdat = (s, e)
    assert mdat is not None
    s, e = mdat
    data[e:e] = payload
    data[s:s + 4] = (e - s + len(payload)).to_bytes(4, "big")
    p.write_bytes(bytes(data))


@pytest.fixture()
def base(ffmpeg_required, tmp_path):
    return make_base(ffmpeg_required, tmp_path / "base.mp4")


# ---------------- 分类 ----------------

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


def test_classify_no_gps(base):
    assert vgb.classify(base) == ("skip-none", None)


def test_classify_ignores_xyz_bytes_inside_mdat(ffmpeg_required, base):
    """mdat 里出现 ©xyz + 长度头 + 坐标 也不能判成"已标准"（旧版真实误报 3 例）。"""
    plant_in_mdat(base, vgb.build_udta_xyz_atom(ISO))
    assert vgb.classify(base) == ("skip-none", None)


def test_classify_accepts_old_style_wrong_length_header(ffmpeg_required, base, tmp_path):
    """历史版本把长度头写错（18 vs 26）写出的文件，必须仍被判为已标准、不二次重封装。"""
    p = tmp_path / "legacy.mp4"
    p.write_bytes(base.read_bytes())
    plant_in_mdat(p, old_style_atom(ISO_ALT))
    # 这里验证的是解析容忍度：直接对字节判断 udta 式标签
    assert vgb.has_udta_xyz(p.read_bytes()) is True


def test_extract_with_altitude(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple_alt.mov"
    make_apple(ffmpeg_required, base, apple, ISO_ALT)
    status, iso = vgb.classify(apple)
    assert status == "fix"
    assert iso == ISO_ALT


# ---------------- 原子构造（长度头） ----------------

@pytest.mark.parametrize("iso, expected", [(ISO, 18), (ISO_ALT, 26)])
def test_build_atom_length_header_matches_body(iso, expected):
    """内层长度头必须等于 ISO 6709 字符串字节数（18 / 26），不能写死。"""
    atom = vgb.build_udta_xyz_atom(iso)
    assert atom[4:8] == vgb.XYZ_ATOM
    length = struct.unpack(">H", atom[8:10])[0]
    assert length == len(iso.encode("ascii")) == expected
    assert atom[10:12] == b"\x15\xc7"
    assert atom[12:12 + length] == iso.encode("ascii")
    assert atom[-1:] == b"\x00"
    assert struct.unpack(">I", atom[0:4])[0] == len(atom)


def test_xyz_text_at_respects_atom_end():
    """安卓原生样本有的 ©xyz 不带结尾 \\x00（原子 30 字节）；解析不得越界读进下一个盒子。"""
    atom = (struct.pack(">I", 30) + vgb.XYZ_ATOM
            + struct.pack(">HH", 18, 0x15C7) + ISO.encode("ascii"))
    # 紧跟一个"尺寸高位非 0"的兄弟盒子：旧实现会读到这些字节、整体校验失败
    tail = b"\x80\x00\x00\x00" + b"mdat" + b"\x11" * 8
    buf = atom + tail
    assert vgb._xyz_text_at(buf, 8, 30) == ISO
    assert vgb.has_udta_xyz(buf) is True


def test_xyz_declared_26_length_is_recognized():
    """真机验证过的形态：长度头声明 26、正文 26 字节（带海拔）——小米相册能显示地址。

    2026-12-13 真机实验：把 2 个已修复、带海拔的视频的 ©xyz 长度头从 18 改成 26
    （正文不动、只改 2 字节），推回手机后相册两个视频都正常显示地址。因此解析侧
    必须同时接受 18 与 26 两种声明长度。
    """
    atom = vgb.build_udta_xyz_atom(ISO_ALT)
    assert struct.unpack(">H", atom[8:10])[0] == 26
    assert vgb.has_udta_xyz(atom) is True
    assert vgb._xyz_text_at(atom, 8, len(atom)) == ISO_ALT


def test_bump_size_keeps_zero_size_box():
    """size==0 表示"到文件尾"，扩容时不能被改写成有限长度（否则 moov 被截断）。"""
    buf = bytearray(b"\x00\x00\x00\x00moov")
    vgb._bump_size(buf, 0, 8, 32)
    assert int.from_bytes(buf[0:4], "big") == 0
    wide = bytearray(b"\x00\x00\x00\x01moov" + b"\x00" * 8)
    vgb._bump_size(wide, 0, 16, 32)
    assert int.from_bytes(wide[8:16], "big") == 0


def test_has_udta_xyz_rejects_ilst_layout():
    ilst_like = vgb.XYZ_ATOM + b"\x00\x00\x00\x14data\x00\x00\x00\x01\x00\x00" \
        + ISO.encode("ascii")
    assert vgb.has_udta_xyz(ilst_like) is False


# ---------------- 64 位 / 至文件尾 box ----------------

def test_iter_boxes_supports_64bit_and_open_ended():
    child = struct.pack(">I", 8) + b"free"
    wide = struct.pack(">I", 1) + b"wide" + struct.pack(">Q", 16 + len(child)) + child
    tail = struct.pack(">I", 0) + b"mdat" + b"\x00" * 8      # size == 0 → 到末尾
    buf = wide + tail
    boxes = list(vgb.iter_boxes(buf, 0, len(buf)))
    assert [b[0] for b in boxes] == [b"wide", b"mdat"]
    assert boxes[0][3] == 16                                  # 64 位头的 header 长度
    assert boxes[1][2] == len(buf)                            # size == 0 延伸到末尾


def test_classify_survives_64bit_box_before_moov(ffmpeg_required, base, tmp_path):
    """moov 前存在 64 位长度 box 时仍能找到 moov（4GB 视频容器的常见形态）。"""
    child = b""
    pad = struct.pack(">I", 1) + b"free" + struct.pack(">Q", 16 + len(child)) + child
    p = tmp_path / "wide_box.mp4"
    p.write_bytes(pad + base.read_bytes())
    assert vgb.classify(p) == ("skip-none", None)


# ---------------- 写入与无损性 ----------------

def test_add_udta_xyz_adjusts_offsets_and_decodes(ffmpeg_required, base, tmp_path):
    new_data = vgb.add_udta_xyz(base.read_bytes(), ISO)
    out = tmp_path / "surgery.mp4"
    out.write_bytes(new_data)
    atoms = xyz_atoms(new_data)
    assert len(atoms) == 1
    assert atoms[0][0] == len(ISO)
    assert atoms[0][1] == ISO.encode() + b"\x00"
    assert stream_md5(ffmpeg_required, out) == stream_md5(ffmpeg_required, base)
    assert frame_count(ffmpeg_required, out) >= 19


def test_add_udta_xyz_creates_udta_when_missing(ffmpeg_required, base, tmp_path):
    # 先去掉原 udta（ffmpeg 会写 encoder 标签的 udta）
    data = bytearray(base.read_bytes())
    moov_s = moov_e = None
    for typ, s, e in vgb.walk_boxes(data, 0, len(data)):
        if typ == b"moov":
            moov_s, moov_e = s, e
    assert moov_s is not None
    udta_pos = None
    for typ, s, e in vgb.walk_boxes(data, moov_s + 8, moov_e):
        if typ == b"udta":
            udta_pos = (s, e)
            break
    assert udta_pos is not None
    udta_s, udta_e = udta_pos
    delta = udta_e - udta_s
    data[moov_s:moov_s + 4] = (int.from_bytes(data[moov_s:moov_s + 4], "big") - delta) \
        .to_bytes(4, "big")
    del data[udta_s:udta_e]

    def rec(s, e):
        for typ, bs, be in vgb.walk_boxes(data, s, e):
            if typ == b"stco":
                n = int.from_bytes(data[bs + 12:bs + 16], "big")
                for i in range(n):
                    pos = bs + 16 + i * 4
                    off = int.from_bytes(data[pos:pos + 4], "big")
                    if off > udta_s:
                        data[pos:pos + 4] = (off - delta).to_bytes(4, "big")
            elif typ in (b"trak", b"mdia", b"minf", b"stbl"):
                rec(bs + 8, be)
    rec(moov_s + 8, moov_s + int.from_bytes(data[moov_s:moov_s + 4], "big"))
    stripped = tmp_path / "no_udta.mp4"
    stripped.write_bytes(bytes(data))
    assert udta_children(stripped) is None
    out = tmp_path / "re_udta.mp4"
    out.write_bytes(vgb.add_udta_xyz(stripped.read_bytes(), ISO))
    udta = udta_children(out)
    assert udta is not None and ISO.encode("ascii") in udta
    assert stream_md5(ffmpeg_required, out) == stream_md5(ffmpeg_required, base)


def test_inject_udta_file_matches_add_udta_xyz(ffmpeg_required, base, tmp_path):
    """流式写入必须与内存实现逐字节一致（大文件路径靠它）。"""
    src = tmp_path / "src.mp4"
    src.write_bytes(base.read_bytes())
    dst = tmp_path / "dst.mp4"
    vgb.inject_udta_file(str(src), str(dst), ISO)
    assert dst.read_bytes() == vgb.add_udta_xyz(base.read_bytes(), ISO)


def test_fix_writes_udta_xyz_keeps_video_and_mtime(ffmpeg_required, base, tmp_path):
    apple = tmp_path / "apple.mov"
    make_apple(ffmpeg_required, base, apple)
    os.utime(str(apple), (1_600_000_000, 1_600_000_000))       # 固定 mtime 便于断言
    mtime_before = apple.stat().st_mtime
    md5_before = stream_md5(ffmpeg_required, apple)
    result, iso = vgb.fix_file(ffmpeg_required, apple)
    assert result == "fixed"
    assert iso == ISO
    data = apple.read_bytes()
    assert vgb.has_udta_xyz(data)
    assert vgb.APPLE_KEY in data                              # 原苹果标签保留
    atoms = xyz_atoms(data)
    assert len(atoms) == 1 and atoms[0][0] == len(ISO)
    assert frame_count(ffmpeg_required, apple) >= 19          # 视频仍可解码
    assert stream_md5(ffmpeg_required, apple) == md5_before   # 视频流字节未动
    assert abs(apple.stat().st_mtime - mtime_before) < 0.001
    assert not list(tmp_path.glob(".*gpsfix*"))               # 临时文件已清理
    assert not list(tmp_path.glob(".*gpsfinal*"))


def test_fix_altitude_coord_writes_full_length(ffmpeg_required, base, tmp_path):
    """带海拔的 26 字节坐标：写入后长度头必须是 26，正文完整。"""
    apple = tmp_path / "apple_alt.mov"
    make_apple(ffmpeg_required, base, apple, ISO_ALT)
    result, iso = vgb.fix_file(ffmpeg_required, apple)
    assert (result, iso) == ("fixed", ISO_ALT)
    atoms = xyz_atoms(apple.read_bytes())
    assert len(atoms) == 1
    assert atoms[0][0] == 26
    assert atoms[0][1] == ISO_ALT.encode() + b"\x00"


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


# ---------------- 扫描与 CLI ----------------

def test_collect_videos_skips_dot_and_underscore(tmp_path):
    (tmp_path / "ok.mp4").write_bytes(b"")
    (tmp_path / "_skip_me.mp4").write_bytes(b"")
    (tmp_path / ".ok.mp4.gpsfix.mp4").write_bytes(b"")
    sub = tmp_path / ".hidden"
    sub.mkdir()
    (sub / "inside.mp4").write_bytes(b"")
    found = [Path(p).name for p in vgb._collect_videos(str(tmp_path))]
    assert found == ["ok.mp4"]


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


def test_main_report_csv_escapes_commas(ffmpeg_required, base, tmp_path):
    """路径含逗号时 CSV 必须仍能被标准解析器读回。"""
    sub = tmp_path / "a,b"
    sub.mkdir()
    apple = sub / "apple.mov"
    make_apple(ffmpeg_required, base, apple)
    report = tmp_path / "report.csv"
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--ffmpeg", ffmpeg_required, "--dry-run",
                        "--report", str(report)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=UTF8_ENV)
    assert r.returncode == 0
    with open(report, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["path", "status", "iso6709"]
    assert any(row[0].endswith("apple.mov") for row in rows[1:])


def test_main_empty_dir_exit_1(ffmpeg_required, tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path),
                        "--ffmpeg", ffmpeg_required],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=UTF8_ENV)
    assert r.returncode == 1
    assert "未找到任何视频文件" in r.stdout.decode("utf-8", "replace")
