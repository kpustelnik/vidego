"""
Widoczność a odporność.
Blokowość i porównanie metod przy równej widoczności.

QIM-DC zmienia średnią jasność całych bloków 8x8, co na gładkich obszarach daje widoczną siatkę bloków.
SSIM słabo na to reaguje, więc mierzymy też blokowość: przyrost średniego skoku jasności na granicach bloków względem nośnika.

Porównujemy trzy punkty pracy:
- QIM-DC, delta = DELTA (96)     - PSNR równy parze DCT (punkt główny eksperymentu),
- QIM-DC, delta = DELTA_VIS (64) - blokowość równa parze DCT (wybór na zbiorze deweloperskim),
- para DCT, alfa = ALPHA (30).
Dane: results/results.csv (klipy syntetyczne) i results/results_nagrania.csv (nagrania z kamery).

Wyniki: results/widocznosc.md, results/widocznosc.csv, figures/widocznosc.png
Uruchomienie:  python widocznosc.py
"""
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


def load(path):
    return list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []


def mean(rows, method, strength, r, ch, field="ber"):
    v = [float(x[field]) for x in rows if x["method"] == method and x["strength"] == str(strength)
         and int(x["repeat"]) == r and x["channel"] == ch]
    assert v, (method, strength, r, ch, field)
    return float(np.mean(v))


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
    L = ["# Widoczność a odporność", "",
         "Blokowość: przyrost średniego skoku jasności na granicach bloków 8x8 względem nośnika (poziomy jasności 0-255)."
         "Im większa, tym wyraźniejsza siatka bloków. \"przed kanałem\" - obraz stego tuż po osadzeniu, \"po CRF 23\" - stego i nośnik po tej samej kompresji."
         "Średnie z klipów i 3 ziaren.", ""]
    out = []
    for name, rows in data.items():
        L += [f"## Tabela A ({name}). Jakość obrazu i widoczność (R = 1)", "",
              "| punkt pracy | PSNR [dB] | SSIM | blokowość przed kanałem | blokowość po CRF 23 |",
              "|---|---|---|---|---|"]
        for meth, st, label in POINTS:
            vals = [mean(rows, meth, st, 1, "brak_zmian", "psnr_embed_db"), mean(rows, meth, st, 1, "brak_zmian", "ssim_embed"),
                    mean(rows, meth, st, 1, "brak_zmian", "blok_embed"), mean(rows, meth, st, 1, "h264_crf23", "blok_kanal")]
            L.append(f"| {label} | {g(vals[0], 1)} | {g(vals[1], 3)} | {g(vals[2], 2)} | {g(vals[3], 2)} |")
            out.append(dict(dane=name, metoda=meth, sila=st, R=1, kanal="brak_zmian", psnr=round(vals[0], 3),
                            ssim=round(vals[1], 5), blok_embed=round(vals[2], 4), blok_crf23=round(vals[3], 4), ber=""))
            
        L += ["", f"## Tabela B ({name}). BER wiadomości przy równym PSNR i przy równej widoczności", "",
              "| punkt pracy | R | " + " | ".join(CH_LABEL) + " |", "|---|---|" + "---|" * len(CH)]
        for meth, st, label in POINTS:
            for r in REPEATS:
                vals = [mean(rows, meth, st, r, c) for c in CH]
                L.append(f"| {label if r == 1 else ''} | {r} | " + " | ".join(f(v) for v in vals) + " |")
                for c, v in zip(CH, vals):
                    out.append(dict(dane=name, metoda=meth, sila=st, R=r, kanal=c, psnr="", ssim="", blok_embed="",
                                    blok_crf23="", ber=round(v, 6)))
        L.append("")

    open("results/widocznosc.md", "w", encoding="utf-8").write("\n".join(L))
    with open("results/widocznosc.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    # rysunek: (1) blokowość a BER po CRF 23 dla przeglądu siły; (2) BER a R przy CRF 28 dla trzech punktów pracy
    syn = data["syntetyczne"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.3))
    ax = axes[0]
    for meth, col, mark, name in ((QIM, "#2a78d6", "o", "delta"), (PAIR, "#eb6834", "D", "alfa")):
        sts = sorted({x["strength"] for x in syn if x["method"] == meth and x["experiment"] == "sila"}, key=float)
        xs = [mean(syn, meth, s, 1, "brak_zmian", "blok_embed") for s in sts]
        ys = [max(mean(syn, meth, s, 1, "h264_crf23"), 1e-5) for s in sts]
        ax.plot(xs, ys, color=col, marker=mark, lw=2, label=meth)
        for x, y, s in zip(xs, ys, sts):
            ax.annotate(f"{name}={s}", (x, y), textcoords="offset points", xytext=(5, 4), fontsize=7.5, color="#555")
    ax.set_yscale("log")
    ax.set_xlabel("blokowość przed kanałem (w prawo = bardziej widoczna siatka bloków)")
    ax.set_ylabel("BER po CRF 23 (R = 1)")
    ax.set_title("Odporność a widoczność (klipy syntetyczne)", loc="left", fontsize=10.5)
    ax.legend(fontsize=8)
    ax = axes[1]
    styles = {(QIM, DELTA): ("#0d3b7a", "o"), (QIM, DELTA_VIS): ("#5b9be6", "s"), (PAIR, ALPHA): ("#eb6834", "D")}
    for name, rows in data.items():
        for meth, st, label in POINTS:
            col, mark = styles[(meth, st)]
            ax.plot(REPEATS, [max(mean(rows, meth, st, r, "h264_crf28"), 1e-5) for r in REPEATS], color=col, marker=mark,
                    ls="-" if name == "syntetyczne" else "--", lw=2 if name == "syntetyczne" else 1.4,
                    label=f"{label}, {name}")
    ax.set_yscale("log")
    ax.set_xticks(REPEATS)
    ax.set_xlabel("R (liczba kopii bitu)")
    ax.set_ylabel("BER po CRF 28 (0 rysowane jako 1e-5)")
    ax.set_title("BER po CRF 28: równa blokowość (delta 64) i równy PSNR (delta 96)", loc="left", fontsize=10)
    ax.legend(fontsize=7, loc="lower left")
    
    for a in axes:
        a.grid(alpha=0.3)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("figures/widocznosc.png", dpi=150)
    print("\n".join(L))
    print("Zapisano results/widocznosc.md, results/widocznosc.csv, figures/widocznosc.png")


if __name__ == "__main__":
    main()
