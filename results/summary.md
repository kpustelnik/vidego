# Wyniki eksperymentu

Średnie po 4 klipach x 3 ziarna (+/- oznacza odchylenie standardowe).

## T1. Siła osadzania x kanał (R = 1), obie metody. W kolumnach kanałów: BER

| metoda | siła | MSE | PSNR [dB] | SSIM | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|---|---|---|
| LSB | - | 0.0078 | 69.20 | 0.9999 | 0,0000 | 0,4846 | 0,4964 | 0,5000 | 0,5002 |
| QIM-DC | delta=32 | 1.487 | 46.41 | 0.9924 | 0,0000 | 0,0542 | 0,1425 | 0,2791 | 0,4299 |
| QIM-DC | delta=48 | 3.179 | 43.11 | 0.9837 | 0,0000 | 0,0169 | 0,0827 | 0,2114 | 0,3684 |
| QIM-DC | delta=64 | 5.782 | 40.51 | 0.9728 | 0,0000 | 0,0049 | 0,0445 | 0,1485 | 0,3173 |
| **QIM-DC** | delta=96 | 11.963 | 37.35 | 0.9456 | 0,0000 | 0,0003 | 0,0115 | 0,0749 | 0,2336 |
| QIM-DC | delta=128 | 20.912 | 34.93 | 0.9121 | 0,0000 | 0,0000 | 0,0025 | 0,0369 | 0,1601 |
| para DCT | alfa=4 | 0.689 | 51.05 | 0.9960 | 0,0000 | 0,3874 | 0,4731 | 0,4868 | 0,4946 |
| para DCT | alfa=12 | 1.869 | 45.60 | 0.9803 | 0,0000 | 0,0771 | 0,3012 | 0,4616 | 0,4896 |
| **para DCT** | alfa=30 | 8.218 | 39.00 | 0.9007 | 0,0000 | 0,0079 | 0,0532 | 0,1676 | 0,4813 |
| para DCT | alfa=60 | 28.775 | 33.54 | 0.7182 | 0,0000 | 0,0000 | 0,0053 | 0,0486 | 0,1965 |
| para DCT | alfa=100 | 78.424 | 29.19 | 0.4945 | 0,0000 | 0,0000 | 0,0001 | 0,0070 | 0,0659 |

## T2. Modyfikacja: redundancja R w punkcie pracy: BER, średnia +/- odchylenie standardowe

| metoda | R | bitów/klatkę | PSNR [dB] | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|---|---|
| QIM-DC delta=96 | 1 | 1584 | 37.35 | 0,0000 +/- 0,0000 | 0,0003 +/- 0,0003 | 0,0115 +/- 0,0111 | 0,0749 +/- 0,0468 | 0,2336 +/- 0,0496 |
| QIM-DC delta=96 | 3 | 528 | 37.35 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0007 +/- 0,0008 | 0,0214 +/- 0,0204 | 0,1407 +/- 0,0559 |
| QIM-DC delta=96 | 5 | 317 | 37.34 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0001 +/- 0,0001 | 0,0075 +/- 0,0082 | 0,0940 +/- 0,0527 |
| QIM-DC delta=96 | 9 | 176 | 37.34 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0013 +/- 0,0018 | 0,0474 +/- 0,0426 |
| QIM-DC delta=96 | 15 | 106 | 37.35 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0001 +/- 0,0002 | 0,0204 +/- 0,0262 |
| para DCT alfa=30 | 1 | 1584 | 39.00 | 0,0000 +/- 0,0000 | 0,0079 +/- 0,0078 | 0,0532 +/- 0,0392 | 0,1676 +/- 0,0767 | 0,4813 +/- 0,0188 |
| para DCT alfa=30 | 3 | 528 | 39.00 | 0,0000 +/- 0,0000 | 0,0004 +/- 0,0004 | 0,0124 +/- 0,0120 | 0,0885 +/- 0,0654 | 0,4740 +/- 0,0216 |
| para DCT alfa=30 | 5 | 317 | 39.00 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0035 +/- 0,0035 | 0,0529 +/- 0,0487 | 0,4708 +/- 0,0239 |
| para DCT alfa=30 | 9 | 176 | 39.00 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0003 +/- 0,0003 | 0,0235 +/- 0,0273 | 0,4654 +/- 0,0315 |
| para DCT alfa=30 | 15 | 106 | 39.00 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0000 | 0,0000 +/- 0,0001 | 0,0089 +/- 0,0123 | 0,4556 +/- 0,0406 |

## T2a. Te same wyniki jako surowe liczby: błędne bity / wszystkie odczytane bity (suma z 4 klipów x 3 ziaren)

