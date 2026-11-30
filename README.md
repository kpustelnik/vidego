# stegvid - steganografia wideo odporna na kompresję H.264

Mini-projekt z przedmiotu *Cyfrowe znaki wodne i steganografia*.
Zespół: Kamil Pustelnik, Adam Pliszka.

**Pytanie badawcze:** czy zapisanie każdego bitu w R losowych blokach rozrzuconych po klatkach całego nagrania (redundancja czasowa) i odczyt przez głosowanie większościowe zmniejsza BER po kompresji H.264 - i jakim kosztem (pojemność, jakość obrazu)?

| element | w projekcie |
|---|---|
| problem | czy redundancja czasowa obniża BER ukrytych danych po kompresji H.264 |
| metoda bazowa | **QIM na współczynniku DC** bloków 8x8 składowej jasności Y (1 bit na blok, krok siatki delta = 96, wybrany na osobnym zbiorze deweloperskim) |
| modyfikacja | każdy bit zapisany R razy (R = 1, 3, 5, 9, 15) w losowych blokach całego nagrania (kopie rozrzucone po klatkach), odczyt przez głosowanie większościowe |
| porównanie | ta sama modyfikacja zastosowana do **metody pary DCT** (bit zapisany w relacji współczynników U[2,3] i U[3,2], margines alfa = 30) oraz **LSB** (podmiana najmłodszego bitu próbek) |
| wykrywalność | prosty detektor: próg ustalony na osobnym zbiorze kalibracyjnym (`calibration`), potem sprawdzony na klipach z tego samego źródła (`same_test`) i z innego źródła (`shifted_test`) |
| kanał | H.264 (koder libx264, preset medium) z CRF 18, 23, 28, 33 oraz kanał bez zmian (bezstratny FFV1) |
| metryki | BER, MSE, PSNR, SSIM, blokowość (widoczność siatki bloków), pojemność (bity na klatkę), przyrost rozmiaru pliku, skuteczność odczytu ramki z HMAC, TP/TN/FP/FN, TPR, FPR, precision, AUC |

Program pakuje wiadomość w ramkę: znacznik `STG1`, długość, ładunek i tag HMAC-SHA256, który wykrywa zły klucz albo zmienioną treść.

Wyniki i wnioski: [RAPORT.md](RAPORT.md). Prezentacja: [prezentacja.pptx](prezentacja.pptx).

## Instalacja

