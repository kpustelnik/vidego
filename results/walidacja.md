# Walidacja na prawdziwych nagraniach

Te same metody i parametry (QIM-DC delta = 96, para DCT alfa = 30), ziarna 2026-2028, kanały i R co w eksperymencie głównym. Średnie z 3 ziaren: "syntetyczne" to średnia z 4 klipów syntetycznych, "nagrania" z 4 sekwencji z kamery.

## Tabela A. Jakość obrazu i BER przy R = 1, osobno dla każdego nagrania

| klip | metoda | PSNR [dB] | SSIM | CRF 18 | CRF 23 | CRF 28 | CRF 33 | przyrost pliku przy CRF 23 |
|---|---|---|---|---|---|---|---|---|
| akiyo | QIM-DC | 37,3 | 0,956 | 0,0010 | 0,026 | 0,129 | 0,303 | 165% |
| akiyo | para DCT | 38,8 | 0,924 | 0,013 | 0,071 | 0,267 | 0,492 | 166% |
| akiyo | LSB | 69,2 | 1,000 | 0,477 | 0,500 | 0,500 | 0,499 | 1% |
| foreman | QIM-DC | 37,3 | 0,966 | 0,00088 | 0,024 | 0,123 | 0,303 | 54% |
| foreman | para DCT | 37,8 | 0,935 | 0,011 | 0,110 | 0,343 | 0,483 | 88% |
| foreman | LSB | 69,2 | 1,000 | 0,498 | 0,499 | 0,502 | 0,501 | 0% |
| mobile | QIM-DC | 37,3 | 0,984 | 0,0040 | 0,069 | 0,207 | 0,367 | 18% |
| mobile | para DCT | 33,9 | 0,957 | 0,026 | 0,177 | 0,359 | 0,460 | 40% |
| mobile | LSB | 69,2 | 1,000 | 0,501 | 0,500 | 0,501 | 0,501 | -0% |
| bus | QIM-DC | 37,3 | 0,982 | 0,0044 | 0,031 | 0,149 | 0,336 | 23% |
| bus | para DCT | 36,9 | 0,965 | 0,018 | 0,148 | 0,376 | 0,475 | 40% |
| bus | LSB | 69,2 | 1,000 | 0,500 | 0,499 | 0,501 | 0,500 | 0% |

## Tabela B. Redundancja: BER wiadomości, średnia z nagrań i z klipów syntetycznych

| metoda | R | dane | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| QIM-DC | 1 | nagrania | 0,0026 | 0,038 | 0,152 | 0,327 |
| QIM-DC | 1 | syntetyczne | 0,00027 | 0,012 | 0,075 | 0,234 |
| QIM-DC | 3 | nagrania | 0,00003 | 0,0049 | 0,065 | 0,252 |
| QIM-DC | 3 | syntetyczne | 0 | 0,00069 | 0,021 | 0,141 |
| QIM-DC | 5 | nagrania | 0 | 0,00079 | 0,030 | 0,203 |
| QIM-DC | 5 | syntetyczne | 0 | 0,00008 | 0,0075 | 0,094 |
| QIM-DC | 9 | nagrania | 0 | 0,00002 | 0,0082 | 0,140 |
| QIM-DC | 9 | syntetyczne | 0 | 0 | 0,0013 | 0,047 |
| QIM-DC | 15 | nagrania | 0 | 0 | 0,0018 | 0,085 |
| QIM-DC | 15 | syntetyczne | 0 | 0 | 0,00011 | 0,020 |
| para DCT | 1 | nagrania | 0,017 | 0,127 | 0,336 | 0,478 |
| para DCT | 1 | syntetyczne | 0,0079 | 0,053 | 0,168 | 0,481 |
| para DCT | 3 | nagrania | 0,0010 | 0,049 | 0,264 | 0,467 |
| para DCT | 3 | syntetyczne | 0,00039 | 0,012 | 0,088 | 0,474 |
| para DCT | 5 | nagrania | 0,00007 | 0,021 | 0,217 | 0,461 |
| para DCT | 5 | syntetyczne | 0,00001 | 0,0035 | 0,053 | 0,471 |
| para DCT | 9 | nagrania | 0 | 0,0050 | 0,158 | 0,449 |
| para DCT | 9 | syntetyczne | 0 | 0,00028 | 0,023 | 0,465 |
| para DCT | 15 | nagrania | 0 | 0,00065 | 0,103 | 0,437 |
| para DCT | 15 | syntetyczne | 0 | 0,00002 | 0,0089 | 0,456 |

## Tabela C. Model dwumianowy na nagraniach (QIM-DC): pomiar a przewidywanie

| kanał | surowy BER kopii p | R = 3: pomiar / model | R = 9: pomiar / model | R = 15: pomiar / model |
|---|---|---|---|---|
| CRF 23 | 0,038 | 0,0049 / 0,0050 | 0,00002 / 0,00004 | 0 / <0,00001 |
| CRF 28 | 0,152 | 0,065 / 0,065 | 0,0082 / 0,0083 | 0,0018 / 0,0016 |
| CRF 33 | 0,327 | 0,252 / 0,252 | 0,140 / 0,139 | 0,085 / 0,085 |
