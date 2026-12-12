# -*- coding: utf-8 -*-
"""pytest 公共 fixture：ffmpeg 定位与工具 import 路径。

ffmpeg 查找顺序：环境变量 FFPEG -> PATH 中的 ffmpeg -> None。
找不到 ffmpeg 时依赖它的用例默认判**失败**（避免"跳过即绿"）；只有显式设置
``TUTU_ALLOW_NO_FFMPEG=1`` 时才降级为 skip。
"""
import os
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))


@pytest.fixture()
def ffmpeg():
    """返回可用的 ffmpeg 路径；找不到返回 None。"""
    return os.environ.get("FFPEG") or shutil.which("ffmpeg")


@pytest.fixture()
def ffmpeg_required(ffmpeg):
    """返回可用的 ffmpeg；找不到时默认判**失败**，防止"跳过即绿"的假绿。

    本仓库的核心校验（动图装配→复校验闭环、源视频帧数）全部依赖 ffmpeg，
    跳过这些用例等于没做验证。因此默认按失败处理，只有显式设置
    ``TUTU_ALLOW_NO_FFMPEG=1`` 时才降级为 skip（供只想跑纯 Python 用例的场景）。
    """
    if ffmpeg:
        return ffmpeg
    msg = (
        "未找到 ffmpeg：请用环境变量 FFPEG 指定 ffmpeg 可执行文件绝对路径"
        "（或把 ffmpeg 加入 PATH）。依赖 ffmpeg 的用例被跳过即视为验证未完成，"
        "故默认判失败；确实只想跑纯 Python 用例时，设 TUTU_ALLOW_NO_FFMPEG=1。"
    )
    if os.environ.get("TUTU_ALLOW_NO_FFMPEG") == "1":
        pytest.skip(msg)
    pytest.fail(msg, pytrace=False)


@pytest.fixture()
def samples_dir():
    """指向仓库 examples/samples 目录。"""
    return REPO / "examples" / "samples"