| metoda | R | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| QIM-DC delta=96 | 1 | 0 / 950 400 | 258 / 950 400 | 10 934 / 950 400 | 71 166 / 950 400 | 221 969 / 950 400 |
| QIM-DC delta=96 | 3 | 0 / 316 800 | 0 / 316 800 | 218 / 316 800 | 6 768 / 316 800 | 44 565 / 316 800 |
| QIM-DC delta=96 | 5 | 0 / 190 080 | 0 / 190 080 | 15 / 190 080 | 1 419 / 190 080 | 17 875 / 190 080 |
| QIM-DC delta=96 | 9 | 0 / 105 600 | 0 / 105 600 | 0 / 105 600 | 140 / 105 600 | 5 008 / 105 600 |
| QIM-DC delta=96 | 15 | 0 / 63 360 | 0 / 63 360 | 0 / 63 360 | 7 / 63 360 | 1 290 / 63 360 |
| para DCT alfa=30 | 1 | 0 / 950 400 | 7 525 / 950 400 | 50 518 / 950 400 | 159 298 / 950 400 | 457 463 / 950 400 |
| para DCT alfa=30 | 3 | 0 / 316 800 | 124 / 316 800 | 3 930 / 316 800 | 28 023 / 316 800 | 150 150 / 316 800 |
| para DCT alfa=30 | 5 | 0 / 190 080 | 2 / 190 080 | 656 / 190 080 | 10 050 / 190 080 | 89 497 / 190 080 |
| para DCT alfa=30 | 9 | 0 / 105 600 | 0 / 105 600 | 30 / 105 600 | 2 478 / 105 600 | 49 143 / 105 600 |
| para DCT alfa=30 | 15 | 0 / 63 360 | 0 / 63 360 | 1 / 63 360 | 566 / 63 360 | 28 866 / 63 360 |

## T3. QIM-DC: surowy BER kopii vs BER po głosowaniu vs model dwumianowy

Model: BER_R = P(Binom(R, p) > R/2), liczony dla każdego przebiegu (klip, ziarno) z jego własnym p, potem uśredniony.

| kanał | R | surowy BER kopii p | BER zmierzony | BER z modelu | pomiar / model |
|---|---|---|---|---|---|
| h264_crf23 | 1 | 0,0115 | 0,01150 | 0,01150 | 1,0 |
| h264_crf23 | 3 | 0,0114 | 0,00069 | 0,00075 | 0,9 |
| h264_crf23 | 5 | 0,0115 | 0,00008 | 0,00006 | 1,4 |
| h264_crf23 | 9 | 0,0114 | 0,00000 | 0,00000 | - |
| h264_crf23 | 15 | 0,0113 | 0,00000 | 0,00000 | - |
| h264_crf28 | 1 | 0,0749 | 0,07488 | 0,07488 | 1,0 |
| h264_crf28 | 3 | 0,0751 | 0,02136 | 0,02163 | 1,0 |
| h264_crf28 | 5 | 0,0749 | 0,00747 | 0,00771 | 1,0 |
| h264_crf28 | 9 | 0,0747 | 0,00133 | 0,00122 | 1,1 |
| h264_crf28 | 15 | 0,0747 | 0,00011 | 0,00010 | 1,2 |
| h264_crf33 | 1 | 0,2336 | 0,23355 | 0,23355 | 1,0 |
| h264_crf33 | 3 | 0,2320 | 0,14067 | 0,14031 | 1,0 |
| h264_crf33 | 5 | 0,2335 | 0,09404 | 0,09362 | 1,0 |
| h264_crf33 | 9 | 0,2333 | 0,04742 | 0,04717 | 1,0 |
| h264_crf33 | 15 | 0,2322 | 0,02036 | 0,02072 | 1,0 |

## T4. BER wg klipu (punkt pracy, R = 1 / 5 / 15)

| metoda | klip | R | SSIM | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| QIM-DC | gladki | 1 | 0.9360 | 0,0009 | 0,0365 | 0,2019 |
| QIM-DC | gladki | 5 | 0.9358 | 0,0000 | 0,0005 | 0,0592 |
| QIM-DC | gladki | 15 | 0.9357 | 0,0000 | 0,0000 | 0,0036 |
| QIM-DC | grafika | 1 | 0.9562 | 0,0256 | 0,1007 | 0,2267 |
| QIM-DC | grafika | 5 | 0.9561 | 0,0003 | 0,0091 | 0,0812 |
| QIM-DC | grafika | 15 | 0.9562 | 0,0000 | 0,0001 | 0,0095 |
| QIM-DC | tekstura | 1 | 0.9536 | 0,0192 | 0,1383 | 0,3162 |
| QIM-DC | tekstura | 5 | 0.9537 | 0,0001 | 0,0202 | 0,1834 |
| QIM-DC | tekstura | 15 | 0.9538 | 0,0000 | 0,0004 | 0,0655 |
| QIM-DC | chmury | 1 | 0.9367 | 0,0004 | 0,0240 | 0,1894 |
| QIM-DC | chmury | 5 | 0.9368 | 0,0000 | 0,0001 | 0,0523 |
| QIM-DC | chmury | 15 | 0.9367 | 0,0000 | 0,0000 | 0,0029 |
| para DCT | gladki | 1 | 0.8881 | 0,0179 | 0,1155 | 0,4869 |
| para DCT | gladki | 5 | 0.8881 | 0,0001 | 0,0137 | 0,4754 |
| para DCT | gladki | 15 | 0.8881 | 0,0000 | 0,0001 | 0,4621 |
| para DCT | grafika | 1 | 0.9088 | 0,0865 | 0,2092 | 0,4505 |
| para DCT | grafika | 5 | 0.9088 | 0,0058 | 0,0674 | 0,4345 |
| para DCT | grafika | 15 | 0.9089 | 0,0001 | 0,0062 | 0,3907 |
| para DCT | tekstura | 1 | 0.9183 | 0,0977 | 0,2704 | 0,4914 |
| para DCT | tekstura | 5 | 0.9183 | 0,0079 | 0,1262 | 0,4816 |
| para DCT | tekstura | 15 | 0.9183 | 0,0000 | 0,0295 | 0,4718 |
| para DCT | chmury | 1 | 0.8876 | 0,0105 | 0,0754 | 0,4966 |
| para DCT | chmury | 5 | 0.8876 | 0,0000 | 0,0042 | 0,4919 |
| para DCT | chmury | 15 | 0.8876 | 0,0000 | 0,0000 | 0,4978 |

