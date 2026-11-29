"""
Działająca metoda bazowa QIM - pierwszy pomiar i wnioski.

Uruchomienie: python weryfikacja_bazy.py [--clip tekstura]

Parametry metod (współczynnik, delta) wybierane za pomocą wybor_parametrow.py na osobnym zbiorze deweloperskim.

Wnioski:
Metoda bazowa działa - wejście nienaruszone, BER=0
BER przy CRF 33 jest bardzo wysoki - duze znieksztalcenie
"""
from __future__ import annotations

import argparse
import csv
import os
import time

import numpy as np

from stegvid.methods import SEED, DctPair, DctQim, Lsb, n_blocks
from stegvid.metrics import ber, mse_psnr, ssim
from stegvid.parametry import ALPHA, COEF, DELTA
from stegvid.video_io import ensure_clip, h264_channel, read_video

CHANNELS = {"brak_zmian": None, "h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
BASE = f"QIM-DC delta={DELTA}"


def section(title):
    print(f"\n{'=' * 76}\n{title}\n{'=' * 76}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clip", default="tekstura")
    ap.add_argument("--out", default="results/pierwszy_pomiar.csv")
    a = ap.parse_args()
    t0 = time.time()

    path = os.path.join("data", f"{a.clip}.mkv")
    ensure_clip(a.clip, path)
    video = read_video(path)
    y = video.y
    bits = np.random.default_rng(SEED).integers(0, 2, n_blocks(y), dtype=np.uint8)

    section(f"1. Metoda bazowa QIM-DC: test kontraktowy na wideo '{a.clip}' ({video.frames} klatek, {bits.size} bloków)")
    original = y.copy()
    base = DctQim(DELTA, 1, COEF)
    marked = base.embed(y, bits, SEED)
    checks = {
        "wideo wejściowe nie zostało zmienione": np.array_equal(y, original),
        "wynik ma ten sam kształt i typ uint8": marked.shape == y.shape and marked.dtype == np.uint8,
        "BER = 0 w kanale bez zmian": ber(bits, base.extract(marked, bits.size, SEED)) == 0,
        "inne ziarno daje BER ok. 0,5": abs(ber(bits, base.extract(marked, bits.size, SEED + 1)) - 0.5) < 0.05,
    }
    for name, ok in checks.items():
        print("OK  -" if ok else "BŁĄD -", name)
    if not all(checks.values()):
        raise SystemExit("Metoda bazowa nie przeszła testu kontraktowego.")

    rows = []

    def measure(label, method, channels, experiment):
        stego = method.embed(y, bits, SEED)
        mse, p = mse_psnr(y, stego)
        s = ssim(y, stego)
        changed = int(np.count_nonzero(stego != y))  # liczba zmienionych próbek Y
        out = {}
        for ch in channels:
            received, _ = h264_channel(video.with_y(stego), CHANNELS[ch])
            out[ch] = ber(bits, method.extract(received.y, bits.size, SEED))
            rows.append({"experiment": experiment, "method": label, "clip": a.clip, "seed": SEED, "channel": ch,
                         "mse_embed": round(mse, 4), "psnr_embed_db": round(p, 2), "ssim_embed": round(s, 4),
                         "bity_osadzone": int(bits.size), "zmienione_probki": changed,
                         "zmienione_probki_pct": round(100 * changed / y.size, 3), "ber": round(out[ch], 4)})
        return p, s, out, changed

    section(f"2. Parametry ze zbioru deweloperskiego: delta = {DELTA}, współczynnik {COEF}, alfa (para DCT) = {ALPHA}")

    section("3. Pierwszy pomiar: metody (R = 1) x kanał H.264")
    print(f"Osadzamy {bits.size} bitów w {y.size} próbkach jasności Y (i ile z nich zmieniamy).")
    print(f"{'metoda':<22}{'PSNR':>7}{'SSIM':>7}{'zmienione':>11} | " + " ".join(f"{c.replace('h264_', ''):>10}" for c in CHANNELS))
    for label, method in [("LSB", Lsb()), (f"para DCT alfa={ALPHA}", DctPair(ALPHA, 1)), (BASE, DctQim(DELTA, 1, COEF))]:
        p, s, out, changed = measure(label, method, list(CHANNELS), "pierwszy_pomiar")
        print(f"{label:<22}{p:>7.2f}{s:>7.3f}{changed:>11} | " + " ".join(f"{out[c]:>10.4f}" for c in CHANNELS))

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Zapisano: {a.out}")

    section("4. Ryzyko zidentyfikowane po pierwszym pomiarze")
    b33 = next(r["ber"] for r in rows if r["method"] == BASE and r["channel"] == "h264_crf33")
    print(f"Przy CRF 33 pojedyncza kopia (QIM-DC) ma BER = {b33:.2f}.")
    print("Głosowanie większościowe pomaga tylko, gdy kopia jest lepsza niż zgadywanie (p < 0,5),")
    print("i działa tym słabiej, im p jest bliższe 0,5, więc redundancja może nie wystarczyć przy silnej kompresji.")
    print(f"\nCzas: {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
