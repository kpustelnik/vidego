"""
Najmniejsza delta QIM-DC, przy której wiadomość jest czytelna (BER <= 0,001) przy R <= 15.

Mniejsza delta to mniej widoczne osadzanie (mniejsza blokowość, wyższy PSNR), ale słabsza odporność, którą trzeba nadrobić liczbą kopii R.
Eksperyment główny mierzy przegląd delta 32-128 tylko przy R = 1.
Tu mierzymy bezpośrednio R = 9, 15 i 25 dla każdej delty, żeby sprawdzić przewidywanie modelu dwumianowego.

Wyniki: results/minimalna_delta.csv, results/minimalna_delta.md
Uruchomienie:  python minimalna_delta.py
"""
from __future__ import annotations

import csv
import glob
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctQim, n_blocks
from stegvid.metrics import ber
from stegvid.video_io import h264_channel, read_video

DELTAS = (32, 48, 64, 96, 128)
REPEATS = (9, 15, 25)
CHANNELS = {"h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
SEEDS = (SEED, SEED + 1, SEED + 2)
LIMIT, R_MAX = 1e-3, 15


def run(job):
    path, dane, seed = job
    video = read_video(path)
    rows = []
    for d in DELTAS:
        for r in REPEATS:
            m = DctQim(d, r)
            n = n_blocks(video.y) // r
            bits = np.random.default_rng(seed).integers(0, 2, n, dtype=np.uint8)
            st = m.embed(video.y, bits, seed)
            for ch, crf in CHANNELS.items():
                out = m.extract(h264_channel(video.with_y(st), crf)[0].y, n, seed)
                rows.append(dict(dane=dane, klip=os.path.basename(path)[:-4], ziarno=seed, delta=d, R=r, kanal=ch,
                                 ber=round(ber(bits, out), 6)))
    return rows


def tail(p, r):
    return sum(math.comb(r, k) * p ** k * (1 - p) ** (r - k) for k in range(r // 2 + 1, r + 1))


def main():
    t0 = time.time()
    jobs = [(p, "syntetyczne", s) for p in sorted(glob.glob("data/*.mkv")) for s in SEEDS]
    jobs += [(p, "nagrania", s) for p in sorted(glob.glob("data/nagrania/*.mkv")) for s in SEEDS]
    rows = []
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        for res in ex.map(run, jobs):
            rows += res
            print(f"- {res[0]['klip']} ziarno {res[0]['ziarno']} gotowe ({time.time() - t0:.0f} s)", flush=True)

    with open("results/minimalna_delta.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # BER przy R = 1 z eksperymentu głównego (przegląd siły) i model dwumianowy jako kontrola
    base = {"syntetyczne": "results/results.csv", "nagrania": "results/results_nagrania.csv"}
    pl = lambda v: "0" if v == 0 else (f"{v:.3f}" if v >= 0.01 else f"{v:.4f}" if v >= 0.0001 else f"{v:.5f}").replace(".", ",")
    L = ["# Najmniejsza delta QIM-DC dająca czytelną wiadomość", "",
         f"Kryterium: średni BER wiadomości <= {pl(LIMIT)} przy R <= {R_MAX}. W komórkach: BER zmierzony przy R = 1 / 9 / 15 / 25 "
         "(R = 1 z eksperymentu głównego) oraz w nawiasie BER przewidziany przez model dwumianowy dla R = 15.", ""]
    for dane, path in base.items():
        main_rows = [x for x in csv.DictReader(open(path, encoding="utf-8")) if x["method"] == "QIM-DC" and x["experiment"] == "sila"]
        L += [f"## {dane}", "", "| delta | " + " | ".join(c.replace("h264_crf", "CRF ") for c in CHANNELS) + " |",
              "|---|" + "---|" * len(CHANNELS)]
        best = {}
        for d in DELTAS:
            cells = []
            for ch in CHANNELS:
                b1 = float(np.mean([float(x["ber"]) for x in main_rows if int(x["strength"]) == d and x["channel"] == ch]))
                raw = [float(x["ber_raw"]) for x in main_rows if int(x["strength"]) == d and x["channel"] == ch]
                meas = {r: float(np.mean([x["ber"] for x in rows if x["dane"] == dane and x["delta"] == d and x["R"] == r
                                          and x["kanal"] == ch])) for r in REPEATS}
                ok = b1 <= LIMIT or any(meas[r] <= LIMIT for r in REPEATS if r <= R_MAX)
                if ok and ch not in best:
                    best[ch] = d
                cells.append(("**" if ok else "") + f"{pl(b1)} / {pl(meas[9])} / {pl(meas[15])} / {pl(meas[25])}"
                             + ("**" if ok else "") + f" ({pl(float(np.mean([tail(p, 15) for p in raw])))})")
            L.append(f"| {d} | " + " | ".join(cells) + " |")
        L += ["", "Najmniejsza delta spełniająca kryterium: " + "; ".join(
            f"{c.replace('h264_crf', 'CRF ')}: {best.get(c, 'brak wśród 32-128')}" for c in CHANNELS) + ".", ""]

    open("results/minimalna_delta.md", "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))
    print(f"({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
