"""
Metody ukrywania danych w wideo.

Metoda bazowa: QIM (Quantization Index Modulation, dither modulation - Chen i Wornell 2001) na współczynniku DC bloków 8x8 luminancji - jeden bit na blok, krok siatki delta.
c' = delta * round((c - d) / delta) + d,  d = -delta/4 (bit 0) lub +delta/4 (bit 1).

Odczyt: bit siatki, do której współczynnik leży bliżej.

Modyfikacja: redundancja czasowo (każdy bit zapisany R razy w losowo wybranych blokach)

Punkty odniesienia:
- metoda pary DCT: relacja pary współczynników a = U[2,3], b = U[3,2] z marginesem alpha
    (s = +1/-1, q = max(0, (alpha - s*(a-b))/2), a' = a + s*q, b' = b - s*q; odczyt 1 gdy a-b >= 0);
- LSB: sekwencyjna podmiana najmłodszego bitu próbek jasności.

Ramka wiadomości: MAGIC "STG1" + długość (uint32 BE) + ładunek + HMAC-SHA256.

Bloki wybierane są z całej sekwencji (klatka, wiersz, kolumna) permutacją z ziarna.
"""
from __future__ import annotations

import hashlib
import hmac
import math
import struct
from dataclasses import dataclass

import numpy as np
from scipy.fft import dctn, idctn

from .parametry import ALPHA, DELTA

BLOCK = 8
COEFF_A = (2, 3)
COEFF_B = (3, 2)
SEED = 2026

MAGIC = b"STG1"
HEADER_SIZE = len(MAGIC) + struct.calcsize(">I")  # 8 B
TAG_SIZE = hashlib.sha256().digest_size  # 32 B
OVERHEAD = HEADER_SIZE + TAG_SIZE  # 40 B
DEMO_KEY = b"lab-only-shared-key-not-for-real-use"


def bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def bits_to_bytes(bits: np.ndarray) -> bytes:
    bits = np.asarray(bits)
    if bits.ndim != 1 or bits.size % 8 or not np.all((bits == 0) | (bits == 1)):
        raise ValueError("Oczekiwano jednowymiarowej tablicy 0/1 o długości podzielnej przez 8")
    return np.packbits(bits.astype(np.uint8)).tobytes()


def _tag(content: bytes, key: bytes) -> bytes:
    return hmac.new(key, content, hashlib.sha256).digest()


def pack_frame(payload: bytes, key: bytes = DEMO_KEY) -> bytes:
    """Uwierzytelnia długość i ładunek"""
    if not isinstance(payload, bytes):
        raise TypeError("Ładunek musi być typu bytes")
    if not key:
        raise ValueError("Klucz nie może być pusty")

    content = MAGIC + struct.pack(">I", len(payload)) + payload
    return content + _tag(content, key)


def frame_size(header: bytes, capacity_bytes: int) -> int:
    """Sprawdza nagłówek i zwraca całkowity rozmiar ramki w bajtach."""
    if len(header) != HEADER_SIZE or not header.startswith(MAGIC):
        raise ValueError("Zły nagłówek - odczyt lub synchronizacja nie powiodły się")
    
    (payload_size,) = struct.unpack(">I", header[len(MAGIC):])
    total = payload_size + OVERHEAD
    if total > capacity_bytes:
        raise ValueError("Zadeklarowany rozmiar ramki przekracza pojemność nośnika")
    
    return total


def unpack_frame(frame: bytes, key: bytes = DEMO_KEY) -> bytes:
    if frame_size(frame[:HEADER_SIZE], len(frame)) != len(frame):
        raise ValueError("Długość ramki nie zgadza się z nagłówkiem")
    
    content, tag = frame[:-TAG_SIZE], frame[-TAG_SIZE:]
    if not hmac.compare_digest(_tag(content, key), tag):
        raise ValueError("Uwierzytelnienie nie powiodło się: zły klucz LUB zmieniona ramka")
    
    return content[HEADER_SIZE:]


