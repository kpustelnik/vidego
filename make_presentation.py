from __future__ import annotations

import csv
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Pt

from stegvid.parametry import ALPHA, DELTA, DELTA_VIS, PAIR_TOL

INK = RGBColor(0x0B, 0x0B, 0x0B)
INK2 = RGBColor(0x52, 0x51, 0x4E)
BLUE = RGBColor(0x25, 0x6A, 0xBF)
BLUE_L = RGBColor(0xE6, 0xF0, 0xFC)
ORANGE = RGBColor(0xEB, 0x68, 0x34)
ORANGE_L = RGBColor(0xFD, 0xEC, 0xE4)
GRAY_L = RGBColor(0xF2, 0xF1, 0xEE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x1A, 0x1A, 0x19)
W, H = Emu(12192000), Emu(6858000)  # 16:9
CM = 360000


def emu(v: float) -> Emu:
    return Emu(int(v))


def find(pattern: str, txt: str) -> str:
    mt = re.search(pattern, txt)
    if mt is None:
        raise ValueError(f"Nie znaleziono wzorca {pattern!r}")
    return mt.group(1)
N_SLIDES = 17
QIM, PAIR, LSB = "QIM-DC", "para DCT", "LSB"

# Źródła: klucz -> (opis, adres).
SRC = {
    "QIM": ("B. Chen, G. W. Wornell. Quantization Index Modulation. IEEE Trans. Information Theory 47(4), 2001.",
            "https://sia.mit.edu/wp-content/uploads/2015/04/2001-chen-wornell-it.pdf"),
    "CACHIN": ("C. Cachin. An Information-Theoretic Model for Steganography, 2004.",
               "https://www.cachin.com/cc/papers/stego.pdf"),
    "LIMITS": ("R. J. Anderson, F. A. P. Petitcolas. On the Limits of Steganography. IEEE JSAC 16(4), 1998.",
               "https://www.petitcolas.net/fabien/publications/jsac98-limsteg.pdf"),
    "BENDER": ("W. Bender i in. Techniques for Data Hiding. IBM Systems Journal, 1996.",
               "https://research.ibm.com/publications/techniques-for-data-hiding"),
    "SSIM": ("Z. Wang i in. Image Quality Assessment: From Error Visibility to Structural Similarity. IEEE TIP 13(4), 2004.",
             "https://ece.uwaterloo.ca/~z70wang/publications/ssim.pdf"),
    "H264": ("ITU-T H.264. Advanced video coding for generic audiovisual services.",
             "https://www.itu.int/rec/T-REC-H.264"),
    "BT601": ("ITU-R BT.601-7. Kodowanie składowych Y, Cb, Cr.",
              "https://www.itu.int/rec/R-REC-BT.601-7-201103-I/en"),
    "MAC": ("H. Krawczyk, M. Bellare, R. Canetti. HMAC. RFC 2104, 1997.",
            "https://www.rfc-editor.org/rfc/rfc2104.html"),
    "AEAD": ("Y. Nir, A. Langley. ChaCha20 and Poly1305 for IETF Protocols (AEAD). RFC 8439, 2018.",
             "https://www.rfc-editor.org/rfc/rfc8439.html"),
    "SRM": ("J. Fridrich, J. Kodovsky. Rich Models for Steganalysis of Digital Images. IEEE TIFS, 2012.",
            "https://ws.binghamton.edu/fridrich/Research/TIFS2012-SRM.pdf"),
    "ATTACKS": ("F. A. P. Petitcolas, R. J. Anderson, M. G. Kuhn. Attacks on Copyright Marking Systems, 1998.",
                "https://www.cl.cam.ac.uk/archive/rja14/Papers/ih98-attacks.pdf"),
    "WESTFELD": ("A. Westfeld, A. Pfitzmann. Attacks on Steganographic Systems, 1999.",
                 "https://www2.htw-dresden.de/~westfeld/publikationen/ihw99.pdf"),
    "FFMPEG": ("FFmpeg: generatory obrazu lavfi (klipy testowe).",
               "https://ffmpeg.org/ffmpeg-filters.html#Video-Sources"),
    "X264": ("FFmpeg: koder libx264 i parametr CRF.", "https://trac.ffmpeg.org/wiki/Encode/H.264"),
    "SCIPY": ("SciPy: funkcja scipy.fft.dctn (DCT-II, normalizacja ortonormalna).",
              "https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.dctn.html"),
    "IMAGEIO": ("imageio-ffmpeg: dołączony program ffmpeg.", "https://github.com/imageio/imageio-ffmpeg"),
    "XIPH": ("Xiph.org Video Test Media (kolekcja derf): sekwencje testowe akiyo, foreman, mobile, bus.",
             "https://media.xiph.org/video/derf/"),
}


def pl(x, prec):
    """Liczba z przecinkiem dziesiętnym."""
    return f"{x:.{prec}f}".replace(".", ",")


def bf(v):
    """BER z liczbą miejsc dobraną do wielkości (0,0003 zamiast 0,000)."""
    if v == 0:
        return "0"
    return pl(v, 5 if v < 1e-4 else 4 if v < 0.01 else 3)


def load():
    rows = list(csv.DictReader(open("results/results.csv", encoding="utf-8")))

    def m(field="ber", **flt):
        sel = [r for r in rows if all(str(r[k]) == str(v) for k, v in flt.items())]
        assert sel, flt
        return float(np.mean([float(r[field]) for r in sel]))
    return m


