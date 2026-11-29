"""
Parametry metod i detektora.
Wyznaczane na podstawie skryptu.
"""

ALPHA = 30 # margines metody pary DCT - ustalony z góry (na jego podstawie dobraliśmy resztę parametrów)
DELTA = 96 # krok QIM-DC: PSNR najbliższy metodzie pary DCT
DELTA_VIS = 64 # krok QIM-DC o blokowości najbliższej metodzie pary DCT (równa widoczność)
COEF = (0, 0) # współczynnik DCT dla QIM wg najniższego BER po CRF 23
QIM_FEATURE = "ze znakiem" # ze znakiem / bez znaku - cecha detektora QIM-DC: cos fazy
PAIR_TOL = 3.0 # tolerancja cechy detektora dla metody pary DCT
