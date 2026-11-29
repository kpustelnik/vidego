"""Kopie podglądowe klipów w MP4 (H.264) oraz wideo porównawcze bez wiadomości / z wiadomością.

Klipy w data/ są zapisane bezstratnym kodekiem FFV1 w kontenerze MKV, którego
wiele odtwarzaczy (m.in. wbudowany w Windows) nie obsługuje. Skrypt robi kopie MP4 (libx264, CRF 18, yuv420p):
data/*.mkv            -> data/podglad/*.mp4            (4 klipy syntetyczne eksperymentu głównego)
data/nagrania/*.mkv   -> data/podglad/nagrania/*.mp4   (4 prawdziwe nagrania z walidacji)
data/dev/*.mkv        -> data/podglad/dev/*.mp4        (9 klipów deweloperskich)
data/detektor/*.mkv   -> data/podglad/detektor/*.mp4   (24 klipy detektora)

Wideo porównawcze: data/podglad/porownanie/<klip>_crf23.mp4 dla 8 klipów eksperymentu i walidacji.
Pięć kolumn, wszystko po kompresji CRF 23 (wiadomość wypełnia wszystkie bloki, ziarno 2026):
  górny rząd: oryginał | QIM-DC delta = 96 (równy PSNR z parą DCT) | QIM-DC delta = 64 (równa blokowość) | QIM-DC delta = 48 | para DCT alfa = 30
  dolny rząd: oryginał bez kompresji | różnice x16 względem oryginału po tej samej kompresji
"""
from __future__ import annotations

import glob
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from stegvid.methods import SEED, DctPair, DctQim, n_blocks
from stegvid.parametry import ALPHA, COEF, DELTA, DELTA_VIS
from stegvid.video_io import FFMPEG, Video, h264_channel, read_video, write_video

PAIRS = [
    ("data", "data/podglad"),
    ("data/nagrania", "data/podglad/nagrania"),
    ("data/dev", "data/podglad/dev"),
    ("data/detektor", "data/podglad/detektor")
]
CMP_DIR, CMP_CRF, GAIN, LABEL_H = "data/podglad/porownanie", 23, 16, 24
VARIANTS = [
    (f"QIM-DC delta={DELTA}", DctQim(DELTA, 1, COEF)),
    (f"QIM-DC delta={DELTA_VIS}", DctQim(DELTA_VIS, 1, COEF)),
    ("QIM-DC delta=48", DctQim(48, 1, COEF)),
    (f"para DCT alfa={ALPHA}", DctPair(ALPHA, 1))
]

def stale(src: str, dst: str) -> bool:
    return not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src)

def preview(src: str, dst: str) -> bool:
    if not stale(src, dst):
        return False
    
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run([
        FFMPEG,
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-i", src,
        "-c:v", "libx264",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-an", dst
    ], check=True)
    return True


def _font():
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, 15)
        except OSError:
            pass
    return ImageFont.load_default()


def _label(text: str, width: int) -> np.ndarray:
    img = Image.new("L", (width, LABEL_H), 0)
    ImageDraw.Draw(img).text((6, 3), text, fill=235, font=_font())
    return np.asarray(img)


def _panel(y: np.ndarray, u: np.ndarray | None, v: np.ndarray | None, text: str):
    t, h, w = y.shape

    gray = np.full((t, h // 2, w // 2), 128, np.uint8)
    u = gray if u is None else u
    v = gray if v is None else v
    lab = np.broadcast_to(_label(text, w), (t, LABEL_H, w))
    lab_c = np.full((t, LABEL_H // 2, w // 2), 128, np.uint8)
    return (np.concatenate([lab, y], 1), np.concatenate([lab_c, u], 1), np.concatenate([lab_c, v], 1))


def _grid(rows):
    return tuple(np.concatenate([np.concatenate([p[i] for p in row], 2) for row in rows], 1) for i in range(3))

def comparison(src: str, dst: str) -> bool:
    if not stale(src, dst):
        return False
    
    video = read_video(src)
    bits = np.random.default_rng(SEED).integers(0, 2, n_blocks(video.y), dtype=np.uint8)
    cover, _ = h264_channel(video, CMP_CRF)
    diff = lambda s: np.clip(np.abs(s.y.astype(np.int16) - cover.y.astype(np.int16)) * GAIN, 0, 255).astype(np.uint8)

    top = [_panel(cover.y, cover.u, cover.v, f"oryginał, CRF {CMP_CRF}")]
    bottom = [_panel(video.y, video.u, video.v, "oryginał bez kompresji")]
    for name, method in VARIANTS:
        stego, _ = h264_channel(video.with_y(method.embed(video.y, bits, SEED)), CMP_CRF)
        top.append(_panel(stego.y, stego.u, stego.v, f"{name}, CRF {CMP_CRF}"))
        bottom.append(_panel(diff(stego), None, None, f"różnica x{GAIN}: {name}"))
    y, u, v = _grid([top, bottom])

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst[:-4] + ".tmp.mkv"
    write_video(Video(y=np.ascontiguousarray(y), u=np.ascontiguousarray(u), v=np.ascontiguousarray(v), fps=video.fps), tmp)
    try:
        os.remove(dst) if os.path.exists(dst) else None
        preview(tmp, dst)
    finally:
        os.remove(tmp)
    return True

def main():
    for src_dir, dst_dir in PAIRS:
        clips = sorted(glob.glob(os.path.join(src_dir, "*.mkv")))
        if not clips:
            print(f"{src_dir}: brak klipów")
            continue

        made = sum(preview(c, os.path.join(dst_dir, os.path.basename(c)[:-4] + ".mp4")) for c in clips)
        print(f"{src_dir}: {len(clips)} klipów, nowych kopii: {made}, katalog {dst_dir}")
        
    clips = sorted(glob.glob("data/*.mkv")) + sorted(glob.glob("data/nagrania/*.mkv"))
    made = sum(comparison(c, os.path.join(CMP_DIR, f"{os.path.basename(c)[:-4]}_crf{CMP_CRF}.mp4")) for c in clips)
    print(f"porównania: {len(clips)} klipów, nowych: {made}, katalog {CMP_DIR}")

if __name__ == "__main__":
    main()
