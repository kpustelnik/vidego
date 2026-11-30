"""
Detektor z progiem ustalonym na zbiorze kalibracyjnym.

Pytanie: czy prosty detektor reaguje na ślad osadzania, czy na właściwości źródła klipów - i co zmienia kompresja H.264?

Test hipotez dla każdej klatki:
H0 - klatka pochodzi z nośnika (cover),
H1 - klatka zawiera ukryte dane (stego).

Decyzja: score >= próg oznacza "stego".

Model obserwatora: zna algorytm i jego parametry, nie zna ziarna pozycji ani klucza HMAC, nie ma oryginalnego wideo.
Widzi wideo po kanale (bez zmian albo H.264).

Detektory (proste cechy):
- LSB: pair_balance_score (wyrównanie liczności par wartości 2i i 2i+1), na wszystkich próbkach Y klatki:
    score = 1 - sum_i |h[2i] - h[2i+1]| / N;
- QIM-DC: zgodność DC z fazą siatki: średnia cos(2*pi*(DC - delta/4) / (delta/2)) po blokach klatki;
- para DCT: odsetek bloków, w których | |U[2,3] - U[3,2]| - alfa | < PAIR_TOL.

Dane i podział: 24 klipy (po 25 klatek CIF) z 7 rodzin generatorów ffmpeg.
- rodzina A (gradienty, szum Perlina, plansze strefowe, obrazy testowe): co drugi klip trafia do `calibration`, pozostałe do `same_test`;
- rodzina B (fraktale Mandelbrota i Sierpińskiego, "gra w życie"): `shifted_test` (zmiana źródła).

Wszystkie warianty jednego klipu pozostają w jednym zbiorze (brak wycieku).
Zajętość (odpowiednik bitów na piksel, bpp): 0,1 / 0,4 / 0,8 bitu na blok (QIM-DC), na próbkę (LSB);
dodatkowo 1,0 bitu na blok - tak osadza eksperyment główny.

Próg (calibrate_threshold): wyznaczany na coverach ze zbioru `calibration`, docelowy FPR = 0,10.
Potem zamrożony i bez zmian użyty na `same_test` i `shifted_test`.
Metryki: TP, TN, FP, FN, TPR, FPR, precision, accuracy; dodatkowo AUC.

Uruchomienie:  python detektor.py
Wyniki: results/detektor_wyniki.csv (score każdej klatki), results/detektor_metryki.csv,
        results/detektor_prog.csv, figures/roc.png, figures/detektor_rozklady.png
"""
from __future__ import annotations

import csv
import hashlib
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.methods import SEED, DctPair, DctQim, _blocks_view, dct2, n_blocks
from stegvid.parametry import ALPHA, COEF, DELTA, PAIR_TOL
from stegvid.video_io import ensure_from_spec, h264_channel, read_video

