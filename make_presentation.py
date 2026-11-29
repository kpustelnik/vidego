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
N_SLIDES = 17
QIM, PAIR, LSB = "QIM-DC", "para DCT", "LSB"

# Źródła: klucz -> (opis, adres).
SRC = {
}
}


def pl(x, prec):
    """Liczba z przecinkiem dziesiętnym."""
    return f"{x:.{prec}f}".replace(".", ",")


def bf(v):
    """BER z liczbą miejsc dobraną do wielkości (0,0003 zamiast 0,000)."""
    if v == 0:
        return "0"
    return pl(v, 5 if v < 1e-4 else 4 if v < 0.01 else 3)


def load_csv(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))
def text(slide, x, y, w, h, s, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
    tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(s if isinstance(s, list) else [s]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.bold = bold
        run.font.name = font
        p.space_after = Pt(6)
    return tb

def notes(slide, *paragraphs):
    """Notatki prelegenta: tekst do wygłoszenia przy slajdzie, akapit po akapicie."""
    slide.notes_slide.notes_text_frame.text = "\n".join(paragraphs)

    out = sys.argv[1] if len(sys.argv) > 1 else "prezentacja.pptx"
    prs.save(out)
    print(f"Zapisano {out}")


if __name__ == "__main__":
    main()
