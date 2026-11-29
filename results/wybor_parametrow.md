# Wybór parametrów na zbiorze deweloperskim

9 klipów deweloperskich (po 25 klatek), innych niż klipy ewaluacji

## Krok 1. Budżet jakości

PSNR metody pary DCT (alfa = 30): **37.57 dB**

## Krok 2. Delta dla QIM-DC (PSNR najbliższe budżetowi)

| delta | PSNR [dB] | różnica od budżetu |
|---|---|---|
| 32 | 46.46 | 8.89 |
| 48 | 43.18 | 5.61 |
| 64 | 40.81 | 3.24 |
| 96 (wybrana) | 37.28 | 0.29 |
| 128 | 34.91 | 2.66 |

## Krok 3. Współczynnik DCT (najniższy BER po CRF 23, delta = 96)

| współczynnik | BER | SSIM |
|---|---|---|
| (0, 0) (wybrany) | 0.0322 | 0.9566 |
| (0, 1) | 0.0442 | 0.9376 |
| (1, 1) | 0.0579 | 0.9275 |
| (2, 1) | 0.0675 | 0.9216 |

## Krok 4. Cechy detektora (średnie AUC: bez zmian i CRF 23)

| cecha | wariant | AUC bez zmian | AUC CRF 23 | średnie AUC |
|---|---|---|---|---|
| QIM-DC | ze znakiem (wybrany) | 1,000 | 0,982 | 0,991 |
| QIM-DC | bez znaku | 1,000 | 0,939 | 0,969 |
| para DCT, tolerancja | 0,5 | 0,930 | 0,929 | 0,930 |
| para DCT, tolerancja | 1,0 | 0,975 | 0,933 | 0,954 |
| para DCT, tolerancja | 1,5 | 1,000 | 0,933 | 0,966 |
| para DCT, tolerancja | 3,0 (wybrany) | 1,000 | 0,934 | 0,967 |

## Krok 5. Delta równej widoczności (blokowość najbliższa parze DCT)

Przyrost blokowości metody pary DCT (alfa = 30): **1.779** poziomu jasności

| delta | przyrost blokowości QIM-DC | różnica od pary DCT |
|---|---|---|
| 32 | 0.834 | 0.945 |
| 40 | 1.015 | 0.764 |
| 48 | 1.290 | 0.489 |
| 56 | 1.492 | 0.287 |
| 64 (wybrana) | 1.763 | 0.016 |
| 80 | 2.242 | 0.463 |
| 96 | 2.761 | 0.982 |

## Porównanie z parametrami użytymi w eksperymentach

| parametr | wybrany na zbiorze deweloperskim | w stegvid/parametry.py |
|---|---|---|
| delta | 96 | 96 |
| coef | (0, 0) | (0, 0) |
| cecha_qim | ze znakiem | ze znakiem |
| tolerancja_pary | 3.0 | 3.0 |
| delta_widocznosc | 64 | 64 |
