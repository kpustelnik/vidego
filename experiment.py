"""
Badanie modyfikacji: czy redundancja czasowa zmniejsza BER ukrytej wiadomości po kompresji H.264?

Dwie metody osadzania, ta sama modyfikacja (redundancja R), ten sam kanał:
- QIM-DC    - metoda bazowa projektu: QIM na współczynniku DC bloków 8x8, krok delta
- para DCT  - punkt odniesienia: bit w relacji U[2,3]/U[3,2], margines alpha
- LSB       - podmiana najmłodszego bitu, punkt odniesienia bez odporności

Dla każdej metody DCT:
- sila   - przegląd siły przy R = 1 (QIM: delta 32..128, para: alpha 4..100)
- repeat - MODYFIKACJA: R in {3, 5, 9, 15} w punkcie pracy (na podstawie parametrow).
    R = 1 to odpowiedni wiersz z eksperymentu 'sila'

Kanały: brak_zmian (FFV1) oraz H.264/libx264 CRF 18 / 23 / 28 / 33.

Każdy wariant DCT wypełnia WSZYSTKIE bloki 8x8 wszystkich klatek, więc przy stałej sile
zniekształcenie jest takie samo dla każdego R - kosztem redundancji jest tylko pojemność.
Powtórzenia: ziarna 2026, 2027, 2028 (pozycje bloków + losowa wiadomość).

Uruchomienie:  python experiment.py
               python experiment.py --quick
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctPair, DctQim, Lsb, n_blocks
from stegvid.parametry import ALPHA, DELTA, DELTA_VIS
from stegvid.metrics import ber, blockiness, mse_psnr, ssim
from stegvid.video_io import CLIPS, ensure_clip, h264_channel, read_video

CHANNELS = {"brak_zmian": None, "h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
QIM, PAIR, LSB = "QIM-DC", "para DCT", "LSB"
STRENGTHS = {QIM: (32, 48, 64, 96, 128), PAIR: (4, 12, 30, 60, 100)}
MAIN = {QIM: DELTA, PAIR: ALPHA}  # punkty pracy wybrane na zbiorze deweloperskim
REPEATS = (1, 3, 5, 9, 15)
FACTORY = {QIM: lambda s, r: DctQim(s, r), PAIR: lambda s, r: DctPair(s, r)}

FIELDS = ["experiment", "clip", "seed", "method", "strength", "repeat", "channel",
          "payload_bits", "bits_per_frame", "mse_embed", "psnr_embed_db", "ssim_embed",
          "ber", "ber_raw", "size_bytes", "cover_size_bytes", "size_increase_pct", "blok_embed", "blok_kanal"]


def run_clip(job: tuple) -> list[dict]:
    clip, path, seeds, channels, strengths, repeats, vis = job
    video = read_video(path)
    t = video.frames

    rows: list[dict] = []
    cover_out = {ch: h264_channel(video, crf) for ch, crf in channels.items()}
    cover_size = {ch: out[1] for ch, out in cover_out.items()}
    cover_blok = {ch: blockiness(out[0].y) for ch, out in cover_out.items()}  # blokowość nośnika po kanale
    blok0 = blockiness(video.y)

    def evaluate(experiment, name, method, seed, strength: float | str = "", repeat=1):
        n_bits = n_blocks(video.y) // repeat  # wiadomość wypełnia wszystkie bloki

        bits = np.random.default_rng(seed).integers(0, 2, n_bits, dtype=np.uint8)
        stego_y = method.embed(video.y, bits, seed)
        
        mse, psnr = mse_psnr(video.y, stego_y)
        s = ssim(video.y, stego_y)
        blok_e = blockiness(stego_y) - blok0  # przyrost blokowości przez osadzenie
        for ch, crf in channels.items():
            received, size = h264_channel(video.with_y(stego_y), crf)
            out, raw = method.extract_raw(received.y, n_bits, seed)
            rows.append(dict(
                experiment=experiment, clip=clip, seed=seed, method=name, strength=strength,
                repeat=repeat, channel=ch, payload_bits=n_bits, bits_per_frame=round(n_bits / t, 2),
                mse_embed=round(mse, 4), psnr_embed_db=round(psnr, 2), ssim_embed=round(s, 5),
                ber=round(ber(bits, out), 6), ber_raw=round(ber(np.repeat(bits, repeat), raw), 6),
                size_bytes=size, cover_size_bytes=cover_size[ch],
                size_increase_pct=round(100 * (size / cover_size[ch] - 1), 2),
                blok_embed=round(blok_e, 4), blok_kanal=round(blockiness(received.y) - cover_blok[ch], 4)))

    for seed in seeds:
        evaluate("lsb", LSB, Lsb(), seed)
        for name, make in FACTORY.items():
            for st in strengths[name]:
                evaluate("sila", name, make(st, 1), seed, st, 1)
            for r in repeats:
                if r > 1:
                    evaluate("repeat", name, make(MAIN[name], r), seed, MAIN[name], r)
        # równa widoczność
        if vis:
            for r in repeats:
                if r > 1 or DELTA_VIS not in strengths[QIM]:
                    evaluate("widocznosc", QIM, DctQim(DELTA_VIS, r), seed, DELTA_VIS, r)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data", help="katalog z klipami (generowane, jeśli brak)")
    ap.add_argument("--out", default=None,
                    help="plik wynikowy (domyślnie results/results.csv; z --quick results/results_quick.csv)")
    ap.add_argument("--frames", type=int, default=50, help="liczba klatek generowanych klipów")
    ap.add_argument("--seeds", type=int, default=3, help=f"liczba powtórzeń (ziarna {SEED}, {SEED + 1}, ...)")
    ap.add_argument("--clips", nargs="*", default=list(CLIPS), help="nazwy klipów lub ścieżki do własnych plików wideo")
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--quick", action="store_true", help="szybki test: 1 klip, 1 ziarno, mniej wariantów")
    a = ap.parse_args()
    if a.out is None:  # szybki test nie może nadpisać wyników pełnego eksperymentu
        a.out = "results/results_quick.csv" if a.quick else "results/results.csv"

    os.makedirs(a.data, exist_ok=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    seeds = [SEED + i for i in range(a.seeds)]
    channels, strengths, repeats, clips = CHANNELS, STRENGTHS, REPEATS, a.clips
    if a.quick:
        clips, seeds, repeats = clips[:1], [SEED], (1, 5)
        strengths = {k: (MAIN[k],) for k in MAIN}
        channels = {k: CHANNELS[k] for k in ("brak_zmian", "h264_crf23")}

    jobs = []
    for c in clips:
        if os.path.exists(c):  # własny plik wideo
            name, path = os.path.splitext(os.path.basename(c))[0], c
        else:
            name, path = c, os.path.join(a.data, f"{c}.mkv")
            ensure_clip(c, path, frames=a.frames)
        jobs.append((name, path, seeds, channels, strengths, repeats, not a.quick))

    t0 = time.time()
    rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for res in ex.map(run_clip, jobs):
            rows += res
            print(f"- klip '{res[0]['clip']}' gotowy ({len(res)} wierszy, {time.time() - t0:.0f} s)", flush=True)

    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Zapisano {len(rows)} wierszy do {a.out}  ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
