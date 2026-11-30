"""
Wykresy i tabele z results/results.csv: rysunki w figures/*.png, tabele w results/summary.md.

Uruchomienie:  python plots.py [--csv results/results.csv]
"""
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

MAIN = {QIM: float(DELTA), PAIR: float(ALPHA)}
SYM = {QIM: "delta", PAIR: "alfa"}
METHOD_COLOR = {QIM: "#2a78d6", PAIR: "#eb6834"}
BLUE = {1: "#9ec5f4", 3: "#6da7ec", 5: "#3987e5", 9: "#256abf", 15: "#104281"}
ORANGE_RAMP = ["#fbd3c1", "#f5a27f", "#eb6834", "#c4481b", "#8a2c0b"]
BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#3987e5", "#1c5cab", "#0d366b"]
GRAY = "#8a8984"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
CH = ["brak_zmian", "h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33"]
CH_LABEL = ["bez zmian", "CRF 18", "CRF 23", "CRF 28", "CRF 33"]
FLOOR = 1e-5  # BER = 0 rysowany na tym poziomie (oś log)

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 2, "lines.markersize": 6,
})


# Dane
def load(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("psnr_embed_db", "ssim_embed", "mse_embed", "ber", "ber_raw", "bits_per_frame", "size_increase_pct"):
            r[k] = float(r[k])
        r["repeat"] = int(r["repeat"])
        r["strength"] = float(r["strength"]) if r["strength"] else None
    return rows


def sila(rows, method):
    """Przegląd siły przy R = 1."""
    return [r for r in rows if r["method"] == method and r["experiment"] == "sila"]


def redund(rows, method):
    """Modyfikacja: punkt pracy metody, wszystkie R (R = 1 pochodzi z przeglądu siły)."""
    return [r for r in rows if r["method"] == method and r["strength"] == MAIN[method]
            and r["experiment"] in ("sila", "repeat")]


def lsb(rows):
    return [r for r in rows if r["method"] == LSB]


def agg(rows, key, val="ber"):
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r[val])
    return {k: (float(np.mean(v)), float(np.std(v)), len(v)) for k, v in g.items()}


def mean(rows, val):
    return float(np.mean([r[val] for r in rows]))