FRAMES = 25
DATA = os.path.join("data", "detektor")
TARGET_FPR = 0.10  # docelowy odsetek fałszywych alarmów na kalibracji
CHANNELS = {"brak_zmian": None, "h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
# wariant: (metoda, zajętość). Zajętość: bity na blok (QIM, para) albo na próbkę Y (LSB).
VARIANTS = {"cover": (None, 0.0),
            "QIM-DC 0,1": ("qim", 0.1), "QIM-DC 0,4": ("qim", 0.4), "QIM-DC 0,8": ("qim", 0.8), "QIM-DC 1,0": ("qim", 1.0),
            "para DCT 1,0": ("pair", 1.0),
            "LSB 0,1": ("lsb", 0.1), "LSB 0,4": ("lsb", 0.4), "LSB 0,8": ("lsb", 0.8)}
SCORE_OF = {"qim": "score_qim", "pair": "score_pair", "lsb": "score_lsb"}

_S = "s=352x288:r=25"
FAMILY_A = {
    # gradienty z własnego, deterministycznego generatora (ffmpeg "gradients" nie jest powtarzalny)
    "gradients": ["synth_gradient:seed=1:speed=0.03", "synth_gradient:seed=2:speed=0.08",
                  "synth_gradient:seed=3:speed=0.05", "synth_gradient:seed=4:speed=0.12"],
    "perlin": [f"perlin={_S}:octaves=4:persistence=0.5:random_mode=seed:random_seed=11",
               f"perlin={_S}:octaves=6:persistence=0.6:xscale=0.5:yscale=0.5:random_mode=seed:random_seed=12",
               f"perlin={_S}:octaves=2:persistence=0.4:tscale=0.5:random_mode=seed:random_seed=13",
               f"perlin={_S}:octaves=8:persistence=0.7:xscale=2:yscale=2:random_mode=seed:random_seed=14"],
    "zoneplate": [f"zoneplate={_S}:kx2=200:ky2=200:kt=10", f"zoneplate={_S}:kx2=60:ky2=90:kt=5:kxt=20",
                  f"zoneplate={_S}:k0=60:kx=30:ky=40:kt=8"],
    "testsrc": [f"testsrc={_S}", f"testsrc2={_S}", f"smptehdbars={_S}"],
}
FAMILY_B = {
    "mandelbrot": [f"mandelbrot={_S}",
                   f"mandelbrot={_S}:start_x=-0.743643887037158:start_y=-0.131825904205311:start_scale=0.02",
                   f"mandelbrot={_S}:start_x=-0.16:start_y=1.0405:start_scale=0.05",
                   f"mandelbrot={_S}:start_x=0.285:start_y=0.01:start_scale=0.3:maxiter=1024"],
    "sierpinski": [f"sierpinski={_S}:seed=3:type=carpet", f"sierpinski={_S}:seed=4:type=triangle",
                   f"sierpinski={_S}:seed=5:type=carpet:jump=3"],
    "life": [f"life={_S}:seed=5:mold=10:ratio=0.3:life_color=#c0c0c0:death_color=#202020:mold_color=#806040",
             f"life={_S}:seed=6:mold=25:ratio=0.5:life_color=#e0d0a0:death_color=#304050:mold_color=#a06040",
             f"life={_S}:seed=7:mold=5:ratio=0.2:life_color=#90c090:death_color=#403030:mold_color=#607080"],
}
SPLITS = ("calibration", "same_test", "shifted_test")


def clip_list():
    out = []
    i = 0
    for fam, specs in FAMILY_A.items():
        for spec in specs:
            out.append((f"{fam}{i}", f"A ({fam})", spec, "calibration" if i % 2 == 0 else "same_test"))
            i += 1
    for fam, specs in FAMILY_B.items():
        for j, spec in enumerate(specs):
            out.append((f"{fam}{j + 1}", f"B ({fam})", spec, "shifted_test"))
    return out


def ensure_clip(name, spec):
    return ensure_from_spec(spec, os.path.join(DATA, f"{name}.mkv"), frames=FRAMES)


def check_leak(jobs):
    """Wyciek danych: ten sam klip (po nazwie) LUB ta sama treść (po skrócie luminancji) w dwóch zbiorach."""
    problems = []
    by_name, by_hash = {}, {}
    for name, _, spec, split in jobs:
        by_name.setdefault(name, set()).add(split)
        y = read_video(ensure_clip(name, spec)).y
        by_hash.setdefault(hashlib.sha256(y.tobytes()).hexdigest(), []).append((name, split))

    problems += [f"klip {n} w zbiorach {sorted(s)}" for n, s in by_name.items() if len(s) > 1]
    problems += [f"identyczna treść: {group}" for group in by_hash.values() if len({s for _, s in group}) > 1]
    return problems


# Cechy
def block_coefs(y):
    flat, _ = _blocks_view(y)
    return dct2(flat).reshape(y.shape[0], -1, 8, 8)


def score_qim(y, delta=DELTA, coef=COEF):
    dc = block_coefs(y)[:, :, coef[0], coef[1]]
    return np.mean(np.cos(2 * np.pi * (dc - delta / 4) / (delta / 2)), axis=1)


def score_pair(y, alpha=ALPHA):
    c = block_coefs(y)
    d = np.abs(c[:, :, 2, 3] - c[:, :, 3, 2])
    return np.mean(np.abs(d - alpha) < PAIR_TOL, axis=1)


def pair_balance_score(frame):
    """score = 1 - sum_i |h[2i] - h[2i+1]| / N; wyższy wynik = bardziej wyrównane pary (ślad LSB)."""
    v = np.asarray(frame, dtype=np.uint8).ravel()
    h = np.bincount(v, minlength=256).astype(np.int64)
    return float(1.0 - np.abs(h[0::2] - h[1::2]).sum() / v.size)


def score_lsb(y):
    return np.array([pair_balance_score(f) for f in y])


def embed_lsb_random(y, rate, seed):
    """LSB replacement w losowo (ziarnem) wybranych próbkach Y; rate = bity na próbkę (bpp)."""
    n = int(y.size * rate)
    pos = np.random.default_rng(seed).permutation(y.size)[:n]
    bits = np.random.default_rng(seed + 1).integers(0, 2, n, dtype=np.uint8)
    out = y.copy().reshape(-1)
    out[pos] = (out[pos] & 0xFE) | bits
    return out.reshape(y.shape)


def run_clip(job):
    name, fam, spec, split = job
    video = read_video(ensure_clip(name, spec))
    y = video.y
    n = n_blocks(y)
    seed = SEED + sum(map(ord, name))  # inne pozycje i wiadomość dla każdego klipu
    stego = {}

    # Embeding
    for var, (meth, rate) in VARIANTS.items():
        if meth is None:
            stego[var] = y
        elif meth == "lsb":
            stego[var] = embed_lsb_random(y, rate, seed)
        else:
            bits = np.random.default_rng(seed).integers(0, 2, int(n * rate), dtype=np.uint8)
            stego[var] = (DctQim(DELTA, 1, COEF) if meth == "qim" else DctPair(ALPHA, 1)).embed(y, bits, seed)

    rows = []
    for ch, crf in CHANNELS.items():
        for var, sy in stego.items():
            seen = h264_channel(video.with_y(sy), crf)[0].y
            sq, sp, sl = score_qim(seen), score_pair(seen), score_lsb(seen)
            meth, rate = VARIANTS[var]
            for f in range(seen.shape[0]):
                rows.append(dict(clip=name, family=fam, split=split, variant=var, method=meth or "cover",
                                 rate=rate, label=int(meth is not None), channel=ch, frame=f,
                                 score_qim=round(float(sq[f]), 6), score_pair=round(float(sp[f]), 6),
                                 score_lsb=round(float(sl[f]), 6)))
    return rows


# Próg i metryki
def calibrate_threshold(cover_scores, target_fpr=TARGET_FPR):
    """Najniższy próg, dla którego liczba coverów z score >= próg nie przekracza floor(target_fpr * n)."""
    s = np.sort(np.asarray(cover_scores, dtype=float))
    n = s.size
    max_fp = math.floor(target_fpr * n + 1e-9)
    if max_fp >= n:
        return float(s[0])
    return float(np.nextafter(s[n - max_fp - 1], np.inf))


def confusion_counts(y_true, y_pred):
    yt, yp = np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int)
    return (int(np.sum((yt == 1) & (yp == 1))), int(np.sum((yt == 0) & (yp == 0))),
            int(np.sum((yt == 0) & (yp == 1))), int(np.sum((yt == 1) & (yp == 0))))


