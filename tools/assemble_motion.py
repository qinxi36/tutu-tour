#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""动图装配工具（小米动态照片格式）

把「封面 JPEG + 视频」装配成小米相册可识别的单文件动态照片：
    [JPEG 数据] + [XMP GCamera:MicroVideo 标记] + [MP4 视频字节]

用法（单文件）：
    python assemble_motion.py --jpeg cover.jpg --video clip.mov --out mvimg.jpg \
        --variant V1 --mode COPY --time-us 850000 --date 20240207_180920

mode:
    COPY  = 用 ffmpeg 重封装视频（HEVC 源→stream copy；其它→转 HEVC；音频→AAC；faststart+mp42）
    RAW   = 直接用现成视频文件字节（不再处理），适合已经处理好的 MP4

variant: V1（MicroVideo，推荐）/ V2（MotionPhoto+Container）/ BOTH
time-us: MicroVideoPresentationTimestampUs，一般取视频时长的一半（微秒）
date:   若提供 yyyyMMdd_HHMMSS，会把输出文件 mtime 设为该时间
"""
import argparse
import os
import struct
import subprocess
import tempfile
from datetime import datetime

XMP_NS = b"http://ns.adobe.com/xap/1.0/\x00"


def run_ffmpeg(ffmpeg, video, out_mp4, mode, crf=20, audio_bitrate="128k"):
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", video,
            "-map", "0:v:0", "-map", "0:a:0?"]
    if mode == "COPY":
        probe = subprocess.run([ffmpeg, "-hide_banner", "-i", video], capture_output=True)
        txt = probe.stderr.decode("utf-8", "replace")
        if "Video: hevc" in txt:
            args += ["-c:v", "copy"]
        else:
            args += ["-c:v", "libx265", "-preset", "medium", "-crf", str(crf),
                     "-pix_fmt", "yuv420p", "-tag:v", "hvc1", "-x265-params", "log-level=error"]
        if "Audio: aac" in txt:
            args += ["-c:a", "copy"]
        else:
            args += ["-c:a", "aac", "-b:a", str(audio_bitrate)]
    else:
        raise ValueError("RAW mode does not call ffmpeg")
    args += ["-movflags", "+faststart", "-brand", "mp42", "-f", "mp4", out_mp4]
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + r.stderr.decode("utf-8", "replace")[:500])
    return os.path.getsize(out_mp4)


def split_jpeg(data):
    """去掉 XMP APP1 段，返回 (其余段列表, SOS 之后的原始数据)。"""
    if data[0:2] != b"\xff\xd8":
        raise ValueError("不是 JPEG")
    pos, segs, n = 2, [], len(data)
    while pos + 4 <= n:
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker in (0xDA, 0xD9):
            break
        seglen = (data[pos + 2] << 8) | data[pos + 3]
        payload_len = seglen - 2
        is_xmp = False
        if marker == 0xE1 and payload_len > 29:
            if data[pos + 4:pos + 4 + 29].startswith(b"http://ns.adobe.com/xap/1.0/"):
                is_xmp = True
        if not is_xmp:
            segs.append(data[pos:pos + 2 + seglen])
        pos += 2 + seglen
    return segs, data[pos:]


def xmp_segment(video_len, variant, time_us):
    attrs = ['xmlns:GCamera="http://ns.google.com/photos/1.0/camera/"']
    if variant in ("V1", "BOTH"):
        attrs += ['GCamera:MicroVideo="1"', 'GCamera:MicroVideoVersion="1"',
                  'GCamera:MicroVideoOffset="%d"' % video_len,
                  'GCamera:MicroVideoPresentationTimestampUs="%s"' % time_us]
    if variant in ("V2", "BOTH"):
        attrs += ['xmlns:Container="http://ns.google.com/photos/1.0/container/"',
                  'xmlns:Item="http://ns.google.com/photos/1.0/container/item/"',
                  'GCamera:MotionPhoto="1"', 'GCamera:MotionPhotoVersion="1"',
                  'GCamera:MotionPhotoPresentationTimestampUs="%s"' % time_us]
    container = ""
    if variant in ("V2", "BOTH"):
        container = (
            "<Container:Directory><rdf:Seq>"
            '<rdf:li rdf:parseType="Resource"><Container:Item Item:Mime="image/jpeg" '
            'Item:Semantic="Primary" Item:Length="0" Item:Padding="0"/></rdf:li>'
            '<rdf:li rdf:parseType="Resource"><Container:Item Item:Mime="video/mp4" '
            'Item:Semantic="MotionPhoto" Item:Length="%d" Item:Padding="0"/></rdf:li>'
            "</rdf:Seq></Container:Directory>" % video_len
        )
    xmp = (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" ' + " ".join(attrs) + ">" + container
        + '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    ).encode("utf-8")
    payload = XMP_NS + xmp
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def segment_to_jpeg(jpeg_path, fileobj):
    pass


def assemble(ffmpeg, jpeg, video, out, variant="V1", mode="COPY", time_us="0",
             date=None, crf=20, audio_bitrate="128k"):
    tmp_mp4 = None
    try:
        if mode == "RAW":
            with open(video, "rb") as f:
                video_bytes = f.read()
        else:
            fd, tmp_mp4 = tempfile.mkstemp(suffix=".mp4")
            os.close(fd)
            run_ffmpeg(ffmpeg, video, tmp_mp4, mode, crf, audio_bitrate)
            with open(tmp_mp4, "rb") as f:
                video_bytes = f.read()
        with open(jpeg, "rb") as f:
            jdata = f.read()
        segs, tail = split_jpeg(jdata)
        eoi = tail.find(b"\xff\xd9")
        if eoi >= 0:
            tail = tail[:eoi + 2]
        buf = bytearray(b"\xff\xd8")
        buf += xmp_segment(len(video_bytes), variant, time_us)
        for s in segs:
            buf += s
        buf += tail
        buf += video_bytes
        with open(out, "wb") as f:
            f.write(buf)
        if date:
            dt = datetime.strptime(date, "%Y%m%d_%H%M%S")
            os.utime(out, (dt.timestamp(), dt.timestamp()))
        return len(buf), len(video_bytes)
    finally:
        if tmp_mp4:
            try:
                os.remove(tmp_mp4)
            except OSError:
                pass


def main():
    ap = argparse.ArgumentParser(description="装配小米动态照片（JPEG + XMP + 视频）")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--jpeg", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--variant", default="V1", choices=["V1", "V2", "BOTH"])
    ap.add_argument("--mode", default="COPY", choices=["COPY", "RAW"])
    ap.add_argument("--time-us", default="0")
    ap.add_argument("--date", default=None)
    ap.add_argument("--crf", type=int, default=20)
    args = ap.parse_args()
    size, vlen = assemble(args.ffmpeg, args.jpeg, args.video, args.out, args.variant,
                          args.mode, args.time_us, args.date, args.crf)
    print("OK %s  %d bytes (video %d)" % (args.out, size, vlen))


if __name__ == "__main__":
    main()