def theory(p, r):
    """BER po głosowaniu większościowym przy niezależnych błędach kopii z prawdop. p."""
    return sum(comb(r, k) * p**k * (1 - p) ** (r - k) for k in range(r // 2 + 1, r + 1))


def model_ber(rows):
    """Model dwumianowy dla każdego przebiegu (klip, ziarno) z jego własnym p, potem średnia.
    Uśrednianie p przed modelem zaniżałoby wynik (p różne między klipami, funkcja nieliniowa)."""
    g = defaultdict(list)
    for r in rows:
        g[r["repeat"]].append(theory(r["ber_raw"], r["repeat"]))
    return {k: float(np.mean(v)) for k, v in g.items()}


def pl(x, prec=4):
    return f"{x:.{prec}f}".replace(".", ",")


def setup_log(ax, label=True):
    ax.set_yscale("log")
    ax.set_ylim(FLOOR * 0.6, 0.8)
    ax.axhline(0.5, color=GRAY, lw=0.8, ls=":")
    if label:
        ax.text(0.02, 0.5, "losowe zgadywanie", color=INK2, fontsize=8, va="bottom", transform=ax.get_yaxis_transform())
    ax.set_yticks([1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 0.5])
    ax.set_yticklabels(["0", "0,0001", "0,001", "0,01", "0,1", "0,5"])


def channel_axis(ax):
    ax.set_xticks(np.arange(len(CH)), CH_LABEL)
    ax.set_xlabel("kanał (H.264 / libx264, preset medium)")


# Wykresy
def fig_sila(rows, out):
    """Przegląd siły osadzania dla obu metod, R = 1."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    x = np.arange(len(CH))
    lb = agg(lsb(rows), lambda r: r["channel"])
    for ax, method, ramp in zip(axes, (QIM, PAIR), (BLUE_RAMP, ORANGE_RAMP)):
        ax.plot(x, [max(lb[c][0], FLOOR) for c in CH], color=GRAY, ls="--", marker="s", label="LSB")
        sub = sila(rows, method)
        ps = agg(sub, lambda r: r["strength"], "psnr_embed_db")
        for st, col in zip(sorted(ps), ramp):
            b = agg([r for r in sub if r["strength"] == st], lambda r: r["channel"])
            lw = 3 if st == MAIN[method] else 2
            ax.plot(x, [max(b[c][0], FLOOR) for c in CH], color=col, marker="o", lw=lw,
                    label=f"{SYM[method]} = {st:g}  ({pl(ps[st][0], 1)} dB)")
            
        setup_log(ax)
        channel_axis(ax)
        ax.set_title(f"{method}" + (" - metoda bazowa" if method == QIM else " - punkt odniesienia"), loc="left", color=INK)
        ax.legend(loc="lower right", fontsize=7.5)
    axes[0].set_ylabel("BER (średnia, skala log)")
    fig.suptitle("Siła osadzania a BER po H.264 (R = 1; w nawiasie PSNR)", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_porownanie(rows, out):
    """BER w funkcji PSNR dla obu metod - porównanie przy tej samej jakości obrazu."""

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
    for ax, c in zip(axes, ["h264_crf23", "h264_crf28", "h264_crf33"]):
        for method in (QIM, PAIR):
            sub = [r for r in sila(rows, method) if r["channel"] == c]
            b = agg(sub, lambda r: r["strength"])
            p = agg(sub, lambda r: r["strength"], "psnr_embed_db")
            st = sorted(b)
            ax.plot([p[s][0] for s in st], [max(b[s][0], FLOOR) for s in st], color=METHOD_COLOR[method],
                    marker="o" if method == QIM else "D", label=method)
            
            m = MAIN[method]
            ax.plot(p[m][0], max(b[m][0], FLOOR), marker="o", ms=12, mfc="none", mec=METHOD_COLOR[method], mew=1.5)

        setup_log(ax, label=False)
        ax.invert_xaxis()
        ax.set_xlabel("PSNR(Y) po osadzeniu [dB]")
        ax.set_title(c.replace("h264_crf", "CRF "), loc="left", color=INK)

    axes[0].set_ylabel("BER (R = 1)")
    axes[0].legend(loc="lower left", fontsize=8.5)
    fig.suptitle("Porównanie metod przy tej samej jakości obrazu (kółko = wybrany punkt pracy; w prawo = gorsza jakość)",
                 x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_ber_vs_crf(rows, out):
    """Modyfikacja: redundancja R dla obu metod w punkcie pracy."""

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    x = np.arange(len(CH))
    lb = agg(lsb(rows), lambda r: r["channel"])
    for ax, method in zip(axes, (QIM, PAIR)):
        ax.plot(x, [max(lb[c][0], FLOOR) for c in CH], color=GRAY, ls="--", marker="s", label="LSB")
        main = redund(rows, method)
        for rr in sorted({r["repeat"] for r in main}):
            b = agg([r for r in main if r["repeat"] == rr], lambda r: r["channel"])
            ax.plot(x, [max(b[c][0], FLOOR) for c in CH], color=BLUE[rr], marker="o", label=f"R = {rr}")

        setup_log(ax)
        channel_axis(ax)
        ax.set_title(f"{method}, {SYM[method]} = {MAIN[method]:g}", loc="left", color=INK)
        ax.legend(loc="lower right", fontsize=8, ncol=2)

    axes[0].set_ylabel("BER wiadomości (średnia, skala log)")
    fig.suptitle("Modyfikacja: redundancja czasowa R a BER po H.264", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_theory(rows, out):
    main = redund(rows, QIM)
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6), sharey=True)
    for ax, c in zip(axes, ["h264_crf23", "h264_crf28", "h264_crf33"]):
        sub = [r for r in main if r["channel"] == c]
        rs = sorted({r["repeat"] for r in sub})
        meas = agg(sub, lambda r: r["repeat"])
        th = model_ber(sub)
        ax.plot(rs, [max(meas[r][0], FLOOR) for r in rs], color=BLUE[5], marker="o", label="pomiar")
        ax.plot(rs, [max(th[r], FLOOR) for r in rs], color=GRAY, ls="--", marker="x", label="model niezależnych błędów")
        setup_log(ax)
        ax.set_xticks(rs)
        ax.set_xlabel("R (liczba kopii bitu)")
        ax.set_title(c.replace("h264_crf", "CRF "), loc="left", color=INK)
        ax.legend(fontsize=7.5, loc="lower left")

    axes[0].set_ylabel("BER po głosowaniu")
    fig.suptitle("QIM-DC: czy błędy kopii są niezależne? Pomiar vs rozkład dwumianowy", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_tradeoff(rows, out):
    """Metoda bazowa: większa delta (koszt: PSNR) czy większe R (koszt: pojemność)?"""

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, c in zip(axes, ["h264_crf23", "h264_crf28"]):
        sub = [r for r in sila(rows, QIM) if r["channel"] == c]
        b = agg(sub, lambda r: r["strength"])
        p = agg(sub, lambda r: r["strength"], "psnr_embed_db")
        st = sorted(b)
        ax.plot([p[s][0] for s in st], [max(b[s][0], FLOOR) for s in st], color=METHOD_COLOR[QIM], marker="o",
                label="większa delta przy R = 1: płacimy jakością (pełna pojemność 1584 b/kl.)")
        for s in st:
            ax.annotate(f"delta={s:g}", (p[s][0], max(b[s][0], FLOOR)), xytext=(0, 8), textcoords="offset points",
                        fontsize=8, color=INK2, ha="center")
        
        rp = [r for r in redund(rows, QIM) if r["channel"] == c]
        br = agg(rp, lambda r: r["repeat"])
        pr = agg(rp, lambda r: r["repeat"], "psnr_embed_db")
        cap = agg(rp, lambda r: r["repeat"], "bits_per_frame")
        rs = [r for r in sorted(br) if r > 1]
        ax.plot([pr[r][0] for r in rs], [max(br[r][0], FLOOR) for r in rs], color="#1baf7a", marker="s", ls="none",
                label=f"większe R przy delta = {MAIN[QIM]:g}: płacimy pojemnością (PSNR bez zmian)")
        
        zero = [r for r in rs if br[r][0] <= FLOOR]  # kilka R z BER = 0 leży w tym samym punkcie: jeden podpis
        for r in rs:
            if r in zero[1:]:
                continue
            txt = (", ".join(f"R={z}" for z in zero) + ": BER 0") if r in zero and len(zero) > 1 else f"R={r}: {cap[r][0]:.0f} b/kl."
            ax.annotate(txt, (pr[r][0], max(br[r][0], FLOOR)), xytext=(-8, 0),
                        textcoords="offset points", fontsize=8, color=INK2, va="center", ha="right")

        setup_log(ax, label=False)
        ax.invert_xaxis()
        ax.set_xlabel("PSNR(Y) po osadzeniu [dB]  (w prawo = gorsza jakość)")
        ax.set_title(c.replace("h264_crf", "CRF "), loc="left", color=INK)

    axes[0].set_ylabel("BER wiadomości")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", fontsize=8.5, bbox_to_anchor=(1.0, 1.02))
    fig.suptitle("QIM-DC, koszt odporności: jakość obrazu (delta)\nczy pojemność (R)?", x=0.01, y=1.02, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_clips(rows, out):
    main = redund(rows, QIM)
    clips = list(dict.fromkeys(r["clip"] for r in main))
    fig, axes = plt.subplots(1, len(clips), figsize=(2.7 * len(clips), 3.4), sharey=True)
    axes = np.atleast_1d(axes)
    x = np.arange(len(CH))
    for ax, cl in zip(axes, clips):
        for rr in (1, 5, 15):
            a = agg([r for r in main if r["clip"] == cl and r["repeat"] == rr], lambda r: r["channel"])
            if a:
                ax.plot(x, [max(a[c][0], FLOOR) for c in CH], color=BLUE[rr], marker="o", label=f"R={rr}")

        setup_log(ax)
        ax.set_xticks(x, ["bez zm.", "18", "23", "28", "33"], fontsize=8)
        ax.set_title(cl, loc="left", color=INK)
        ax.set_xlabel("CRF")

    axes[0].set_ylabel("BER wiadomości")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncol=3, fontsize=8.5, bbox_to_anchor=(1.0, 1.0))
    fig.suptitle(f"Zależność od treści wideo (QIM-DC, delta = {MAIN[QIM]:g})", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_frames(data_dir, out, clip="tekstura", frame=25):
    """Ta sama klatka i ten sam wycinek: oryginał, QIM-DC, para DCT, różnice."""
    from stegvid.methods import SEED, DctPair, DctQim, n_blocks
    from stegvid.metrics import psnr, ssim
    from stegvid.video_io import read_video

    v = read_video(os.path.join(data_dir, f"{clip}.mkv"))
    bits = np.random.default_rng(SEED).integers(0, 2, n_blocks(v.y), dtype=np.uint8)
    q = DctQim(MAIN[QIM], 1).embed(v.y, bits, SEED)
    p = DctPair(MAIN[PAIR], 1).embed(v.y, bits, SEED)

    crop = (slice(64, 192), slice(16, 176))
    dq = np.abs(q[frame].astype(int) - v.y[frame].astype(int))
    dp = np.abs(p[frame].astype(int) - v.y[frame].astype(int))
    panels = [(v.y[frame][crop], "oryginał (wycinek)"),
              (q[frame][crop], f"QIM-DC, delta={MAIN[QIM]:g}: {pl(psnr(v.y, q), 1)} dB, SSIM {pl(ssim(v.y, q), 2)}"),
              (p[frame][crop], f"para, alfa=30: {pl(psnr(v.y, p), 1)} dB, SSIM {pl(ssim(v.y, p), 2)}"),
              (np.clip(dq[crop] * 16, 0, 255), "różnica x16 (QIM-DC)"),
              (np.clip(dp[crop] * 16, 0, 255), "różnica x16 (para DCT)")]
    
    fig, axes = plt.subplots(1, 5, figsize=(15, 2.8))
    for ax, (img, t) in zip(axes, panels):
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="nearest")
        ax.set_title(t, fontsize=8.5, loc="left", color=INK)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


# Tabele
def summary(rows, out):
    L = ["# Wyniki eksperymentu\n"]
    n_cl = len({r["clip"] for r in rows})
    n_sd = len({r["seed"] for r in rows})
    L.append(f"Średnie po {n_cl} klipach x {n_sd} ziarna (+/- oznacza odchylenie standardowe).\n")

    L.append("## T1. Siła osadzania x kanał (R = 1), obie metody. W kolumnach kanałów: BER\n")
    L.append("| metoda | siła | MSE | PSNR [dB] | SSIM | " + " | ".join(CH_LABEL) + " |")
    L.append("|---|---|---|---|---|" + "---|" * len(CH))
    lb = lsb(rows)
    a = agg(lb, lambda r: r["channel"])
    L.append(f"| {LSB} | - | {mean(lb, 'mse_embed'):.4f} | {mean(lb, 'psnr_embed_db'):.2f} | {mean(lb, 'ssim_embed'):.4f} | "
             + " | ".join(pl(a[c][0]) for c in CH) + " |")
    for method in (QIM, PAIR):
        sub = sila(rows, method)
        for st in sorted({r["strength"] for r in sub}):
            s = [r for r in sub if r["strength"] == st]
            a = agg(s, lambda r: r["channel"])
            name = f"**{method}**" if st == MAIN[method] else method
            L.append(f"| {name} | {SYM[method]}={st:g} | {mean(s, 'mse_embed'):.3f} | {mean(s, 'psnr_embed_db'):.2f} | "
                     f"{mean(s, 'ssim_embed'):.4f} | " + " | ".join(pl(a[c][0]) for c in CH) + " |")
    L.append("")

    L.append("## T2. Modyfikacja: redundancja R w punkcie pracy: BER, średnia +/- odchylenie standardowe\n")
    L.append("| metoda | R | bitów/klatkę | PSNR [dB] | " + " | ".join(CH_LABEL) + " |")
    L.append("|---|---|---|---|" + "---|" * len(CH))
    for method in (QIM, PAIR):
        main = redund(rows, method)
        for rr in sorted({r["repeat"] for r in main}):
            s = [r for r in main if r["repeat"] == rr]
            a = agg(s, lambda r: r["channel"])
            L.append(f"| {method} {SYM[method]}={MAIN[method]:g} | {rr} | {s[0]['bits_per_frame']:.0f} | "
                     f"{mean(s, 'psnr_embed_db'):.2f} | " + " | ".join(f"{pl(a[c][0])} +/- {pl(a[c][1])}" for c in CH) + " |")
    L.append("")

    L.append("## T2a. Te same wyniki jako surowe liczby: błędne bity / wszystkie odczytane bity "
             "(suma z 4 klipów x 3 ziaren)\n")
    L.append("| metoda | R | " + " | ".join(CH_LABEL) + " |")
    L.append("|---|---|" + "---|" * len(CH))
    sp = lambda n: f"{n:,}".replace(",", " ")
    for method in (QIM, PAIR):
        main = redund(rows, method)
        for rr in sorted({r["repeat"] for r in main}):
            cells = []
            for c in CH:
                s = [r for r in main if r["repeat"] == rr and r["channel"] == c]
                errors = sum(round(r["ber"] * int(r["payload_bits"])) for r in s)
                total = sum(int(r["payload_bits"]) for r in s)
                cells.append(f"{sp(errors)} / {sp(total)}")
            L.append(f"| {method} {SYM[method]}={MAIN[method]:g} | {rr} | " + " | ".join(cells) + " |")
    L.append("")

    L.append("## T3. QIM-DC: surowy BER kopii vs BER po głosowaniu vs model dwumianowy\n")
    L.append("Model: BER_R = P(Binom(R, p) > R/2), liczony dla każdego przebiegu (klip, ziarno) z jego własnym p, potem uśredniony.\n")
    L.append("| kanał | R | surowy BER kopii p | BER zmierzony | BER z modelu | pomiar / model |\n|---|---|---|---|---|---|")
    main = redund(rows, QIM)
    for c in ["h264_crf23", "h264_crf28", "h264_crf33"]:
        s = [r for r in main if r["channel"] == c]
        th = model_ber(s)
        for rr in sorted({r["repeat"] for r in s}):
            sr = [r for r in s if r["repeat"] == rr]
            m = mean(sr, "ber")
            ratio = f"{m / th[rr]:.1f}".replace(".", ",") if th[rr] > 1e-6 else "-"
            L.append(f"| {c} | {rr} | {pl(mean(sr, 'ber_raw'))} | {pl(m, 5)} | {pl(th[rr], 5)} | {ratio} |")
    L.append("")

    L.append("## T4. BER wg klipu (punkt pracy, R = 1 / 5 / 15)\n")
    clips = list(dict.fromkeys(r["clip"] for r in rows))
    L.append("| metoda | klip | R | SSIM | CRF 23 | CRF 28 | CRF 33 |\n|---|---|---|---|---|---|---|")
    for method in (QIM, PAIR):
        main = redund(rows, method)
        for cl in clips:
            for rr in (1, 5, 15):
                s = [r for r in main if r["clip"] == cl and r["repeat"] == rr]
                if s:
                    a = agg(s, lambda r: r["channel"])
                    L.append(f"| {method} | {cl} | {rr} | {mean(s, 'ssim_embed'):.4f} | "
                             + " | ".join(pl(a[c][0]) for c in ["h264_crf23", "h264_crf28", "h264_crf33"]) + " |")
    L.append("")

    L.append("## T5. Przyrost rozmiaru pliku względem nośnika (punkt pracy, R = 1) [%]\n")
    L.append("| metoda | klip | CRF 18 | CRF 23 | CRF 28 | CRF 33 |\n|---|---|---|---|---|---|")
    for name, s in [(LSB, lsb(rows))] + [(f"{m} {SYM[m]}={MAIN[m]:g}", [r for r in sila(rows, m) if r["strength"] == MAIN[m]])
                                         for m in (QIM, PAIR)]:
        for cl in clips:
            a = agg([r for r in s if r["clip"] == cl], lambda r: r["channel"], "size_increase_pct")
            L.append(f"| {name} | {cl} | " + " | ".join(f"{a[c][0]:+.0f}" for c in CH[1:]) + " |")
    L.append("")
    L += capacity_tables(rows)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


# Pojemność
FPS = 25
HEADER_SLOTS = 64 * 51   # nagłówek ramki (8 B) zapisany z R = 51 (CLI)
TAG_BYTES = 32           # HMAC-SHA256
TARGET_BER = 1e-3        # próg użytecznego odczytu


def h2(p):
    """Entropia binarna; 1 - h2(p) = pojemność kanału binarnego symetrycznego (Shannon)."""
    return 0.0 if p <= 0 or p >= 1 else -p * np.log2(p) - (1 - p) * np.log2(1 - p)


def capacity_info(rows):
    """Wymiary nośnika z danych: liczba bloków na klatkę, klatek, pikseli Y."""
    r0 = next(r for r in rows if r["experiment"] == "sila" and r["repeat"] == 1)
    blocks = int(r0["payload_bits"])
    frames = round(blocks / r0["bits_per_frame"])
    return blocks, frames


def usable(rows, method, ch):
    """Najmniejsze zmierzone R, przy którym średni BER <= TARGET_BER (None, jeśli żadne)."""
    main = [r for r in redund(rows, method) if r["channel"] == ch]
    b = agg(main, lambda r: r["repeat"])
    ok = [rr for rr in sorted(b) if b[rr][0] <= TARGET_BER]
    return (ok[0], b[ok[0]][0]) if ok else (None, min(b[rr][0] for rr in b))


def shannon_bits_per_frame(rows, method, ch, blocks_per_frame):
    sub = [r for r in sila(rows, method) if r["strength"] == MAIN[method] and r["channel"] == ch]
    p = mean(sub, "ber_raw")
    return p, blocks_per_frame * (1 - h2(p))


def capacity_tables(rows):
    blocks, frames = capacity_info(rows)
    bpf = blocks / frames
    y_samples = frames * 352 * 288
    th = lambda n: f"{n:,.0f}".replace(",", " ")  # separator tysięcy: spacja
    L = ["## T6. Pojemność surowa i netto (klip CIF 352x288, "
         f"{frames} klatek = {frames / FPS:g} s przy {FPS} fps)\n",
         "B_raw = liczba miejsc x bity na miejsce.\n",
         "| metoda | miejsca | B_raw [bit] | [B] | b/klatkę | kb/s |\n|---|---|---|---|---|---|"]
    for name, n, unit in [("LSB, tylko Y (c = 1, k = 1)", y_samples, "próbek"),
                          ("LSB, Y + Cb + Cr 4:2:0", int(y_samples * 1.5), "próbek"),
                          ("QIM-DC / para (1 bit na blok 8x8)", blocks, "bloków")]:
        L.append(f"| {name} | {th(n)} {unit} | {th(n)} | {th(n // 8)} | {th(n / frames)} | {pl(n / frames * FPS / 1000, 1)} |")
    L.append("")
    L.append("Pojemność netto metod blokowych z redundancją R (wiadomość wypełnia wszystkie bloki). Ostatnia kolumna: "
             f"maksymalny ładunek w ramce STG1+HMAC z CLI (nagłówek {HEADER_SLOTS} bloków, tag {TAG_BYTES} B).\n")
    L.append("| R | bity wiadomości | [B] | b/klatkę | b/s | maks. ładunek w ramce [B] |\n|---|---|---|---|---|---|")
    for rr in (1, 3, 5, 9, 15):
        n = blocks // rr
        frame_payload = (blocks - HEADER_SLOTS) // rr // 8 - TAG_BYTES
        L.append(f"| {rr} | {th(n)} | {th(n // 8)} | {th(n / frames)} | {th(n / frames * FPS)} | {th(frame_payload)} |")
    L.append("")
    L.append("## T7. Pojemność użyteczna (BER do 0,001) a granica Shannona\n")
    L.append("Użyteczna = największa zmierzona pojemność netto (najmniejsze R) ze średnim BER nie większym niż 0,001. "
             "Granica Shannona = bloki na klatkę x (1 - h(p)) dla surowego BER kopii p - to górna granica dla "
             "*dowolnego* kodu korekcyjnego w modelu kanału binarnego symetrycznego (błędy niezależne), "
             "liczona dla średniego p, więc przybliżona.\n")
    L.append("| metoda | kanał | p (kopia) | najmniejsze R z BER do 0,001 | użyteczna [b/klatkę] | granica Shannona [b/klatkę] |")
    L.append("|---|---|---|---|---|---|")
    for method in (QIM, PAIR):
        for ch in CH[1:]:
            r_ok, b = usable(rows, method, ch)
            p, sh = shannon_bits_per_frame(rows, method, ch, bpf)
            use = f"{bpf / r_ok:.0f}" if r_ok else f"0 (R = 15: BER {pl(b, 4)})"
            L.append(f"| {method} | {ch.replace('h264_crf', 'CRF ')} | {pl(p)} | {r_ok or '-'} | {use} | {sh:.0f} |")
    L.append("")
    return L


def fig_capacity(rows, out):
    """Pojemność użyteczna (kod powtórzeniowy, zmierzona) vs granica Shannona dla każdego kanału."""
    blocks, frames = capacity_info(rows)
    bpf = blocks / frames
    chans = CH[1:]
    x = np.arange(len(chans))
    w = 0.27
    fig, ax = plt.subplots(figsize=(8, 4))
    for i, method in enumerate((QIM, PAIR)):
        vals = []
        for ch in chans:
            r_ok, _ = usable(rows, method, ch)
            vals.append(bpf / r_ok if r_ok else 0)
        bars = ax.bar(x + (i - 1) * w, vals, w * 0.92, color=METHOD_COLOR[method], label=f"{method} + kod powtórzeniowy (zmierzone)")
        for bx, v in zip(bars, vals):
            ax.text(bx.get_x() + bx.get_width() / 2, v + 15, f"{v:.0f}" if v else "0", ha="center", fontsize=8, color=INK2)

    sh = [shannon_bits_per_frame(rows, QIM, ch, bpf)[1] for ch in chans]
    bars = ax.bar(x + w, sh, w * 0.92, color="none", edgecolor=METHOD_COLOR[QIM], hatch="///", lw=1.2,
                  label="QIM-DC: granica Shannona (teoria, dowolny kod)")
    
    for bx, v in zip(bars, sh):
        ax.text(bx.get_x() + bx.get_width() / 2, v + 15, f"{v:.0f}", ha="center", fontsize=8, color=INK2)

    ax.axhline(bpf, color=GRAY, ls=":", lw=1)
    ax.text(len(chans) - 0.55, bpf + 12, f"B_raw = {bpf:.0f} b/klatkę (R = 1, bez błędów)", ha="right", va="bottom",
            fontsize=8, color=INK2)
    ax.set_xticks(x, [c.replace("h264_crf", "CRF ") for c in chans])
    ax.set_ylabel(f"bity wiadomości na klatkę (BER do 0,001)")
    ax.set_ylim(0, bpf * 1.25)
    ax.set_title("Pojemność użyteczna po H.264: kod powtórzeniowy vs granica teoretyczna", loc="left", color=INK)
    ax.legend(fontsize=8, loc="upper right", bbox_to_anchor=(1.0, 0.78))
    fig.savefig(out)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="results/results.csv")
    ap.add_argument("--figures", default="figures")
    ap.add_argument("--data", default="data")

    a = ap.parse_args()
    os.makedirs(a.figures, exist_ok=True)

    rows = load(a.csv)
    fig_sila(rows, os.path.join(a.figures, "sila_vs_crf.png"))
    fig_porownanie(rows, os.path.join(a.figures, "porownanie_metod.png"))
    fig_ber_vs_crf(rows, os.path.join(a.figures, "ber_vs_crf.png"))
    fig_theory(rows, os.path.join(a.figures, "teoria_vs_pomiar.png"))
    fig_tradeoff(rows, os.path.join(a.figures, "kompromis.png"))
    fig_clips(rows, os.path.join(a.figures, "klipy.png"))
    fig_capacity(rows, os.path.join(a.figures, "pojemnosc.png"))
    if os.path.exists(os.path.join(a.data, "tekstura.mkv")):
        fig_frames(a.data, os.path.join(a.figures, "klatki.png"))
    summary(rows, os.path.join(os.path.dirname(a.csv), "summary.md"))
    print(f"Wykresy: {a.figures}/, tabele: {os.path.dirname(a.csv)}/summary.md")


if __name__ == "__main__":
    main()