def safe_div(a, b):
    return float(a / b) if b else float("nan")


def auc(cov, st):
    """AUC = P(score stego > score cover) + 0,5 P(remis) (statystyka Manna-Whitneya)."""
    cov, st = np.asarray(cov, dtype=float), np.asarray(st, dtype=float)
    allv = np.concatenate([cov, st])
    order = np.argsort(allv, kind="mergesort")
    sv = allv[order]
    ranks = np.empty(len(allv))
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1] == sv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[len(cov):].sum() - len(st) * (len(st) + 1) / 2) / (len(cov) * len(st)))


def roc(cov, st):
    thr = np.unique(np.concatenate([cov, st]))[::-1]
    return (np.array([0.0] + [float(np.mean(cov >= t)) for t in thr] + [1.0]),
            np.array([0.0] + [float(np.mean(st >= t)) for t in thr] + [1.0]))


def evaluate(rows):
    metrics, thresholds = [], []
    for meth, key in SCORE_OF.items():
        for ch in CHANNELS:
            sel = [r for r in rows if r["channel"] == ch]
            cal = [r[key] for r in sel if r["split"] == "calibration" and r["label"] == 0]
            tau = calibrate_threshold(cal)
            cal_fpr = sum(s >= tau for s in cal) / len(cal)
            thresholds.append(dict(detektor=meth, kanal=ch, prog=round(tau, 6), n_cover_kalibracja=len(cal),
                                   fpr_kalibracja=round(cal_fpr, 4)))
            for split in ("same_test", "shifted_test"):
                covers = [r[key] for r in sel if r["split"] == split and r["label"] == 0]
                for var, (m, rate) in VARIANTS.items():
                    if m != meth:
                        continue
                    stegos = [r[key] for r in sel if r["split"] == split and r["variant"] == var]
                    y_true = [0] * len(covers) + [1] * len(stegos)
                    y_pred = [int(s >= tau) for s in covers + stegos]
                    tp, tn, fp, fn = confusion_counts(y_true, y_pred)
                    metrics.append(dict(split=split, wariant=var, metoda=meth, rate=rate, kanal=ch, prog=round(tau, 6),
                                        n_cover=len(covers), n_stego=len(stegos), TP=tp, TN=tn, FP=fp, FN=fn,
                                        TPR=round(safe_div(tp, tp + fn), 4), FPR=round(safe_div(fp, fp + tn), 4),
                                        precision=round(safe_div(tp, tp + fp), 4),
                                        accuracy=round(safe_div(tp + tn, tp + tn + fp + fn), 4),
                                        AUC=round(auc(covers, stegos), 4)))
    return metrics, thresholds