Wymagany jest Python 3.12 lub nowszy (tego wymagają użyte wersje numpy i scipy; projekt testowano na Pythonie 3.15). Nie trzeba instalować ffmpeg - pakiet `imageio-ffmpeg` zawiera gotowy program ffmpeg z koderem libx264.

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# Linux/macOS:         source .venv/bin/activate
pip install -r requirements.txt
```

## Szybki start

```bash
python -m stegvid generate                         # tworzy klipy testowe w data/*.mkv (bezstratny FFV1)
python -m stegvid roundtrip data/tekstura.mkv      # błąd przejścia DCT i odwrotnej DCT dla pierwszego bloku (powinien wynosić 0)
python -m stegvid contract  data/tekstura.mkv      # test kontraktowy: BER = 0 bez zmian kanału
python -m stegvid demo -i data/tekstura.mkv --crf 28 -m "Spotkanie o 18:00 przy fontannie."
```

Polecenie `demo`:
1. ukrywa tekst w ramce STG1 z HMAC;
2. koduje wideo do H.264 z podanym CRF;
3. odczytuje wiadomość z powstałego pliku `.mp4`.

Na ekranie wypisuje:
- MSE, PSNR i SSIM;
- BER ramki i surowy BER pojedynczych kopii przed głosowaniem;
- odczytany tekst;
- wynik dwóch prób kontrolnych: złe ziarno pozycji (program zgłasza "zły nagłówek") i zły klucz HMAC (program zgłasza nieudane uwierzytelnienie).

Każde polecenie przyjmuje opcję `--method para`, która przełącza na metodę pary DCT.

Pliki `.mkv` w katalogu `data/` są zapisane bezstratnym kodekiem FFV1, którego nie obsługuje wbudowany odtwarzacz Windows. Do podglądu służą kopie MP4 tworzone przez `python podglad.py`:
- `data/podglad/`: klipy syntetyczne eksperymentu głównego;
- `data/podglad/nagrania/`: prawdziwe nagrania z walidacji;
- `data/podglad/dev/` i `data/podglad/detektor/`: klipy deweloperskie i klipy detektora;
- `data/podglad/porownanie/<klip>_crf23.mp4`: wideo porównawcze dla 8 klipów eksperymentu i walidacji, wszystko po kompresji CRF 23. Górny rząd: oryginał, QIM-DC z deltą 96 (równy PSNR z parą DCT), 64 (równa blokowość) i 48 oraz para DCT; dolny rząd: oryginał bez kompresji oraz różnice (x16) między każdą wersją z wiadomością a oryginałem.

Można też użyć programu VLC.

Osobne kroki:

```bash
python -m stegvid embed   -i data/chmury.mkv -m "tajne" -o stego.mp4 --crf 23
python -m stegvid extract -i stego.mp4
python -m stegvid embed   -i data/chmury.mkv -m "tajne" -o stego.mkv     # zapis bezstratny (FFV1)
```

| parametr | wartość domyślna | znaczenie |
|---|---|---|
| `-i/--input` | - | wideo wejściowe (dowolny format obsługiwany przez ffmpeg; wymiary muszą być parzyste) |
| `-m/--message` | - | tekst do ukrycia (UTF-8) |
| `-o/--output` | - (w `demo`: `<wejście>_stego_crf<CRF>.mp4`) | plik `.mp4` oznacza zapis w H.264; plik `.mkv` bez `--crf` oznacza zapis bezstratny (FFV1) |
| `--crf` | 23 | jakość H.264: większa wartość oznacza silniejszą kompresję |
| `--method` | `qim` | `qim` to QIM-DC (metoda bazowa), `para` to metoda pary DCT |
| `-d/--delta` | 96 | odstęp siatki QIM, czyli siła osadzania (dla `--method qim`) |
| `-a/--alpha` | 30 | margines alfa pary współczynników (dla `--method para`) |
| `-s/--seed` | 2026 | ziarno, z którego wyznaczana jest kolejność bloków; służy powtarzalności, nie jest kluczem kryptograficznym |
| `-k/--key` | klucz demonstracyjny | klucz HMAC-SHA256 ramki |
| `-r/--repeat` | 0 (automatycznie) | R, czyli liczba kopii każdego bitu (liczba nieparzysta); 0 oznacza największe R, przy którym ramka mieści się w nośniku |

Polecenie `extract` musi dostać te same wartości `--method`, `--delta` lub `--alpha`, `--seed`, `--key` i `--repeat` co `embed`. Nagłówek ramki (znacznik i długość, 64 bity) jest zawsze zapisywany z 51 kopiami, żeby odczyt długości był pewny.

## Odtworzenie eksperymentów

Procedura ma osiem kroków (0-6), w tej samej kolejności, w jakiej realizowany był projekt:

```bash
python wybor_parametrow.py    # 0. wybór delta, współczynnika DCT i cech detektora na 9 klipach deweloperskich (data/dev/)
python weryfikacja_bazy.py    # 1. test metody bazowej, pierwszy pomiar i ryzyko; wynik: results/pierwszy_pomiar.csv
python experiment.py          # 2. pełny eksperyment; wynik: results/results.csv
python plots.py               # 3. wykresy w figures/, tabele (w tym pojemność) w results/summary.md
python ramka.py               # 4. metryki ramki z HMAC (skuteczność odczytu, niewykryte błędy, zły klucz)
python detektor.py            # 5. detektor steganografii z progiem z osobnego zbioru kalibracyjnego (TP, TN, FP, FN, TPR, FPR, precision, AUC)
python pobierz_nagrania.py    # 6. walidacja: pobiera 50 klatek z 4 prawdziwych nagrań testowych (ok. 30 MB) do data/nagrania/
python experiment.py --clips data/nagrania/akiyo.mkv data/nagrania/foreman.mkv data/nagrania/mobile.mkv data/nagrania/bus.mkv --out results/results_nagrania.csv
python walidacja.py           #    porównanie nagrań z klipami syntetycznymi: results/walidacja.md, figures/walidacja.png
python widocznosc.py          #    widoczność (blokowość) a odporność, porównanie przy równej widoczności: results/widocznosc.md
python minimalna_delta.py     #    dodatkowo: najmniejsza delta QIM-DC dająca BER do 0,001 przy R do 15: results/minimalna_delta.md
python dcqim.py               #    dodatkowo: DC-QIM (QIM z kompensacją zniekształceń): results/dcqim.md, figures/dcqim.png
python podglad.py             # opcjonalnie: kopie MP4 do podglądu i wideo porównawcze
```

Krok 0 wybiera parametry na klipach, które nie występują w żadnej ewaluacji:
- delta: PSNR najbliższy metodzie pary DCT przy alfa = 30 (wynik: 96);
- współczynnik DCT: najniższy BER po CRF 23 (wynik: DC);
- cechy detektora: najwyższe AUC;
- delta równej widoczności: blokowość najbliższa metodzie pary DCT przy alfa = 30 (wynik: 64); ten punkt pracy służy tylko do porównania metod przy tej samej widoczności.

Krok 1:
- uruchamia test kontraktowy QIM-DC na wideo;
- mierzy na jednym klipie metodę bazową obok metody pary DCT i LSB (BER, MSE, PSNR, SSIM, liczba zmienionych próbek).

Ten pomiar ujawnił główne ryzyko projektu: przy CRF 33 pojedyncza kopia bitu jest odczytywana niewiele lepiej niż losowo, więc głosowanie może tam niewiele dać. Krok 2 sprawdza to ryzyko na 4 klipach.

| opcja `experiment.py` | wartość domyślna | znaczenie |
|---|---|---|
| `--seeds` | 3 | liczba powtórzeń: ziarna 2026, 2027, 2028 (pozycje bloków i losowa wiadomość) |
| `--frames` | 50 | długość generowanych klipów w klatkach |
| `--clips` | gladki grafika tekstura chmury | nazwy klipów syntetycznych albo ścieżki do własnych plików wideo |
| `--data` | data | katalog z klipami (brakujące klipy syntetyczne są generowane) |
| `--workers` | 4 (najwyżej liczba rdzeni) | liczba równoległych procesów |
| `--quick` | - | szybki test instalacji: 1 klip, 1 ziarno, R = 1 i 5, kanały bez zmian i CRF 23 |
| `--out` | results/results.csv | plik wynikowy (z `--quick`: results/results_quick.csv) |

Krok 4 sprawdza warstwę kryptograficzną: czy wiadomość w ramce z HMAC przeżywa kanał i czy HMAC odrzuca każdą uszkodzoną lub podrobioną ramkę. Krok 5 bada wykrywalność: próg detektora dobierany tylko na zbiorze `calibration`, zamrożony i sprawdzany na `same_test` oraz `shifted_test` (zmiana źródła klipów).

Krok 6 sprawdza, czy wyniki z klipów syntetycznych przenoszą się na prawdziwe nagrania. Używa 4 standardowych sekwencji testowych z kamery z kolekcji Xiph (media.xiph.org/video/derf): akiyo, foreman, mobile i bus, w rozdzielczości CIF i formacie YUV 4:2:0. Parametry metod pozostają zamrożone; nagrania nie służą do żadnego wyboru.

Dwa eksperymenty dodatkowe korzystają z klipów syntetycznych i nagrań z kroku 6, ale nie zmieniają metody ani jej parametrów:
- `minimalna_delta.py` szuka najmniejszej delta QIM-DC, przy której BER wiadomości po kompresji nie przekracza 0,001 dla R do 15 (przegląd delta = 32-128, R = 9, 15, 25; porównanie z modelem dwumianowym);
- `dcqim.py` sprawdza DC-QIM, czyli QIM z kompensacją zniekształceń (a = 1,0-0,5 przy stałym zniekształceniu). Wynik jest negatywny: w kanałach CRF 18-28 kompensacja podnosi BER.

## Testy i kontrola poprawności

```bash
python testy.py # testy kontraktowe wszystkich warstw: DCT, osadzanie i odczyt, głosowanie, ramka z HMAC i jej przypadki brzegowe, funkcje detektora, kanał H.264
```

## Struktura

```
stegvid/
  parametry.py  parametry wybrane na zbiorze deweloperskim (delta, współczynnik, alfa, cechy detektora)
  methods.py    QIM-DC (baza), metoda pary DCT, redundancja R, LSB i ramka z HMAC
  metrics.py    MSE, PSNR, BER, SSIM
  video_io.py   odczyt i zapis YUV 4:2:0 przez ffmpeg, kanał H.264, generator klipów
  __main__.py   polecenia: generate, roundtrip, contract, embed, extract, demo
