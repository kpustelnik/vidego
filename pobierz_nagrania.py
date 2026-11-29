"""Pobiera prawdziwe nagrania testowe do walidacji wyników z kolekcji Xiph (media.xiph.org/video/derf),
powszechnie stosowanych w badaniach nad kodowaniem wideo. Są w rozdzielczości CIF 352x288 i formacie YUV 4:2:0.
- akiyo - prezenterka w studiu, kamera nieruchoma, mało ruchu
- foreman - kamera z ręki, twarz, ruch i na końcu panorama budowy
- mobile - kalendarz i zabawki: bardzo dużo drobnych szczegółów, powolny ruch kamery
- bus - autobus i szybkie przesuwanie kamery
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import urllib.request

from stegvid.video_io import FFMPEG, read_video

URL = "https://media.xiph.org/video/derf/y4m/{}_cif.y4m"
SEQUENCES = ["akiyo", "foreman", "mobile", "bus"]
FRAMES = 50
W, H = 352, 288
FRAME_BYTES = W * H * 3 // 2
OUT_DIR = os.path.join("data", "nagrania")


def fetch_frames(name: str) -> bytes:
    """Pobiera nagłówek Y4M i wybrana ilosc klatek."""
    want = 200 + FRAMES * (FRAME_BYTES + 64)
    req = urllib.request.Request(
        URL.format(name),
        headers={
            "Range": f"bytes=0-{want}",
            "User-Agent": "video-research-client"
        }
    )
    data = urllib.request.urlopen(req, timeout=120).read()

    end = data.index(b"\n") + 1
    header = data[:end]
    if not header.startswith(b"YUV4MPEG2") or f"W{W} H{H}".encode() not in header:
        raise ValueError(f"{name}: nieoczekiwany nagłówek {header[:80]!r}")
    
    if b" C" in header and b"C420" not in header:
        raise ValueError(f"{name}: format inny niż YUV 4:2:0: {header!r}")
    
    out, pos = [header], end
    for _ in range(FRAMES):
        line_end = data.index(b"\n", pos) + 1
        if not data[pos:line_end].startswith(b"FRAME"):
            raise ValueError(f"{name}: uszkodzony znacznik klatki")
        
        out.append(b"FRAME\n" + data[line_end:line_end + FRAME_BYTES])
        pos = line_end + FRAME_BYTES
        if pos > len(data):
            raise ValueError(f"{name}: pobrano za mało danych")
        
    return b"".join(out)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in SEQUENCES:
        path = os.path.join(OUT_DIR, f"{name}.mkv")
        side = path + ".spec"
        if os.path.exists(path) and os.path.exists(side):
            print(f"{name}: już jest ({path})")
            continue

        y4m = fetch_frames(name)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, f"{name}.y4m")
            open(src, "wb").write(y4m)
            subprocess.run([
                FFMPEG,
                "-hide_banner",
                "-loglevel", "error",
                "-y",
                "-r", "25",
                "-i", src,
                "-frames:v", str(FRAMES),
                "-c:v", "ffv1",
                "-level", "3",
                "-pix_fmt", "yuv420p",
                "-r", "25", 
                path
            ], check=True)

        v = read_video(path)
        assert v.y.shape == (FRAMES, H, W), v.y.shape
        digest = hashlib.sha256(v.y.tobytes()).hexdigest()
        with open(side, "w", encoding="utf-8") as f:
            f.write(f"{URL.format(name)}|frames={FRAMES}|fps=25|sha256(Y)={digest}")
        print(f"{name}: zapisano {path} ({v.y.shape[0]} klatek), sha256(Y) = {digest[:16]}")


if __name__ == "__main__":
    main()
