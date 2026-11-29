"""
Wybór parametrów na osobnym zbiorze deweloperskim.

Wybór następuje wg:
1. Budżetu jakości: PSNR metody pary DCT przy alfa = 30 (wartość z laboratoriów).
2. Delta dla QIM-DC: wartość z siatki {32, 48, 64, 96, 128}, której PSNR jest najbliższe budżetowi
    (obie metody porównujemy przy tej samej jakości).
3. Współczynnik DCT: spośród (0,0), (0,1), (1,1), (2,1) ten z najniższym BER po H.264 CRF 23
    (R = 1, wybrana delta); przy remisie wyższe SSIM.
4. Cechy detektora: dla QIM-DC wariant "ze znakiem" (cos fazy) albo "bez znaku" (długość wektora średniej fazy),
    dla metody pary DCT tolerancja {0,5; 1,0; 1,5; 3,0}.
    Wybór: najwyższe średnie AUC (cover a stego, pełne wypełnienie) dla kanałów: bez zmian i CRF 23.
5. Delta równej widoczności (dodane po zauważeniu, że QIM-DC daje widoczną blokowość): przyrost
    blokowości metody pary DCT przy alfa = 30 to budżet widoczności.
    Wybieramy deltę z siatki {32, 40, 48, 56, 64, 80, 96}, której przyrost blokowości
    jest najbliższy temu budżetowi. Ten punkt pracy służy tylko do porównania przy równej widoczności.

Uruchomienie:  python wybor_parametrow.py
Wyniki: results/wybor_parametrow.md, results/wybor_parametrow.csv
"""
from __future__ import annotations

import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from detektor import auc, block_coefs
from stegvid.methods import SEED, DctPair, DctQim, n_blocks
from stegvid.metrics import ber, blockiness, mse_psnr, ssim
from stegvid import parametry
from stegvid.video_io import ensure_from_spec, h264_channel, read_video

FRAMES = 25
DATA = os.path.join("data", "dev")
_S = "s=352x288:r=25"
DEV = {
    "dev_gradients1": "synth_gradient:seed=21:speed=0.04",
    "dev_gradients2": "synth_gradient:seed=22:speed=0.10",
    "dev_perlin1": f"perlin={_S}:octaves=5:persistence=0.55:random_mode=seed:random_seed=31",
    "dev_perlin2": f"perlin={_S}:octaves=3:persistence=0.5:xscale=1.5:yscale=1.5:random_mode=seed:random_seed=32",
    "dev_mandelbrot1": f"mandelbrot={_S}:start_x=-1.25066:start_y=0.02012:start_scale=0.05",
    "dev_mandelbrot2": f"mandelbrot={_S}:start_x=-0.7453:start_y=0.1127:start_scale=0.01",
    "dev_zoneplate1": f"zoneplate={_S}:kx2=120:ky2=40:kt=6",
    "dev_sierpinski1": f"sierpinski={_S}:seed=9:type=triangle",
    "dev_life1": f"life={_S}:seed=21:mold=15:ratio=0.4:life_color=#b0b0d0:death_color=#282828:mold_color=#7a5030",
}
DELTAS = (32, 48, 64, 96, 128)
DELTAS_VIS = (32, 40, 48, 56, 64, 80, 96)  # siatka dla kroku 5 (równa widoczność)
COEFS = ((0, 0), (0, 1), (1, 1), (2, 1))
ALPHA_PAIR = 30
TOLS = (0.5, 1.0, 1.5, 3.0)
USED = {"delta": parametry.DELTA, "coef": parametry.COEF, "cecha_qim": parametry.QIM_FEATURE,
        "tolerancja_pary": parametry.PAIR_TOL, "delta_widocznosc": parametry.DELTA_VIS}


def ensure(name):
    return ensure_from_spec(DEV[name], os.path.join(DATA, f"{name}.mkv"), frames=FRAMES)


def qim_scores(y, delta, coef):
    c = block_coefs(y)[:, :, coef[0], coef[1]]
    signed = np.mean(np.cos(2 * np.pi * (c - delta / 4) / (delta / 2)), axis=1)
    unsigned = np.abs(np.mean(np.exp(2j * np.pi * c / (delta / 2)), axis=1))
    return {"ze znakiem": signed, "bez znaku": unsigned}


