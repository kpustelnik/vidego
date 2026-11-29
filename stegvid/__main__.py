"""Interfejs wiersza poleceń:

python -m stegvid <polecenie> [opcje]
  generate  - generuje syntetyczne klipy testowe do katalogu data/
  roundtrip - DCT i odwrotna DCT pierwszego bloku pierwszej klatki
  contract  - BER = 0 w kanale bez zmian, wejście nienaruszone itd.
  embed     - ukrywa wiadomość (ramka STG1 z HMAC) i zapisuje wideo
  extract   - odczytuje i uwierzytelnia wiadomość
  demo      - embed + H.264 + extract, z PSNR, BER i próbami złego ziarna / złego klucza

Metoda osadzania: --method qim (domyślnie, QIM na DC, krok --delta) albo --method para
(metoda pary DCT: bit w relacji współczynników U[2,3] i U[3,2], margines --alpha).
"""
from __future__ import annotations

import argparse
import os

import numpy as np

from .methods import (HEADER_SIZE, SEED, DEMO_KEY, DctPair, DctQim, bits_to_bytes, bytes_to_bits, dct2, frame_size, idct2, n_blocks, pack_frame, unpack_frame)
from .metrics import ber, mse_psnr, ssim
from .parametry import ALPHA, DELTA
from .video_io import CLIPS, generate_clip, read_video, write_video

HEADER_R = 51  # nagłówek ramki (MAGIC + długość, 64 bity) z bardzo silną redundancją
HEADER_SLOTS = 8 * HEADER_SIZE * HEADER_R


def bity(n: int) -> str:
    if n == 1:
        return "1 bit"
    return f"{n} bity" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f"{n} bitów"


def make_method(a, r: int):
    """QIM-DC (domyślnie) albo metoda pary DCT, z redundancją R."""
    return DctQim(a.delta, r) if a.method == "qim" else DctPair(a.alpha, r)


def describe(m) -> str:
    return f"QIM-DC, delta = {m.delta:g}" if isinstance(m, DctQim) else f"para DCT U[2,3]/U[3,2], alfa = {m.alpha:g}"


def _free_blocks(y: np.ndarray) -> int:
    """Bloki dostępne dla treści ramki (po odjęciu bloków nagłówka)."""
    free = n_blocks(y) - HEADER_SLOTS
    if free <= 0:
        raise ValueError(f"Wideo za krótkie: {n_blocks(y)} bloków, sam nagłówek ramki zajmuje {HEADER_SLOTS}.")
    return free