# DCT 8x8 wektorowo
def dct2(blocks: np.ndarray) -> np.ndarray:
    """DCT bloków 8x8."""
    b = np.asarray(blocks)
    if b.shape[-2:] != (BLOCK, BLOCK):
        raise ValueError("DCT wymaga bloków 8x8.")
    
    return np.asarray(dctn(b.astype(np.float64) - 128.0, type=2, norm="ortho", axes=(-2, -1)))


def idct2(coeff: np.ndarray) -> np.ndarray:
    """IDCT, zaokrąglenie, ograniczenie do [0, 255], uint8."""
    c = np.asarray(coeff, dtype=np.float64)
    if c.shape[-2:] != (BLOCK, BLOCK):
        raise ValueError("IDCT wymaga bloków 8x8.")
    
    pixels = np.asarray(idctn(c, type=2, norm="ortho", axes=(-2, -1))) + 128.0
    return np.clip(np.round(pixels), 0, 255).astype(np.uint8)


def _check_video_y(y: np.ndarray) -> np.ndarray:
    y = np.asarray(y)
    if y.ndim != 3 or y.dtype != np.uint8:
        raise ValueError("Oczekiwano luminancji wideo: tablica uint8 (klatki, wysokość, szerokość).")
    return y


def _check_bits(bits) -> np.ndarray:
    m = np.asarray(bits)
    if m.ndim != 1 or m.size == 0 or not np.all((m == 0) | (m == 1)):
        raise ValueError("Wiadomość musi być niepustym ciągiem bitów 0/1.")
    return m.astype(np.uint8)