def pair_scores(y, alpha=ALPHA_PAIR):
    c = block_coefs(y)
    d = np.abs(c[:, :, 2, 3] - c[:, :, 3, 2])
    return {t: np.mean(np.abs(d - alpha) < t, axis=1) for t in TOLS}


def stage_quality(name):
    """PSNR dla siatki delta i alfa pary DCT; BER i SSIM dla współczynników."""
    v = read_video(ensure(name))
    y = v.y

    bits = np.random.default_rng(SEED).integers(0, 2, n_blocks(y), dtype=np.uint8)
    pair_y = DctPair(ALPHA_PAIR, 1).embed(y, bits, SEED)
    
    out = {"psnr_pair": mse_psnr(y, pair_y)[1], "blok_pair": blockiness(pair_y) - blockiness(y)}
    for d in DELTAS_VIS:  # przyrost blokowości QIM-DC dla siatki delta
        out[f"blok_qim_{d}"] = blockiness(DctQim(d, 1).embed(y, bits, SEED)) - blockiness(y)
    for d in DELTAS:
        out[f"psnr_qim_{d}"] = mse_psnr(y, DctQim(d, 1).embed(y, bits, SEED))[1]
    for d in DELTAS: # BER współczynników liczymy dla każdej delty
        for coef in COEFS:
            m = DctQim(d, 1, coef)
            st = m.embed(y, bits, SEED)
            seen = h264_channel(v.with_y(st), 23)[0].y
            out[f"ber_{d}_{coef}"] = ber(bits, m.extract(seen, bits.size, SEED))
            out[f"ssim_{d}_{coef}"] = ssim(y, st)
    return name, out


def stage_detector(job):
    """wyniki cech dla cover i stego w dwóch kanałach."""
    name, delta, coef = job
    v = read_video(ensure(name))
    y = v.y

    bits = np.random.default_rng(SEED).integers(0, 2, n_blocks(y), dtype=np.uint8)
    variants = {
        "cover": y,
        "qim": DctQim(delta, 1, coef).embed(y, bits, SEED),
        "pair": DctPair(ALPHA_PAIR, 1).embed(y, bits, SEED)
    }
    out = {}
    for ch, crf in (("brak_zmian", None), ("h264_crf23", 23)):
        for var, sy in variants.items():
            seen = h264_channel(v.with_y(sy), crf)[0].y
            out[(ch, var, "qim")] = qim_scores(seen, delta, coef)
            out[(ch, var, "pair")] = pair_scores(seen)
    return out