# Wykresy
def plots(rows, metrics, thresholds):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, gray = "#0b0b0b", "#52514e", "#8a8984"
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.color": "#e4e3df", "axes.spines.top": False,
                         "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 150,
                         "savefig.bbox": "tight", "lines.linewidth": 2})
    lab = {"brak_zmian": "bez zmian", "h264_crf18": "CRF 18", "h264_crf23": "CRF 23", "h264_crf28": "CRF 28",
           "h264_crf33": "CRF 33"}
    ramp = {"brak_zmian": "#0d366b", "h264_crf18": "#1c5cab", "h264_crf23": "#3987e5", "h264_crf28": "#86b6ef",
            "h264_crf33": "#cde2fb"}
    m_of = lambda split, var, ch, f: next(mm[f] for mm in metrics
                                          if mm["split"] == split and mm["wariant"] == var and mm["kanal"] == ch)
    scores = lambda split, var, ch, key: np.array([r[key] for r in rows if r["split"] == split and r["channel"] == ch
                                                   and r["variant"] == var])

    # ROC na same_test
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4))
    ax = axes[0]
    for ch in CHANNELS:
        f, t = roc(scores("same_test", "cover", ch, "score_qim"), scores("same_test", "QIM-DC 1,0", ch, "score_qim"))
        ax.plot(f, t, color=ramp[ch], label=f"{lab[ch]} (AUC {m_of('same_test', 'QIM-DC 1,0', ch, 'AUC'):.2f})".replace(".", ","))

    ax.plot([0, 1], [0, 1], color=gray, ls=":", lw=1)
    ax.set_title("QIM-DC, zajętość 1,0: wpływ kanału", loc="left", color=ink)
    ax.set_xlabel("FPR (fałszywe alarmy)"); ax.set_ylabel("TPR (wykrycia)")
    ax.legend(fontsize=8, loc="lower right")
    ax = axes[1]
    cols = {"QIM-DC 1,0": ("#104281", "score_qim"), "QIM-DC 0,4": ("#3987e5", "score_qim"),
            "QIM-DC 0,1": ("#9ec5f4", "score_qim"), "para DCT 1,0": ("#eb6834", "score_pair"),
            "LSB 0,4": ("#8a8984", "score_lsb")}
    
    for var, (col, key) in cols.items():
        f, t = roc(scores("same_test", "cover", "brak_zmian", key), scores("same_test", var, "brak_zmian", key))
        ax.plot(f, t, color=col, ls="--" if var.startswith("LSB") else "-",
                label=f"{var} (AUC {m_of('same_test', var, 'brak_zmian', 'AUC'):.2f})".replace(".", ","))
    ax.plot([0, 1], [0, 1], color=gray, ls=":", lw=1)
    ax.set_title("Bez kompresji: wpływ zajętości i metody", loc="left", color=ink)
    ax.set_xlabel("FPR (fałszywe alarmy)")
    ax.legend(fontsize=8, loc="lower right")
    fig.suptitle("Krzywe ROC na zbiorze same_test (przekątna = zgadywanie)", x=0.01, ha="left", color=ink)
    fig.tight_layout()
    fig.savefig(os.path.join("figures", "roc.png"))
    plt.close(fig)

    # rozkłady score na same_test i shifted_test
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.4))
    shades = {"QIM-DC 0,1": "#9ec5f4", "QIM-DC 0,4": "#3987e5", "QIM-DC 0,8": "#104281"}
    for i, split in enumerate(("same_test", "shifted_test")):
        for j, ch in enumerate(("brak_zmian", "h264_crf23")):
            ax = axes[i, j]
            cov = scores(split, "cover", ch, "score_qim")
            allv = np.concatenate([cov] + [scores(split, v, ch, "score_qim") for v in shades])
            bins = np.linspace(allv.min(), allv.max(), 40)
            ax.hist(cov, bins=bins, color=gray, alpha=0.6, label="cover")
            for v, col in shades.items():
                ax.hist(scores(split, v, ch, "score_qim"), bins=bins, histtype="step", color=col, lw=2,
                        label=f"stego, zajętość {v.split()[-1]}")
            tau = next(t["prog"] for t in thresholds if t["detektor"] == "qim" and t["kanal"] == ch)
            ax.axvline(tau, color=ink, ls="--", lw=1)
            ax.text(tau, ax.get_ylim()[1] * 0.9, " próg", fontsize=8, color=ink2)
            ax.set_title(f"{split}, {lab[ch]}", loc="left", color=ink)
            if i == 1:
                ax.set_xlabel("score detektora QIM-DC")
            if j == 0:
                ax.set_ylabel("liczba klatek")
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Rozkłady score: zamrożony próg z kalibracji na same_test i shifted_test",
                 x=0.01, ha="left", color=ink)
    fig.tight_layout()
    fig.savefig(os.path.join("figures", "detektor_rozklady.png"))
    plt.close(fig)


