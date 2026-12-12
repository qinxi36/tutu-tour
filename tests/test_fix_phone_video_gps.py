# -*- coding: utf-8 -*-
"""fix_phone_video_gps 测试：用假 adb 验证"盘点 / 试点 / 全量"的编排逻辑。

真机流程无法在 CI 里跑，但编排顺序（pull → 分类 → 修复 → push → touch → 扫描）、
"--scan 绝不写手机"、"--limit 只处理 N 个"、"已标准文件一个字节不动" 都是可以
用假 adb 精确断言的。字节手术本身由 test_video_gps_bridge.py 负责。
"""
import argparse
import subprocess
from pathlib import Path

import pytest

import fix_phone_video_gps as fpvg
import video_gps_bridge as vgb

ISO = "+31.1234+121.5678/"
REMOTE_DIR = "/sdcard/DCIM/Camera/APPLE"


class FakeAdb:
    """内存版 adb：远端文件 = {路径: [字节, mtime]}。"""

    def __init__(self, files):
        self.files = files
        self.pushes = []
        self.scans = []
        self.touches = []
        self.pulls = []

    def shell(self, cmd):
        if cmd.startswith("find "):
            return "\n".join(sorted(self.files))
        if cmd.startswith("stat -c %s "):
            return str(len(self.files[cmd.split("'")[1]][0]))
        if cmd.startswith("stat -c %Y "):
            return str(self.files[cmd.split("'")[1]][1])
        if cmd.startswith("date -d @"):
            return "202401020304.05"
        if cmd.startswith("touch -t "):
            self.touches.append(cmd)
            return ""
        if cmd.startswith("am broadcast "):
            self.scans.append(cmd)
            return ""
        raise AssertionError("未预期的 shell 命令：%s" % cmd)

    def pull(self, remote, local):
        self.pulls.append(remote)
        Path(local).write_bytes(self.files[remote][0])
        return Path(local)

    def push(self, local, remote):
        self.pushes.append(remote)
        self.files[remote][0] = Path(local).read_bytes()

    def size(self, remote):
        return len(self.files[remote][0])

    def mtime(self, remote):
        return self.files[remote][1]

    def touch(self, remote, epoch):
        self.files[remote][1] = epoch
        self.touches.append(remote)

    def scan(self, remote):
        self.scans.append(remote)


def _ff(ffmpeg, args):
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error"] + args,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[:400])


def _make_base(ffmpeg, out):
    _ff(ffmpeg, ["-f", "lavfi", "-i", "testsrc2=size=64x64:rate=10", "-t", "2",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)])
    return Path(out)


def _apple_video(ffmpeg, base, out, iso=ISO):
    _ff(ffmpeg, ["-i", str(base), "-c", "copy", "-movflags", "+use_metadata_tags",
                 "-metadata", "com.apple.quicktime.location.ISO6709=" + iso, str(out)])
    return Path(out)


def _files(ffmpeg, tmp_path, extra_fixable=False):
    """造三台"手机里的视频"：可修（苹果标签）、已标准（udta 式）、无位置。"""
    base = _make_base(ffmpeg, tmp_path / "base.mp4")
    apple = _apple_video(ffmpeg, base, tmp_path / "need_fix.mov")
    huawei = tmp_path / "already.mp4"
    huawei.write_bytes(vgb.add_udta_xyz(base.read_bytes(), ISO))
    files = {
        REMOTE_DIR + "/need_fix.mov": [apple.read_bytes(), 1600000100],
        REMOTE_DIR + "/already.mp4": [huawei.read_bytes(), 1600000200],
        REMOTE_DIR + "/plain.mp4": [base.read_bytes(), 1600000300],
    }
    if extra_fixable:
        second = _apple_video(ffmpeg, base, tmp_path / "need_fix2.mov")
        files[REMOTE_DIR + "/need_fix2.mov"] = [second.read_bytes(), 1600000400]
    return files


def _args(tmp_path, **kw):
    base = dict(phone_dir=REMOTE_DIR, adb="adb", ffmpeg="ffmpeg", scan=False,
                limit=0, apply=False, backup_dir=None,
                work_dir=str(tmp_path / "work"), report=None)
    base.update(kw)
    return argparse.Namespace(**base)


