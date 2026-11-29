from __future__ import annotations

import argparse
import csv
import os
from collections import defaultdict
from math import comb

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

QIM, PAIR, LSB = "QIM-DC", "para DCT", "LSB"
from stegvid.parametry import ALPHA, DELTA
    fig.savefig(out)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="results/results.csv")
    ap.add_argument("--figures", default="figures")
    ap.add_argument("--data", default="data")

    a = ap.parse_args()
    os.makedirs(a.figures, exist_ok=True)
    print(f"Wykresy: {a.figures}/, tabele: {os.path.dirname(a.csv)}/summary.md")


if __name__ == "__main__":
    main()