wybor_parametrow.py  krok 0: wybór parametrów na zbiorze deweloperskim
weryfikacja_bazy.py  krok 1: test kontraktowy, pierwszy pomiar, ryzyko
experiment.py        krok 2: eksperyment zw. z modyfikacją
plots.py             krok 3: wykresy i tabele
pobierz_nagrania.py  krok 6: pobranie 4 prawdziwych nagrań testowych
walidacja.py         krok 6: porównanie nagrań z klipami syntetycznymi
widocznosc.py        krok 6: blokowość a odporność; QIM-DC przy równej widoczności (delta = 64)
minimalna_delta.py   eksperyment dodatkowy: najmniejsza delta QIM-DC
dcqim.py             eksperyment dodatkowy: DC-QIM (kompensacja zniekształceń)
ramka.py             krok 4: metryki warstwy kryptograficznej (ramka z HMAC)
detektor.py          krok 5: detektor steganografii (24 klipy w data/detektor/)
testy.py             testy
podglad.py           kopie MP4 wszystkich klipów i wideo porównawcze w data/podglad/
RAPORT.md            raport techniczny (wyniki, wnioski, ograniczenia, źródła)
prezentacja.pptx     prezentacja końcowa
data/                klipy testowe (FFV1), podgląd w MP4, klipy deweloperskie, detektora i nagrania
results/             wyniki wszystkich eksperymentów (CSV) i tabele (summary.md)
figures/             wykresy
```

## Dokumentacja użytych narzędzi

- FFmpeg, generatory obrazu (lavfi): https://ffmpeg.org/ffmpeg-filters.html#Video-Sources
- FFmpeg, koder libx264 i parametr CRF: https://trac.ffmpeg.org/wiki/Encode/H.264
- SciPy, funkcja `scipy.fft.dctn`: https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.dctn.html
- imageio-ffmpeg: https://github.com/imageio/imageio-ffmpeg
- HMAC (RFC 2104): https://www.rfc-editor.org/rfc/rfc2104.html
- QIM (Chen i Wornell, 2001): https://sia.mit.edu/wp-content/uploads/2015/04/2001-chen-wornell-it.pdf
