#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""手机端视频位置修复封装（方案一：小米换机迁移后，一键修 iPhone 视频位置）

为什么需要它：修视频位置要在"手机相册里"生效，流程本身不复杂但步骤琐碎——
逐个 `adb pull` → 电脑端 `video_gps_bridge.fix_file()` → 视频流 md5 前后比对 →
`adb push` 回原路径 → `touch -t` 恢复拍摄时间 → 逐文件触发媒体扫描。手拼这串
shell 命令极易出错（顺序、引号、中文路径、mtime 时区），所以固化成一个脚本。

本脚本**只负责搬运与编排**，字节手术/坐标解析全部调用 ``tools/video_gps_bridge.py``
的 ``classify()`` 与 ``fix_file()``，不复制任何格式逻辑。不打包也不下载 adb。

三条命令（对应"盘点 → 试点 → 全量"必须的人工关卡）：

.. code-block:: text

    # 1. 只读盘点：只拉回分类，绝不改动手机上的任何文件
    python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <手机视频目录> --scan

    # 2. 试点：只修前 N 个，人类在相册确认地址显示后再全量
    python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --limit 3

    # 3. 全量：按拍摄时间升序逐个替换（幂等，已标准的文件一个字节不动）
    python tools/fix_phone_video_gps.py --adb <adb> --phone-dir <目录> --apply

``--apply`` / ``--limit`` 是破坏性开关，必须显式给出；``--backup-dir`` 建议一并给出，
写回手机前会把原文件在电脑端留一份。

退出码：0 = 全部成功；1 = 存在失败（含盘点失败、推送校验不一致）。
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_gps_bridge as vgb  # noqa: E402  （同目录模块，必须在 sys.path 之后导入）

VIDEO_FIND = ("find '%s' -type f \\( -iname '*.mp4' -o -iname '*.mov' "
              "-o -iname '*.m4v' \\)")
TOUCH_FMT = "%Y%m%d%H%M.%S"


class Adb:
    """对 adb 命令行的一层薄封装（便于测试时替换成假实现）。"""

    def __init__(self, exe="adb", timeout=600):
        self.exe = exe
        self.timeout = timeout

    def _run(self, args, check=True):
        r = subprocess.run([self.exe] + args, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=self.timeout)
        out = r.stdout.decode("utf-8", "replace")
        if check and r.returncode != 0:
            raise RuntimeError("adb %s 失败（%d）：%s"
                               % (" ".join(args), r.returncode, out[:400]))
        return out

    def shell(self, cmd):
        return self._run(["shell", cmd]).strip()

    def pull(self, remote, local):
        self._run(["pull", remote, str(local)])
        return Path(local)

    def push(self, local, remote):
        self._run(["push", str(local), remote])

    def size(self, remote):
        out = self.shell("stat -c %%s '%s'" % remote)
        try:
            return int(out.strip())
        except ValueError:
            raise RuntimeError("读不到远端文件大小：%s（%s）" % (remote, out[:200]))

    def mtime(self, remote):
        out = self.shell("stat -c %%Y '%s'" % remote)
        try:
            return int(out.strip())
        except ValueError:
            raise RuntimeError("读不到远端文件时间：%s（%s）" % (remote, out[:200]))

    def touch(self, remote, epoch):
        """把远端文件的修改时间设成 epoch（用设备本地时区换算，避免时区偏差）。"""
        stamp = self.shell("date -d @%d +'%s'" % (int(epoch), TOUCH_FMT)).strip()
        if not stamp:
            raise RuntimeError("设备不支持 date -d，无法恢复时间：%s" % remote)
        self.shell("touch -t %s '%s'" % (stamp, remote))

    def scan(self, remote):
        """逐文件触发媒体扫描（小米相册直接读文件，但仍需让媒体库感知变更）。"""
        self.shell("am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE "
                   "-d 'file://%s'" % remote)


def list_remote_videos(adb, phone_dir):
    """返回手机端视频的绝对路径列表（find 已按路径排序，顺序稳定）。"""
    out = adb.shell(VIDEO_FIND % phone_dir)
    paths = [line.strip() for line in out.splitlines() if line.strip()]
    return [p for p in paths if not os.path.basename(p).startswith((".", "_"))]


def stream_md5(ffmpeg, path):
    """视频流 md5（`-c:v copy` 不解码，用于证明画面一个字节没动）。"""
    r = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-map", "0:v:0",
                        "-c:v", "copy", "-f", "md5", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        return ""
    return r.stdout.decode("ascii", "replace").strip().split("=")[-1].strip()


def _unique_name(remote_path):
    """把远端路径压成一个不重名的本地文件名：<父目录>__<文件名>。"""
    p = Path(remote_path.replace("\\", "/"))
    return "%s__%s" % (p.parent.name, p.name)


