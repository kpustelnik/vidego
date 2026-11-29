"""Walidacja na prawdziwych nagraniach.
Sprawdzamy czy wyniki z klipów syntetycznych się przenoszą.

Dane:
- results/results_nagrania.csv - eksperyment uruchomiony na 4 sekwencjach testowych z kamery
- results/results.csv (4 klipy syntetyczne)

Wyniki: results/walidacja.md (tabele), results/walidacja.csv (średnie), figures/walidacja.png

Uruchomienie:
- python pobierz_nagrania.py
- python experiment.py --clips data/nagrania/akiyo.mkv data/nagrania/foreman.mkv \\
         data/nagrania/mobile.mkv data/nagrania/bus.mkv --out results/results_nagrania.csv
- python walidacja.py
"""
from __future__ import annotations

import csv
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from stegvid.parametry import ALPHA, DELTA

QIM, PAIR, LSB = "QIM-DC", "para DCT", "LSB"
CH = ["brak_zmian", "h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33"]
CH_LABEL = ["bez zmian", "CRF 18", "CRF 23", "CRF 28", "CRF 33"]
REAL_CLIPS = ["akiyo", "foreman", "mobile", "bus"]
STRENGTH = {QIM: str(DELTA), PAIR: str(ALPHA), LSB: ""}


def load(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def pick(rows, method, r, ch, clip=None):
    return [x for x in rows if x["method"] == method and x["channel"] == ch and int(x["repeat"]) == r
            and x["strength"] == STRENGTH[method] and (clip is None or x["clip"] == clip)]


def mean(rows, method, r, ch, field="ber", clip=None):
    sel = pick(rows, method, r, ch, clip)
    assert sel, (method, r, ch, clip)
    return float(np.mean([float(x[field]) for x in sel]))


def binom_tail(p, r):
    """P(Binom(r, p) > r/2) - BER po głosowaniu z r kopii przy niezależnych błędach."""
    return sum(math.comb(r, k) * p ** k * (1 - p) ** (r - k) for k in range(r // 2 + 1, r + 1))


def model(rows, method, r, ch):
    """Model dwumianowy liczony osobno dla każdego klipu i ziarna z surowym BER kopii (R = 1), średnia."""
    base = pick(rows, method, 1, ch)
    return float(np.mean([binom_tail(float(x["ber_raw"]), r) for x in base]))


def f(v):
    if v == 0:
        return "0"
    if v < 0.000005:
        return "<0.00001"
    return f"{v:.5f}".rstrip("0") if v < 0.001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"


def main():
    syn, real = load("results/results.csv"), load("results/results_nagrania.csv")
    pl = lambda s: s.replace(".", ",")
    L = ["# Walidacja na prawdziwych nagraniach", "",
         f"Te same metody i parametry (QIM-DC delta = {DELTA}, para DCT alfa = {ALPHA}), ziarna 2026-2028, "
         "kanały i R co w eksperymencie głównym. Średnie z 3 ziaren: \"syntetyczne\" to średnia z 4 klipów "
         "syntetycznych, \"nagrania\" z 4 sekwencji z kamery.", ""]

    L += ["## Tabela A. Jakość obrazu i BER przy R = 1, osobno dla każdego nagrania", "",
          "| klip | metoda | PSNR [dB] | SSIM | CRF 18 | CRF 23 | CRF 28 | CRF 33 | przyrost pliku przy CRF 23 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for clip in REAL_CLIPS:
        for m in (QIM, PAIR, LSB):
            L.append(f"| {clip} | {m} | {pl(f'{mean(real, m, 1, CH[0], "psnr_embed_db", clip):.1f}')} | "
                     f"{pl(f'{mean(real, m, 1, CH[0], "ssim_embed", clip):.3f}')} | "
                     + " | ".join(pl(f(mean(real, m, 1, c, clip=clip))) for c in CH[1:])
                     + f" | {pl(f'{mean(real, m, 1, "h264_crf23", "size_increase_pct", clip):.0f}')}% |")
    L.append("")

    L += ["## Tabela B. Redundancja: BER wiadomości, średnia z nagrań i z klipów syntetycznych", "",
          "| metoda | R | dane | CRF 18 | CRF 23 | CRF 28 | CRF 33 |", "|---|---|---|---|---|---|---|"]
    out = []
    for m in (QIM, PAIR):
        for r in (1, 3, 5, 9, 15):
            for name, rows in (("nagrania", real), ("syntetyczne", syn)):
                vals = [mean(rows, m, r, c) for c in CH[1:]]
                L.append(f"| {m} | {r} | {name} | " + " | ".join(pl(f(v)) for v in vals) + " |")
                for c, v in zip(CH[1:], vals):
                    out.append(dict(metoda=m, R=r, dane=name, kanal=c, ber=round(v, 6),
                                    model=round(model(rows, m, r, c), 6) if r > 1 else "",
                                    ber_raw=round(mean(rows, m, 1, c, "ber_raw"), 6)))
    L.append("")

    L += ["## Tabela C. Model dwumianowy na nagraniach (QIM-DC): pomiar a przewidywanie", "",
          "| kanał | surowy BER kopii p | R = 3: pomiar / model | R = 9: pomiar / model | R = 15: pomiar / model |",
          "|---|---|---|---|---|"]
    for c, lab in zip(CH[2:], CH_LABEL[2:]):
        L.append(f"| {lab} | {pl(f(mean(real, QIM, 1, c, 'ber_raw')))} | "
                 + " | ".join(f"{pl(f(mean(real, QIM, r, c)))} / {pl(f(model(real, QIM, r, c)))}" for r in (3, 9, 15)) + " |")
    L.append("")
    open("results/walidacja.md", "w", encoding="utf-8").write("\n".join(L))
    with open("results/walidacja.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    # wykres: BER a kanał, nagrania (linia ciągła) i klipy syntetyczne (przerywana)
    floor = 1e-5
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    colors = {1: "#9ec5f4", 3: "#5b9be6", 15: "#0d3b7a"}
    for ax, m in zip(axes, (QIM, PAIR)):
        for r, col in colors.items():
            ax.plot(range(5), [max(mean(real, m, r, c), floor) for c in CH], color=col, marker="o", lw=2.2,
                    label=f"R = {r}, nagrania")
            ax.plot(range(5), [max(mean(syn, m, r, c), floor) for c in CH], color=col, ls="--", lw=1.4,
                    label=f"R = {r}, syntetyczne")
        ax.plot(range(5), [max(mean(real, LSB, 1, c), floor) for c in CH], color="#888888", ls=":", marker="s",
                label="LSB, nagrania")
        ax.set_yscale("log")
        ax.set_ylim(floor * 0.7, 0.8)
        ax.axhline(0.5, color="#999999", lw=0.8, ls=":")
        ax.set_xticks(range(5), CH_LABEL)
        ax.set_title(f"{m}, {'delta' if m == QIM else 'alfa'} = {DELTA if m == QIM else ALPHA}", loc="left")
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("BER wiadomości (skala log; 0 rysowane jako 1e-5)")
    axes[1].legend(fontsize=8, loc="lower right", ncol=2)
    fig.suptitle("Walidacja: prawdziwe nagrania (linia ciągła) a klipy syntetyczne (przerywana)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig("figures/walidacja.png", dpi=150)
    print("\n".join(L))
    print("Zapisano results/walidacja.md, results/walidacja.csv, figures/walidacja.png")


if __name__ == "__main__":
    main()