def _body_method(a, y: np.ndarray, n_body_bits: int):
    """--repeat 0 (domyślnie) = auto: największe nieparzyste R, przy którym ramka mieści się w nośniku."""
    free = _free_blocks(y)
    if n_body_bits > free:
        raise ValueError(f"Wiadomość za długa: {bity(n_body_bits)}, pojemność {bity(free)} (przy R = 1)")
    
    r = a.repeat
    if r == 0: # Ustalony automatycznie (dopasowany do nosnika)
        r = max(1, free // max(n_body_bits, 1))
        r -= (r % 2 == 0)
    elif r < 0 or r % 2 == 0:
        raise ValueError("--repeat musi być nieparzyste (głosowanie większościowe bez remisów) albo 0 (auto)")
    if n_body_bits * r > free:
        raise ValueError(f"Za mało miejsca dla R={r}: potrzeba {n_body_bits * r} bloków, wolnych {free}")
    
    return make_method(a, r)


def embed_message(a, y: np.ndarray, payload: bytes):
    frame = bytes_to_bits(pack_frame(payload, a.key))
    header, body = frame[: 8 * HEADER_SIZE], frame[8 * HEADER_SIZE:]
    m = _body_method(a, y, body.size)
    y2 = make_method(a, HEADER_R).embed(y, header, a.seed) # Umieszczenie headera
    y2 = m.embed(y2, body, a.seed, offset=HEADER_SLOTS) # Umieszczenie tresci
    return y2, frame, m


def read_message(a, y: np.ndarray):
    """Odczyt ramki: najpierw nagłówek (ograniczona długość), potem cała ramka i HMAC."""
    try:
        header = bits_to_bytes(make_method(a, HEADER_R).extract(y, 8 * HEADER_SIZE, a.seed))
        total = frame_size(header, HEADER_SIZE + _free_blocks(y) // 8)
        n_body = 8 * (total - HEADER_SIZE)
        m = _body_method(a, y, n_body)
    except ValueError as e:
        return None, None, None, str(e)
    
    body = m.extract(y, n_body, a.seed, offset=HEADER_SLOTS)
    frame_bits = np.concatenate([bytes_to_bits(header), body])
    try:
        return unpack_frame(bits_to_bytes(frame_bits), a.key), frame_bits, m, "HMAC poprawny"
    except ValueError as e:
        return None, frame_bits, m, str(e)


def _save(video, path: str, crf: int | None) -> int:
    if path.lower().endswith(".mkv") and crf is None:
        return write_video(video, path, codec="ffv1")
    return write_video(video, path, codec="x264", crf=23 if crf is None else crf)


def cmd_generate(a) -> None:
    os.makedirs(a.out, exist_ok=True)
    for name in CLIPS:
        p = os.path.join(a.out, f"{name}.mkv")
        generate_clip(name, p, frames=a.frames)
        print(f"{name:9s} zapisano: {p}")


def cmd_roundtrip(a) -> None:
    y = read_video(a.input, max_frames=1).y
    block = y[0, :8, :8]
    rec = idct2(dct2(block))
    print("max_abs_error_after_uint8_roundtrip =", int(np.max(np.abs(block.astype(np.int16) - rec.astype(np.int16)))))


def cmd_contract(a) -> None:
    y = read_video(a.input).y
    original = y.copy()
    bits = np.random.default_rng(a.seed).integers(0, 2, n_blocks(y), dtype=np.uint8)
    m = make_method(a, 1)
    marked = m.embed(y, bits, a.seed)
    recovered = m.extract(marked, bits.size, a.seed)
    checks = {
        "wideo wejściowe nie zostało zmienione": np.array_equal(y, original),
        "wynik ma ten sam kształt i typ uint8": marked.shape == y.shape and marked.dtype == np.uint8,
        "odczytano tyle bitów, ile osadzono": recovered.size == bits.size,
        f"BER = 0 w kanale bez zmian (BER = {ber(bits, recovered)})": ber(bits, recovered) == 0,
        "inne ziarno daje inne bity (BER ok. 0,5)": abs(ber(bits, m.extract(marked, bits.size, a.seed + 1)) - 0.5) < 0.05,
    }
    for name, passed in checks.items():
        print("OK -" if passed else "BLAD -", name)
    if not all(checks.values()):
        raise SystemExit("Test kontraktowy nie przeszedł.")
    print(f"Test kontraktowy zaliczony ({bity(bits.size)}, {describe(m)}).")


def cmd_embed(a) -> None:
    cover = read_video(a.input)
    stego_y, frame, m = embed_message(a, cover.y, a.message.encode("utf-8"))
    print(f"Ramka: {bity(frame.size)} (nagłówek: {bity(8 * HEADER_SIZE)} w {HEADER_R} kopiach, treść i HMAC w R = {m.repeat} kopiach), {describe(m)}")
    size = _save(cover.with_y(stego_y), a.output, a.crf)
    mse, p = mse_psnr(cover.y, stego_y)
    print(f"MSE = {mse:.3f}   PSNR(Y) = {p:.2f} dB   SSIM(Y) = {ssim(cover.y, stego_y):.4f}")
    print(f"Zapisano {a.output} ({size / 1024:.1f} KiB)")


def cmd_extract(a) -> None:
    payload, _, m, status = read_message(a, read_video(a.input).y)
    if payload is None or m is None:
        raise SystemExit(f"Odczyt nieudany: {status}")
    print(f"[{status}, R = {m.repeat}] {payload.decode('utf-8', errors='replace')}")


def cmd_demo(a) -> None:
    cover = read_video(a.input)
    payload = a.message.encode("utf-8")
    stego_y, frame, m = embed_message(a, cover.y, payload)
    out = a.output or os.path.splitext(a.input)[0] + f"_stego_crf{a.crf}.mp4"
    mse, p = mse_psnr(cover.y, stego_y)

    print(f"[1] Ramka STG1+HMAC: {bity(frame.size)}; treść w R = {m.repeat} kopiach, {describe(m)}")
    print(f"MSE = {mse:.3f}, PSNR(Y) = {p:.2f} dB, SSIM(Y) = {ssim(cover.y, stego_y):.4f}")

    size = _save(cover.with_y(stego_y), out, a.crf)
    print(f"[2] Zakodowano H.264 CRF {a.crf} do pliku {out} ({size / 1024:.1f} KiB)")
    
    received = read_video(out).y
    got, bits, m2, status = read_message(a, received)
    if bits is not None and m2 is not None and bits.size == frame.size:
        print(f"[3] Odczyt z pliku: BER ramki = {ber(frame, bits):.4f} ({int((frame != bits).sum())} z {frame.size} bitów), {status}")

        _, raw = m2.extract_raw(received, frame.size - 8 * HEADER_SIZE, a.seed, offset=HEADER_SLOTS)
        body = frame[8 * HEADER_SIZE:]
        print(f"Surowy BER pojedynczych kopii (przed głosowaniem): {ber(np.repeat(body, m2.repeat), raw):.4f}")
    else:
        print(f"[3] Odczyt z pliku nieudany: {status}")
    if got is not None:
        print(f"Odczytany tekst: {got.decode('utf-8', errors='replace')!r}")

    wrong_seed = argparse.Namespace(**{**vars(a), "seed": a.seed + 1})
    print(f"[4] Złe ziarno pozycji ({a.seed + 1}): {read_message(wrong_seed, received)[3]}")

    wrong_key = argparse.Namespace(**{**vars(a), "key": b"inny-klucz"})
    print(f"[5] Dobre ziarno, zły klucz HMAC: {read_message(wrong_key, received)[3]}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m stegvid", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="generuj klipy testowe")
    g.add_argument("--out", default="data")
    g.add_argument("--frames", type=int, default=50)
    g.set_defaults(func=cmd_generate)

    rt = sub.add_parser("roundtrip", help="DCT i odwrotna DCT pierwszego bloku")
    rt.add_argument("input")
    rt.set_defaults(func=cmd_roundtrip)

    def method_args(p):
        p.add_argument("--method", choices=["qim", "para"], default="qim",
                       help="qim = QIM-DC (metoda bazowa), para = metoda pary DCT")
        p.add_argument("-d", "--delta", type=float, default=float(DELTA), help="krok QIM (siła), dla --method qim")
        p.add_argument("-a", "--alpha", type=float, default=float(ALPHA), help="margines alpha, dla --method para")

    ct = sub.add_parser("contract", help="test kontraktowy: BER = 0 bez zmian kanału, wejście nienaruszone")
    ct.add_argument("input")
    method_args(ct)
    ct.add_argument("--seed", type=int, default=SEED)
    ct.set_defaults(func=cmd_contract)

    def common(p, need_msg: bool):
        p.add_argument("-i", "--input", required=True, help="plik wideo wejściowy")
        if need_msg:
            p.add_argument("-m", "--message", required=True, help="tekst do ukrycia (UTF-8)")
        p.add_argument("-k", "--key", type=lambda s: s.encode("utf-8"), default=DEMO_KEY,
                       help="klucz HMAC-SHA256 ramki")
        p.add_argument("-s", "--seed", type=int, default=SEED, help="ziarno pozycji bloków (domyślnie 2026)")
        method_args(p)
        p.add_argument("-r", "--repeat", type=int, default=0,
                       help="R - krotność redundancji (nieparzysta); 0 = auto (wypełnij cały nośnik)")

    e = sub.add_parser("embed", help="ukryj wiadomość")
    common(e, True)
    e.add_argument("-o", "--output", required=True, help=".mp4 = H.264, .mkv bez --crf = bezstratnie (FFV1)")
    e.add_argument("--crf", type=int, default=None, help="CRF dla H.264 (domyślnie 23)")
    e.set_defaults(func=cmd_embed)

    x = sub.add_parser("extract", help="odczytaj i uwierzytelnij wiadomość")
    common(x, False)
    x.set_defaults(func=cmd_extract)

    d = sub.add_parser("demo", help="embed + H.264 + extract")
    common(d, True)
    d.add_argument("-o", "--output", default=None)
    d.add_argument("--crf", type=int, default=23)
    d.set_defaults(func=cmd_demo)

    a = ap.parse_args()
    try:
        a.func(a)
    except ValueError as e:
        raise SystemExit(f"Błąd: {e}")


if __name__ == "__main__":
    main()