def scan_or_fix(adb, args):
    """盘点 / 试点 / 全量 三合一主循环；返回统计字典。"""
    work = Path(args.work_dir) if args.work_dir else Path(tempfile.mkdtemp(prefix="tutu_gps_"))
    work.mkdir(parents=True, exist_ok=True)
    backup = Path(args.backup_dir) if args.backup_dir else None
    if backup:
        backup.mkdir(parents=True, exist_ok=True)

    remote_all = list_remote_videos(adb, args.phone_dir)
    stats = {"total": len(remote_all), "skip_xyz": 0, "skip_none": 0,
             "fixable": 0, "fixed": 0, "failed": 0}
    rows = []
    if not remote_all:
        print("手机目录下没有找到视频文件：%s" % args.phone_dir)
        return stats, rows

    # 先按拍摄时间升序（拍摄顺序），时间读不到时退化为路径序
    timed = []
    for remote in remote_all:
        try:
            timed.append((adb.mtime(remote), remote))
        except RuntimeError:
            timed.append((0, remote))
    timed.sort(key=lambda x: (x[0], x[1]))

    limit = args.limit if args.limit and args.limit > 0 else 0
    write_enabled = bool(args.apply or limit)
    pending = 0
    for idx, (mtime, remote) in enumerate(timed, 1):
        # 试点只处理前 N 个：修够就停，不再把手机上剩下的视频逐个拉回电脑
        if limit and pending >= limit:
            print("已达到 --limit %d，停止盘点/修复（剩余 %d 个未处理）"
                  % (limit, len(timed) - idx + 1))
            break
        local = None
        try:
            local = adb.pull(remote, work / _unique_name(remote))
            status, iso = vgb.classify(local)
            if status == "skip-xyz":
                stats["skip_xyz"] += 1
                print("[%d/%d] 已标准   %s" % (idx, len(timed), Path(remote).name))
                rows.append((remote, "skip-xyz", ""))
                continue
            if status == "skip-none":
                stats["skip_none"] += 1
                print("[%d/%d] 无位置   %s" % (idx, len(timed), Path(remote).name))
                rows.append((remote, "skip-none", ""))
                continue
            if status != "fix":
                stats["failed"] += 1
                print("[%d/%d] 解析失败 %s" % (idx, len(timed), Path(remote).name))
                rows.append((remote, "fail", ""))
                continue
            stats["fixable"] += 1
            if not write_enabled:
                print("[%d/%d] 待修复   %s  %s"
                      % (idx, len(timed), Path(remote).name, iso or ""))
                rows.append((remote, "fix", iso or ""))
                continue
            pending += 1
            if backup:
                shutil.copy2(str(local), str(backup / _unique_name(remote)))
            md5_before = stream_md5(args.ffmpeg, local)
            result, iso2 = vgb.fix_file(args.ffmpeg, local)
            if result != "fixed":
                stats["failed"] += 1
                print("[%d/%d] 未修复   %s（%s）" % (idx, len(timed), Path(remote).name, result))
                rows.append((remote, result, ""))
                continue
            md5_after = stream_md5(args.ffmpeg, local)
            # 防假绿：md5 取不到（ffmpeg 出错会返回空串）也视为失败，绝不在"没验证"的情况下推回手机
            if not md5_before or not md5_after or md5_before != md5_after:
                stats["failed"] += 1
                print("[%d/%d] 放弃     %s：视频流 md5 校验未通过"
                      % (idx, len(timed), Path(remote).name))
                rows.append((remote, "md5-mismatch", iso2 or ""))
                continue
            adb.push(local, remote)
            adb.touch(remote, mtime)
            adb.scan(remote)
            if adb.size(remote) != local.stat().st_size:
                stats["failed"] += 1
                print("[%d/%d] 放弃     %s：推送后大小不一致" % (idx, len(timed), Path(remote).name))
                rows.append((remote, "size-mismatch", iso2 or ""))
                continue
            stats["fixed"] += 1
            print("[%d/%d] 已修复   %s  %s" % (idx, len(timed), Path(remote).name, iso2 or ""))
            rows.append((remote, "fixed", iso2 or ""))
        except RuntimeError as e:
            stats["failed"] += 1
            print("[%d/%d] 失败     %s：%s" % (idx, len(timed), Path(remote).name, str(e)[:200]))
            rows.append((remote, "fail", ""))
        finally:
            if local is not None:
                try:
                    local.unlink()
                except OSError:
                    pass
    if not getattr(args, "work_dir", None):
        shutil.rmtree(str(work), ignore_errors=True)
    return stats, rows


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="手机端视频位置修复封装（盘点/试点/全量；只搬运，格式逻辑在 video_gps_bridge.py）")
    ap.add_argument("--phone-dir", required=True, help="手机上的视频目录（如 /sdcard/DCIM/Camera/APPLE）")
    ap.add_argument("--adb", default="adb", help="adb 可执行文件或 PATH 名")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg 可执行文件或 PATH 名")
    ap.add_argument("--scan", action="store_true", help="只读盘点：不写手机、不改任何文件")
    ap.add_argument("--limit", type=int, default=0, help="只修前 N 个（试点用，例如 3）")
    ap.add_argument("--apply", action="store_true", help="全量修复（破坏性开关，必须显式给出）")
    ap.add_argument("--backup-dir", default=None, help="写回手机前把原文件备份到该电脑目录")
    ap.add_argument("--work-dir", default=None, help="本地临时工作目录（默认系统临时目录）")
    ap.add_argument("--report", default=None, help="可选：结果 CSV 路径")
    args = ap.parse_args(argv)
    if not args.scan and not args.apply and not args.limit:
        print("未指定动作：--scan（只读盘点）/ --limit N（试点）/ --apply（全量）三选一。")
        return 2
    adb = Adb(args.adb)
    stats, rows = scan_or_fix(adb, args)
    print("-" * 60)
    print("共 %d 个视频：已标准 %d；无位置 %d；可修复 %d；本次已修复 %d；失败 %d"
          % (stats["total"], stats["skip_xyz"], stats["skip_none"],
             stats["fixable"], stats["fixed"], stats["failed"]))
    if args.report:
        with open(args.report, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["remote_path", "status", "iso6709"])
            writer.writerows(rows)
        print("报告已写入 " + args.report)
    # 防假绿：0 个视频（目录填错/未连设备）也算失败，与 video_gps_bridge.py 保持一致
    return 1 if (stats["failed"] or stats["total"] == 0) else 0


if __name__ == "__main__":
    sys.exit(main())
