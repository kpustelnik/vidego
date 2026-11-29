"""
DC-QIM (QIM z kompensacją zniekształceń) zamiast podstawowej QIM na DC.

DC-QIM (Chen i Wornell 2001):
krok siatki delta' = delta / a, a współczynnik przesuwamy tylko o ułamek a drogi do punktu siatki: c' = c + a * (q(c) - c).
Przy delta' = delta / a średnie zniekształcenie jest takie samo jak w podstawowej QIM z krokiem delta (a = 1), więc porównanie jest przy (w przybliżeniu) tym samym PSNR.
Mniejsze a daje większy odstęp siatek, ale współczynnik nie trafia dokładnie w punkt siatki (szum własny osadzania).

Warianty: a = 1,0 / 0,9 / 0,8 / 0,7 / 0,6 / 0,5 przy zniekształceniu odpowiadającym delta = 96 i 64,
R = 1 i R = 15; klipy syntetyczne (data/*.mkv) i nagrania (data/nagrania/*.mkv); ziarna 2026-2028;
kanały: bez zmian oraz H.264 CRF 18 / 23 / 28 / 33.

Wyniki: results/dcqim.csv, results/dcqim.md, figures/dcqim.png
"""
from __future__ import annotations

import csv
import glob
import os
import time
from concurrent.futures import ProcessPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from stegvid.methods import SEED, DctQim, n_blocks
from stegvid.metrics import ber, blockiness, mse_psnr
from stegvid.video_io import h264_channel, read_video

COMPS = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5)
BASES = (96, 64)
REPEATS = (1, 15)
CHANNELS = {"brak_zmian": None, "h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
SEEDS = (SEED, SEED + 1, SEED + 2)


def run(job):
    path, dane, seed = job
    video = read_video(path)
    blok0 = blockiness(video.y)
    rows = []
    for base in BASES:
        for a in COMPS:
            for r in REPEATS:
                m = DctQim(base / a, r, (0, 0), a)
                n = n_blocks(video.y) // r
                bits = np.random.default_rng(seed).integers(0, 2, n, dtype=np.uint8)
                st = m.embed(video.y, bits, seed)

                psnr = mse_psnr(video.y, st)[1]
                blok = blockiness(st) - blok0
                for ch, crf in CHANNELS.items():
                    seen = h264_channel(video.with_y(st), crf)[0].y
                    out, raw = m.extract(seen, n, seed, return_raw=True)
                    rows.append(dict(dane=dane, klip=os.path.basename(path)[:-4], ziarno=seed, delta_bazowa=base, a=a,
                                     delta_siatki=round(base / a, 2), R=r, kanal=ch, psnr=round(psnr, 3),
                                     blokowosc=round(blok, 4), ber=round(ber(bits, out), 6),
                                     ber_raw=round(ber(np.repeat(bits, r), raw), 6)))
    return rows


def main():
    t0 = time.time()
    jobs = [(p, "syntetyczne", s) for p in sorted(glob.glob("data/*.mkv")) for s in SEEDS]
    jobs += [(p, "nagrania", s) for p in sorted(glob.glob("data/nagrania/*.mkv")) for s in SEEDS]
    rows = []
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        for res in ex.map(run, jobs):
            rows += res
            print(f"- {res[0]['klip']} ziarno {res[0]['ziarno']} gotowe ({time.time() - t0:.0f} s)", flush=True)

    with open("results/dcqim.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    mean = lambda dane, base, a, r, ch, fld="ber": float(np.mean([float(x[fld]) for x in rows if x["dane"] == dane and
                                                                    x["delta_bazowa"] == base and x["a"] == a and
                                                                    x["R"] == r and x["kanal"] == ch]))
    pl = lambda v, n: f"{v:.{n}f}".replace(".", ",")
    fb = lambda v: "0" if v == 0 else pl(v, 3 if v >= 0.01 else 4 if v >= 0.0001 else 5)
    L = ["# DC-QIM: kompensacja zniekształceń", "",
         "a = 1 to podstawowa QIM-DC; krok siatki = delta / a, więc zniekształcenie jest w przybliżeniu stałe. "
         "Średnie z klipów i 3 ziaren.", ""]
    for dane in ("syntetyczne", "nagrania"):
        for base in BASES:
            L += [f"## {dane}, zniekształcenie jak QIM z delta = {base}", "",
                  "| a | krok siatki | PSNR [dB] | blokowość | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 | CRF 28, R = 15 | CRF 33, R = 15 |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
            for a in COMPS:
                L.append(f"| {pl(a, 1)} | {base / a:.0f} | {pl(mean(dane, base, a, 1, 'brak_zmian', 'psnr'), 1)} | "
                         f"{pl(mean(dane, base, a, 1, 'brak_zmian', 'blokowosc'), 2)} | "
                         + " | ".join(fb(mean(dane, base, a, 1, c)) for c in CHANNELS) + " | "
                         + " | ".join(fb(mean(dane, base, a, 15, c)) for c in ("h264_crf28", "h264_crf33")) + " |")
            L.append("")

    open("results/dcqim.md", "w", encoding="utf-8").write("\n".join(L))

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True)
    cols = {"h264_crf18": "#9ec5f4", "h264_crf23": "#5b9be6", "h264_crf28": "#2a78d6", "h264_crf33": "#0d3b7a"}
    for ax, base in zip(axes, BASES):
        for ch, col in cols.items():
            for dane, ls in (("syntetyczne", "-"), ("nagrania", "--")):
                ax.plot(COMPS, [max(mean(dane, base, a, 1, ch), 1e-5) for a in COMPS], color=col, ls=ls, marker="o",
                        lw=2 if ls == "-" else 1.3, label=f"{ch.replace('h264_crf', 'CRF ')}, {dane}")
        ax.set_yscale("log")
        ax.invert_xaxis()
        ax.set_xlabel("a (1 = podstawowa QIM; mniej = silniejsza kompensacja)")
        ax.set_title(f"Zniekształcenie jak QIM z delta = {base} (R = 1)", loc="left", fontsize=10.5)
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
        
    axes[0].set_ylabel("BER wiadomości (0 rysowane jako 1e-5)")
    axes[1].legend(fontsize=7, ncol=2, loc="lower left")
    fig.suptitle("DC-QIM: wpływ kompensacji zniekształceń na BER (linia ciągła: klipy syntetyczne, przerywana: nagrania)",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig("figures/dcqim.png", dpi=150)
    print("\n".join(L))
    print(f"Zapisano results/dcqim.csv, results/dcqim.md, figures/dcqim.png ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