## T5. Przyrost rozmiaru pliku względem nośnika (punkt pracy, R = 1) [%]

| metoda | klip | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|
| LSB | gladki | +1 | +1 | -0 | -0 |
| LSB | grafika | +1 | +0 | +1 | +0 |
| LSB | tekstura | +0 | -0 | +1 | -0 |
| LSB | chmury | +0 | -1 | +0 | -0 |
| QIM-DC delta=96 | gladki | +160 | +193 | +160 | +78 |
| QIM-DC delta=96 | grafika | +46 | +59 | +73 | +67 |
| QIM-DC delta=96 | tekstura | +30 | +38 | +42 | +37 |
| QIM-DC delta=96 | chmury | +36 | +60 | +76 | +72 |
| para DCT alfa=30 | gladki | +271 | +318 | +205 | -17 |
| para DCT alfa=30 | grafika | +53 | +48 | +57 | +6 |
| para DCT alfa=30 | tekstura | +38 | +35 | +28 | -3 |
| para DCT alfa=30 | chmury | +83 | +121 | +131 | -39 |

## T6. Pojemność surowa i netto (klip CIF 352x288, 50 klatek = 2 s przy 25 fps)

B_raw = liczba miejsc x bity na miejsce.

| metoda | miejsca | B_raw [bit] | [B] | b/klatkę | kb/s |
|---|---|---|---|---|---|
| LSB, tylko Y (c = 1, k = 1) | 5 068 800 próbek | 5 068 800 | 633 600 | 101 376 | 2534,4 |
| LSB, Y + Cb + Cr 4:2:0 | 7 603 200 próbek | 7 603 200 | 950 400 | 152 064 | 3801,6 |
| QIM-DC / para (1 bit na blok 8x8) | 79 200 bloków | 79 200 | 9 900 | 1 584 | 39,6 |

Pojemność netto metod blokowych z redundancją R (wiadomość wypełnia wszystkie bloki). Ostatnia kolumna: maksymalny ładunek w ramce STG1+HMAC z CLI (nagłówek 3264 bloków, tag 32 B).

| R | bity wiadomości | [B] | b/klatkę | b/s | maks. ładunek w ramce [B] |
|---|---|---|---|---|---|
| 1 | 79 200 | 9 900 | 1 584 | 39 600 | 9 460 |
| 3 | 26 400 | 3 300 | 528 | 13 200 | 3 132 |
| 5 | 15 840 | 1 980 | 317 | 7 920 | 1 866 |
| 9 | 8 800 | 1 100 | 176 | 4 400 | 1 022 |
| 15 | 5 280 | 660 | 106 | 2 640 | 600 |

## T7. Pojemność użyteczna (BER do 0,001) a granica Shannona

Użyteczna = największa zmierzona pojemność netto (najmniejsze R) ze średnim BER nie większym niż 0,001. Granica Shannona = bloki na klatkę x (1 - h(p)) dla surowego BER kopii p - to górna granica dla *dowolnego* kodu korekcyjnego w modelu kanału binarnego symetrycznego (błędy niezależne), liczona dla średniego p, więc przybliżona.

| metoda | kanał | p (kopia) | najmniejsze R z BER do 0,001 | użyteczna [b/klatkę] | granica Shannona [b/klatkę] |
|---|---|---|---|---|---|
| QIM-DC | CRF 18 | 0,0003 | 1 | 1584 | 1578 |
| QIM-DC | CRF 23 | 0,0115 | 3 | 528 | 1440 |
| QIM-DC | CRF 28 | 0,0749 | 15 | 106 | 976 |
| QIM-DC | CRF 33 | 0,2336 | - | 0 (R = 15: BER 0,0204) | 342 |
| para DCT | CRF 18 | 0,0079 | 3 | 528 | 1478 |
| para DCT | CRF 23 | 0,0532 | 9 | 176 | 1109 |
| para DCT | CRF 28 | 0,1676 | - | 0 (R = 15: BER 0,0089) | 551 |
| para DCT | CRF 33 | 0,4813 | - | 0 (R = 15: BER 0,4556) | 2 |
