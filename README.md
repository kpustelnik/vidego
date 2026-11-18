# stegvid — znak z Laboratorium 2 w wideo, odporny na H.264 dzięki redundancji czasowej

Mini-projekt z przedmiotu *Cyfrowe znaki wodne i steganografia*.
Zespół: Kamil Pustelnik, Adam Pliszka.

**Pytanie badawcze:** czy zapisanie każdego bitu w R blokach różnych klatek (redundancja
czasowa + decyzja większościowa) zmniejsza BER metody DCT z Laboratorium 2 po kompresji H.264 —
i jakim kosztem (pojemność, jakość obrazu)?

| element (checkpoint z Lab 2) | w projekcie |
|---|---|
| problem | czy redundancja czasowa obniża BER ukrytych danych po kompresji H.264 |
| baza | metoda z **Lab 2**: relacja pary U[2,3] / U[3,2] w blokach 8×8, margines α, ziarno 2026 — tu na luminancji Y klatek wideo |
| modyfikacja | **jedna**: każdy bit zapisany R ∈ {1, 3, 5, 9, 15} razy w losowych blokach różnych klatek, odczyt większościowy |
| kanał | H.264 (libx264, preset medium) CRF 18 / 23 / 28 / 33 + kanał bez zmian (FFV1) |
| metryki | BER, MSE, PSNR (jak w Lab 1/2) + SSIM, pojemność [b/klatkę], przyrost rozmiaru pliku |
| punkty odniesienia | sekwencyjne LSB z **Lab 1**; zwiększanie α zamiast R (macierz α × kanał jak w Zadaniu D) |

Z **Lab 1** pochodzi też ramka wiadomości `STG1 + długość + ładunek + HMAC-SHA256` używana w CLI.

Wyniki i wnioski: [RAPORT.md](RAPORT.md). Prezentacja: [prezentacja.pptx](prezentacja.pptx).

## Instalacja

Wymagany Python ≥ 3.10. ffmpeg **nie** musi być zainstalowany — pakiet `imageio-ffmpeg`
dostarcza binarkę z libx264.

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# Linux/macOS:         source .venv/bin/activate
pip install -r requirements.txt
```

## Szybki start

```bash
python -m stegvid generate                         # klipy testowe -> data/*.mkv (FFV1, bezstratnie)
python zgodnosc_z_lab.py                           # implementacja == lab2.py, odtwarza wyniki_lab2.csv
python -m stegvid roundtrip data/tekstura.mkv      # jak Lab 2 Zadanie A: błąd DCT->IDCT = 0
python -m stegvid contract  data/tekstura.mkv      # jak test kontraktowy Lab 2: BER = 0 bez zmian kanału
python -m stegvid demo -i data/tekstura.mkv --crf 28 -m "Spotkanie o 18:00 przy fontannie."
```

`demo` ukrywa tekst w ramce STG1+HMAC, koduje wideo do H.264, odczytuje wiadomość z pliku `.mp4`
i wypisuje: MSE/PSNR/SSIM, BER ramki, surowy BER kopii przed głosowaniem, odczytany tekst oraz
wynik dwóch prób: złe ziarno pozycji (→ „zły nagłówek”) i zły klucz HMAC (→ „uwierzytelnienie
nie powiodło się”).

Pliki `.mkv` w `data/` używają kodeka FFV1 (bezstratnego), którego nie odtwarza wbudowany
odtwarzacz Windows — do podglądu służą kopie w `data/podglad/*.mp4` albo VLC.

Osobne kroki:

```bash
python -m stegvid embed   -i data/chmury.mkv -m "tajne" -o stego.mp4 --crf 23
python -m stegvid extract -i stego.mp4
python -m stegvid embed   -i data/chmury.mkv -m "tajne" -o stego.mkv     # bezstratnie (FFV1)
```

| parametr | domyślnie | znaczenie |
|---|---|---|
| `-i/--input` | — | wideo wejściowe (dowolny format czytany przez ffmpeg; wymiary parzyste) |
| `-m/--message` | — | tekst do ukrycia (UTF-8) |
| `-o/--output` | — | `.mp4` → H.264; `.mkv` bez `--crf` → bezstratnie (FFV1) |
| `--crf` | 23 | jakość H.264 (większy = silniejsza kompresja) |
| `-a/--alpha` | 30 | margines α pary współczynników (Lab 2) |
| `-s/--seed` | 2026 | ziarno pozycji bloków (Lab 2) — powtarzalność, nie kryptografia |
| `-k/--key` | klucz demonstracyjny z Lab 1 | klucz HMAC-SHA256 ramki |
| `-r/--repeat` | 0 (auto) | R — kopie każdego bitu (nieparzyste); 0 = największe R, przy którym ramka wypełnia cały nośnik |

`extract` musi dostać te same `--alpha`, `--seed`, `--key` i `--repeat` co `embed`.
Nagłówek ramki (MAGIC + długość, 64 bity) jest zapisany z 51-krotną redundancją.

## Odtworzenie eksperymentu

```bash
python experiment.py          # macierz -> results/results.csv (~5 min na 4 rdzeniach)
python plots.py               # wykresy -> figures/, tabele -> results/summary.md
python make_presentation.py   # prezentacja.pptx
```

| opcja `experiment.py` | domyślnie | znaczenie |
|---|---|---|
| `--seeds` | 3 | powtórzenia: ziarna 2026, 2027, 2028 (pozycje + losowa wiadomość) |
| `--frames` | 50 | długość generowanych klipów |
| `--clips` | gladki grafika tekstura chmury | nazwy klipów syntetycznych **lub ścieżki do własnych plików wideo** |
| `--workers` | 4 | liczba procesów |
| `--quick` | — | szybki test instalacji (1 klip, 1 ziarno) |
| `--out` | results/results.csv | plik wynikowy |

Siatka (α, R, kanały) jest zdefiniowana stałymi na początku `experiment.py`. x264 pracuje
w jednym wątku, więc wyniki są powtarzalne bit w bit.

## Struktura

```
stegvid/
  methods.py    metoda z Lab 2 (dct2/idct2, para współczynników), redundancja R, LSB i ramka HMAC z Lab 1
  metrics.py    MSE/PSNR, BER (jak w labach), SSIM
  video_io.py   odczyt/zapis YUV 4:2:0 przez ffmpeg, kanał H.264, generator klipów
  __main__.py   CLI: generate / roundtrip / contract / embed / extract / demo
zgodnosc_z_lab.py  test zgodności z steganografia/lab2/lab2.py i wyniki_lab2.csv
experiment.py      eksperyment -> results/results.csv
plots.py           wykresy + tabele
make_presentation.py
RAPORT.md          raport techniczny
steganografia/     kod z Laboratoriów 1 i 2 (punkt wyjścia)
```
