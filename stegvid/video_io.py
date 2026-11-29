"""
Wejście / wyjście wideo z wykorzystaniem ffmpeg.

Cały proces odbywa się w przestrzeni kodeka: YUV 4:2:0 (yuv420p), 8 bitów.
Dzięki temu nie ma strat na konwersji RGB <-> YUV
i jedynym źródłem zniekształceń jest celowo zastosowany kanał (kompresja H.264).
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from dataclasses import dataclass

import imageio_ffmpeg
import numpy as np

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

@dataclass
class Video:
    y: np.ndarray  # (T, H, W) uint8 - luminancja
    u: np.ndarray  # (T, H/2, W/2) uint8
    v: np.ndarray  # (T, H/2, W/2) uint8
    fps: float = 25.0

    @property
    def frames(self) -> int:
        return self.y.shape[0]

    @property
    def size(self) -> tuple[int, int]:
        """(szerokość, wysokość)"""
        return self.y.shape[2], self.y.shape[1]

    def with_y(self, y: np.ndarray) -> "Video":
        return Video(y=y, u=self.u, v=self.v, fps=self.fps)

    def to_raw(self) -> bytes:
        t = self.frames
        parts = [
            np.concatenate([self.y[i].ravel(), self.u[i].ravel(), self.v[i].ravel()])
            for i in range(t)
        ]
        return np.concatenate(parts).tobytes()


def _run(cmd: list[str], data: bytes | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, input=data, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffmpeg error ({' '.join(cmd[:6])}...):\n{proc.stderr.decode(errors='replace')[-2000:]}"
        )
    return proc


def probe(path: str) -> tuple[int, int, float]:
    """Zwraca (szerokość, wysokość, fps) pierwszego strumienia wideo."""
    proc = subprocess.run([
        FFMPEG,
        "-hide_banner",
        "-i", path
    ], capture_output=True)

    info = proc.stderr.decode(errors="replace")
    m = re.search(r"Stream #.*Video: .*?(\d{2,5})x(\d{2,5})", info)
    if not m:
        raise RuntimeError(f"Nie rozpoznano strumienia wideo w {path}")
    
    f = re.search(r"([\d.]+) fps", info)
    return int(m.group(1)), int(m.group(2)), float(f.group(1)) if f else 25.0


def read_video(path: str, max_frames: int | None = None) -> Video:
    w, h, fps = probe(path)
    if w % 2 or h % 2:
        raise ValueError(f"{path}: wymiary {w}x{h} muszą być parzyste (format YUV 4:2:0).")
    
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel", "error",
        "-i", path
    ]
    if max_frames:
        cmd += ["-frames:v", str(max_frames)]

    cmd += [
        "-f", "rawvideo",
        "-pix_fmt", "yuv420p", "-"
    ]
    raw = np.frombuffer(_run(cmd).stdout, dtype=np.uint8)
    fsz = w * h * 3 // 2
    t = raw.size // fsz
    raw = raw[: t * fsz].reshape(t, fsz)
    y = raw[:, : w * h].reshape(t, h, w).copy()
    u = raw[:, w * h : w * h + w * h // 4].reshape(t, h // 2, w // 2).copy()
    v = raw[:, w * h + w * h // 4 :].reshape(t, h // 2, w // 2).copy()
    return Video(y, u, v, fps)


def _codec_args(codec: str, crf: int | None, preset: str) -> list[str]:
    if codec == "ffv1":  # bezstratny zapis (archiwum / kanał referencyjny)
        return [
            "-c:v", "ffv1", 
            "-level", "3"
        ]
    
    if codec == "x264":
        # threads=1 -> wynik bit-w-bit powtarzalny między uruchomieniami
        return [
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-threads", "1", 
            "-pix_fmt", "yuv420p"
        ]
    raise ValueError(codec)


def write_video(video: Video, path: str, codec: str = "ffv1", crf: int | None = None, preset: str = "medium") -> int:
    """Koduje wideo do pliku, zwracajac rozmiar pliku w bajtach."""
    w, h = video.size
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-f", "rawvideo",
        "-pix_fmt", "yuv420p",
        "-s", f"{w}x{h}",
        "-r", str(video.fps),
        "-i", "-",
        *_codec_args(codec, crf, preset),
        path
    ]
    _run(cmd, video.to_raw())
    return os.path.getsize(path)


def h264_channel(video: Video, crf: int | None, preset: str = "medium") -> tuple[Video, int]:
    """
    Kanał transmisyjny: kodowanie i dekodowanie H.264 z danym CRF.

    crf=None oznacza kanał bezstratny (FFV1).
    Zwraca zdekodowane wideo i rozmiar strumienia w bajtach.
    """
    ext, codec = (".mkv", "ffv1") if crf is None else (".mp4", "x264")
    fd, path = tempfile.mkstemp(suffix=ext)
    os.close(fd)
    try:
        size = write_video(video, path, codec=codec, crf=crf, preset=preset)
        out = read_video(path)
        out.fps = video.fps
        return out, size
    finally:
        os.remove(path)


# Klipy testowe generowane syntetycznie
CLIPS = {
    "gladki": "synth_gradient:seed=7:speed=0.03",
    "grafika": "testsrc2=s={w}x{h}:r={fps}",
    "tekstura": "mandelbrot=s={w}x{h}:r={fps}",
    "chmury": "perlin=s={w}x{h}:r={fps}:octaves=6:persistence=0.6:xscale=0.6:yscale=0.6:tscale=0.4:random_mode=seed:random_seed=3",
}

# Własna funkcja ponieważ ta wbudowana w FFMPEG okazała się niedeterministyczna
def synth_gradient(seed: int, speed: float, frames: int, size: tuple[int, int], fps: float = 25.0) -> Video:
    """Deterministyczny gładki gradient: dwa kolory przejścia, kierunek obraca się z prędkością `speed`"""
    w, h = size
    rng = np.random.default_rng(seed)
    c1, c2 = rng.uniform([40, 90, 90], [120, 170, 170]), rng.uniform([140, 90, 90], [220, 170, 170])  # (Y, U, V)
    theta0, phase0 = rng.uniform(0, 2 * np.pi), rng.uniform(0, 1)

    def plane(t, ww, hh):
        yy, xx = np.mgrid[0:hh, 0:ww]
        th = theta0 + 2 * np.pi * speed * t
        s = (xx / ww - 0.5) * np.cos(th) + (yy / hh - 0.5) * np.sin(th)  # położenie wzdłuż kierunku
        u = 0.5 + 0.5 * np.sin(2 * np.pi * (s + phase0 + 0.01 * t))  # łagodne przejście 0..1
        return u

    ys, us, vs = [], [], []
    for t in range(frames):
        u_full, u_half = plane(t, w, h), plane(t, w // 2, h // 2)
        ys.append(np.round(c1[0] + (c2[0] - c1[0]) * u_full))
        us.append(np.round(c1[1] + (c2[1] - c1[1]) * u_half))
        vs.append(np.round(c1[2] + (c2[2] - c1[2]) * u_half))
        
    to8 = lambda a: np.clip(np.array(a), 0, 255).astype(np.uint8)
    return Video(y=to8(ys), u=to8(us), v=to8(vs), fps=fps)


def generate_from_spec(spec: str, out_path: str, frames: int = 50, size: tuple[int, int] = (352, 288), fps: int = 25) -> None:
    """Tworzy klip z opisu wykorzystując FFMPEG"""
    w, h = size
    if spec.startswith("synth_gradient"): # Wyjątek - własna funkcja
        opts = dict(kv.split("=") for kv in spec.split(":")[1:])
        write_video(synth_gradient(int(opts["seed"]), float(opts["speed"]), frames, size, fps), out_path, codec="ffv1")
        return

    src = spec.format(w=w, h=h, fps=fps)
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-f", "lavfi",
        "-i", src,
        "-frames:v", str(frames),
        "-pix_fmt", "yuv420p",
        "-c:v", "ffv1",
        "-level", "3", 
        out_path
    ]
    _run(cmd)


def generate_clip(name: str, out_path: str, frames: int = 50, size: tuple[int, int] = (352, 288), fps: int = 25) -> None:
    generate_from_spec(CLIPS[name], out_path, frames, size, fps)


def ensure_from_spec(spec: str, out_path: str, frames: int = 50, size: tuple[int, int] = (352, 288), fps: int = 25) -> str:
    """
    Generuje klip jeśli już nie istnieje i zwraca ścieżkę.
    """
    tag = f"{spec}|frames={frames}|size={size[0]}x{size[1]}|fps={fps}"
    side = out_path + ".spec"

    try:
        with open(side, encoding="utf-8") as f:
            same = os.path.exists(out_path) and f.read() == tag
    except OSError:
        same = False

    if not same:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        generate_from_spec(spec, out_path, frames, size, fps)
        with open(side, "w", encoding="utf-8") as f:
            f.write(tag)
    return out_path

def ensure_clip(name: str, out_path: str, frames: int = 50) -> str:
    return ensure_from_spec(CLIPS[name], out_path, frames)
