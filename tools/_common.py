#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""tools/ 公共工具：文件名 → 基准键（folder 内用于配对的 base 名）

背景：
  rebuild_all.py 重建输出**保留原文件名**（如 IMG_0001.jpg），文件名不带时间戳；
  而若干工具早期按 iOS 导出的旧命名 "_YYYYMMDD_HHMMSS_" 建映射，导致 rebuild_all
  之后永远匹配不到（heic_exif.py batch 恒 ok=0 却仍退 0，看日志像"没东西可修"）。
  统一用 extract_base_key() 建 (folder, base_upper) -> path 映射。

只依赖标准库。
"""
import re
from pathlib import Path

# 旧版 iOS 导出命名：<任意前缀>_<YYYYMMDD>_<HHMMSS>_<真正的 base>.<jpg>
OLD_NAME_RE = re.compile(r"^(.+)_(\d{8})_(\d{6})_(.+)\.(jpe?g)$", re.IGNORECASE)


def extract_base_key(filename):
    """从文件名提取 folder 内唯一的 base 键，返回大写字符串。

    - 命中旧"带时间戳"命名 → 取时间戳之后的那段（group(4)）；
    - 否则（rebuild_all 保留原名的新命名）→ 取去扩展名的文件名。
    """
    name = Path(filename).name
    m = OLD_NAME_RE.match(name)
    if m:
        return m.group(4).upper()
    return Path(name).stem.upper()
