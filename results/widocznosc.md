# Widoczność a odporność

Blokowość: przyrost średniego skoku jasności na granicach bloków 8x8 względem nośnika (poziomy jasności 0-255).
Im większa, tym wyraźniejsza siatka bloków.
"przed kanałem" - obraz stego tuż po osadzeniu, "po CRF 23" - stego i nośnik po tej samej kompresji.
Średnie z klipów i 3 ziaren.

## Tabela A (syntetyczne). Jakość obrazu i widoczność (R = 1)

| punkt pracy | PSNR [dB] | SSIM | blokowość przed kanałem | blokowość po CRF 23 |
|---|---|---|---|---|
| QIM-DC, delta = 96 (równy PSNR) | 37,4 | 0,946 | 3,30 | 0,70 |
| QIM-DC, delta = 64 (równa blokowość) | 40,5 | 0,973 | 2,18 | 0,31 |
| para DCT, alfa = 30 | 39,0 | 0,901 | 2,02 | 0,37 |

## Tabela B (syntetyczne). BER wiadomości przy równym PSNR i przy równej widoczności

| punkt pracy | R | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|
| QIM-DC, delta = 96 (równy PSNR) | 1 | 0,0003 | 0,012 | 0,075 | 0,234 |
|  | 3 | 0 | 0,0007 | 0,021 | 0,141 |
|  | 5 | 0 | 0,00008 | 0,0075 | 0,094 |
|  | 9 | 0 | 0 | 0,0013 | 0,047 |
|  | 15 | 0 | 0 | 0,0001 | 0,020 |
| QIM-DC, delta = 64 (równa blokowość) | 1 | 0,0049 | 0,044 | 0,149 | 0,317 |
|  | 3 | 0,0001 | 0,0092 | 0,069 | 0,243 |
|  | 5 | 0 | 0,0023 | 0,039 | 0,195 |
|  | 9 | 0 | 0,0002 | 0,016 | 0,137 |
|  | 15 | 0 | 0 | 0,0048 | 0,093 |
| para DCT, alfa = 30 | 1 | 0,0079 | 0,053 | 0,168 | 0,481 |
|  | 3 | 0,0004 | 0,012 | 0,088 | 0,474 |
|  | 5 | 0,00001 | 0,0035 | 0,053 | 0,471 |
|  | 9 | 0 | 0,0003 | 0,023 | 0,465 |
|  | 15 | 0 | 0,00002 | 0,0089 | 0,456 |

## Tabela A (nagrania). Jakość obrazu i widoczność (R = 1)

| punkt pracy | PSNR [dB] | SSIM | blokowość przed kanałem | blokowość po CRF 23 |
|---|---|---|---|---|
| QIM-DC, delta = 96 (równy PSNR) | 37,3 | 0,972 | 1,76 | 0,38 |
| QIM-DC, delta = 64 (równa blokowość) | 40,7 | 0,986 | 0,99 | 0,10 |
| para DCT, alfa = 30 | 36,8 | 0,945 | 1,43 | 0,32 |

## Tabela B (nagrania). BER wiadomości przy równym PSNR i przy równej widoczności

| punkt pracy | R | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|
| QIM-DC, delta = 96 (równy PSNR) | 1 | 0,0026 | 0,038 | 0,152 | 0,327 |
|  | 3 | 0,00003 | 0,0049 | 0,065 | 0,252 |
|  | 5 | 0 | 0,0008 | 0,030 | 0,203 |
|  | 9 | 0 | 0,00002 | 0,0082 | 0,140 |
|  | 15 | 0 | 0 | 0,0018 | 0,085 |
| QIM-DC, delta = 64 (równa blokowość) | 1 | 0,018 | 0,112 | 0,263 | 0,430 |
|  | 3 | 0,0012 | 0,038 | 0,173 | 0,395 |
|  | 5 | 0,00005 | 0,015 | 0,122 | 0,370 |
|  | 9 | 0 | 0,0031 | 0,066 | 0,336 |
|  | 15 | 0 | 0,0005 | 0,029 | 0,291 |
| para DCT, alfa = 30 | 1 | 0,017 | 0,127 | 0,336 | 0,478 |
|  | 3 | 0,0010 | 0,049 | 0,264 | 0,467 |
|  | 5 | 0,00007 | 0,021 | 0,217 | 0,461 |
|  | 9 | 0 | 0,0050 | 0,158 | 0,449 |
|  | 15 | 0 | 0,0006 | 0,103 | 0,437 |
