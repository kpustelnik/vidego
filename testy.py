"""
Testy projektu: sprawdzają podstawowe wymagania wobec każdej funkcji.

Uruchomienie:  python testy.py
Sprawdza każdą warstwę systemu na małym syntetycznym wideo:
1. DCT i odwrotna DCT,
2. osadzanie i odczyt: QIM-DC, para DCT, LSB - BER = 0 bez zmian kanału, wejście nienaruszone,
3. redundancja: głosowanie poprawia mniejszość błędnych kopii,
4. ramka STG1 z HMAC: poprawna, zły klucz, zmieniona treść, przypadki brzegowe
    (pusta wiadomość, ASCII, polskie znaki, ładunek równy pojemności, przekroczenie pojemności),
5. funkcje detektora: cecha pair_balance_score, kalibracja progu, TP/TN/FP/FN, AUC,
6. kanał H.264 (ffmpeg z libx264) działa i zachowuje wymiary.
"""
from __future__ import annotations

import numpy as np

import detektor
from stegvid.methods import (DEMO_KEY, DctPair, DctQim, Lsb, bits_to_bytes, bytes_to_bits, dct2, idct2,
                             majority_decode, n_blocks, pack_frame, repeat_encode, unpack_frame)
from stegvid.video_io import Video, h264_channel

passed = 0
def require(cond, msg):
    global passed
    if not cond:
        raise AssertionError(msg)
    passed += 1


rng = np.random.default_rng(0)
y = rng.integers(16, 240, (4, 64, 96), dtype=np.uint8)  # 4 klatki 64x96, bez nasycenia
video = Video(y=y, u=np.full((4, 32, 48), 128, np.uint8), v=np.full((4, 32, 48), 128, np.uint8))

# 1. DCT i odwrotna DCT
block = y[0, :8, :8]
require(np.array_equal(idct2(dct2(block)), block), "DCT -> IDCT powinno odtworzyć blok bez błędu.")

# 2. osadzanie i odczyt bez zmian kanału
for method in (DctQim(64, 1), DctQim(64, 3), DctPair(30, 1), Lsb()):
    n = n_blocks(y) // getattr(method, "repeat", 1)
    
    bits = rng.integers(0, 2, n, dtype=np.uint8)
    original = y.copy()
    stego = method.embed(y, bits, 2026)
    
    require(np.array_equal(y, original), f"{method}: wejście nie może być modyfikowane.")
    require(stego.shape == y.shape and stego.dtype == np.uint8, f"{method}: zły kształt lub typ wyniku.")
    
    out = method.extract(stego, n, 2026)
    require(np.array_equal(out, bits), f"{method}: BER powinien wynosić 0 w kanale bez zmian.")
    
    if not isinstance(method, Lsb):
        wrong = method.extract(stego, n, 2027)
        require(0.3 < np.mean(wrong != bits) < 0.7, f"{method}: inne ziarno powinno dawać BER ok. 0,5.")

# 3. redundancja i głosowanie
bits = rng.integers(0, 2, 200, dtype=np.uint8)
coded = repeat_encode(bits, 5).reshape(200, 5)
coded[:, :2] ^= 1  # 2 z 5 kopii każdego bitu błędne
require(np.array_equal(majority_decode(coded.ravel(), 5), bits), "Głosowanie 3 z 5 powinno naprawić 2 błędne kopie.")
coded[:, 2] ^= 1  # 3 z 5 błędne
require(np.array_equal(majority_decode(coded.ravel(), 5), 1 - bits), "Przy większości błędnych kopii wynik musi być błędny.")

# 4. ramka z HMAC
frame = pack_frame("zażółć gęślą jaźń".encode("utf-8"))
require(bits_to_bytes(bytes_to_bits(frame)) == frame, "Bajty -> bity -> bajty powinno być odwracalne.")
require(unpack_frame(frame) == "zażółć gęślą jaźń".encode("utf-8"), "Poprawna ramka powinna zostać przyjęta.")
for bad, why in [(lambda: unpack_frame(frame, b"inny-klucz"), "zły klucz"),
                 (lambda: unpack_frame(frame[:10] + bytes([frame[10] ^ 1]) + frame[11:]), "zmieniona treść"),
                 (lambda: unpack_frame(frame[:-1]), "obcięta ramka")]:
    try:
        bad()
        require(False, f"HMAC powinien odrzucić ramkę: {why}.")
    except ValueError:
        require(True, "")
require(len(pack_frame(b"")) == 40, "Pusta wiadomość: ramka powinna mieć 40 bajtów narzutu.")

