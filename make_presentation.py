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
# Elementy slajdów
def text(slide, x, y, w, h, s, size: float = 16, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
    tb = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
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
            r2.text = " " + rest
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

def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # 1. Temat i zespół
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(0), emu(0), emu(0.5 * CM), H)
    bar.fill.solid(); bar.fill.fore_color.rgb = BLUE; bar.line.fill.background()
    text(s, 2 * CM, 4.2 * CM, 30 * CM, 3.4 * CM,
         "Steganografia wideo odporna na kompresję H.264: modulacja QIM współczynnika DC z redundancją czasową",
         size=34, bold=True)
    out = sys.argv[1] if len(sys.argv) > 1 else "prezentacja.pptx"
    prs.save(out)
    print(f"Zapisano {out}")


if __name__ == "__main__":
    main()