def main():
    t0 = time.time()
    names = list(DEV)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        q = dict(ex.map(stage_quality, names))

    mean = lambda key: float(np.mean([q[n][key] for n in names]))
    rows, lines = [], ["# Wybór parametrów na zbiorze deweloperskim\n",
                       f"9 klipów deweloperskich (po {FRAMES} klatek), innych niż klipy ewaluacji.\n"]

    budget = mean("psnr_pair")
    lines.append(f"## Krok 1. Budżet jakości\n\nPSNR metody pary DCT (alfa = {ALPHA_PAIR}): **{budget:.2f} dB**\n")
    
    lines.append("## Krok 2. Delta dla QIM-DC (PSNR najbliższe budżetowi)\n\n| delta | PSNR [dB] | różnica od budżetu |\n|---|---|---|")
    psnr_d = {d: mean(f"psnr_qim_{d}") for d in DELTAS}
    delta = min(DELTAS, key=lambda d: abs(psnr_d[d] - budget))
    for d in DELTAS:
        lines.append(f"| {d}{' (wybrana)' if d == delta else ''} | {psnr_d[d]:.2f} | {abs(psnr_d[d] - budget):.2f} |")
        rows.append(dict(krok=2, parametr="delta", wartosc=d, psnr=round(psnr_d[d], 3), wybrany=int(d == delta)))

    lines.append(f"\n## Krok 3. Współczynnik DCT (najniższy BER po CRF 23, delta = {delta})\n\n| współczynnik | BER | SSIM |\n|---|---|---|")
    ber_c = {c: mean(f"ber_{delta}_{c}") for c in COEFS}
    ssim_c = {c: mean(f"ssim_{delta}_{c}") for c in COEFS}
    coef = min(COEFS, key=lambda c: (round(ber_c[c], 6), -ssim_c[c]))
    for c in COEFS:
        lines.append(f"| {c}{' (wybrany)' if c == coef else ''} | {ber_c[c]:.4f} | {ssim_c[c]:.4f} |")
        rows.append(dict(krok=3, parametr="wspolczynnik", wartosc=str(c), ber=round(ber_c[c], 5),
                         ssim=round(ssim_c[c], 5), wybrany=int(c == coef)))

    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        det = list(ex.map(stage_detector, [(n, delta, coef) for n in names]))
    cat = lambda ch, var, kind, key: np.concatenate([d[(ch, var, kind)][key] for d in det])

    lines.append("\n## Krok 4. Cechy detektora (średnie AUC: bez zmian i CRF 23)\n\n| cecha | wariant | AUC bez zmian | AUC CRF 23 | średnie AUC |\n|---|---|---|---|---|")
    best = {}
    for kind, keys, var in (("qim", ("ze znakiem", "bez znaku"), "qim"), ("pair", TOLS, "pair")):
        scores = {}
        for k in keys:
            a = [auc(cat(ch, "cover", kind, k), cat(ch, var, kind, k)) for ch in ("brak_zmian", "h264_crf23")]
            scores[k] = (a[0], a[1], float(np.mean(a)))

        best[kind] = max(keys, key=lambda k: scores[k][2])
        for k in keys:
            label = "QIM-DC" if kind == "qim" else "para DCT, tolerancja"
            lines.append(f"| {label} | {k}{' (wybrany)' if k == best[kind] else ''} | {scores[k][0]:.3f} | "
                         f"{scores[k][1]:.3f} | {scores[k][2]:.3f} |".replace(".", ","))
            rows.append(dict(krok=4, parametr=f"cecha_{kind}", wartosc=k, auc_bez_zmian=round(scores[k][0], 4),
                             auc_crf23=round(scores[k][1], 4), wybrany=int(k == best[kind])))

    blok_budget = mean("blok_pair")
    blok_d = {d: mean(f"blok_qim_{d}") for d in DELTAS_VIS}
    delta_vis = min(DELTAS_VIS, key=lambda d: abs(blok_d[d] - blok_budget))
    lines.append(f"\n## Krok 5. Delta równej widoczności (blokowość najbliższa parze DCT)\n\n"
                 f"Przyrost blokowości metody pary DCT (alfa = {ALPHA_PAIR}): **{blok_budget:.3f}** poziomu jasności\n\n"
                 "| delta | przyrost blokowości QIM-DC | różnica od pary DCT |\n|---|---|---|")
    for d in DELTAS_VIS:
        lines.append(f"| {d}{' (wybrana)' if d == delta_vis else ''} | {blok_d[d]:.3f} | {abs(blok_d[d] - blok_budget):.3f} |")
        rows.append(dict(krok=5, parametr="delta_widocznosc", wartosc=d, blokowosc=round(blok_d[d], 4), wybrany=int(d == delta_vis)))
    rows.append(dict(krok=5, parametr="blokowosc_pary", wartosc=ALPHA_PAIR, blokowosc=round(blok_budget, 4), wybrany=0))

    chosen = {"delta": delta, "coef": coef, "cecha_qim": best["qim"], "tolerancja_pary": best["pair"], "delta_widocznosc": delta_vis}
    same = chosen == USED
    lines.append("\n## Porównanie z parametrami użytymi w eksperymentach\n\n| parametr | wybrany na zbiorze deweloperskim | w stegvid/parametry.py |\n|---|---|---|")
    for k in chosen:
        lines.append(f"| {k} | {chosen[k]} | {USED[k]} |")

    os.makedirs("results", exist_ok=True)
    open(os.path.join("results", "wybor_parametrow.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    with open(os.path.join("results", "wybor_parametrow.csv"), "w", newline="", encoding="utf-8") as f:
        fields = ["krok", "parametr", "wartosc", "psnr", "ber", "ssim", "auc_bez_zmian", "auc_crf23", "blokowosc", "wybrany"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)

    print("\n".join(lines))
    print(f"\nCzas: {time.time() - t0:.0f} s")
    if not same:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