# 4b. przypadki brzegowe ramki w pełnym torze programu: osadzenie ramki w wideo i odczyt
import argparse

from stegvid.__main__ import HEADER_SLOTS, embed_message, read_message

big = rng.integers(16, 240, (8, 288, 352), dtype=np.uint8)  # 12 672 bloki
args = lambda r: argparse.Namespace(key=DEMO_KEY, seed=2026, method="qim", delta=96.0, alpha=30.0, repeat=r)

capacity_bytes = (n_blocks(big) - HEADER_SLOTS) // 8 - 32  # pojemność przy R = 1 minus tag HMAC
for name, payload, r in [("pusta wiadomość", b"", 0), ("krótki ASCII", b"abc", 0),
                         ("polskie znaki", "zażółć gęślą jaźń".encode("utf-8"), 0),
                         ("ładunek równy pojemności", bytes(range(256)) * (capacity_bytes // 256)
                          + bytes(capacity_bytes % 256), 1)]:
    stego_y, _, _ = embed_message(args(r), big, payload)
    got, _, _, status = read_message(args(r), stego_y)
    require(got == payload, f"Ramka, {name}: wiadomość powinna wrócić bez zmian ({status}).")

try:
    embed_message(args(1), big, bytes(capacity_bytes + 1))
    require(False, "Ramka: przekroczenie pojemności powinno zostać odrzucone.")
except ValueError:
    require(True, "")

# 4c. nagłówek z poprawnym znacznikiem, ale długością większą niż miejsce poza nagłówkiem:
#     odczyt ma zwrócić błąd
import struct

from stegvid.__main__ import HEADER_R, make_method
from stegvid.methods import HEADER_SIZE, MAGIC

too_long = (n_blocks(big) // 8) - HEADER_SIZE - 40  # mieści się w n_blocks/8, ale nie poza nagłówkiem
fake = make_method(args(0), HEADER_R).embed(big, bytes_to_bits(MAGIC + struct.pack(">I", too_long)), 2026)
got, _, _, status = read_message(args(0), fake)
require(got is None and "pojemność" in status, f"Za duża długość w nagłówku powinna dać błąd odczytu ({status}).")

# 4d. ograniczenie (raport, sekcja 8): metoda nie jest odporna na usunięcie ani dodanie klatki -
#     permutacja bloków zależy od liczby klatek. Odczyt powinien się nie udać, ale bez przyjęcia złej treści.
stego_y, _, _ = embed_message(args(0), big, b"abc")
for name, v in [("usunięta ostatnia klatka", stego_y[:-1]), ("usunięta klatka 3", np.delete(stego_y, 3, axis=0)),
                ("dodana kopia klatki 0", np.concatenate([stego_y[:1], stego_y]))]:
    got, _, _, status = read_message(args(0), v)
    require(got is None, f"Ramka, {name}: odczyt nie powinien zwrócić treści ({status}).")

# 5. funkcje detektora
require(abs(detektor.pair_balance_score(np.zeros((8, 8), np.uint8))) < 1e-12, "Detektor: score dla samych zer = 0.")
require(abs(detektor.pair_balance_score(np.array([0, 1] * 32, np.uint8).reshape(8, 8)) - 1) < 1e-12,
        "Detektor: score dla wyrównanej pary 0/1 = 1.")
scores = [0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.22, 0.24, 0.26, 0.28]
th = detektor.calibrate_threshold(scores, target_fpr=0.20)
require(sum(s >= th for s in scores) == 2, "Detektor: próg powinien pozostawić dokładnie 2 alarmy.")
require(detektor.confusion_counts([1, 1, 1, 0, 0, 0], [1, 0, 1, 1, 0, 0]) == (2, 2, 1, 1), "Detektor: błędne TP/TN/FP/FN.")
require(abs(detektor.auc([0, 1], [2, 3]) - 1.0) < 1e-12 and abs(detektor.auc([0, 1], [0, 1]) - 0.5) < 1e-12,
        "AUC: rozdzielone klasy = 1, identyczne = 0,5.")

# 6. kanał H.264
seen, size = h264_channel(video, 23)
require(seen.y.shape == y.shape and size > 0, "Kanał H.264 powinien zwrócić wideo tych samych wymiarów.")
lossless, _ = h264_channel(video, None)
require(np.array_equal(lossless.y, y), "Kanał bez zmian (FFV1) powinien być bezstratny.")

print(f"OK: wszystkie testy kontraktowe przeszły ({passed} sprawdzeń).")
