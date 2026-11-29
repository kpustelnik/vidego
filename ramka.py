"""Metryki warstwy kryptograficznej: ramka STG1 z HMAC-SHA256 po kanale H.264.

Projekt nie szyfruje wiadomości, tylko ją uwierzytelnia (HMAC). Mierzymy więc to, co ta warstwa ma zapewnić:
- skuteczność odczytu ramki - odsetek wiadomości odczytanych bez błędu i z poprawnym HMAC,
- wykrywanie uszkodzeń - czy HMAC odrzuca każdą ramkę, w której po głosowaniu zostały błędne bity
    (niewykryty błąd = ramka zaakceptowana mimo innej treści, oczekiwane 0),
- fałszywa akceptacja przy złym kluczu - odsetek ramek zaakceptowanych z innym kluczem (oczekiwane 0).

Wiadomość ma długość 64, 256, 1024 lub 4096 bajtów; R jest dobierane automatycznie tak, by ramka wypełniła nośnik, więc krótsza wiadomość dostaje więcej kopii.
Metoda: QIM-DC. Klipy: 4 klipy z eksperymentu głównego, 3 ziarna, kanały jak w eksperymencie.

Wyniki: results/ramka_proby.csv (każda próba), results/ramka_metryki.csv (podsumowanie)
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from stegvid.__main__ import embed_message, read_message
from stegvid.methods import DEMO_KEY, SEED
from stegvid.parametry import ALPHA, DELTA
from stegvid.video_io import CLIPS, ensure_clip, h264_channel, read_video

LENGTHS = (64, 256, 1024, 4096)
CHANNELS = {"brak_zmian": None, "h264_crf18": 18, "h264_crf23": 23, "h264_crf28": 28, "h264_crf33": 33}
SEEDS = (SEED, SEED + 1, SEED + 2)

def args_for(seed, key=DEMO_KEY):
    return argparse.Namespace(key=key, seed=seed, method="qim", delta=float(DELTA), alpha=float(ALPHA), repeat=0)

def run_clip(clip):
    path = os.path.join("data", f"{clip}.mkv")
    ensure_clip(clip, path)
    video = read_video(path)
    rows = []
    for seed in SEEDS:
        a = args_for(seed)
        for length in LENGTHS:
            payload = np.random.default_rng(seed * 10 + length).integers(0, 256, length, dtype=np.uint8).tobytes()

            stego_y, frame_bits, m = embed_message(a, video.y, payload)
            for ch, crf in CHANNELS.items():
                seen = h264_channel(video.with_y(stego_y), crf)[0].y
                got, bits, _, status = read_message(a, seen)
                frame_ber = float(np.mean(bits != frame_bits)) if bits is not None and bits.size == frame_bits.size else None
                if got is None and bits is None:
                    outcome = "zły nagłówek"
                elif got is None:
                    outcome = "odrzucona przez HMAC"
                elif got == payload:
                    outcome = "poprawna"
                else:
                    outcome = "niewykryty błąd"
                wrong = read_message(args_for(seed, key=b"inny-klucz"), seen)[0]
                rows.append(dict(clip=clip, seed=seed, dlugosc_B=length, R=m.repeat, kanal=ch,
                                 wynik=outcome, ber_ramki="" if frame_ber is None else round(frame_ber, 6),
                                 akceptacja_zlym_kluczem=int(wrong is not None)))
    return rows


def main():
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        for res in ex.map(run_clip, list(CLIPS)):
            rows += res
            print(f"- klip {res[0]['clip']} gotowy ({time.time() - t0:.0f} s)", flush=True)
    os.makedirs("results", exist_ok=True)
    with open(os.path.join("results", "ramka_proby.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    summary = []
    for length in LENGTHS:
        for ch in CHANNELS:
            sel = [r for r in rows if r["dlugosc_B"] == length and r["kanal"] == ch]
            n = len(sel)
            cnt = {k: sum(r["wynik"] == k for r in sel) for k in
                   ("poprawna", "odrzucona przez HMAC", "zły nagłówek", "niewykryty błąd")}
            damaged = cnt["odrzucona przez HMAC"] + cnt["niewykryty błąd"]
            summary.append(dict(dlugosc_B=length, R=sel[0]["R"], kanal=ch, proby=n,
                                poprawne=cnt["poprawna"], odrzucone_HMAC=cnt["odrzucona przez HMAC"],
                                zly_naglowek=cnt["zły nagłówek"], niewykryte_bledy=cnt["niewykryty błąd"],
                                skutecznosc_odczytu=round(cnt["poprawna"] / n, 3),
                                wykrywanie_uszkodzen="" if damaged == 0 else round(cnt["odrzucona przez HMAC"] / damaged, 3),
                                akceptacja_zlym_kluczem=sum(r["akceptacja_zlym_kluczem"] for r in sel)))
            
    with open(os.path.join("results", "ramka_metryki.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    
    for s in summary:
        print(s)
    print(f"Gotowe ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