def n_blocks(y: np.ndarray) -> int:
    """Liczba pełnych bloków 8x8 w całej sekwencji = maks. liczba bitów przy R = 1."""
    t, h, w = y.shape
    return t * (h // BLOCK) * (w // BLOCK)


def positions_for(y: np.ndarray, n_slots: int, seed: int = SEED, offset: int = 0) -> np.ndarray:
    """Indeksy bloków (płaskie: klatka*wiersze*kolumny + wiersz*kolumny + kolumna)."""
    total = n_blocks(y)
    if offset < 0 or n_slots < 0 or offset + n_slots > total:
        raise ValueError(f"Za mało bloków 8x8: potrzeba {offset + n_slots}, jest {total}.")
    return np.random.default_rng(seed).permutation(total)[offset : offset + n_slots]


def _blocks_view(y: np.ndarray) -> tuple[np.ndarray, tuple]:
    t, h, w = y.shape
    hb, wb = h // BLOCK, w // BLOCK
    blocks = y[:, : hb * BLOCK, : wb * BLOCK].reshape(t, hb, BLOCK, wb, BLOCK).transpose(0, 1, 3, 2, 4)
    return blocks.reshape(-1, BLOCK, BLOCK), (t, hb, wb)


def _write_blocks(y: np.ndarray, flat: np.ndarray, dims: tuple) -> np.ndarray:
    t, hb, wb = dims
    out = y.copy()
    out[:, : hb * BLOCK, : wb * BLOCK] = (flat.reshape(t, hb, wb, BLOCK, BLOCK).transpose(0, 1, 3, 2, 4).reshape(t, hb * BLOCK, wb * BLOCK))
    return out


def _resolve(y, n, seed, offset, positions):
    if positions is None:
        return positions_for(y, n, seed, offset)
    
    positions = np.asarray(positions)
    if positions.size != n:
        raise ValueError("Liczba pozycji musi być równa liczbie bitów.")
    
    return positions


def embed_watermark(y: np.ndarray, bits, alpha: float, seed: int = SEED, offset: int = 0, positions=None) -> np.ndarray:
    """Metoda pary DCT: bit zapisany w relacji U[2,3] i U[3,2], po jednym bicie na blok. Nie modyfikuje wejścia."""
    y = _check_video_y(y)
    message = _check_bits(bits)
    if not math.isfinite(alpha) or alpha <= 0:
        raise ValueError("alpha musi być skończoną liczbą dodatnią.")
    
    pos = _resolve(y, message.size, seed, offset, positions)
    flat, dims = _blocks_view(y)
    coeff = dct2(flat[pos])
    a, b = coeff[:, COEFF_A[0], COEFF_A[1]], coeff[:, COEFF_B[0], COEFF_B[1]]
    
    s = message.astype(np.float64) * 2 - 1
    q = np.maximum(0.0, (alpha - s * (a - b)) / 2)
    coeff[:, COEFF_A[0], COEFF_A[1]] = a + s * q
    coeff[:, COEFF_B[0], COEFF_B[1]] = b - s * q
    
    new_flat = flat.copy()
    new_flat[pos] = idct2(coeff)
    return _write_blocks(y, new_flat, dims)


def extract_watermark(y: np.ndarray, n_bits: int, seed: int = SEED, offset: int = 0, positions=None) -> np.ndarray:
    """Odczyt: 1, gdy a - b >= 0, w przeciwnym razie 0."""
    y = _check_video_y(y)
    pos = _resolve(y, n_bits, seed, offset, positions)
    flat, _ = _blocks_view(y)
    coeff = dct2(flat[pos])
    return (coeff[:, COEFF_A[0], COEFF_A[1]] - coeff[:, COEFF_B[0], COEFF_B[1]] >= 0).astype(np.uint8)


# Redundancja
def repeat_encode(bits: np.ndarray, r: int) -> np.ndarray:
    """[b0, b1, ...] -> [b0 x R, b1 x R, ...]."""
    return np.repeat(np.asarray(bits, dtype=np.uint8), r)


def majority_decode(coded: np.ndarray, r: int) -> np.ndarray:
    n = coded.size // r
    votes = coded[: n * r].reshape(n, r).sum(axis=1)
    return (votes * 2 > r).astype(np.uint8)  # R nieparzyste -> brak remisów


def _qim_points(x: np.ndarray, bit, delta: float) -> np.ndarray:
    """Najbliższy punkt siatki dla danego bitu: delta*Z - delta/4 (bit 0) lub delta*Z + delta/4 (bit 1)."""
    d = (np.asarray(bit, dtype=np.float64) - 0.5) * (delta / 2)
    return delta * np.round((x - d) / delta) + d


def embed_qim(y: np.ndarray, bits, delta: float, coef: tuple[int, int] = (0, 0), seed: int = SEED, offset: int = 0, comp: float = 1.0) -> np.ndarray:
    """QIM jednego współczynnika DCT (domyślnie DC) w każdym wybranym bloku. Nie modyfikuje wejścia.

    comp < 1 to DC-QIM (distortion-compensated QIM, Chen i Wornell 2001)
    współczynnik przesuwamy tylko o ułamek comp drogi do punktu siatki,
    c' = c + comp * (q(c) - c). comp = 1 to podstawowa QIM."""
    y = _check_video_y(y)
    message = _check_bits(bits)
    if not math.isfinite(delta) or delta <= 0:
        raise ValueError("delta musi być skończoną liczbą dodatnią.")
    
    pos = positions_for(y, message.size, seed, offset)
    flat, dims = _blocks_view(y)
    coeff = dct2(flat[pos])
    u, v = coef
    target = _qim_points(coeff[:, u, v], message, delta)
    if not 0.5 <= comp <= 1:
        raise ValueError("comp (kompensacja DC-QIM) musi należeć do przedziału [0,5; 1].")
    
    coeff[:, u, v] = target if comp == 1 else coeff[:, u, v] + comp * (target - coeff[:, u, v])
    new_flat = flat.copy()
    new_flat[pos] = idct2(coeff)
    return _write_blocks(y, new_flat, dims)

def extract_qim(y: np.ndarray, n_bits: int, delta: float, coef: tuple[int, int] = (0, 0), seed: int = SEED, offset: int = 0) -> np.ndarray:
    """Odczyt: bit siatki, do której współczynnik leży bliżej."""
    y = _check_video_y(y)
    pos = positions_for(y, n_bits, seed, offset)
    flat, _ = _blocks_view(y)
    x = dct2(flat[pos])[:, coef[0], coef[1]]
    d0 = np.abs(x - _qim_points(x, 0, delta))
    d1 = np.abs(x - _qim_points(x, 1, delta))
    return (d1 < d0).astype(np.uint8)

def _check_repeat(r: int) -> None:
    if r < 1 or r % 2 == 0:
        raise ValueError("R musi być nieparzyste (głosowanie bez remisów).")


@dataclass
class DctQim:
    """QIM na DC + redundancja czasowa R"""
    delta: float = float(DELTA)
    repeat: int = 1
    coef: tuple[int, int] = (0, 0)
    comp: float = 1.0  # < 1: DC-QIM (kompensacja zniekształceń); 1: podstawowa QIM

    def __post_init__(self):
        _check_repeat(self.repeat)

    def capacity(self, y: np.ndarray) -> int:
        return n_blocks(y) // self.repeat

    def embed(self, y, bits, seed: int = SEED, offset: int = 0) -> np.ndarray:
        return embed_qim(y, repeat_encode(bits, self.repeat), self.delta, self.coef, seed, offset, self.comp)

    def extract(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> np.ndarray:
        return self.extract_raw(y, n_bits, seed, offset)[0]

    def extract_raw(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> tuple[np.ndarray, np.ndarray]:
        """Bity po głosowaniu oraz surowe bity wszystkich kopii (przed głosowaniem)."""
        raw = extract_qim(y, n_bits * self.repeat, self.delta, self.coef, seed, offset)
        return majority_decode(raw, self.repeat), raw


@dataclass
class DctPair:
    """Metoda pary DCT (+ opcjonalnie redundancja R)."""
    alpha: float = float(ALPHA)
    repeat: int = 1

    def __post_init__(self):
        _check_repeat(self.repeat)

    def capacity(self, y: np.ndarray) -> int:
        return n_blocks(y) // self.repeat

    def embed(self, y, bits, seed: int = SEED, offset: int = 0) -> np.ndarray:
        return embed_watermark(y, repeat_encode(bits, self.repeat), self.alpha, seed, offset)

    def extract(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> np.ndarray:
        return self.extract_raw(y, n_bits, seed, offset)[0]

    def extract_raw(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> tuple[np.ndarray, np.ndarray]:
        """Bity po głosowaniu oraz surowe bity wszystkich kopii (przed głosowaniem)."""
        raw = extract_watermark(y, n_bits * self.repeat, seed, offset)
        return majority_decode(raw, self.repeat), raw


# Implementacja LSB
def embed_lsb(y: np.ndarray, bits) -> np.ndarray:
    """Sekwencyjna podmiana LSB."""
    y = _check_video_y(y)
    message = _check_bits(bits)
    if message.size > y.size:
        raise ValueError("Za mało próbek dla podanej liczby bitów.")
    
    out = y.copy()
    flat = out.reshape(-1)
    flat[: message.size] = (flat[: message.size] & 0xFE) | message # & 254 | bit
    return out


def extract_lsb(y: np.ndarray, n_bits: int) -> np.ndarray:
    y = _check_video_y(y)
    if not 0 < n_bits <= y.size:
        raise ValueError("Nieprawidłowa liczba bitów do odczytu.")
    
    return (y.reshape(-1)[:n_bits] & 1).astype(np.uint8)


@dataclass
class Lsb:
    def capacity(self, y):
        return y.size

    def embed(self, y, bits, seed: int = SEED, offset: int = 0):
        return embed_lsb(y, bits)

    def extract(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> np.ndarray:
        return extract_lsb(y, n_bits)

    def extract_raw(self, y, n_bits: int, seed: int = SEED, offset: int = 0) -> tuple[np.ndarray, np.ndarray]:
        out = extract_lsb(y, n_bits)
        return out, out