def load_csv(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def budget_dev():
    txt = open("results/wybor_parametrow.md", encoding="utf-8").read()
    return find(r"\*\*([0-9.]+) dB\*\*", txt).replace(".", ",")


def load_first():
    rows = list(csv.DictReader(open("results/pierwszy_pomiar.csv", encoding="utf-8")))
    return lambda meth, ch, f="ber": float(next(r[f] for r in rows if r["method"] == meth and r["channel"] == ch))


# Elementy slajdów
def text(slide, x, y, w, h, s, size: float = 16, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
    tb = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(s if isinstance(s, list) else [s]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        head, sep, rest = line.partition("|")  # "początek|reszta": początek pogrubiony, jak w bullets()
        for txt, b in ((head, bold or bool(sep)), (" " + rest.lstrip(), bold)) if sep else ((line, bold),):
            run = p.add_run()
            run.text = txt
            run.font.size = Pt(size)
            run.font.color.rgb = color
            run.font.bold = b
            run.font.name = font
        p.space_after = Pt(6)
    return tb


def bullets(slide, x, y, w, h, items, size: float = 16):
    tb = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        head, _, rest = it.partition("|")
        r1 = p.add_run()
        r1.text = "• " + head
        r1.font.size = Pt(size)
        r1.font.color.rgb = INK
        r1.font.bold = bool(rest)
        if rest:
            r2 = p.add_run()
            r2.text = " " + rest.lstrip()
            r2.font.size = Pt(size)
            r2.font.color.rgb = INK2
        p.space_after = Pt(9)
    return tb


def box(slide, x, y, w, h, s, fill=BLUE_L, color=INK, size: float = 13):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    shp.adjustments[0] = 0.12
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    for i, line in enumerate(s.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size if i == 0 else size - 2)
        r.font.color.rgb = color if (i == 0 or color != INK) else INK2
        r.font.bold = i == 0
    return shp


def arrow(slide, x1, y1, x2, y2):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(x1), emu(y1), emu(x2), emu(y2))
    c.line.color.rgb = INK2
    c.line.width = Pt(1.5)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd", {"type": "triangle"}))


def notes(slide, *paragraphs):
    """Notatki prelegenta: tekst do wygłoszenia przy slajdzie, akapit po akapicie."""
    slide.notes_slide.notes_text_frame.text = "\n".join(paragraphs)


def header(prs, num, title, takeaway=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 0.9 * CM, 0.6 * CM, 30 * CM, 0.8 * CM, f"{num} / {N_SLIDES}", size=11, color=INK2)
    text(s, 0.9 * CM, 1.2 * CM, 32 * CM, 1.6 * CM, title, size=30, bold=True)
    if takeaway:
        text(s, 0.9 * CM, 2.9 * CM, 32 * CM, 1.4 * CM, takeaway, size=17, color=BLUE)
    return s


def grid(slide, header_row, rows, x, y, widths, highlight=None, size: float = 14, row_h=1.0):
    shp = slide.shapes.add_table(len(rows) + 1, len(header_row), emu(x), emu(y), emu(sum(widths)),
                                 emu(row_h * CM * (len(rows) + 1)))
    t = shp.table
    for j, w in enumerate(widths):
        t.columns[j].width = emu(w)
    for i, row in enumerate([header_row] + rows):
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.text = v
            for par in c.text_frame.paragraphs:  # komórka z "\n" ma kilka akapitów
                for r in par.runs:
                    r.font.size = Pt(size)
                    r.font.bold = i == 0 or j == 0 or i == highlight
                    r.font.color.rgb = WHITE if i == 0 else INK
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else (BLUE_L if i == highlight else (GRAY_L if i % 2 else WHITE))


def terminal(slide, x, y, w, h, lines, size=12.5):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    bg.fill.solid(); bg.fill.fore_color.rgb = DARK; bg.line.fill.background()
    tb = text(slide, x + 0.5 * CM, y + 0.3 * CM, w - 1 * CM, h - 0.6 * CM, lines, size=size,
              color=RGBColor(0xF0, 0xEF, 0xEC), font="Consolas")
    for p in tb.text_frame.paragraphs:
        p.space_after = Pt(1)


def h2(p):
    return 0.0 if p <= 0 or p >= 1 else -p * math.log2(p) - (1 - p) * math.log2(1 - p)


# Slajdy
def main():
    m = load()
    first = load_first()
    q = lambda r, ch, f="ber": m(f, method=QIM, strength=DELTA, repeat=r, channel=ch)
    p = lambda r, ch, f="ber": m(f, method=PAIR, strength=ALPHA, repeat=r, channel=ch)
    dev = load_csv("results/wybor_parametrow.csv")
    qim_lab, pair_lab = f"QIM-DC delta={DELTA}", f"para DCT alfa={ALPHA}"
    qs = lambda d, ch, f="ber": m(f, method=QIM, experiment="sila", strength=d, channel=ch)
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # 1. Temat i zespół
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(0), emu(0), emu(0.5 * CM), H)
    bar.fill.solid(); bar.fill.fore_color.rgb = BLUE; bar.line.fill.background()
    text(s, 2 * CM, 4.2 * CM, 30 * CM, 3.4 * CM,
         "Steganografia wideo odporna na kompresję H.264: modulacja QIM współczynnika DC z redundancją czasową",
         size=34, bold=True)
    text(s, 2 * CM, 9.2 * CM, 29 * CM, 2.5 * CM,
         "Sprawdzamy, czy zapisanie każdego ukrytego bitu w wielu klatkach pozwala odczytać wiadomość po kompresji wideo i ile to kosztuje. Wyniki porównujemy z metodą pary współczynników DCT i z LSB, a wykrywalność badamy prostym detektorem.",
         size=20, color=INK2)
    text(s, 2 * CM, 13.5 * CM, 29 * CM, 2 * CM,
         ["Zespół: Kamil Pustelnik, Adam Pliszka", "Mini-projekt z przedmiotu Cyfrowe znaki wodne i steganografia"],
         size=15, color=INK2)
    notes(s,
        "Nasz mini-projekt dotyczy steganografii wideo. Wiadomość ma dać się odczytać także po kompresji H.264. "
        "To jeden z najpopularniejszych standardów kompresji wideo: "
        "w nim kodowana jest większość filmów wysyłanych przez komunikatory i serwisy internetowe. "
        "Metodą bazową jest modulacja QIM współczynnika DC, w skrócie QIM na DC. "
        "Współczynnik DC pochodzi z transformaty DCT. DCT zamienia blok 8 na 8 pikseli na zestaw współczynników: "
        "od średniej jasności bloku po coraz drobniejsze szczegóły. "
        "Używa jej JPEG, a H.264 stosuje jej całkowitoliczbowe przybliżenie. "
        "QIM, z angielskiego Quantization Index Modulation, czyli modulacja indeksu kwantyzacji, "
        "zapisuje bit, zaokrąglając współczynnik do punktu jednej z dwóch siatek wartości. "
        "Dokładnie pokażemy to niedługo."
        "Naszą modyfikacją jest redundancja czasowa: każdy ukryty bit zapisujemy w kilku klatkach,"
        "a przy odczycie jego wartość ustalamy przez głosowanie większościowe. "
        "Sprawdzamy, czy metoda ta działa i ile kosztuje. "
        "Wyniki porównujemy z dwiema prostszymi metodami: metodą pary współczynników DCT i metodą LSB. "
        "Sprawdzamy też, czy osadzanie da się wykryć prostym detektorem.")

    # 2. Problem i pytanie
    s = header(prs, 2, "Problem i pytanie badawcze",
               f"Dane ukryte metodą LSB (w najmłodszych bitach pikseli) nie przetrwają nawet łagodnej kompresji H.264: przy CRF 18 BER = {pl(m(method=LSB, channel='h264_crf18'), 2)}, czyli poziom losowego zgadywania.")
    bullets(s, 0.9 * CM, 4.6 * CM, 15.5 * CM, 11 * CM, [
        "Wideo prawie zawsze jest ponownie kompresowane|(zwykle do H.264) przy wysyłce przez komunikatory i serwisy.",
        "H.264 to nie tylko JPEG dla każdej klatki:|zaokrągla współczynniki, a do tego przewiduje bloki z poprzednich klatek i zapisuje tylko różnice.",
        "Wideo ma coś, czego nie ma pojedynczy obraz:|dziesiątki klatek, czyli miejsce na kopie bitów.",
        "BER|to odsetek błędnie odczytanych bitów: 0 oznacza bezbłędny odczyt, a 0,5 poziom losowego zgadywania.",
    ], size=17)
    box(s, 17.6 * CM, 4.8 * CM, 15 * CM, 5.4 * CM,
        "Pytanie badawcze\nCzy zapisanie każdego bitu w R blokach\nrozrzuconych po klatkach nagrania\ni odczyt przez głosowanie większościowe\n"
        "zmniejszają BER po H.264? Jaki jest tego koszt?", size=17)
    box(s, 17.6 * CM, 10.8 * CM, 15 * CM, 4.8 * CM,
        f"Założenia\nmetoda bazowa: QIM na DC (delta = {DELTA})\n"
        "modyfikacja: zmieniamy tylko R, czyli liczbę kopii bitu\n"
        "porównanie: metoda pary DCT i LSB\nkanał: H.264, CRF 18-33; metryki: BER, PSNR, SSIM",
        fill=GRAY_L, size=15)
    notes(s,
          "Zacznijmy od problemu. Najprostsza metoda, LSB, ukrywa dane w najmłodszych bitach pikseli. W wideo "
          "to nie działa: już przy CRF 18, czyli bardzo łagodnej kompresji, BER wynosi 0,48. BER to odsetek "
          "błędnie odczytanych bitów. Wartość 0 oznacza bezbłędny odczyt, a 0,5 oznacza, że odbiorca równie "
          "dobrze mógłby rzucać monetą.",
          "Przyczyna jest taka, że H.264 zaokrągla, czyli kwantyzuje, współczynniki transformaty, a najmłodsze "
          "bity pikseli giną już przy najmniejszym zaokrągleniu. Dodatkowo koder przewiduje bloki z poprzednich"
          " klatek i zapisuje tylko różnice. Wideo ma jednak coś, czego nie ma pojedynczy obraz: dziesiątki "
          "klatek, czyli miejsce na kopie tego samego bitu.",
          "Stąd nasze pytanie badawcze: czy zapisanie każdego bitu w R blokach "
          "rozrzuconych po klatkach nagrania i odczyt przez głosowanie większościowe zmniejszają BER po H.264? "
          "I jaki jest tego koszt? Założenia zostały przedstawione na slajdzie. Metoda bazowa to QIM na DC z krokiem siatki delta równym 96. "
          "Zmieniamy tylko jeden parametr: R, czyli liczbę kopii bitu. Wyniki porównujemy z dwiema metodami - parami DCT i LSB. "
          "Warto nadmienić że: "
          "CRF to parametr jakości kodera: im wyższa wartość, tym mocniejsza "
          "kompresja, gorsza jakość i mniejszy plik. Metryki jakości obrazu już znamy.")

    # 3. Klasyfikacja i model
    s = header(prs, 3, "Klasyfikacja i model komunikacji",
               "W steganografii wymagamy odporności na zmiany w kanale.")
    grid(s, ["oś klasyfikacji", "nasz projekt"],
         [["nośnik", "wideo (składowa jasności Y)"],
          ["domena", "współczynniki DCT (DC) oraz czas"],
          ["cel", "ukryta komunikacja - HMAC wykrywa zmiany"],
          ["odczyt", "ślepy (bez oryginału) - wynikiem są bity wiadomości"]],
         0.9 * CM, 4.6 * CM, [5.6 * CM, 9.8 * CM], size=13)
    grid(s, ["model komunikacji", "w projekcie"],
         [["nośnik C", "klip wideo 352x288, 50 klatek"],
          ["wiadomość M", "ramka STG1 z HMAC"],
          ["osadzanie E", "QIM na DC, R kopii każdego bitu"],
          ["klucz K", "ziarno pozycji (2026) i klucz HMAC"],
          ["kanał A", "kodowanie i dekodowanie H.264"],
          ["odczyt D", "QIM, głosowanie, sprawdzenie HMAC"]],
         17.0 * CM, 4.6 * CM, [5.2 * CM, 10.8 * CM], size=13)
    bullets(s, 0.9 * CM, 10.4 * CM, 15.4 * CM, 7 * CM, [
        "Kanał A jest aktywny, ale nie wrogi:|kompresja zmienia dane bez celowego ataku.",
        "Obserwator pasywny:|modelujemy go prostym detektorem - slajd 14.",
    ], size=13)
    text(s, 17.0 * CM, 12.0 * CM, 16 * CM, 4 * CM,
         ["Budowa: ochrona kryptograficzna (HMAC), potem ramka z kodem korekcyjnym, na końcu osadzanie.",
          "Nasza redundancja R to warstwa kodu korekcyjnego (kod powtórzeniowy).",
          "Luka: HMAC tylko uwierzytelnia, nie szyfruje."], size=13, color=INK2)
    notes(s,
          "Na slajdzie omówiliśmy jak klasyfikuje się nasz mini projekt. "
          "Nośnikiem w projekcie jest wideo, a dokładnie składowa jasności Y."
          "Domena to współczynniki DCT, konkretnie DC, oraz czas. Celem jest ukryta komunikacja. "
          "Zmiany wykrywa HMAC, czyli kod uwierzytelniający wiadomość: kryptograficzna suma kontrolna liczona z"
          " tajnym kluczem. Bez klucza nie da się jej podrobić, a po zmianie choćby jednego bitu treści "
          "przestaje się zgadzać. Odczyt jest ślepy, czyli nie wymaga oryginalnego nagrania.",

          "W prawej tabeli przedstawiliśmy model komunikacji. Nośnik C to klip 352 na 288 pikseli, 50 klatek. Wiadomość M "
          "pakujemy w ramkę z podpisem. Osadzanie E to QIM z R kopiami każdego bitu. Klucz K to ziarno oraz"
          " klucz HMAC. Ziarno to liczba startowa generatora pseudolosowego: nadawca i odbiorca z tym samym "
          "ziarnem dostają tę samą kolejność bloków. Kanał A to"
          " kodowanie i dekodowanie H.264. Kanał jest aktywny, bo zmienia dane, ale nie wrogi, bo nikt celowo "
          "nie atakuje wiadomości.",

          "Kod korekcyjny dodaje do wiadomości nadmiarowe bity, dzięki którym "
          "odbiorca może naprawić część błędów. Nasza redundancja to najprostszy taki kod, czyli kod "
          "powtórzeniowy: ten sam bit wysyłamy kilka razy. W metodzie brakuje czyli szyfrowania połączonego z uwierzytelnianiem.")

    # 4. Metoda
    s = header(prs, 4, "Metoda",
               "Metoda bazowa: modulacja QIM współczynnika DC. Modyfikacja: R kopii każdego bitu rozrzuconych po klatkach.")
    y0 = 4.9 * CM
    steps = [("Ramka", "STG1, długość,\nładunek, HMAC"), ("R kopii", "każdy bit\nzapisany R razy"),
             ("Pozycje", "permutacja bloków\nz ziarna 2026"), ("QIM na DC", "siatka co delta,\ninna dla 0 i 1"),
             ("H.264", "CRF 18-33"), ("Odczyt", "bliższa siatka,\ngłosowanie"), ("Weryfikacja", "nagłówek\ni HMAC")]
    bw, gap = 4.0 * CM, 0.6 * CM
    for i, (a, b) in enumerate(steps):
        x = 0.9 * CM + i * (bw + gap)
        h264 = a == "H.264"
        box(s, x, y0, bw, 2.8 * CM, f"{a}\n{b}", fill=ORANGE if h264 else BLUE_L, color=WHITE if h264 else INK, size=13)
        if i:
            arrow(s, x - gap + 0.08 * CM, y0 + 1.4 * CM, x - 0.08 * CM, y0 + 1.4 * CM)
    bullets(s, 0.9 * CM, 8.4 * CM, 16 * CM, 9 * CM, [
        "DC|to współczynnik DCT opisujący średnią jasność bloku 8x8.",
        "QIM:|DC przesuwamy do najbliższego punktu jednej z dwóch siatek o kroku delta. Wybór siatki koduje wartość bitu.",
        f"Bit przetrwa,|jeśli kompresja przesunie DC o mniej niż delta/4 (dla delta = {DELTA}: o mniej niż {DELTA // 4}).",
        "Głosowanie:|odczytujemy R kopii i wybieramy wartość, która występuje częściej.",
        f"Porównanie:|ta sama modyfikacja zastosowana do metody pary DCT (bit w relacji U[2,3] i U[3,2], alfa = {ALPHA}).",
    ], size=14)
    s.shapes.add_picture("figures/klatki.png", emu(17.4 * CM), emu(8.8 * CM), width=emu(15.8 * CM))
    text(s, 17.4 * CM, 12.0 * CM, 15.8 * CM, 3 * CM,
         "Ten sam wycinek klatki. QIM na DC zmienia jasność całych bloków (blokowość widoczna na gładkim tle). "
         "Metoda pary DCT dodaje do każdego bloku drobny wzór.", size=12, color=INK2)
    notes(s,
          "Tutaj przedstawiliśmy samą metodę na schemacie.",

          "Ramka składa się ze znacznika STG1, po którym "
          "odbiorca poznaje, że poprawnie odczytał nagłówek, z długości wiadomości, z samej wiadomości, czyli "
          "ładunku, oraz z tagu HMAC, pełniącego funkcję sumy kontrolnej.",
           
          "Każdy bit ramki powtarzamy"
          " R razy, a nagłówek, czyli znacznik i długość, zawsze 51 razy.",
           
          "Cały klip traktujemy jako jedną pulę "
          "79 200 bloków ze wszystkich 50 klatek. Permutacja wyznaczona z ziarna 2026, czyli pseudolosowa "
          "kolejność tej puli, rozrzuca kopie po blokach 8 na 8 całego nagrania, zwykle w różnych klatkach. Nie"
          " wymuszamy osobnej klatki dla każdej kopii.",

          "W każdym bloku zmieniamy jeden współczynnik: DC, czyli składową opisującą średnią jasność bloku. QIM"
          " działa tak: mamy dwie siatki wartości o kroku delta, przesunięte względem siebie o pół kroku. Jedna"
          " siatka oznacza zero, druga jedynkę. Żeby zapisać bit, przesuwamy DC do najbliższego punktu "
          "właściwej siatki. Przy odczycie sprawdzamy, do której siatki DC leży bliżej. Bit przetrwa, jeśli kompresja przesunie DC o "
          "mniej niż ćwierć kroku, czyli dla delty 96 o mniej niż 24. "
          "Istnieje też wariant DC-QIM, czyli QIM z kompensacją zniekształceń, który przesuwa współczynnik tylko o część drogi zamiast w konkretny punkt siatki.",

          "Po kompresji odczytujemy wszystkie R kopii i wybieramy wartość, która występuje częściej. Na końcu "
          "sprawdzamy nagłówek i HMAC. Dla porównania tę samą modyfikację stosujemy do metody pary DCT. Używa "
          "ona pary współczynników DCT średniej częstotliwości: U[2,3], czyli z wiersza 2 i kolumny 3 bloku, "
          "oraz U[3,2]. Bit 1 zapisujemy tak, żeby pierwszy był większy od drugiego co najmniej o alfa, a bit 0"
          " odwrotnie. Przy odczycie wystarczy sprawdzić, który jest większy. Alfa to siła osadzania; w punkcie"
          " pracy wynosi 30.",

          "Na wycinku klatki widać różnicę. QIM na DC zmienia jasność całych "
          "bloków, więc na gładkim tle widać blokowość, czyli granice między blokami 8 na 8. Metoda pary DCT "
          "dodaje do każdego bloku drobny wzór.")

    # 5. Wybór parametrów na zbiorze deweloperskim + test + pierwszy pomiar + ryzyko
    s = header(prs, 5, "Metoda bazowa: wybór parametrów, test, pierwszy pomiar i ryzyko",
               "Parametry wybraliśmy na 9 osobnych klipach deweloperskich według reguł ustalonych z góry, a potem zamroziliśmy.")
    sel = lambda step, par: [r for r in dev if r["krok"] == step and r["parametr"] == par]
    psnr_dev = {r["wartosc"]: float(r["psnr"]) for r in sel("2", "delta")}
    coef_dev = {r["wartosc"]: float(r["ber"]) for r in sel("3", "wspolczynnik")}
    dsel = next(r["wartosc"] for r in sel("2", "delta") if r["wybrany"] == "1")
    blok_d = float(next(r["blokowosc"] for r in sel("5", "delta_widocznosc") if r["wybrany"] == "1"))
    blok_p = float(next(r["blokowosc"] for r in sel("5", "blokowosc_pary")))
    csel = next(r["wartosc"] for r in sel("3", "wspolczynnik") if r["wybrany"] == "1")
    grid(s, ["reguła (zbiór deweloperski)", "wynik"],
         [["budżet jakości: PSNR metody pary DCT", f"alfa = {ALPHA}: {budget_dev()} dB"],
          ["delta: PSNR najbliższy budżetowi", f"delta = {dsel} ({pl(psnr_dev[dsel], 1)} dB)"],
          ["współczynnik: najniższy BER po CRF 23", f"{csel}{' = DC' if csel.replace(' ', '') == '(0,0)' else ''}: BER {pl(coef_dev[csel], 3)} (inne współczynniki: "
           + ", ".join(pl(v, 3) for k, v in coef_dev.items() if k != csel) + ")"],
          ["cechy detektora: najwyższe AUC", f"QIM ze znakiem, tolerancja pary {pl(PAIR_TOL, 1)}"],
          ["równa widoczność: blokowość najbliższa parze DCT", f"delta = {DELTA_VIS} ({pl(blok_d, 2)} wobec {pl(blok_p, 2)})"]],
         0.9 * CM, 4.6 * CM, [6.6 * CM, 8.0 * CM], size=12)
    meth = [("LSB", "LSB"), (pair_lab, f"para DCT, alfa {ALPHA}"), (qim_lab, f"QIM-DC, delta {DELTA}")]
    body = [[label, pl(first(mm, "brak_zmian", "mse_embed"), 2), pl(first(mm, "brak_zmian", "ssim_embed"), 3)]
            + [bf(first(mm, c)) for c in ("brak_zmian", "h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33")]
            for mm, label in meth]
    grid(s, ["pierwszy pomiar", "MSE", "SSIM", "bez zm.", "CRF 18", "CRF 23", "CRF 28", "CRF 33"], body,
         15.9 * CM, 4.6 * CM, [3.7 * CM, 1.6 * CM, 1.7 * CM] + [2.0 * CM] * 5, highlight=3, size=12)
    text(s, 15.9 * CM, 8.8 * CM, 17 * CM, 1 * CM, "Klip \"tekstura\", R = 1, ziarno 2026. W kolumnach kanałów podany jest BER.",
         size=11, color=INK2)
    box(s, 15.9 * CM, 9.9 * CM, 17.0 * CM, 4.6 * CM,
        f"Ryzyko\nPrzy CRF 33 pojedyncza kopia ma BER {pl(first(qim_lab, 'h264_crf33'), 2)} (QIM na DC) "
        f"i {pl(first(pair_lab, 'h264_crf33'), 2)} (para DCT).\n"
        "Głosowanie pomaga tylko wtedy, gdy BER kopii (p) jest mniejszy niż 0,5,\n"
        "i działa tym słabiej, im p jest bliższy 0,5.",
        fill=ORANGE_L, size=14)
    notes(s,
          "Zgodnie z zasadami parametrów nie wolno dobierać na danych testowych. Wybraliśmy je więc na 9 osobnych klipach "
          "deweloperskich, które nie biorą udziału w żadnej ocenie.",

          "Budżet jakości to PSNR metody pary DCT przy alfa 30 to 37,57 dB. "
          "Deltę dobraliśmy tak, żeby PSNR QIM był jak najbliższy temu budżetowi. "
          "Wybrana delta to 96, przy której PSNR wynosi 37,3 dB, więc obie metody porównujemy przy tej samej "
          "jakości. Spośród czterech sprawdzonych współczynników DC ma najniższy BER po CRF 23: 0,032, wobec od"
          " 0,044 do 0,067 dla pozostałych.",

          "Cechy detektora wybraliśmy według najwyższego AUC. "
          "Dla QIM na DC wygrał wariant ze znakiem, który sprawdza, czy wartości DC "
          "skupiają się dokładnie przy punktach siatki QIM, a nie tylko w jakimkolwiek regularnym rytmie. Dla "
          "metody pary DCT wybraliśmy tolerancję 3,0, czyli dopuszczalne odchylenie różnicy pary współczynników"
          " od alfa, przy którym blok uznajemy za oznaczony.",
          
          "W tabeli przedstawiliśmy pierwszy pomiar z klipu tekstury, z jedną kopią każdego bitu. Bez kompresji "
          "wszystkie metody mają BER 0. LSB po każdym CRF ma około 0,5. QIM przy CRF 18 ma 0,0003, a para "
          "DCT ma 0,016.",

          "Ryzyko jest widoczne w ostatniej kolumnie tabeli. Przy CRF 33 pojedyncza kopia QIM ma BER 0,32, a para DCT 0,49."
          " Głosowanie pomaga tylko wtedy, gdy kopia jest lepsza niż zgadywanie, i działa tym słabiej, im jej "
          "BER jest bliższy 0,5. Spodziewamy się więc, że przy CRF 33 para prawie nic nie zyska na redundancji.")

    # 6. Eksperyment
    s = header(prs, 6, "Eksperyment", "4 klipy x 3 ziarna (2026-2028) x 19 wariantów x 5 kanałów = 1140 pomiarów.")
    grid(s, ["element", "ustawienia"],
         [["Dane", "4 syntetyczne klipy CIF 352x288, 50 klatek: gładki gradient, grafika, tekstura (fraktal z przybliżaniem), \"chmury\"\n"
                   "format YUV 4:2:0, 8 bitów (jak w koderze), bez konwersji RGB"],
          ["Przegląd siły (R = 1)", "QIM na DC: delta = 32, 48, 64, 96, 128; para DCT: alfa = 4, 12, 30, 60, 100; LSB"],
          ["Modyfikacja", f"R = 1, 3, 5, 9, 15 w punkcie pracy obu metod (delta = {DELTA}, alfa = {ALPHA})"],
          ["Wybór parametrów", "9 klipów deweloperskich innych niż klipy testowe"],
          ["Kanał", "bez zmian (bezstratny FFV1) oraz H.264, koder libx264, preset medium, CRF 18, 23, 28, 33"],
          ["Metryki", "BER, surowy BER kopii, MSE, PSNR, SSIM, blokowość, bity na klatkę, przyrost rozmiaru pliku"],
          ["Ramka i HMAC", "4 długości wiadomości x 5 kanałów x 12 prób - skuteczność odczytu, niewykryte błędy, fałszywa akceptacja"],
          ["Detektor", "próg z osobnego zbioru kalibracyjnego: 24 klipy, zbiory calibration, same_test, shifted_test - TP, TN, FP, FN, TPR, FPR, precision, AUC"],
          ["Walidacja", "4 prawdziwe nagrania z kamery (akiyo, foreman, mobile, bus; CIF, 50 klatek), te same ustawienia"]],
         0.9 * CM, 4.4 * CM, [7 * CM, 25 * CM], size=13, row_h=0.95)
    text(s, 0.9 * CM, 15.0 * CM, 32 * CM, 3 * CM,
         ["Zmieniamy jeden parametr naraz.",
          "Powtarzalność: koder pracuje w jednym wątku, więc wyniki są powtarzalne co do bitu.",
          "Ciekawostka:| generator gradients z FFMPEG dawał przy każdym uruchomieniu inny klip, więc dwa przebiegi "
          "eksperymentu się różniły. Klip \"gładki\" liczymy z tego powodu własną, deterministyczną funkcją w numpy."],
         size=13, color=INK2)
    notes(s,
          "W eksperymencie używamy 4 klipów syntetycznych, wygenerowanych z użyciem FFMPEG. "
          "Mają rozdzielczość CIF, czyli 352 na 288 pikseli, i po 50 klatek. "
          "Są to: gładki gradient, grafika, tekstura w postaci fraktala z przybliżaniem oraz chmury.",

          "W każdym klipie osadzamy dane z trzema różnymi ziarnami, a "
          "na koniec te same pomiary powtarzamy na czterech prawdziwych nagraniach z kamery.",

          "Cała praca odbywa się w formacie, którego używa koder, czyli YUV 4:2:0 z 8 bitami na próbkę. Nie "
          "konwertujemy klatek do RGB i z powrotem, bo samo zaokrąglanie przy takiej konwersji zmieniałoby "
          "piksele. Dzięki temu jedynym źródłem zniekształceń jest badany kanał, czyli kompresja H.264, a na "
          "klipach syntetycznych w kanale bez zmian BER wynosi dokładnie 0.",

          "Eksperyment składa się z dwóch części. Pierwsza to przegląd siły osadzania przy jednej kopii: pięć wartości "
          "delta dla QIM, pięć wartości alfa dla pary DCT oraz LSB. Druga to właściwa modyfikacja: R równe "
          "1, 3, 5, 9 i 15 w punkcie pracy obu metod. Punkt pracy to parametry wybrane do dalszych badań: "
          "delta 96 i alfa 30.",

          "Każdy wariant przechodzi przez pięć kanałów. Pierwszy to FFV1, kodek bezstratny, czyli kanał, który "
          "niczego nie zmienia. Pozostałe cztery to H.264 z CRF 18, 23, 28 i 33. Do kodowania używamy libx264, "
          "otwartej implementacji H.264 dostępnej w FFMPEG, z presetem medium, czyli domyślnym ustawieniem "
          "równoważącym szybkość kodowania i rozmiar pliku. Razem daje to 1140 pomiarów.",

          "Mierzymy BER wiadomości, surowy BER pojedynczych kopii przed głosowaniem, MSE, PSNR, SSIM, blokowość, liczbę "
          "bitów na klatkę i przyrost rozmiaru pliku. SSIM lepiej niż PSNR oddaje to, co widzi człowiek, bo "
          "porównuje strukturę obrazu, a nie pojedyncze piksele. Osobno badamy ramkę z HMAC oraz wykrywalność "
          "prostym detektorem.",

          "Ciekawostka: powtarzalność nie była oczywista. Klip gładki pierwotnie tworzył generator gradients "
          "wbudowany w FFMPEG. Okazało się, że przy każdym uruchomieniu daje on trochę inny obraz, więc dwa "
          "przebiegi tego samego eksperymentu dawały różne wyniki. Wykryliśmy to, porównując dwa przebiegi, i "
          "zastąpiliśmy generator własną funkcją w numpy, która przy tym samym ziarnie zawsze daje identyczny "
          "klip. Pozostałe generatory ffmpeg są deterministyczne.")

    # 7. Wyniki: porównanie metod
    s = header(prs, 7, "Wyniki: QIM na DC a metoda pary DCT (R = 1)",
               "Przy tym samym PSNR QIM ma niższy BER w każdym kanale. Jest jednak bardziej widoczna.")
    s.shapes.add_picture("figures/porownanie_metod.png", emu(0.9 * CM), emu(4.4 * CM), width=emu(32 * CM))
    text(s, 0.9 * CM, 15.3 * CM, 32 * CM, 3 * CM, [
        f"Punkty pracy: QIM na DC, delta = {DELTA}: MSE {pl(q(1, 'brak_zmian', 'mse_embed'), 2)}, "
        f"PSNR {pl(q(1, 'brak_zmian', 'psnr_embed_db'), 1)} dB, SSIM "
        f"{pl(q(1, 'brak_zmian', 'ssim_embed'), 2)}, BER przy CRF 23 = {pl(q(1, 'h264_crf23'), 3)}. Para DCT, "
        f"alfa = {ALPHA}: MSE {pl(p(1, 'brak_zmian', 'mse_embed'), 2)}, PSNR {pl(p(1, 'brak_zmian', 'psnr_embed_db'), 1)} dB, "
        f"SSIM {pl(p(1, 'brak_zmian', 'ssim_embed'), 2)}, "
        f"BER {pl(p(1, 'h264_crf23'), 3)}.",
        "LSB ma BER ok. 0,5 po każdym CRF. Małe wartości alfa (4 i 12) są dla H.264 za słabe."], size=13, color=INK2)
    notes(s,
          "Pierwszy wynik to porównanie metod bez redundancji. "
          
          "Na każdym wykresie oś pozioma to PSNR po osadzeniu. "
          "Im dalej w prawo, tym gorsza jakość. Oś pionowa to BER w skali logarytmicznej. Każdy "
          "punkt to inna siła osadzania, a kółka oznaczają punkty pracy. W każdym z trzech kanałów niebieska "
          "krzywa QIM leży niżej niż pomarańczowa krzywa metody pary DCT. Przy tym samym PSNR QIM "
          "popełnia mniej błędów.",
          "W punktach pracy, po uśrednieniu po 4 klipach i 3 ziarnach, QIM przy delcie 96 ma MSE 11,96, PSNR"
          " 37,4 dB, SSIM 0,95 i BER 0,012 po CRF 23. Para DCT przy alfa 30 ma MSE 8,22, PSNR 39,0 dB, SSIM "
          "0,90 i BER 0,053. Na klipach deweloperskich PSNR obu metod był prawie równy, ale na klipach "
          "testowych różni się o 1,6 dB, bo zależy od treści klipu. "
          "QIM-DC ma nieco niższy PSNR, wyższy SSIM i ponad czterokrotnie niższy BER. Wyższy "
          "SSIM nie oznacza jednak, że osadzanie jest mniej widoczne, do czego jeszcze wrócimy.",
          "Małe wartości alfa, 4 i 12, są dla H.264 za słabe, bo BER jest bliski 0,5. LSB po każdym CRF ma BER "
          "około 0,5.")

    # 8. Widoczność a odporność
    vis = load_csv("results/widocznosc.csv")
    vv = lambda dane, meth, st, r, ch, f="ber": float(next(x[f] for x in vis if x["dane"] == dane and x["metoda"] == meth
                                                           and x["sila"] == str(st) and x["R"] == str(r) and x["kanal"] == ch))
    s = header(prs, 8, "Widoczność: QIM na DC a para DCT przy tej samej blokowości",
               "Przy tym samym PSNR QIM jest bardziej widoczna. Przy równej blokowości przewaga przy CRF 23 znika, a zostaje przy CRF 28-33.")
    s.shapes.add_picture("figures/widocznosc.png", emu(0.9 * CM), emu(4.3 * CM), width=emu(30.5 * CM))
    text(s, 0.9 * CM, 15.9 * CM, 32 * CM, 2.6 * CM, [
        f"Blokowość przed kanałem: QIM-DC delta = {DELTA}: {pl(vv('syntetyczne', QIM, DELTA, 1, 'brak_zmian', 'blok_embed'), 2)}, "
        f"delta = {DELTA_VIS}: {pl(vv('syntetyczne', QIM, DELTA_VIS, 1, 'brak_zmian', 'blok_embed'), 2)}, para DCT: "
        f"{pl(vv('syntetyczne', PAIR, ALPHA, 1, 'brak_zmian', 'blok_embed'), 2)}. SSIM (0,95 wobec 0,90) tego nie pokazuje.",
        f"Równa blokowość (delta = {DELTA_VIS}): BER po CRF 23 {bf(vv('syntetyczne', QIM, DELTA_VIS, 1, 'h264_crf23'))} wobec "
        f"{bf(vv('syntetyczne', PAIR, ALPHA, 1, 'h264_crf23'))}, po CRF 33 przy R = 15 {bf(vv('syntetyczne', QIM, DELTA_VIS, 15, 'h264_crf33'))} "
        f"wobec {bf(vv('syntetyczne', PAIR, ALPHA, 15, 'h264_crf33'))}. Mniejsza widoczność kosztuje pojemność: potrzeba więcej kopii."],
         size=12, color=INK2)
    notes(s,
          "Wideo porównawcze pokazało coś, czego nie widać w PSNR ani w SSIM. QIM przy delcie 96 na gładkich "
          "obszarach tworzy widoczną siatkę bloków osiem na osiem, bo zmienia średnią jasność całych bloków. "
          "Para DCT dodaje drobny wzór, który po kompresji jest mniej widoczny. SSIM wskazywał odwrotnie, bo "
          "silnie karze drobny wzór, a słabo reaguje na przesunięcie jasności całych bloków.",

          "Dlatego dodaliśmy miarę blokowości: o ile skok jasności na granicach bloków jest większy niż wewnątrz "
          "bloków, w porównaniu z oryginałem. Przy delcie 96 wynosi ona 3,30, a dla pary DCT 2,02, czyli QIM "
          "jest o około 60 procent bardziej widoczna. Na zbiorze deweloperskim wybraliśmy też deltę o tej samej "
          "blokowości co para DCT, uzyskując wartość 64.",

          "Na lewym wykresie widoczne jest, że gdy na osi poziomej jest blokowość zamiast PSNR, obie metody leżą prawie na tej "
          "samej krzywej przy CRF 23. Przy tej samej widoczności są więc podobnie odporne na umiarkowaną "
          "kompresję: 0,044 wobec 0,053. Wcześniejsza przewaga QIM wynikała w dużej części z tego, że PSNR "
          "słabo karze blokowość.",

          "Na prawym wykresie można zauważyć, że przy silniejszej kompresji przewaga pozostaje niezmienna. Po CRF 28 i CRF 33 QIM z deltą "
          "64 ma niższy BER niż para DCT, a przy CRF 33 i piętnastu kopiach 0,093 wobec 0,456. Na nagraniach z "
          "kamery delta 64 jest wręcz mniej widoczna niż para i ma niższy BER w każdym kanale. Mniejsza "
          "widoczność kosztuje pojemność: przy delcie 64 trzeba więcej kopii, na przykład przy CRF 23 dziewięciu "
          "zamiast trzech, żeby zejść do BER 0,001.",

          "Wniosek: QIM i para DCT to kompromis między odpornością a widocznością, a redundancja pozwala "
          "zamienić widoczność na pojemność. Należy jednak zaznaczyć, że blokowość to prosta miara i nie robiliśmy "
          "testów z udziałem ludzi.")

    # 9. Wyniki: redundancja
    s = header(prs, 9, "Wyniki: redundancja działa, ale do pewnej granicy",
               f"QIM: przy CRF 23 BER spada z {bf(q(1, 'h264_crf23'))} do {bf(q(3, 'h264_crf23'))} (R = 3), "
               f"przy CRF 28 z {bf(q(1, 'h264_crf28'))} do {bf(q(15, 'h264_crf28'))} (R = 15). PSNR się nie zmienia.")
    s.shapes.add_picture("figures/ber_vs_crf.png", emu(2.2 * CM), emu(4.2 * CM), height=emu(11.2 * CM))
    bullets(s, 0.9 * CM, 15.5 * CM, 32 * CM, 3 * CM, [
        "Zgodność z modelem dwumianowym:|BER po głosowaniu jest równy prawdopodobieństwu, że błędna jest więcej niż połowa kopii. Pomiar potwierdza model.",
        f"Ryzyko przy CRF 33:|para DCT: potwierdzone w pełni (BER spada tylko z {pl(p(1, 'h264_crf33'), 2)} do "
        f"{pl(p(15, 'h264_crf33'), 2)}); QIM: częściowo (BER spada z {pl(q(1, 'h264_crf33'), 2)} do {pl(q(15, 'h264_crf33'), 2)} przy R = 15).",
    ], size=13)
    notes(s,
          "Przyszedł czas na główny wynik, czyli efekt modyfikacji.",
          "Na osi poziomej są kanały od bezstratnego do CRF 33, na"
          " pionowej BER w skali logarytmicznej. Kolejne odcienie niebieskiego to coraz większe R, a szara "
          "linia przerywana to LSB.",
          "Dla QIM przy CRF 23 BER spada z 0,012 przy jednej kopii do 0,0007 przy trzech. Przy CRF 28 spada "
          "z 0,075 do 0,0001 przy piętnastu kopiach. PSNR się nie zmienia, bo liczba zmienionych bloków jest "
          "taka sama.",
          "Wynik zgadza się z modelem dwumianowym. Według modelu BER po głosowaniu to prawdopodobieństwo, że "
          "błędna jest więcej niż połowa z R kopii. Model liczymy z surowego BER pojedynczej kopii, osobno dla "
          "każdego klipu i ziarna. Zgodność modelu z pomiarem wskazuje, że kopie mylą się niezależnie od "
          "siebie, więc R można dobrać do kanału jeszcze przed wysłaniem.",
          "Granica, o której mówi tytuł, leży przy CRF 33. Dla pary DCT ryzyko potwierdziło się w pełni: "
          "pojedyncza kopia jest prawie losowa, a BER spada tylko z 0,48 do 0,46. Dla QIM ryzyko "
          "potwierdziło się częściowo: BER spada z 0,23 do 0,02 przy R równym 15, ale to wciąż około dwóch "
          "błędnych bitów na sto.")

    # 9. Wyniki: koszt
    s = header(prs, 10, "Wyniki: koszt odporności (QIM-DC)",
               "Spadek BER można uzyskać kosztem pojemności (większe R) albo jakości obrazu (większa delta).")
    s.shapes.add_picture("figures/kompromis.png", emu(3.0 * CM), emu(4.2 * CM), height=emu(11.6 * CM))
    text(s, 0.9 * CM, 16.0 * CM, 32 * CM, 2 * CM, [
        f"Punkt pracy delta = {DELTA}: PSNR {pl(q(1, 'brak_zmian', 'psnr_embed_db'), 1)} dB. Silniejsze osadzanie "
        f"(delta = 128, PSNR {pl(qs(128, 'brak_zmian', 'psnr_embed_db'), 1)} dB) daje BER {bf(qs(128, 'h264_crf23'))} przy CRF 23 "
        f"i {bf(qs(128, 'h264_crf28'))} przy CRF 28; redundancja R = 3 przy delta = {DELTA} daje "
        f"{bf(q(3, 'h264_crf23'))} i {bf(q(3, 'h264_crf28'))} bez straty jakości, kosztem 67% pojemności."], size=13, color=INK2)
    notes(s,
          "Redundancja nie jest darmowa. Ten wykres pokazuje dwie drogi do niższego BER. Niebieska linia to "
          "większa delta przy jednej kopii: płacimy jakością obrazu, bo punkty przesuwają się w prawo, w stronę"
          " niższego PSNR. Zielone kwadraty to większe R przy delcie 96: PSNR się nie zmienia, a płacimy "
          "pojemnością. Przy każdym kwadracie podana jest liczba bitów na klatkę.",
          "Konkretnie: delta 128 obniża PSNR z 37,4 do 34,9 dB i daje BER 0,0025 przy CRF 23 oraz 0,037 przy "
          "CRF 28. Trzy kopie przy delcie 96 dają 0,0007 i 0,021, czyli mniej i bez straty jakości, ale kosztem"
          " 67 procent pojemności.",
          "Ogólna zasada: większy margines nie daje odporności za darmo, tylko przesuwa punkt kompromisu. "
          "Redundancja lepiej sprawdza się dla krótkich wiadomości, a większa delta wtedy, gdy potrzebujemy "
          "dużo miejsca.")

    # 10. Walidacja na prawdziwych nagraniach
    wal = load_csv("results/walidacja.csv")
    wv = lambda meth, r, dane, ch, f="ber": float(next(x[f] for x in wal if x["metoda"] == meth and x["R"] == str(r)
                                                      and x["dane"] == dane and x["kanal"] == ch))
    real = load_csv("results/results_nagrania.csv")
    rv = lambda meth, r, ch, f="ber", clip=None: float(np.mean([
        float(x[f]) for x in real if x["method"] == meth and x["repeat"] == str(r) and x["channel"] == ch
        and x["strength"] == (str(DELTA) if meth == QIM else str(ALPHA)) and (clip is None or x["clip"] == clip)]))
    ratio = [wv(QIM, 1, "nagrania", c, "ber_raw") / wv(QIM, 1, "syntetyczne", c, "ber_raw") for c in ("h264_crf23", "h264_crf28", "h264_crf33")]
    r23 = next(r for r in (1, 3, 5, 9, 15) if wv(QIM, r, "nagrania", "h264_crf23") <= 1e-3)
    s = header(prs, 11, "Walidacja: prawdziwe nagrania z kamery",
               f"Wnioski się potwierdzają, ale nagrania są trudniejsze: przy CRF 23 BER QIM-DC (R = 1) wynosi "
               f"{bf(wv(QIM, 1, 'nagrania', 'h264_crf23'))} zamiast {bf(wv(QIM, 1, 'syntetyczne', 'h264_crf23'))}.")
    s.shapes.add_picture("figures/walidacja.png", emu(0.9 * CM), emu(4.3 * CM), width=emu(19.6 * CM))
    vrows = []
    for meth, r in ((QIM, 1), (QIM, 5), (QIM, 15), (PAIR, 1), (PAIR, 15)):
        vrows.append([f"{meth}, R = {r}"] + [f"{bf(wv(meth, r, 'nagrania', c))} / {bf(wv(meth, r, 'syntetyczne', c))}"
                                            for c in ("h264_crf23", "h264_crf28", "h264_crf33")])
    grid(s, ["BER: nagrania / syntetyczne", "CRF 23", "CRF 28", "CRF 33"], vrows, 0.9 * CM, 12.2 * CM,
         [6.2 * CM, 4.4 * CM, 4.5 * CM, 4.5 * CM], size=11, row_h=0.8)
    bullets(s, 21.2 * CM, 4.4 * CM, 12.0 * CM, 14 * CM, [
        "Sekwencje testowe Xiph:|akiyo (studio), foreman (kamera z ręki), mobile (dużo szczegółów), bus (szybki ruch)\nCIF, 50 klatek",
        f"Potwierdza się:|redundancja obniża BER, model dwumianowy jest trafny (CRF 28, R = 9: pomiar {bf(wv(QIM, 9, 'nagrania', 'h264_crf28'))}, "
        f"model {bf(wv(QIM, 9, 'nagrania', 'h264_crf28', 'model'))}), QIM ma niższy BER niż para DCT na każdym nagraniu.",

        f"Zmienia się:|wersja z obecną redundancją myli się {pl(min(ratio), 1)}-{pl(max(ratio), 1)} razy częściej. BER mniejsze niż 0,001 przy CRF 23 wymaga R = {r23} "
        f"zamiast 3, przy CRF 28 nie wystarcza R = 15 ({bf(wv(QIM, 15, 'nagrania', 'h264_crf28'))}).",
        f"Problem:|obcinanie pikseli w jasnych i ciemnych blokach (bus): BER {bf(rv(QIM, 1, 'brak_zmian', clip='bus'))} "
        f"bez kompresji; głosowanie usuwa go od R = 3 ({bf(rv(QIM, 3, 'brak_zmian', clip='bus'))}).",
    ], size=12)
    notes(s,
          "Do tej pory wszystkie wyniki pochodziły z klipów syntetycznych. Żeby sprawdzić, czy wnioski się "
          "przenoszą, powtórzyliśmy cały eksperyment, bez zmiany żadnego parametru, na czterech standardowych "
          "nagraniach testowych z kamery z kolekcji Xiph, używanych w badaniach nad kodowaniem wideo.",

          "Linie ciągłe na wykresie to nagrania, przerywane to klipy syntetyczne. Kształt jest ten sam: "
          "kolejne kopie obniżają BER, a para DCT przy CRF 33 pozostaje bliska zgadywania. Model dwumianowy "
          "nadal jest trafny: przy CRF 28 i dziewięciu kopiach pomiar daje 0,0082, a model 0,0083. QIM ma "
          "niższy BER niż para DCT na każdym z czterech nagrań.",

          "Same statystyki są jednak gorsze. Pojedyncza kopia myli się od 1,4 do 3,3 razy częściej niż na klipach "
          "syntetycznych. Przy CRF 23 jedna kopia daje BER 0,038 zamiast 0,012, więc żeby zejść do 0,001, "
          "potrzeba pięciu kopii zamiast trzech. Przy CRF 28 nie wystarcza nawet piętnaście kopii: zostaje BER "
          "0,0018.",

          "Nagrania pokazały też nowy przypadek, w którym metoda zawodzi. Na nagraniu bus QIM-DC ma błędy już "
          "bez żadnej kompresji: BER 0,0011. Przyczyną jest obcinanie wartości pikseli. W bardzo jasnych i "
          "bardzo ciemnych blokach przesunięcie średniej jasności wychodzi poza zakres od 0 do 255, więc "
          "współczynnik DC nie trafia w punkt siatki. Sprawdziliśmy, że wszystkie błędne bity leżą właśnie w "
          "takich blokach. Głosowanie naprawia ten błąd już przy trzech kopiach.",
          "Wniosek z walidacji: jakościowe wnioski się przenoszą, a liczby nie. Cztery krótkie nagrania to "
          "jednak nadal mała próba.")

    # 11. Pojemność
    blocks = int(m("payload_bits", method=QIM, experiment="sila", strength=DELTA, channel="brak_zmian"))
    frames = round(blocks / m("bits_per_frame", method=QIM, experiment="sila", strength=DELTA, channel="brak_zmian"))
    bpf = blocks / frames
    y_samples = frames * 352 * 288
    sp = lambda n: f"{n:,.0f}".replace(",", " ")
    usable, eff = [], []
    for ch in ("h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33"):
        rr = next((r for r in (1, 3, 5, 9, 15) if q(r, ch) <= 1e-3), None)
        shannon = bpf * (1 - h2(q(1, ch, "ber_raw")))
        usable.append(f"CRF {ch[-2:]}: " + (f"R = {rr}, {sp(bpf / rr)} bit/klatkę" if rr else "żadne zbadane R"))
        if rr and rr > 1:
            eff.append(100 * bpf / rr / shannon)
    s = header(prs, 12, "Pojemność: ile danych mieści klip?",
               f"LSB ma {round(y_samples / blocks)} razy więcej miejsc na bity, ale po H.264 nie przenosi nic. Kod powtórzeniowy "
               f"wykorzystuje {min(eff):.0f}-{max(eff):.0f}% możliwości kanału.")
    grid(s, ["metoda (klip 2 s)", "B_raw [bit]", "bit/klatkę"],
         [["LSB, składowa Y", sp(y_samples), sp(y_samples / frames)],
          ["QIM lub para", sp(blocks), sp(bpf)]],
         0.9 * CM, 4.6 * CM, [5.6 * CM, 3.6 * CM, 3.2 * CM], size=13)
    
    net = []
    for rr in (1, 3, 5, 9, 15):
        net.append([str(rr), sp(blocks // rr), sp(blocks / rr / frames), sp((blocks - 64 * 51) // rr // 8 - 32)])
    grid(s, ["R", "bity na klip", "bit/klatkę", "maks. ładunek [B]"], net, 0.9 * CM, 8.1 * CM,
         [1.6 * CM, 3.8 * CM, 3.2 * CM, 3.8 * CM], size=13)
    sh23 = bpf * (1 - h2(q(1, "h264_crf23", "ber_raw")))
    r23 = next(r for r in (1, 3, 5, 9, 15) if q(r, "h264_crf23") <= 1e-3)
    s.shapes.add_picture("figures/pojemnosc.png", emu(13.9 * CM), emu(4.4 * CM), width=emu(19.3 * CM))
    text(s, 13.9 * CM, 14.4 * CM, 19.3 * CM, 3.6 * CM, [
        "Pojemność użyteczna (BER do 0,001): " + "; ".join(usable) + ".",
        f"Granica Shannona dla QIM przy CRF 23: {sp(sh23)} bit/klatkę, czyli najlepszy możliwy kod korekcyjny "
        f"przeniósłby {pl(sh23 / (bpf / r23), 1)} razy więcej danych niż kod powtórzeniowy (R = {r23})."], size=12, color=INK2)
    text(s, 0.9 * CM, 14.6 * CM, 12.6 * CM, 3 * CM,
         "Maks. ładunek: wiadomość w ramce STG1 po odjęciu nagłówka (64 bity w 51 kopiach) i tagu HMAC (32 B).",
         size=11, color=INK2)
    notes(s,
          "Ile w takim razie danych mieści klip? Pojemność surowa, w tabeli oznaczona B_raw, to "
          "dla każdej klatki szerokość razy wysokość razy liczba składowych razy liczba bitów na "
          "próbkę. LSB na składowej Y ma ponad 5 milionów miejsc w dwusekundowym klipie, 64 razy więcej niż "
          "metody blokowe, które mają 79 200 bloków. Po H.264 LSB nie przenosi jednak nic.",

          "Dolna tabela pokazuje koszt R. Jedna kopia daje 1584 bity na klatkę i maksymalnie 9460 bajtów "
          "wiadomości. Piętnaście kopii daje już tylko 106 bitów na klatkę i 600 bajtów. Maksymalny ładunek "
          "uwzględnia narzut ramki.",

          "Pojemność użyteczna to liczba bitów na klatkę, które da się przenieść z małym BER. "
          "Przy CRF 18 wystarcza jedna kopia, przy CRF 23 trzy, przy CRF 28 piętnaście, a przy CRF 33 żadne "
          "zbadane R nie wystarcza.",

          "Wykres porównuje to z granicą Shannona, czyli z liczbą bitów, którą teoretycznie "
          "przeniósłby najlepszy możliwy kod korekcyjny przy zmierzonym surowym BER. Przy CRF 23 granica wynosi"
          " 1440 bitów na klatkę, a kod powtórzeniowy przenosi 528, czyli 37 procent. Przy CRF 28 wykorzystuje "
          "tylko 11 procent. Lepszy kod korekcyjny mógłby więc przenieść od 2,7 do około 9 razy więcej danych.")

    # 11. Warstwa kryptograficzna: ramka i HMAC
    fr = load_csv("results/ramka_metryki.csv")
    probe = load_csv("results/ramka_proby.csv")
    s = header(prs, 13, "Warstwa kryptograficzna: ramka z HMAC",
               "HMAC nie przepuścił żadnej uszkodzonej ani podrobionej ramki. Bez redundancji już jeden błędny bit powoduje odrzucenie ramki.")
    chans = ["brak_zmian", "h264_crf18", "h264_crf23", "h264_crf28", "h264_crf33"]
    body = []
    for length in ("64", "256", "1024", "4096"):
        sel = {r["kanal"]: r for r in fr if r["dlugosc_B"] == length}
        body.append([f"{length} B", sel["brak_zmian"]["R"]] + [f"{sel[c]['poprawne']}/{sel[c]['proby']}" for c in chans])
    grid(s, ["wiadomość", "R", "bez zm.", "CRF 18", "CRF 23", "CRF 28", "CRF 33"], body,
         0.9 * CM, 4.6 * CM, [3.0 * CM, 1.6 * CM] + [2.4 * CM] * 5, size=14)
    text(s, 0.9 * CM, 9.8 * CM, 16.6 * CM, 1 * CM,
         "Liczba poprawnych odczytów ramki (treść bez błędu i poprawny HMAC) z 12 prób (4 klipy x 3 ziarna). R dobrane tak, by wypełnić nośnik.",
         size=11, color=INK2)
    cell = lambda length, ch: next(f"{r['poprawne']}/{r['proby']}" for r in fr if r["dlugosc_B"] == length and r["kanal"] == ch)
    damaged = sum(r["wynik"] in ("odrzucona przez HMAC", "niewykryty błąd") for r in probe)
    undetected = sum(r["wynik"] == "niewykryty błąd" for r in probe)
    wrongkey = sum(int(r["akceptacja_zlym_kluczem"]) for r in probe)
    grid(s, ["metryka integralności", "wynik"],
         [["niewykryte błędy (zła treść przyjęta)", f"{undetected} z {len(probe)}"],
          ["ramki z błędami odrzucone przez HMAC", f"{damaged - undetected} z {damaged} (100%)"],
          ["fałszywa akceptacja przy złym kluczu", f"{wrongkey} z {len(probe)}"]],
         18.6 * CM, 4.6 * CM, [9.4 * CM, 5.0 * CM], size=14)
    bullets(s, 0.9 * CM, 11.0 * CM, 32 * CM, 6 * CM, [
        "Odbiorca dostaje albo poprawną wiadomość, albo komunikat o błędzie|- nigdy błędnej treści jako poprawnej.",
        f"Jeden błędny bit wystarcza, by HMAC odrzucił ramkę:|przy R = 1 już po CRF 18 poprawnych jest tylko {cell('4096', 'h264_crf18')} "
        "(mały BER niszczy całą ramkę).",
        f"Krótka wiadomość z dużym R przetrwa CRF 28|(64 B: {cell('64', 'h264_crf28')}, 256 B: {cell('256', 'h264_crf28')}); "
        f"wiadomość 64 B nawet CRF 33: {cell('64', 'h264_crf33')}.",
        "Projekt nie szyfruje treści|",
    ], size=14)
    notes(s,
          "Warstwa kryptograficzna. Ramka ma tag HMAC-SHA256, więc odbiorca wie, czy dostał dokładnie to, co "
          "wysłano. W lewej tabeli jest liczba poprawnych odczytów z 12 prób dla czterech długości wiadomości. "
          "R dobieramy tak, żeby wypełnić nośnik: krótka wiadomość dostaje dużo kopii, a długa mało.",
          "Wiadomość 64-bajtowa jest zapisana w 97 kopiach i poprawnie przechodzi nawet CRF 33, w 11 próbach na"
          " 12. Wiadomość 4096-bajtowa ma tylko jedną kopię. Już po CRF 18 odczytuje się poprawnie tylko w 6 "
          "próbach na 12, a od CRF 23 w żadnej. To ilustruje ogólną obserwację: nawet mały BER niszczy ramkę, "
          "bo jeden błędny bit wystarczy, żeby HMAC ją odrzucił.",
          "Najważniejsza jest prawa tabela. Odbiorca ani razu nie przyjął błędnej treści jako poprawnej: 0 na "
          "240 prób. Wszystkie 67 ramek z błędami zostały odrzucone przez HMAC. Przy złym kluczu żadna ramka "
          "nie została przyjęta, również 0 na 240. Odbiorca dostaje więc albo poprawną wiadomość, albo "
          "komunikat o błędzie, nigdy błędną treść jako poprawną.",
          "Projekt nie szyfruje treści, więc metryk poufności tu nie podajemy.")

    # 12. Wykrywalność: detektor
    dm = load_csv("results/detektor_metryki.csv")
    g = lambda split, var, ch, f: next(r[f] for r in dm if r["split"] == split and r["wariant"] == var and r["kanal"] == ch)
    fmt = lambda v: "-" if v == "nan" else pl(float(v), 2)
    cal_fpr = [float(r["fpr_kalibracja"]) for r in load_csv("results/detektor_prog.csv")]
    s = header(prs, 14, "Wykrywalność: prosty detektor z progiem z kalibracji",
               "Ślad QIM przeżywa kompresję razem z danymi. Próg ustalony na jednym źródle klipów nie sprawdza się na innym.")
    s.shapes.add_picture("figures/roc.png", emu(0.9 * CM), emu(4.3 * CM), width=emu(17.2 * CM))
    rows_t = []
    for split, var, ch, label in [("same_test", "QIM-DC 1,0", "brak_zmian", "QIM 1,0, bez zmian"),
                                  ("same_test", "QIM-DC 1,0", "h264_crf28", "QIM 1,0, CRF 28"),
                                  ("same_test", "QIM-DC 1,0", "h264_crf33", "QIM 1,0, CRF 33"),
                                  ("same_test", "QIM-DC 0,1", "h264_crf23", "QIM 0,1, CRF 23"),
                                  ("same_test", "para DCT 1,0", "h264_crf28", "para 1,0, CRF 28"),
                                  ("shifted_test", "para DCT 1,0", "brak_zmian", "para, shifted"),
                                  ("shifted_test", "LSB 0,4", "brak_zmian", "LSB 0,4, shifted")]:
        rows_t.append([label] + [g(split, var, ch, f) for f in ("TP", "TN", "FP", "FN")]
                      + [fmt(g(split, var, ch, f)) for f in ("TPR", "FPR", "precision", "AUC")])
    grid(s, ["wariant", "TP", "TN", "FP", "FN", "TPR", "FPR", "prec.", "AUC"], rows_t, 18.4 * CM, 4.3 * CM,
         [4.0 * CM, 1.2 * CM, 1.2 * CM, 1.1 * CM, 1.2 * CM, 1.3 * CM, 1.3 * CM, 1.3 * CM, 1.3 * CM], size=10.5, row_h=0.8)
    text(s, 18.4 * CM, 11.0 * CM, 14.4 * CM, 7 * CM, [
        "Podział: calibration (7 klipów rodziny A), same_test (7 innych klipów A), shifted_test (10 klipów rodziny B).",
        f"Próg wyznaczony tylko na czystych klipach z calibration, docelowy FPR 0,10 (na kalibracji: {pl(min(cal_fpr), 3)}-{pl(max(cal_fpr), 3)})",
        "Zajętość (odpowiednik bitów na piksel, bpp): TPR QIM bez kompresji wynosi "
        + " / ".join(fmt(g("same_test", f"QIM-DC {o}", "brak_zmian", "TPR")) for o in ("0,1", "0,4", "0,8")) + " przy zajętości 0,1 / 0,4 / 0,8.",
        f"shifted_test: FPR dla pary DCT rośnie do {fmt(g('shifted_test', 'para DCT 1,0', 'brak_zmian', 'FPR'))}, "
        f"a dla LSB spada do {fmt(g('shifted_test', 'LSB 0,4', 'brak_zmian', 'FPR'))}: próg nie pasuje do innego źródła.",
        "Mała zajętość utrudnia wykrycie (QIM 0,1 po CRF 23), ale zostawia mniej miejsca na kopie.",
        "Detektory są proste i ukierunkowane: brak wykrycia nie dowodzi bezpieczeństwa.",
    ], size=11, color=INK2)
    notes(s,
          "Ostatnie pytanie brzmi: czy obserwator wykryje, że w nagraniu coś ukryto? Badamy to na 24 "
          "dodatkowych klipach. Detektor liczy dla każdej klatki jedną liczbę, zwaną cechą, i zgłasza alarm, "
          "gdy przekracza ona próg.",
          
          "Dla LSB cechą jest pair_balance_score. Mierzy on, jak bardzo wyrównane są "
          "liczby pikseli o wartościach różniących się tylko najmłodszym bitem, na przykład 100 i 101. Zapis "
          "LSB wyrównuje te liczby.",
          
          "Dla QIM cechą jest to, jak blisko punktów siatki QIM leżą wartości DC: w"
          " czystym nagraniu rozkładają się równomiernie, a po osadzeniu skupiają się przy siatce.",
          
          "Dla metody pary DCT cechą jest odsetek bloków, w których różnica pary współczynników wynosi prawie dokładnie alfa.",

          "Próg ustalamy wyłącznie na czystych klipach ze zbioru calibration. Następnie sprawdzamy go na same_test, czyli innych klipach z "
          "tej samej rodziny, oraz na shifted_test, czyli klipach z innej rodziny. Rodzina to rodzaj generatora"
          " klipów: w rodzinie A są gradienty, szum i plansze testowe, w rodzinie B fraktale i gra w życie. "
          "Zajętość mówi, jaka część bloków, a dla LSB jaka część pikseli, niesie dane. Odpowiada liczbie bitów"
          " na piksel, czyli bpp.",
  
          "Do opisu wyników używamy standardowych miar, liczonych dla klatek. TPR to odsetek wykrytych klatek z wiadomością, FPR to odsetek fałszywych alarmów wśród "
          "czystych klatek, a precision mówi, jaka część alarmów była trafna. Krzywa ROC pokazuje TPR i FPR dla"
          " wszystkich możliwych progów naraz, a AUC to pole pod nią: 1 oznacza idealne rozdzielenie, a 0,5 "
          "zgadywanie, czyli przekątną wykresu.",

          "Lewy wykres pokazuje krzywe ROC dla QIM przy pełnej zajętości. Bez kompresji"
          " i do CRF 23 włącznie AUC wynosi 1, a przy CRF 28 i 33 nadal 0,93 i 0,96, co jest ważną obserwacją: ślad "
          "QIM przeżywa kompresję razem z danymi, więc odporność i wykrywalność idą w parze. W tabeli widać "
          "to samo w liczbach: przy CRF 33 detektor wykrywa 74 procent klatek z wiadomością bez żadnego "
          "fałszywego alarmu.",

          "Mniejsza zajętość utrudnia wykrycie. Przy zajętości 0,1 i po CRF 23 detektor wykrywa tylko 2 procent"
          " klatek z QIM-DC, ale wtedy zostaje mniej miejsca na kopie.",
          
          "Na shifted_test widać rozbieżności wynikające ze źródeł: próg ustalony na jednym źródle nie sprawdza się na innym. Dla "
          "pary DCT fałszywe alarmy rosną do 35 procent. Dla LSB fałszywe alarmy spadają do zera, ale "
          "wykrywalność spada do 36 procent.",
          
          "To proste, ukierunkowane detektory, więc brak wykrycia nie dowodzi bezpieczeństwa.")

    # 13. Wnioski i ograniczenia
    s = header(prs, 15, "Wnioski i ograniczenia")
    text(s, 0.9 * CM, 3.4 * CM, 15.5 * CM, 1 * CM, "Odpowiedź (w naszym eksperymencie)", size=18, bold=True, color=BLUE)
    bullets(s, 0.9 * CM, 4.6 * CM, 15.5 * CM, 12 * CM, [
        "Tak, dla CRF 18-28:|redundancja wyraźnie obniża BER, bez zmiany PSNR i SSIM.",
        f"Koszt:|R razy mniejsza pojemność; R = 3 daje niższy BER niż delta = 128, która obniża PSNR o "
        f"{pl(q(1, 'brak_zmian', 'psnr_embed_db') - qs(128, 'brak_zmian', 'psnr_embed_db'), 1)} dB.",
        "QIM-DC a para DCT to kompromis:|przy tym samym PSNR QIM jest odporniejsza, ale bardziej widoczna. Przy równej "
        "blokowości wygrywa przy CRF 28-33 i na nagraniach.",
        "Przewidywalność:|model dwumianowy pozwala dobrać R do kanału przed wysłaniem. Sprawdza się też na prawdziwych nagraniach.",
        f"Ryzyko przy CRF 33:|para prawie bez poprawy, QIM-DC przy R = 15 nadal BER {bf(q(15, 'h264_crf33'))}. Potrzebna większa delta albo lepszy kod.",
        "HMAC i wykrywalność:|zero przepuszczonych błędnych ramek. Ślad QIM-DC przeżywa kompresję razem z danymi.",
    ], size=14)
    text(s, 17.6 * CM, 3.4 * CM, 15.5 * CM, 1 * CM, "Co musimy przyznać", size=18, bold=True, color=ORANGE)
    bullets(s, 17.6 * CM, 4.6 * CM, 15.5 * CM, 12 * CM, [
        "Mała próba:| 4 klipy syntetyczne i 4 krótkie nagrania z kamery (CIF). Na nagraniach BER jest 1,4-3,3 razy większy, nie wyznaczaliśmy przedziałów ufności.",
        "Jeden koder i jeden preset|(x264 medium): nie badaliśmy skalowania, zmiany jasności ani zmiany liczby klatek na sekundę.",
        "Brak odporności na usunięcie lub dodanie klatki:| przy zmianie permutacji bloków odczyt zawiedzie już na nagłówku (bez przyjęcia złej treści) - jest to potencjalny kierunek rozwoju projektu.",
        "PSNR i SSIM nie oddają widoczności:| blokowość QIM-DC widać na gładkim tle, a większy plik zdradza osadzanie.",
        "Detektor jest prosty i ukierunkowany:| silniejsze detektory (rich models, uczenie maszynowe) mogą wykryć więcej.",
        "Ziarno nie jest kluczem kryptograficznym:| HMAC uwierzytelnia, ale nie szyfruje.",
    ], size=14)
    notes(s,
          "Podsumujmy.",
          
          "W naszym eksperymencie odpowiedź na pytanie badawcze brzmi: tak, dla CRF od 18 do 28 "
          "redundancja wyraźnie obniża BER i nie zmienia PSNR ani SSIM.",
          
          "Kosztem jest R razy mniejsza pojemność."
          " Przy tym trzy kopie dają niższy BER niż zwiększenie delty do 128, które obniża PSNR o 2,4 dB.",
          "QIM i para DCT to kompromis. Przy tym samym PSNR QIM ma niższy BER, ale realnie jest nieco bardziej "
          "widoczna. Przy tej samej blokowości obie metody są podobnie odporne na CRF 23, a QIM wygrywa przy "
          "CRF 28 i 33 oraz na nagraniach z kamery. Model dwumianowy pozwala dobrać R do kanału przed wysłaniem.",

          "Pokazujemy też przypadek, w którym metoda zawodzi. Przy CRF 33 para prawie nic nie zyskuje, a QIM"
          " nawet przy 15 kopiach ma BER 0,020. Potrzebna byłaby większa delta albo lepszy kod. HMAC nie "
          "przepuścił żadnej błędnej ramki. Z kolei ślad QIM przeżywa kompresję razem z danymi, więc "
          "osadzanie da się wykryć.",

          "Co musimy przyznać?",
          
          "Próba jest mała: cztery klipy syntetyczne i cztery"
          " krótkie nagrania z kamery. Na nagraniach BER był od 1,4 do 3,3 razy większy niż na klipach "
          "syntetycznych, więc konkretne liczby zależą od treści. Nie podajemy przedziałów ufności, czyli "
          "zakresów, w których z dużym prawdopodobieństwem leży prawdziwa wartość. Przy tak małej próbie byłyby"
          " bardzo szerokie.",
          
          "Użyliśmy jednego kodera i jednego presetu. Nie badaliśmy skalowania, zmiany "
          "jasności ani zmiany liczby klatek na sekundę.",
          
          "Sprawdziliśmy natomiast usuwanie klatek i metoda nie "
          "jest na nie odporna: pozycje bloków to permutacja całej puli bloków, a jej wielkość zależy od liczby"
          " klatek. Po usunięciu lub dodaniu choćby jednej klatki odbiorca wylicza zupełnie inną permutację i "
          "odczyt zawodzi już na nagłówku.",
          
          "Program nie przyjmuje wtedy błędnej treści, ale wiadomość jest "
          "stracona. PSNR i SSIM nie oddają widoczności: blokowość QIM widać na gładkim tle, a większy plik "
          "zdradza osadzanie."
          " Silniejsze detektory, na przykład rich models, czyli zestawy tysięcy cech statystycznych połączone "
          "z uczeniem maszynowym, mogłyby wykryć więcej. Wreszcie ziarno nie jest kluczem kryptograficznym, a "
          "HMAC uwierzytelnia, ale nie szyfruje.")

    # 14. Demonstracja
    s = header(prs, 16, "Demonstracja",
               "Ramka STG1 z HMAC, kopie bitów w klatkach, kompresja H.264 (CRF 28), odczyt i weryfikacja.")
    msg = "Spotkanie o 18:00 przy fontannie. Hasło: zielony parasol."
    tmp = os.path.join(tempfile.mkdtemp(), "tekstura_stego_crf28.mp4")
    run = subprocess.run([sys.executable, "-m", "stegvid", "demo", "-i", "data/tekstura.mkv", "--crf", "28", "-m", msg, "-o", tmp],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    out_lines = run.stdout.replace(tmp, "data/tekstura_stego_crf28.mp4").rstrip().splitlines()
    raw = float(find(r"przed głosowaniem\): ([0-9.]+)", run.stdout))
    terminal(s, 0.9 * CM, 4.6 * CM, 32 * CM, 6.4 * CM,
             out_lines)
    text(s, 0.9 * CM, 11.5 * CM, 32 * CM, 3 * CM,
         [f"Pojedyncze kopie są błędne w {round(raw * 100)}% przypadków, a wiadomość wraca bez błędu i z poprawnym HMAC: "
          "tak działa głosowanie. Wydruk powyżej pochodzi z uruchomienia programu."],
         size=14, color=INK2)
    notes(s,
          "Na koniec demonstracja. Ukrywamy zdanie: spotkanie o 18:00 przy fontannie, hasło: zielony parasol. W"
          " punkcie 1 program pakuje je w ramkę STG1 z HMAC o długości 784 bitów i zapisuje każdy bit w 105 "
          "kopiach metodą QIM-DC. PSNR wynosi 37,4 dB. W punkcie 2 nagranie z ukrytą wiadomością kodujemy H.264"
          " z CRF 28 do pliku o rozmiarze około 115 kilobajtów.",
          "W punkcie 3 odczytujemy wiadomość z tego pliku. Pojedyncze kopie mylą się w 14 procentach "
          "przypadków, ale po głosowaniu ramka nie ma ani jednego błędnego bitu, HMAC się zgadza i dostajemy "
          "oryginalny tekst.",
          "Punkty 4 i 5 pokazują rolę kluczy. Przy złym ziarnie nie da się nawet odczytać nagłówka, bo nie "
          "wiadomo, w których blokach są dane. Przy właściwym ziarnie, ale złym kluczu HMAC ramka zostaje "
          "odrzucona.")

    # 15. Źródła i dokumentacja
    s = header(prs, 17, "Źródła i dokumentacja")
    keys = ["QIM", "CACHIN", "LIMITS", "BENDER", "SSIM", "H264", "BT601", "MAC", "AEAD", "SRM", "WESTFELD", "ATTACKS",
            "FFMPEG", "X264", "SCIPY", "IMAGEIO", "XIPH"]
    lines = [f"[{k}] {SRC[k][0]}" + (f"  {SRC[k][1]}" if SRC[k][1] else "") for k in keys]
    text(s, 0.9 * CM, 3.3 * CM, 32.3 * CM, 15 * CM, lines, size=10.5, color=INK2)
    notes(s, "Dziękujemy za uwagę. Chętnie odpowiemy na pytania.")

    out = sys.argv[1] if len(sys.argv) > 1 else "prezentacja.pptx"
    prs.save(out)
    print(f"Zapisano {out}")


if __name__ == "__main__":
    main()
