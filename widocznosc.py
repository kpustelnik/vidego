
from __future__ import annotations

import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from stegvid.parametry import ALPHA, DELTA, DELTA_VIS

QIM, PAIR = "QIM-DC", "para DCT"
CH = ["h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33"]
CH_LABEL = ["CRF 18", "CRF 23", "CRF 28", "CRF 33"]
POINTS = [
    (QIM, DELTA, f"QIM-DC, delta = {DELTA} (równy PSNR)"),
    (QIM, DELTA_VIS, f"QIM-DC, delta = {DELTA_VIS} (równa blokowość)"),
    (PAIR, ALPHA, f"para DCT, alfa = {ALPHA}")
]
REPEATS = (1, 3, 5, 9, 15)

def f(v):
    if v == 0:
        return "0"
    if v < 0.000005:
        return "<0,00001"
    s = f"{v:.5f}".rstrip("0") if v < 0.0001 else f"{v:.4f}" if v < 0.01 else f"{v:.3f}"
    return s.replace(".", ",")


def g(v, n):
    return f"{v:.{n}f}".replace(".", ",")


def main():
    data = {"syntetyczne": load("results/results.csv"), "nagrania": load("results/results_nagrania.csv")}
    data = {k: v for k, v in data.items() if v}
        L.append("")
    open("results/widocznosc.md", "w", encoding="utf-8").write("\n".join(L))
    with open("results/widocznosc.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for a in axes:
        a.grid(alpha=0.3)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("figures/widocznosc.png", dpi=150)
    print("\n".join(L))
    print("Zapisano results/widocznosc.md, results/widocznosc.csv, figures/widocznosc.png")


if __name__ == "__main__":
    main()