def test_scan_only_never_writes_phone(ffmpeg_required, tmp_path):
    files = _files(ffmpeg_required, tmp_path)
    adb = FakeAdb(files)
    before = {k: v[0] for k, v in files.items()}
    stats, _rows = fpvg.scan_or_fix(adb, _args(tmp_path, ffmpeg=ffmpeg_required, scan=True))
    assert stats == {"total": 3, "skip_xyz": 1, "skip_none": 1,
                     "fixable": 1, "fixed": 0, "failed": 0}
    assert adb.pushes == [] and adb.touches == []
    assert {k: v[0] for k, v in files.items()} == before


def test_limit_fixes_only_n_then_apply_fixes_rest(ffmpeg_required, tmp_path):
    files = _files(ffmpeg_required, tmp_path, extra_fixable=True)
    adb = FakeAdb(files)
    already = files[REMOTE_DIR + "/already.mp4"][0]

    # 试点：修够 N 个就停，不得把手机上剩余视频继续拉回电脑
    stats, _ = fpvg.scan_or_fix(adb, _args(tmp_path, ffmpeg=ffmpeg_required, limit=1))
    assert stats["fixable"] == 1 and stats["fixed"] == 1
    assert len(adb.pushes) == 1
    assert len(adb.pulls) == 1           # 关键：--limit 之后不再 pull 剩余文件

    stats, _ = fpvg.scan_or_fix(adb, _args(tmp_path, ffmpeg=ffmpeg_required, apply=True))
    assert stats["fixed"] == 1 and stats["failed"] == 0
    assert files[REMOTE_DIR + "/already.mp4"][0] == already      # 已标准文件逐字节不动

    for name in ("need_fix.mov", "need_fix2.mov"):
        local = tmp_path / name
        local.write_bytes(files[REMOTE_DIR + "/" + name][0])
        assert vgb.classify(local) == ("skip-xyz", None)
    assert files[REMOTE_DIR + "/need_fix.mov"][1] == 1600000100  # 拍摄时间已恢复
    assert len(adb.scans) == 2                                   # 每个修复文件都触发扫描


def test_md5_unavailable_aborts_push(monkeypatch, ffmpeg_required, tmp_path):
    """ffmpeg 取不到视频流 md5（空串）时必须判失败，绝不在"没验证"的情况下推回手机。"""
    files = _files(ffmpeg_required, tmp_path)
    adb = FakeAdb(files)
    before = files[REMOTE_DIR + "/need_fix.mov"][0]
    monkeypatch.setattr(fpvg, "stream_md5", lambda ffmpeg, path: "")
    stats, _ = fpvg.scan_or_fix(adb, _args(tmp_path, ffmpeg=ffmpeg_required, apply=True))
    assert stats["failed"] == 1 and stats["fixed"] == 0
    assert adb.pushes == []                                   # 没有推回手机
    assert files[REMOTE_DIR + "/need_fix.mov"][0] == before   # 手机上的文件未被改动


def test_empty_phone_dir_exits_nonzero(monkeypatch):
    """手机目录填错/没有视频时返回 1（与 video_gps_bridge 的"0 个视频即失败"一致）。"""
    monkeypatch.setattr(fpvg, "Adb", lambda exe: FakeAdb({}))
    assert fpvg.main(["--phone-dir", REMOTE_DIR, "--scan"]) == 1


def test_backup_dir_keeps_original(ffmpeg_required, tmp_path):
    files = _files(ffmpeg_required, tmp_path)
    original = files[REMOTE_DIR + "/need_fix.mov"][0]
    backup = tmp_path / "backup"
    adb = FakeAdb(files)
    fpvg.scan_or_fix(adb, _args(tmp_path, ffmpeg=ffmpeg_required, apply=True, backup_dir=str(backup)))
    saved = list(backup.iterdir())
    assert len(saved) == 1 and saved[0].read_bytes() == original


def test_list_remote_videos_skips_hidden_and_underscore():
    adb = FakeAdb({
        REMOTE_DIR + "/a.mp4": [b"", 0],
        REMOTE_DIR + "/.a.mp4.gpsfix.mp4": [b"", 0],
        REMOTE_DIR + "/_a.mp4": [b"", 0],
    })
    assert fpvg.list_remote_videos(adb, REMOTE_DIR) == [REMOTE_DIR + "/a.mp4"]