def main():
    t0 = time.time()
    jobs = clip_list()
    leak = check_leak(jobs)
    print("Wyciek danych (ta sama nazwa lub treść klipu w więcej niż jednym zbiorze):", "BRAK" if not leak else leak)
    if leak:
        raise SystemExit("Wyciek danych między zbiorami - popraw listę klipów.")
    
    for sp in SPLITS:
        print(f"- {sp}: {sum(j[3] == sp for j in jobs)} klipów x {FRAMES} klatek")
    rows = []
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        for res in ex.map(run_clip, jobs):
            rows += res
            print(f"- klip {res[0]['clip']} gotowy ({time.time() - t0:.0f} s)", flush=True)

    os.makedirs("results", exist_ok=True)
    os.makedirs("figures", exist_ok=True)
    with open(os.path.join("results", "detektor_wyniki.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    metrics, thresholds = evaluate(rows)
    for name, data in (("detektor_metryki.csv", metrics), ("detektor_prog.csv", thresholds)):
        with open(os.path.join("results", name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader(); w.writerows(data)

    plots(rows, metrics, thresholds)
    for t in thresholds:
        print(f"próg {t['detektor']:4s} {t['kanal']:11s} = {t['prog']:.6f}, FPR na kalibracji = {t['fpr_kalibracja']:.3f}")
    for mm in metrics:
        print(f"{mm['split']:12s} {mm['wariant']:17s} {mm['kanal']:11s} TP={mm['TP']:3d} TN={mm['TN']:3d} FP={mm['FP']:3d} "
              f"FN={mm['FN']:3d} TPR={mm['TPR']:.3f} FPR={mm['FPR']:.3f} prec={mm['precision']:.3f} "
              f"acc={mm['accuracy']:.3f} AUC={mm['AUC']:.3f}")
    print(f"Gotowe ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
