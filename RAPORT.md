# Redundancja czasowa a odporność steganografii w wideo na kompresję H.264

**Raport techniczny - mini-projekt na przedmiot Cyfrowe znaki wodne i steganografia**
Zespół: Kamil Pustelnik, Adam Pliszka.

---

## 1. Cel i pytanie badawcze

Wideo publikowane w sieci prawie zawsze przechodzi przez kodek stratny, najczęściej jest to H.264. Kodek ten zaokrągla (kwantuje) współczynniki DCT mocniej niż JPEG i dodatkowo przewiduje bloki na podstawie poprzednich klatek. Przez to dane ukryte w obrazie łatwo giną. Wideo ma jednak cechę, której nie ma pojedynczy obraz: składa się z dziesiątek klatek, więc jest w nim dużo miejsca na **powtórzenie** tej samej informacji.

> **Pytanie badawcze:** czy zapisanie każdego ukrytego bitu w R losowych blokach rozrzuconych po klatkach całego nagrania (redundancja czasowa) i odczyt przez głosowanie większościowe zmniejsza BER po kompresji H.264 - i jakim kosztem (pojemność, jakość obrazu)?

| element | opis |
|---|---|
| problem | Czy redundancja czasowa obniża BER ukrytych danych po kompresji H.264? |
| metoda bazowa | QIM na współczynniku DC bloków 8x8 luminancji, krok delta = 96. |
| modyfikacja | Każdy bit zapisany R razy w losowych blokach całego nagrania (kopie rozrzucone po klatkach), odczyt przez głosowanie większościowe. |
| porównanie | Ta sama modyfikacja zastosowana do metody pary DCT (bit zapisany w relacji dwóch współczynników DCT średniej częstotliwości) oraz LSB (podmiana najmłodszego bitu próbek); wykrywalność badamy prostym detektorem z progiem ustalonym na osobnym zbiorze kalibracyjnym. |
| dane | 4 klipy syntetyczne (eksperyment główny) oraz 4 prawdziwe nagrania z kamery (walidacja). |
| kanał | Kodowanie H.264 (koder libx264) z CRF 18, 23, 28, 33 oraz kanał bez zmian. |
| metryki | BER (poprawność odczytu), MSE, PSNR, SSIM i blokowość (koszt jakości i widoczność), bity na klatkę (pojemność), skuteczność odczytu ramki z HMAC, TP/TN/FP/FN, TPR, FPR, precision i AUC detektora. |

### 1.1 Klasyfikacja projektu

Nasz projekt skupia się na odporności w steganografii wideo z uwzględnieniem uwierzytelniania ramki wiadomości (HMAC) bez szyfrowania.

| oś | nasz projekt |
|---|---|
| nośnik | wideo (składowa jasności Y klatek w formacie YUV 4:2:0) |
| domena | współczynniki transformacji (DCT bloków 8x8, współczynnik DC) oraz czas (kopie bitów rozłożone na różne klatki) |
| cel | ukryta komunikacja; dodatkowo wykrywanie zmian w ramce (HMAC) |
| odczyt | bez oryginału (odczyt "ślepy"); odczytujemy bity wiadomości, a nie tylko wykrywamy obecność znaku |

Te same cechy na czterech osiach opisu systemu ukrywania:
- **widoczność:** zamierzony niewidoczny;
- **odporność:** odporny tylko na wybrany kanał - H.264 do CRF 28 (przy CRF 33 zawodzi);
- **detekcja:** bez materiału referencyjnego - odbiorca potrzebuje tylko wideo, ziarna i klucza;
- **payload (ładunek):** wiadomość tekstowa, a nie tylko informacja "znak jest / nie ma".

### 1.2 Model komunikacji i zagrożeń

Model komunikacji w naszym systemie:

| element modelu | w projekcie |
|---|---|
| nośnik C | klip wideo: składowa Y, 50 klatek CIF 352x288 |
| wiadomość M | ramka STG1 + długość + ładunek + HMAC |
| osadzanie E | QIM na DC z redundancją R |
| klucz K | ziarno pozycji bloków (2026) oraz klucz HMAC |
| stego S | wideo z osadzoną ramką |
| kanał A | kodowanie H.264 (CRF 18-33) i ponowne dekodowanie |
| odczyt D | odczyt QIM, głosowanie większościowe, sprawdzenie nagłówka i HMAC |

- **Kanał A jest aktywny, ale nie wrogi** - Ponowna kompresja zmienia dane, ale nie atakuje ich celowo.
- **Obserwatora pasywnego modelujemy prostym detektorem**- Dla każdej klatki rozstrzygamy, czy pochodzi ona ze zwykłego nośnika, czy zawiera ukryte dane. Zna algorytm i jego parametry, ale nie zna ziarna, klucza HMAC ani oryginalnego wideo.
- **Model zagrożeń:**
  - algorytm jest jawny;
  - przeciwnik nie zna ziarna ani klucza HMAC i nie ma oryginalnego wideo.

Ziarno pozycji służy powtarzalności eksperymentu i nie jest kluczem kryptograficznym.

### 1.3 Budowa systemu

Typowa kolejność warstw systemu ukrywania to: wiadomość, szyfrowanie uwierzytelnione (AEAD), ramka z kodem korekcyjnym, osadzanie. Odbiorca wykonuje je w odwrotnej kolejności: odczyt, korekcja błędów, sprawdzenie znacznika (tagu), odszyfrowanie. Nasz system realizuje tę budowę z jedną świadomą zmianą:

| warstwa | nasz projekt |
|---|---|
| ochrona treści (AEAD) | tylko uwierzytelnienie HMAC-SHA256, **bez szyfrowania** - to ograniczenie |
| ramka | STG1 + długość (4 bajty) + ładunek + tag HMAC; narzut 40 bajtów |
| kod korekcyjny | **redundancja R z głosowaniem, czyli kod powtórzeniowy** - to badana modyfikacja |
| osadzanie | QIM na DC w blokach wybranych permutacją z ziarna |

Nawet mały BER może zniszczyć nagłówek, długość albo tag. Dlatego nagłówek ramki zapisujemy z większą liczbą kopii (R = 51) niż resztę wiadomości. Hash, MAC i podpis cyfrowy odpowiadają na różne pytania. MAC wystarcza, bo nadawca i odbiorca dzielą tajny klucz, a publiczna weryfikacja nie jest potrzebna.

### 1.4 Kryteria oceny i reguła projektowa

- **Nie ma jednej liczby opisującej "jakość ukrywania"**.
  Mierzymy osobno:
  - pojemność (ile bitów wiadomości mieści się w klatce),
  - zniekształcenie (MSE, PSNR, SSIM),
  - odporność (BER po kanale).

  Do tego dochodzą metryki warstwy kryptograficznej (skuteczność odczytu ramki, wykrywanie uszkodzeń, fałszywa akceptacja) oraz wykrywalność mierzona detektorem (TP, TN, FP, FN, TPR, FPR, ROC, AUC). PSNR i SSIM opisują zniekształcenie, a nie bezpieczeństwo, dlatego wykrywalność mierzymy osobno.
- Obie metody wypełniają te same 79 200 bloków i dostają ten sam kanał oraz te same klipy.
- **Proces:**
  1. Kanał: H.264 kwantuje współczynniki i przewiduje bloki między klatkami.
  2. Stabilna cecha: współczynnik DC i niskie częstotliwości są zwykle bardziej stabilne przy kompresji, ale ich zmiana jest bardziej widoczna.
  3. Reguła osadzania: QIM.
  4. Odczyt: bez oryginału, z głosowaniem.
  5. Metryki: BER, PSNR, SSIM, blokowość, pojemność.

  Osadzamy w składowej jasności Y, bo przy próbkowaniu 4:2:0 składowe barwne mają czterokrotnie mniej próbek i przechodzą przez inną ścieżkę przetwarzania. Porównanie czterech współczynników na zbiorze deweloperskim sprawdza, czy DC rzeczywiście przeżywa kanał najlepiej. Samo użycie transformacji nie gwarantuje odporności - pokazuje ją dopiero test.

## 2. Metoda

### 2.1 Metoda bazowa - QIM na współczynniku DC

1. Klatkę dzielimy na bloki 8x8 pikseli składowej jasności Y.
2. Dla bloku liczymy dwuwymiarową transformatę DCT (wariant ortonormalny) po odjęciu 128 od każdego piksela. Bit zapisujemy we współczynniku **DC**, czyli `c = U[0,0]`. DC opisuje średnią jasność bloku.
3. **QIM z przesunięciem (dither modulation)** [1]: współczynnik przesuwamy do najbliższego punktu jednej z dwóch siatek. Obie siatki mają odstęp delta i są przesunięte względem siebie o delta/2:
   - bit 0: punkty siatki leżą w miejscach `k * delta - delta/4` (k - dowolna liczba całkowita);
   - bit 1: punkty siatki leżą w miejscach `k * delta + delta/4`.
   Wzór: `c' = delta * round((c - d) / delta) + d`, gdzie `d = -delta/4` dla bitu 0 i `d = +delta/4` dla bitu 1.

   **Uwaga o nazwie:** skrót "QIM-DC" oznacza w tym raporcie **QIM na współczynniku DC**. To nie jest DC-QIM (*distortion-compensated QIM*) z [1], czyli modyfikacja QIM, która używa większego kroku siatki i przesuwa współczynnik tylko o część drogi do punktu siatki: `c' = c + a * (q(c) - c)`, `0 < a < 1`. My stosujemy podstawową QIM z ditherem: współczynnik trafia dokładnie w punkt siatki (odpowiada to `a = 1`), bez kompensacji zniekształceń. Wariant z kompensacją sprawdziliśmy osobno - nie poprawia wyników.
4. Odwrotna DCT, dodanie 128, zaokrąglenie, obcięcie do zakresu 0-255, zapis jako uint8.
5. **Odczyt:** liczymy DCT bloku i sprawdzamy, do której siatki współczynnik leży bliżej. Bit zostanie odczytany poprawnie, jeśli kanał przesunie współczynnik o mniej niż delta/4.
6. **Pozycje bloków:** losowa permutacja wszystkich bloków sekwencji (50 klatek x 36 x 44 = 79 200 bloków) wyznaczona z ziarna 2026.
7. Pracujemy na składowej Y w natywnym formacie kodeka (YUV 4:2:0), bez konwersji do RGB. Dzięki temu jedynym źródłem błędów jest badany kanał.

Przykład dla delta = 96: punkty obu siatek łącznie leżą co 48. Jeśli DC = 500, a chcemy zapisać bit 1, przesuwamy DC do 504 (5 * 96 + 24). Odczyt da 1, dopóki kompresja nie zmieni DC o więcej niż 24.

Dlaczego DC i delta = 96: na zbiorze deweloperskim DC miał najniższy BER po H.264 i najwyższe SSIM spośród czterech badanych współczynników, a delta = 96 daje PSNR najbliższy metodzie pary DCT przy alfa = 30, więc obie metody porównujemy przy podobnej jakości obrazu. Zmiana DC to równomierne rozjaśnienie lub przyciemnienie całego bloku, a kodek najdokładniej zachowuje właśnie średnią jasność bloku.

### 2.2 Modyfikacja - redundancja czasowa

- Każdy bit wiadomości powtarzamy **R razy**; R jest nieparzyste (1, 3, 5, 9 lub 15), żeby głosowanie nie kończyło się remisem. R = 1 to sama metoda bazowa.
- Kopie trafiają w kolejne pozycje permutacji, czyli w losowe bloki losowych klatek. Nie wymuszamy, by każda kopia leżała w innej klatce: przy 50 klatkach i R = 3 dwie kopie tego samego bitu trafiają do jednej klatki dla 6% bitów, przy R = 9 dla 53%, a przy R = 15 dla 90% (średnio 13,1 różnych klatek na 15 kopii). Redundancja jest więc czasowo-przestrzenna: kopie są rozrzucone w czasie i w obrębie klatki.
- Odczyt: odczytujemy R kopii i wybieramy wartość, która występuje częściej (**głosowanie większościowe**).
- Jeżeli każda kopia jest odczytywana błędnie z prawdopodobieństwem p i błędy kopii są od siebie niezależne, to BER po głosowaniu jest równy prawdopodobieństwu, że błędnych jest więcej niż połowa kopii: `BER_R = P(Binom(R, p) > R/2)`. Tę przewidywaną wartość porównujemy z pomiarem.

### 2.3 Metody porównawcze

- **Metoda pary DCT (w tabelach: para DCT):** bit zapisujemy w relacji dwóch współczynników DCT średniej częstotliwości, `a = U[2,3]` i `b = U[3,2]`, z marginesem alfa. Dla bitu 1 wymuszamy `a - b >= alfa`, dla bitu 0 `b - a >= alfa`. Odczyt daje 1, gdy `a - b >= 0`. Punkt pracy to alfa = 30, wartość ustalona z góry i niedostrajana (wynikająca z laboratoriów). Stosujemy do niej tę samą modyfikację R.
- **LSB (podmiana najmłodszego bitu):** sekwencyjna podmiana najmłodszego bitu próbek jasności, `(x & 254) OR b`, ta sama liczba bitów. Metoda nie ma żadnej odporności na kompresję.

### 2.4 Ramka wiadomości

W programie demonstracyjnym wiadomość pakujemy w ramkę: znacznik `STG1`, długość ładunku (4 bajty), ładunek i tag HMAC-SHA256 (32 bajty).
- Nagłówek ramki (8 bajtów = 64 bity) zapisujemy z R = 51.
- Resztę ramki zapisujemy z R dobranym automatycznie tak, by wypełnić nośnik.
- Odczyt najpierw sprawdza nagłówek i to, czy zadeklarowana długość mieści się w nośniku, a dopiero potem tag HMAC.

Program odróżnia więc dwa rodzaje porażki: złe ziarno pozycji daje "zły nagłówek", a zły klucz albo zbyt wiele błędnych bitów - "uwierzytelnienie nie powiodło się". Ramka uwierzytelnia treść, ale jej nie szyfruje.

## 3. Dane i kanał

| klip | źródło (generator ffmpeg lavfi lub numpy) | charakter |
|---|---|---|
| gladki | gradient liczony w numpy (`synth_gradient`, ziarno 7) | wolno zmieniający się gradient |
| grafika | `testsrc2` | ostre krawędzie, tekst, ruchome elementy |
| tekstura | `mandelbrot` | drobne szczegóły i ciągłe przybliżanie (zoom) |
| chmury | `perlin` | miękka tekstura o niskim kontraście |

Każdy klip ma rozdzielczość CIF 352x288, 50 klatek i 25 klatek na sekundę (2 s), zapis bezstratny w kodeku FFV1. Klip "gladki" liczymy w numpy, bo generator `gradients` z ffmpeg daje przy każdym uruchomieniu inny obraz. Pozostałe generatory ffmpeg są deterministyczne.

**Zbiór deweloperski** (tylko do wyboru parametrów): 9 klipów po 25 klatek CIF w `data/dev` - gradienty numpy o innych ziarnach, szum Perlina, fraktal Mandelbrota w innych miejscach, plansza strefowa, trójkąt Sierpińskiego i "gra w życie" z innymi ziarnami. Żaden z nich nie występuje w eksperymencie głównym ani w zbiorach detektora. Porównanie skrótów wszystkich klatek znalazło jeden wyjątek: pierwsza klatka `dev_sierpinski1` jest identyczna z pierwszą klatką `sierpinski2` ze zbioru `shifted_test` detektora (ziarno generatora zmienia tylko ruch, obraz startowy jest wspólny). To 1 z 225 klatek deweloperskich, więc na wybór parametrów praktycznie nie wpływa.

Kanał: kodowanie H.264 koderem libx264 (preset *medium*, domyślna struktura GOP) z parametrem **CRF 18, 23, 28 lub 33**, a następnie dekodowanie. Dodatkowo kanał "bez zmian" (zapis bezstratny FFV1) jako kontrola poprawności. CRF to **ustawienie kodera, a nie procent zachowanej informacji**: większa wartość oznacza silniejszą kompresję. Koder pracuje w jednym wątku, dzięki czemu każde uruchomienie daje identyczne wyniki co do bitu.

**Prawdziwe nagrania do walidacji**: 4 standardowe sekwencje testowe z kamery z kolekcji Xiph [19] (akiyo, foreman, mobile, bus), pierwsze 50 klatek, CIF 352x288, YUV 4:2:0, zapis bezstratny FFV1 z 25 klatkami na sekundę. Skrypt `pobierz_nagrania.py` pobiera je i sprawdza skrót SHA-256 ich treści.

## 4. Metoda bazowa: weryfikacja, wybór parametrów, pierwszy pomiar i ryzyko

Zanim uruchomiliśmy pełny eksperyment:
- sprawdziliśmy, że metoda bazowa działa,
- wybraliśmy parametry (krok delta, współczynnik DCT, cechy detektora) na osobnym zbiorze deweloperskim, a nie na klipach, na których raportujemy wyniki,
- zrobiliśmy pierwszy pomiar na jednym klipie i na jego podstawie nazwaliśmy główne ryzyko projektu.

Kroki te odtwarzają skrypty `wybor_parametrow.py` i `weryfikacja_bazy.py`.

### 4.1 Czy metoda bazowa działa?

Test kontraktowy (sprawdzenie podstawowych wymagań wobec funkcji osadzającej) na klipie "tekstura" (50 klatek, 79 200 bitów, delta = 96):
- wideo wejściowe nie zostaje zmienione;
- wynik ma ten sam kształt i typ uint8;
- BER = 0 w kanale bez zmian;
- odczyt z innym ziarnem pozycji daje BER ok. 0,5 (losowe zgadywanie).

Błąd przejścia DCT i odwrotnej DCT dla pierwszego bloku (`python -m stegvid roundtrip`) wynosi 0.
Przypadki brzegowe ramki sprawdza `python testy.py` w pełnym torze programu (ramka STG1 z HMAC osadzona w wideo i odczytana): pusta wiadomość, krótki tekst ASCII, polskie znaki w UTF-8, ładunek dokładnie równy pojemności oraz ładunek o 1 bajt za duży, który program odrzuca.

### 4.2 Wybór parametrów na zbiorze deweloperskim

Parametry wybieraliśmy na 9 klipach deweloperskich (po 25 klatek CIF, katalog `data/dev`), które nie występują w żadnej ewaluacji: inne ziarna i ustawienia generatorów niż klipy z sekcji 3 i klipy detektora. Reguły wyboru zapisaliśmy przed obliczeniem:
1. **Budżet jakości:** PSNR metody pary DCT przy alfa = 30 (wartość ustalona z góry na podstawie laboratoriów). Na zbiorze deweloperskim wynosi on **37,57 dB**.
2. **Delta:** wartość z siatki {32, 48, 64, 96, 128}, której PSNR jest najbliższe budżetowi, żeby obie metody porównywać przy tej samej jakości obrazu.
3. **Współczynnik DCT:** ten z najniższym BER po CRF 23 (R = 1, wybrana delta).
4. **Cechy detektora:** wariant o najwyższym średnim AUC.
5. **Delta równej widoczności**: delta QIM, której przyrost blokowości jest najbliższy parze DCT przy alfa = 30. Wynik: **delta = 64**. Służy tylko do porównania metod przy tej samej widoczności.

| delta | PSNR [dB] (zbiór deweloperski) | różnica od budżetu 37,57 dB |
|---|---|---|
| 32 | 46,46 | 8,89 |
| 48 | 43,18 | 5,61 |
| 64 | 40,81 | 3,24 |
| **96** | **37,28** | **0,29** |
| 128 | 34,91 | 2,66 |

| współczynnik (delta = 96) | BER po CRF 23 | SSIM |
|---|---|---|
| **(0,0) DC** | **0,032** | **0,957** |
| (0,1) | 0,044 | 0,938 |
| (1,1) | 0,058 | 0,928 |
| (2,1) | 0,067 | 0,922 |

Wybór: **delta = 96 i współczynnik DC**. DC ma najniższy BER i jednocześnie najwyższe SSIM. Przeliczyliśmy ponadto alternatywę z parametrem delta=64.

### 4.3 Pierwszy pomiar

Metoda bazowa obok metod porównawczych, R = 1, klip "tekstura", ziarno 2026. Wiadomość wypełnia wszystkie bloki: 79 200 bitów w 5 068 800 próbkach jasności. Kolumna "zmienione próbki" mówi, ile składowych obrazu zmieniło wartość. W kolumnach kanałów podany jest BER.

| metoda | MSE | PSNR [dB] | SSIM | zmienione próbki | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|---|---|---|
| LSB | 0,01 | 69,2 | 1,000 | 39 596 (0,8%) | 0 | 0,497 | 0,498 | 0,502 | 0,503 |
| para DCT, alfa = 30 | 8,89 | 38,6 | 0,918 | 3 906 708 (77,1%) | 0 | 0,016 | 0,099 | 0,270 | 0,487 |
| **QIM-DC, delta = 96** | 11,81 | 37,4 | 0,954 | 4 699 164 (92,7%) | 0 | 0,0003 | 0,020 | 0,139 | 0,316 |

Co z tego wynikało dla dalszej pracy:
- metoda bazowa działa (BER = 0 bez kompresji), a LSB ginie już przy CRF 18,
- QIM-DC jest odporniejsza od metody pary DCT w każdym kanale, przy wyższym SSIM i nieco niższym PSNR,
- przy CRF 23-28 BER metody bazowej wynosi od 0,02 do 0,14, więc jest co poprawiać redundancją,
- **liczba zmienionych próbek nie mówi, jak bardzo obraz się zmienił.** LSB zmienia tylko połowę z 79 200 próbek (w pozostałych najmłodszy bit już ma właściwą wartość), każdą o 1. Zmiana jednego współczynnika DCT rozkłada się na wszystkie 64 piksele bloku, więc metody blokowe zmieniają większość próbek, ale o małe wartości.

### 4.4 Zidentyfikowane ryzyko

> **Ryzyko:** przy CRF 33 pojedyncza kopia bitu ma BER 0,32 (QIM-DC) lub 0,49 (para DCT).
> Głosowanie większościowe poprawia wynik tylko wtedy, gdy pojedyncza kopia jest lepsza  zgadywanie (p mniejsze niż 0,5), i działa tym wolniej, im p jest bliższe 0,5. Redundancja może więc mieć granicę stosowalności i przy silnej kompresji dawać niewiele albo nic.

Aby to sprawdzić, pełny eksperyment obejmuje CRF 33 dla wszystkich wartości R oraz przegląd siły osadzania. Drugie ryzyko - że wynik z jednego klipu się nie uogólnia - sprawdzamy na 4 klipach o różnej treści i 3 ziarnach.

Wynik:
- pierwsze ryzyko potwierdziło się w pełni dla metody pary DCT i częściowo dla QIM-DC,
- drugie także się potwierdziło.

## 5. Eksperyment

| element | wartości |
|---|---|
| przegląd siły osadzania (R = 1) | QIM-DC: delta = 32, 48, 64, 96, 128; para DCT: alfa = 4, 12, 30, 60, 100 |
| modyfikacja | R = 1, 3, 5, 9, 15 w punkcie pracy obu metod (delta = 96, alfa = 30) |
| odniesienie | LSB (podmiana najmłodszego bitu) |
| kanały | bez zmian, CRF 18, 23, 28, 33 |
| powtórzenia | 4 klipy x 3 ziarna (2026, 2027, 2028); ziarno wyznacza pozycje bloków i losową wiadomość |
| metryki | BER, liczba błędnych bitów, surowy BER kopii (przed głosowaniem), MSE, PSNR, SSIM [5], blokowość (przed kanałem i po kanale), bity na klatkę, przyrost rozmiaru pliku |
| równa widoczność | QIM-DC przy delta = 64 (blokowość równa parze DCT), R = 1, 3, 5, 9, 15: 240 dodatkowych pomiarów |
| łącznie | 1380 pomiarów: 1140 w przeglądzie siły i modyfikacji oraz 240 przy równej widoczności |
| walidacja | ten sam eksperyment na 4 prawdziwych nagraniach: kolejne 1380 pomiarów |
| eksperymenty dodatkowe | najmniejsza delta: delta = 32-128 x R = 9, 15, 25 x 4 kanały H.264 na klipach i nagraniach, 1440 pomiarów; DC-QIM: a = 1,0-0,5 x 2 poziomy zniekształcenia x R = 1, 15 x 5 kanałów, 2880 pomiarów |
| warstwa kryptograficzna | 4 długości wiadomości (64, 256, 1024, 4096 bajtów) x 5 kanałów x 4 klipy x 3 ziarna = 240 prób odczytu ramki, plus 240 prób złym kluczem |
| wykrywalność | prosty detektor z progiem ustalonym na osobnym zbiorze kalibracyjnym: 24 klipy z 7 rodzin generatorów, zbiory `calibration`, `same_test`, `shifted_test`; cover i 8 wariantów stego x 5 kanałów; decyzja dla każdej klatki |

Każdy wariant DCT wypełnia wszystkie 79 200 bloków. Dlatego przy stałej sile osadzania zniekształcenie obrazu jest takie samo dla każdego R (PSNR ok. 37,4 dB dla QIM-DC i 39,0 dB dla pary DCT). Jedynym kosztem redundancji jest pojemność: 1584 / R bitów wiadomości na klatkę. Zmieniamy jedną rzecz naraz: albo R przy stałej sile, albo siłę przy R = 1.

### 5.1 Rzetelność eksperymentu

**Rozdzielenie wyboru parametrów od ewaluacji.** Delta, współczynnik DCT i cechy detektora wybieramy na 9 klipach deweloperskich według reguł zapisanych przed obliczeniem. Alfa = 30 jest ustalone z góry i nie jest dostrajane. Wszystkie skrypty biorą parametry z jednego pliku `stegvid/parametry.py`.
**Metoda bazowa i jedna zmiana**: porównujemy R = 1 z R większym od 1, przy tej samej sile osadzania.
**Te same dane i kanały dla każdej metody:** te same 4 klipy, ziarna, wiadomości i ustawienia kodera.
**Surowe liczby, nie tylko odsetki:** liczby błędnych bitów, liczby prób ramki oraz TP, TN, FP, FN detektora.
**Powtarzalność:** stałe ziarna, koder H.264 w jednym wątku, zapis bezstratny. 

Co zauważyliśmy w trakcie:
**Niedeterministyczny generator klipu.** Generator `gradients` z ffmpeg dawał przy każdym uruchomieniu inny klip "gladki", więc powtórzony eksperyment różnił się od poprzedniego. Wykryliśmy to, porównując dwa przebiegi, i zastąpiliśmy go deterministycznym gradientem liczonym w numpy.
**Widoczność oceniana tylko przez PSNR i SSIM.** Punkt pracy delta = 96 wybraliśmy przy równym PSNR z parą DCT, a SSIM wskazywał, że QIM-DC zniekształca obraz mniej. Wideo porównawcze pokazało jednak widoczną siatkę bloków na gładkich obszarach. Dodaliśmy miarę blokowości i drugi punkt pracy o równej blokowości (delta = 64). Dotychczasowe wyniki się nie zmieniły - doszły nowe pomiary.

**Co nadal może zniekształcać wyniki:**
- **Mało nośników.** 4 klipy ewaluacji i 4 krótkie nagrania walidacyjne; różnice między klipami są duże, a 3 ziarna w obrębie klipu nie są niezależnymi powtórzeniami treści. Odchylenie standardowe opisuje rozrzut między przebiegami; nie liczymy przedziałów ufności ani testów istotności.
- **Równa jakość tylko w przybliżeniu.** Budżet PSNR ustaliliśmy na zbiorze deweloperskim. Na klipach ewaluacji para DCT przy alfa = 30 ma PSNR 39,0 dB, a QIM-DC przy delta = 96 - 37,4 dB. Dlatego porównujemy całe krzywe BER (PSNR), a nie jeden punkt. PSNR słabo karze blokowość, więc porównanie przy równej blokowości daje mniejszą przewagę QIM-DC.
- **Klatki nie są niezależnymi próbami detektora**.
- **W eksperymencie z ramką długość wiadomości i R zmieniają się razem** (R dobierane automatycznie), więc nie da się oddzielić wpływu długości od wpływu R.
- **LSB osadza bity sekwencyjnie** (pierwsze próbki pierwszej klatki), a metody DCT w losowych blokach. Nie zmienia to wniosku, że LSB nie przeżywa H.264 (BER ok. 0,5), ale rozmieszczenie zmian jest inne.

## 6. Wyniki

### 6.1 Siła osadzania a BER (R = 1)

![siła](figures/sila_vs_crf.png)

**Tabela 1.** Średnie z 4 klipów x 3 ziarna. W kolumnach kanałów podany jest BER.

| metoda | siła | MSE | PSNR [dB] | SSIM | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|---|---|---|
| LSB | - | 0,008 | 69,2 | 0,9999 | 0 | 0,485 | 0,496 | 0,500 | 0,500 |
| QIM-DC | delta = 32 | 1,49 | 46,4 | 0,992 | 0 | 0,054 | 0,142 | 0,279 | 0,430 |
| QIM-DC | delta = 48 | 3,18 | 43,1 | 0,984 | 0 | 0,017 | 0,083 | 0,211 | 0,368 |
| QIM-DC | delta = 64 | 5,78 | 40,5 | 0,973 | 0 | 0,0049 | 0,044 | 0,149 | 0,317 |
| **QIM-DC** | **delta = 96** | 11,96 | 37,4 | 0,946 | 0 | 0,0003 | 0,012 | 0,075 | 0,234 |
| QIM-DC | delta = 128 | 20,91 | 34,9 | 0,912 | 0 | 0,00002 | 0,0025 | 0,037 | 0,160 |
| para DCT | alfa = 4 | 0,69 | 51,0 | 0,996 | 0 | 0,387 | 0,473 | 0,487 | 0,495 |
| para DCT | alfa = 12 | 1,87 | 45,6 | 0,980 | 0 | 0,077 | 0,301 | 0,462 | 0,490 |
| **para DCT** | **alfa = 30** | 8,22 | 39,0 | 0,901 | 0 | 0,0079 | 0,053 | 0,168 | 0,481 |
| para DCT | alfa = 60 | 28,78 | 33,5 | 0,718 | 0 | 0,00003 | 0,0053 | 0,049 | 0,197 |
| para DCT | alfa = 100 | 78,42 | 29,2 | 0,494 | 0 | 0 | 0,00009 | 0,0070 | 0,066 |

MSE to średni kwadrat różnicy pikseli między nośnikiem a stego (przed kanałem); PSNR jest jego
logarytmiczną postacią: PSNR = 10 log10(255^2 / MSE).

Obserwacje:
1. BER bez zmian wynosi 0, a więc implementacja jest poprawna.
2. PSNR spada wraz ze wzrostem siły.
3. Można obserwować BER w wyniku kanału stratnego oraz wpływ parametrów.
4. BER zależy jednak silnie od treści klipu, dlatego używamy 4 klipów i 3 ziaren.

Dodatkowo: **LSB** przeżywa tylko kanał bez zmian (BER ok. 0,5 po każdym CRF), tak jak przy kompresji JPEG obrazów.

### 6.2 Porównanie metod przy tej samej jakości obrazu

![porównanie](figures/porownanie_metod.png)

W całym zbadanym zakresie PSNR (ok. 35-46 dB) i w każdym kanale krzywa QIM-DC leży **poniżej** krzywej pary DCT, czyli QIM-DC ma mniejszy BER przy tym samym PSNR. Przykłady, w których QIM-DC ma **wyższe** PSNR od pary, a mimo to niższy BER:

| kanał | QIM-DC | para DCT |
|---|---|---|
| CRF 23 | delta = 64: BER 0,044 przy 40,5 dB, SSIM 0,97 | alfa = 30: BER 0,053 przy 39,0 dB, SSIM 0,90 |
| CRF 28 | delta = 128: BER 0,037 przy 34,9 dB, SSIM 0,91 | alfa = 60: BER 0,049 przy 33,5 dB, SSIM 0,72 |
| CRF 33 | delta = 64: BER 0,32 przy 40,5 dB | alfa = 30: BER 0,48 przy 39,0 dB |

SSIM też wskazuje na QIM-DC: para DCT zmienia współczynniki średnich częstotliwości, które dodają do bloku drobny wzór szachownicy, a QIM-DC zmienia tylko jasność bloku. **Ani PSNR, ani SSIM nie oddają jednak widoczności blokowości**, którą tworzy QIM-DC na gładkich obszarach. Przy równej blokowości przewaga QIM-DC przy CRF 23 prawie znika.

### 6.3 Modyfikacja: redundancja czasowa

![BER a CRF dla różnych R](figures/ber_vs_crf.png)

**Tabela 2.** BER wiadomości: średnia +/- odchylenie standardowe z 4 klipów x 3 ziarna. Odchylenie wynika głównie z różnic między klipami; między ziarnami w obrębie klipu różnice są bardzo małe.

| metoda | R | bitów na klatkę | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| QIM-DC, delta = 96 | 1 | 1584 | 0,0003 +/- 0,0003 | 0,012 +/- 0,011 | 0,075 +/- 0,047 | 0,234 +/- 0,050 |
| | 3 | 528 | 0 | 0,0007 +/- 0,0008 | 0,021 +/- 0,020 | 0,141 +/- 0,056 |
| | 5 | 317 | 0 | 0,00008 +/- 0,0001 | 0,0075 +/- 0,0082 | 0,094 +/- 0,053 |
| | 9 | 176 | 0 | 0 | 0,0013 +/- 0,0018 | 0,047 +/- 0,043 |
| | 15 | 106 | 0 | 0 | 0,0001 +/- 0,0002 | 0,020 +/- 0,026 |
| para DCT, alfa = 30 | 1 | 1584 | 0,0079 +/- 0,0078 | 0,053 +/- 0,039 | 0,168 +/- 0,077 | 0,481 +/- 0,019 |
| | 3 | 528 | 0,0004 +/- 0,0004 | 0,012 +/- 0,012 | 0,088 +/- 0,065 | 0,474 +/- 0,022 |
| | 5 | 317 | 0,00001 | 0,0035 +/- 0,0035 | 0,053 +/- 0,049 | 0,471 +/- 0,024 |
| | 9 | 176 | 0 | 0,0003 +/- 0,0003 | 0,023 +/- 0,027 | 0,465 +/- 0,032 |
| | 15 | 106 | 0 | 0,00002 | 0,0089 +/- 0,012 | 0,456 +/- 0,041 |

**Tabela 2a.** Te same wyniki jako surowe liczby: błędne bity / wszystkie odczytane bity wiadomości, suma z 4 klipów x 3 ziaren. Pełna tabela dla wszystkich R: `results/summary.md` (T2a).

| metoda | R | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|
| QIM-DC, delta = 96 | 1 | 258 / 950 400 | 10 934 / 950 400 | 71 166 / 950 400 | 221 969 / 950 400 |
| | 5 | 0 / 190 080 | 15 / 190 080 | 1 419 / 190 080 | 17 875 / 190 080 |
| | 15 | 0 / 63 360 | 0 / 63 360 | 7 / 63 360 | 1 290 / 63 360 |
| para DCT, alfa = 30 | 1 | 7 525 / 950 400 | 50 518 / 950 400 | 159 298 / 950 400 | 457 463 / 950 400 |
| | 5 | 2 / 190 080 | 656 / 190 080 | 10 050 / 190 080 | 89 497 / 190 080 |
| | 15 | 0 / 63 360 | 1 / 63 360 | 566 / 63 360 | 28 866 / 63 360 |

Mianownik maleje z R, bo przy większym R ta sama liczba bloków niesie mniej bitów wiadomości.

- **CRF 18-28: redundancja wyraźnie obniża BER w obu metodach**, bez zmiany PSNR i SSIM. Dla QIM-DC:
  - CRF 18: z 0,0003 do 0 (od R = 3);
  - CRF 23: z 0,012 do 0,0007 przy R = 3 i do 0 od R = 9;
  - CRF 28: z 0,075 do 0,0001 przy R = 15 (z 71 166 błędnych bitów na 950 400 do 7 na 63 360).

- **CRF 33 - ryzyko, w którym metoda zawodzi:**
  - **para DCT: ryzyko potwierdziło się w pełni.** Pojedyncza kopia ma p ok. 0,48, a nawet 15 kopii daje BER 0,46 (28 866 błędnych bitów na 63 360).
  - **QIM-DC: ryzyko potwierdziło się częściowo.** Kopia ma p ok. 0,23, więc głosowanie pomaga (BER z 0,23 do 0,020 przy R = 15), ale działa wolno i nie usuwa błędów. Na najtrudniejszym klipie ("tekstura", p ok. 0,32) przy R = 15 zostaje BER 0,065.
  - **Wyjaśnienie:** przy CRF 33 koder kwantuje DC tak mocno, że zmiana DC często przekracza delta/4 = 24, a dla pary DCT zaokrągla współczynniki średnich częstotliwości prawie do zera, przez co znak różnicy a - b jest przypadkowy. Głosowanie nie odtworzy informacji, której w pojedynczych kopiach prawie nie ma.

### 6.4 Czy błędy kopii są niezależne?

![teoria a pomiar](figures/teoria_vs_pomiar.png)

**Tabela 3.** QIM-DC: zmierzony BER po głosowaniu i BER przewidziany przez model `P(Binom(R, p) > R/2)`. Model liczymy osobno dla każdego przebiegu (klip, ziarno) z jego własnym p i dopiero potem uśredniamy. Pełna tabela znajduje się w `results/summary.md`.

| kanał | R | p (pojedyncza kopia) | BER zmierzony | BER z modelu | pomiar / model |
|---|---|---|---|---|---|
| CRF 23 | 3 | 0,0114 | 0,00069 | 0,00075 | 0,9 |
| CRF 23 | 5 | 0,0115 | 0,00008 | 0,00006 | 1,4 |
| CRF 28 | 5 | 0,0749 | 0,00747 | 0,00771 | 1,0 |
| CRF 28 | 15 | 0,0747 | 0,00011 | 0,00010 | 1,2 |
| CRF 33 | 9 | 0,2333 | 0,04742 | 0,04717 | 1,0 |
| CRF 33 | 15 | 0,2322 | 0,02036 | 0,02072 | 1,0 |

Model niezależnych błędów przewiduje wynik z dokładnością do kilku procent, gdy błędów jest dużo.
Przy bardzo małym BER (np. CRF 23, R = 5: 15 błędnych bitów w sumie) stosunek pomiaru do modelu waha się bardziej, bo pomiar opiera się na kilkunastu błędach. Losowe rozmieszczenie kopii w wielu klatkach i miejscach rozbija zależności między błędami. Znając surowy BER kanału, można więc **z góry dobrać R** do wymaganego BER.

Uwaga metodologiczna: gdyby model liczyć z p uśrednionego po wszystkich klipach, zaniżałby przewidywanie. Wartość p mocno różni się między klipami, a funkcja `BER_R(p)` jest nieliniowa.

### 6.5 Koszt odporności: większe R czy większa delta?

![kompromis](figures/kompromis.png)

| kanał | redundancja (delta = 96) | silniejsze osadzanie (R = 1) |
|---|---|---|
| CRF 23 | R = 3: BER 0,0007, PSNR 37,4 dB, **pojemność mniejsza o 67%** | delta = 128: BER 0,0025, **PSNR 34,9 dB (o 2,4 dB mniej)**, SSIM 0,91 |
| CRF 28 | R = 3: BER 0,021, PSNR 37,4 dB, **pojemność mniejsza o 67%** | delta = 128: BER 0,037, **PSNR 34,9 dB (o 2,4 dB mniej)**, SSIM 0,91 |

W punkcie pracy delta = 96 redundancja R = 3 daje niższy BER niż zwiększenie delta do 128 i nie pogarsza obrazu. Płacimy za to pojemnością. Redundancja jest więc właściwym wyborem, gdy wiadomość jest krótka w porównaniu z nośnikiem: wolną pojemność przeznaczamy wtedy na kopie. Zwiększanie delty ma sens, gdy potrzebna jest duża pojemność, a można zaakceptować gorszą jakość obrazu.

**Przy CRF 33 potrzebne jest połączenie obu parametrów.** Przy delta = 96 nawet R = 15 zostawia BER 0,020. Przy delta = 128 surowy BER kopii spada do 0,16; model z sekcji 6.4 przewiduje wtedy BER ok. 0,013 dla R = 9 i ok. 0,0035 dla R = 15. Pomiar w sekcji 6.13 potwierdził tę prognozę: 0,014 dla R = 9 i 0,0039 dla R = 15.

### 6.6 Zależność od treści

![klipy](figures/klipy.png)

**Tabela 4.** QIM-DC, delta = 96, BER dla każdego klipu.

| klip | R = 1: CRF 23 / 28 / 33 | R = 5: CRF 23 / 28 / 33 | R = 15: CRF 23 / 28 / 33 |
|---|---|---|---|
| gladki | 0,0009 / 0,036 / 0,202 | 0 / 0,0005 / 0,059 | 0 / 0 / 0,0036 |
| grafika | 0,026 / 0,101 / 0,227 | 0,0003 / 0,0091 / 0,081 | 0 / 0,00006 / 0,0095 |
| tekstura | 0,019 / 0,138 / 0,316 | 0,00006 / 0,020 / 0,183 | 0 / 0,0004 / 0,065 |
| chmury | 0,0004 / 0,024 / 0,189 | 0 / 0,00008 / 0,052 | 0 / 0 / 0,0029 |

- **Treść zmienia BER kilkudziesięciokrotnie.** Przy CRF 23 klipy z ostrymi krawędziami i drobnymi szczegółami (grafika 0,026, tekstura 0,019) mają BER ok. 20-65 razy wyższy niż klipy gładkie (gladki 0,0009, chmury 0,0004). Przy CRF 28 i 33 najtrudniejsza jest tekstura (drobne szczegóły i ciągłe przybliżanie).
- **Przyczyna:** przy dużej ilości szczegółów i ruchu koder zużywa bity na ich opis, a drobne zmiany jasności bloków giną przy przewidywaniu bloków z poprzednich klatek.
- **Przypadek, w którym metoda zawodzi:** tekstura przy CRF 33 - nawet R = 15 zostawia BER 0,065, podczas gdy na klipach gładkich spada do ok. 0,003.
- Jeden nośnik nie jest więc dowodem skuteczności metody. Pierwszy pomiar wykonaliśmy na trudnym klipie; średnia z 4 klipów jest lepsza: przy CRF 23 BER wynosi 0,012 zamiast 0,020.

### 6.7 Widoczność i ślad w strumieniu

![klatki](figures/klatki.png)

- **Widoczność.** QIM-DC przy delta = 96 ma PSNR ok. 37,4 dB i SSIM ok. 0,95. Zmiana jasności całych bloków daje jednak na gładkim tle widoczną blokowość (widać ją w powiększeniu). Para DCT przy alfa = 30 dodaje do każdego bloku drobny wzór szachownicy (SSIM ok. 0,90). PSNR nie oddaje charakteru żadnego z tych zniekształceń, bo mierzy tylko średni błąd pikseli, a SSIM zaniża widoczność blokowości. Miara blokowości: przyrost 3,30 dla QIM-DC wobec 2,02 dla pary DCT.
- **Rozmiar pliku.** Przy tym samym CRF plik z ukrytą wiadomością jest większy niż plik bez niej.
  Dla QIM-DC (delta = 96, CRF 23) wzrost wynosi:
  - gladki: 193%;
  - chmury: 60%;
  - grafika: 59%;
  - tekstura: 38%.

  Losowe zmiany w każdym bloku utrudniają koderowi przewidywanie bloków z poprzednich klatek. R nie wpływa na rozmiar pliku. LSB nie zmienia rozmiaru, bo koder i tak usuwa wprowadzone przez nie zmiany. Tak duży wzrost rozmiaru to łatwy ślad dla steganoanalizy.

### 6.8 Pojemność

Rachunek pojemności surowej to liczba dostępnych miejsc pomnożona przez liczbę bitów na miejsce: `B_raw = W * H * c * k`, gdzie W i H to wymiary obrazu, c liczba składowych, a k liczba bitów na próbkę. To rachunek miejsc, a nie bezpieczna pojemność.

**Pojemność surowa** klipu 352x288, 50 klatek (2 s przy 25 klatkach na sekundę):

| metoda | miejsca | B_raw [bit] | [bajty] | bitów na klatkę | kbit/s |
|---|---|---|---|---|---|
| LSB, tylko Y (c = 1, k = 1) | 5 068 800 próbek | 5 068 800 | 633 600 | 101 376 | 2534 |
| LSB, Y oraz składowe barwne 4:2:0 | 7 603 200 próbek | 7 603 200 | 950 400 | 152 064 | 3802 |
| QIM-DC lub para (1 bit na blok 8x8) | 79 200 bloków | 79 200 | 9 900 | 1584 | 39,6 |

LSB ma 64 razy większą pojemność surową niż metody blokowe, ale po kompresji H.264 nie przenosi żadnej informacji (BER ok. 0,5). Pojemność surowa bez odporności na kanał jest bezużyteczna.

**Pojemność netto z redundancją R.** Narzut ramki z programu to nagłówek (64 bity zapisane z R = 51, czyli 3264 bloki) oraz tag HMAC (32 bajty):

| R | bity wiadomości na klip | [bajty] | bitów na klatkę | bit/s | maks. ładunek ramki [bajty] |
|---|---|---|---|---|---|
| 1 | 79 200 | 9 900 | 1584 | 39 600 | 9 460 |
| 3 | 26 400 | 3 300 | 528 | 13 200 | 3 132 |
| 5 | 15 840 | 1 980 | 317 | 7 920 | 1 866 |
| 9 | 8 800 | 1 100 | 176 | 4 400 | 1 022 |
| 15 | 5 280 | 660 | 106 | 2 640 | 600 |

Dla porównania: wiadomość z demonstracji (58 bajtów) mieści się w nośniku z R = 105, czyli z ogromnym zapasem kopii.

**Pojemność użyteczna** to największa zmierzona pojemność netto, przy której średni BER nie przekracza 0,001 (najmniejsze R spełniające ten warunek). Porównujemy ją z **granicą Shannona** dla kanału binarnego symetrycznego: `1584 * (1 - h(p))` bitów na klatkę, gdzie p to surowy BER pojedynczej kopii, a `h(p) = -p log2 p - (1 - p) log2 (1 - p)` to entropia binarna. Ta granica mówi, ile bitów na klatkę mógłby przenieść **najlepszy możliwy** kod korekcyjny w tym kanale.
Model ma sens, bo błędy kopii okazały się niezależne. Liczymy go dla średniego p, więc jest przybliżony.

![pojemność](figures/pojemnosc.png)

| kanał | p (QIM-DC) | najmniejsze R z BER do 0,001 | pojemność użyteczna [bit/klatkę] | granica Shannona [bit/klatkę] |
|---|---|---|---|---|
| CRF 18 | 0,0003 | 1 | 1584 | 1578 |
| CRF 23 | 0,0115 | 3 | 528 | 1440 |
| CRF 28 | 0,0749 | 15 | 106 | 976 |
| CRF 33 | 0,2336 | brak wśród R do 15 (model: R ok. 29, czyli ok. 55) | 0 | 342 |

Metoda pary DCT ma pojemność użyteczną 528 bitów na klatkę przy CRF 18 (R = 3) i 176 przy CRF 23 (R = 9), przy CRF 28 nie osiąga BER 0,001 wśród R do 15, a przy CRF 33 jej granica Shannona spada praktycznie do zera (p ok. 0,48).

Wnioski o pojemności:
- **Kod powtórzeniowy wykorzystuje tylko 11-37% możliwości kanału** tam, gdzie korekcja jest potrzebna (CRF 23: 528 z 1440 bitów na klatkę; CRF 28: 106 z 976). Lepszy kod korekcyjny (kodowanie korekcyjne naprawia część błędów kosztem pojemności), np. BCH albo kod splotowy, mógłby przenieść kilka razy więcej danych przy tym samym BER.
- **Przy CRF 33 nawet idealny kod przeniósłby tylko ok. 342 bity na klatkę**, czyli ok. 22% B_raw. Silna kompresja ogranicza pojemność niezależnie od zastosowanego kodu.

### 6.9 Warstwa kryptograficzna: ramka z HMAC

Projekt nie szyfruje wiadomości, tylko ją uwierzytelnia (HMAC-SHA256). Mierzymy więc to, co ta warstwa ma zapewnić:
- **skuteczność odczytu ramki:** odsetek wiadomości odczytanych bez błędu i z poprawnym HMACm
- **wykrywanie uszkodzeń:** czy HMAC odrzuca każdą ramkę, w której po głosowaniu zostały błędne bity. Niewykryty błąd oznaczałby, że program przyjął zmienioną treść jako poprawną,
- **fałszywa akceptacja:** odsetek ramek przyjętych przy złym kluczu HMAC.

Metoda QIM-DC (delta = 96). R jest dobierane automatycznie tak, by ramka wypełniła nośnik, więc krótsza wiadomość dostaje więcej kopii. Na każdą komórkę tabeli przypada 12 prób (4 klipy x 3 ziarna).

**Tabela 5.** Skuteczność odczytu ramki: odsetek i liczba poprawnych odczytów z 12 prób; po średniku przyczyny porażek (odrzucenie przez HMAC albo zły nagłówek).

| długość wiadomości | R | bez zmian | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| 64 B | 97 | 100% (12/12) | 100% (12/12) | 100% (12/12) | 100% (12/12) | 92% (11/12; 1 x HMAC) |
| 256 B | 31 | 100% (12/12) | 100% (12/12) | 100% (12/12) | 100% (12/12) | 42% (5/12; 7 x HMAC) |
| 1024 B | 7 | 100% (12/12) | 100% (12/12) | 92% (11/12; 1 x HMAC) | 50% (6/12; 6 x HMAC) | 0% (0/12; 11 x HMAC, 1 x zły nagłówek) |
| 4096 B | 1 | 100% (12/12) | 50% (6/12; 6 x HMAC) | 0% (0/12; 12 x HMAC) | 0% (0/12; 12 x HMAC) | 0% (0/12; 11 x HMAC, 1 x zły nagłówek) |

Metryki integralności ze wszystkich 240 prób:

| metryka | wynik |
|---|---|
| niewykryte błędy (ramka z błędami przyjęta jako poprawna) | **0 z 240** prób |
| wykrywanie uszkodzeń (ramki z błędami odrzucone przez HMAC) | **100%** (wszystkie 67 ramek z błędami w treści) |
| fałszywa akceptacja przy złym kluczu | **0 z 240** |

Wnioski:
- **HMAC działa zgodnie z założeniem:** żadna uszkodzona ani podrobiona ramka nie została przyjęta. Odbiorca nigdy nie dostaje błędnej treści jako poprawnej - dostaje albo poprawną wiadomość, albo komunikat o błędzie. Zero niewykrytych błędów jest tu oczekiwane z definicji, a nie odkryciem eksperymentu: przypadkowa zgodność 256-bitowego tagu ma prawdopodobieństwo rzędu 2^-256. Pomiar potwierdza więc poprawność implementacji (tag liczony z całej ramki, porównanie przed zwróceniem treści), a nie siłę HMAC.
- **Bez redundancji ramka nie przeżywa kompresji tam, gdzie pojawia się choć jeden błąd.** Przy R = 1 (4096 B) i CRF 18 połowa ramek została odrzucona (klipy grafika i tekstura), choć BER ramki był bardzo mały (od 0,00045 do 0,0049). Wystarczy jeden błędny bit, żeby tag HMAC się nie zgadzał - nawet mały BER niszczy ramkę.
- **Krótka wiadomość z dużym R przeżywa CRF 28 bez strat** (64 B i 256 B: 12/12), a 64 B także CRF 33 w 11 z 12 prób. Zły nagłówek pojawił się tylko 2 razy (CRF 33): nagłówek z 51 kopiami jest chroniony lepiej niż reszta ramki z R = 7 lub R = 1.

### 6.10 Wykrywalność: prosty detektor z progiem z osobnego zbioru kalibracyjnego

Steganografia ma ukryć sam fakt przekazu, więc odporność i jakość nie wystarczą - trzeba też sprawdzić, czy obserwator wykryje osadzanie.

Protokół: próg detektora ustalamy na osobnym zbiorze kalibracyjnym, a potem bez zmian sprawdzamy go na danych z tego samego źródła i z innego źródła.
Pytanie brzmi: czy prosty detektor reaguje na ślad osadzania, czy na właściwości źródła danych? Dodajemy do tego kanał H.264.

**Test hipotez.** Dla każdej klatki H0 oznacza "zwykły nośnik (cover)", a H1 "klatka zawiera ukryte dane (stego)".
Detektor nie czyta wiadomości. Liczy wynik (score) z cechy statystycznej i porównuje go z progiem: score większy lub równy progowi oznacza decyzję "stego".

**Detektory (proste cechy).** Obserwator zna algorytm i jego parametry, ale nie zna ziarna ani klucza:
- **LSB:** `pair_balance_score` (równowaga par histogramu, idea ataku par wartości z [13]), `score = 1 - suma |h[2i] - h[2i+1]| / N`, liczony na wszystkich próbkach jasności klatki. LSB replacement wyrównuje liczności w parach wartości (2i, 2i+1), więc score rośnie.
- **QIM-DC:** osadzanie ustawia DC bloków w punktach `k * delta + delta/4` lub `k * delta - delta/4`, czyli zawsze w tej samej fazie względem okresu delta/2. Score to średnia z `cos(2 * pi * (DC - delta/4) / (delta/2))` po blokach klatki: blisko 1 dla stego, około 0 dla typowego nośnika (wariant "ze znakiem", wybrany na zbiorze deweloperskim: średnie AUC 0,991 wobec 0,969 dla wariantu "bez znaku", który mierzy tylko skupienie fazy, bez jej kierunku).
- **para DCT:** osadzanie ustawia w wielu blokach `|a - b|` dokładnie na marginesie alfa. Score to odsetek bloków, w których `|a - b|` różni się od alfa o mniej niż 3,0 (tolerancja wybrana na zbiorze deweloperskim spośród 0,5 / 1,0 / 1,5 / 3,0).

**Dane i podział.** 24 klipy (po 25 klatek CIF) z 7 rodzin generatorów:
- **rodzina A** (gradienty, szum Perlina, plansze strefowe, obrazy testowe): co drugi klip trafia do zbioru `calibration`, pozostałe do `same_test` - po 7 klipów, czyli po 175 klatek;
- **rodzina B** (fraktale Mandelbrota i Sierpińskiego, "gra w życie"): zbiór `shifted_test`, czyli zmiana źródła danych - 10 klipów, 250 klatek;
- wszystkie warianty jednego klipu (cover i każde stego) zostają w jednym zbiorze, więc nie ma wycieku danych. Skrypt sprawdza to automatycznie, zarówno po nazwie klipu, jak i po skrócie (hash) jego treści, i przerywa pracę, jeśli ta sama treść trafi do dwóch zbiorów;
- cover i stego przechodzą przez ten sam kanał (ten sam koder i CRF), więc klasy nie różnią się ścieżką przetwarzania;
- dwa klipy detektora nie są nowe: `mandelbrot1` (`shifted_test`) to pierwsze 25 klatek klipu "tekstura", a `testsrc12` (`calibration`) to pierwsze 25 klatek klipu "grafika" z eksperymentu głównego. Nie jest to wyciek, bo ani na klipach eksperymentu głównego, ani na zbiorach detektora niczego nie dobieramy, ale nowych klipów jest 22, a nie 24;
- `shifted_test` oznacza zmianę źródła **względem progu**, który pochodzi tylko z rodziny A. Cechy detektora (wariant "ze znakiem" i tolerancja 3,0) wybraliśmy jednak na zbiorze deweloperskim, który zawiera generatory z rodziny B (Mandelbrot, Sierpiński, "gra w życie"). Względem wyboru cechy `shifted_test` nie jest więc całkiem nowym źródłem.

**Zajętość** (odpowiednik liczby bitów na piksel, bpp): 0,1 / 0,4 / 0,8 bitu na blok dla QIM-DC i 0,1 / 0,4 / 0,8 bitu na próbkę dla LSB. Dodatkowo zajętość 1,0 bitu na blok, bo tak osadza eksperyment główny.

**Próg (`calibrate_threshold`).** Wyznaczamy go **wyłącznie na coverach ze zbioru `calibration`**: to najniższy próg, przy którym fałszywych alarmów jest najwyżej 10% (docelowy FPR). Potem próg jest zamrożony i bez zmian użyty na `same_test` i `shifted_test`. Próg liczymy osobno dla każdego kanału, bo cover też przechodzi przez kanał.

**Metryki:** TP, TN, FP, FN, TPR, FPR, precision i accuracy przy zamrożonym progu oraz AUC, które nie zależy od progu.

![rozkłady score](figures/detektor_rozklady.png)

**Tabela 6.** Zbiór `same_test` (ta sama rodzina co kalibracja), 175 klatek cover i 175 klatek stego w każdym wierszu. "-" oznacza, że precision nie da się policzyć (brak decyzji „stego”).

| detektor i zajętość | kanał | TP | TN | FP | FN | TPR | FPR | precision | AUC |
|---|---|---|---|---|---|---|---|---|---|
| QIM-DC, 0,1 | bez zmian | 74 | 174 | 1 | 101 | 0,42 | 0,01 | 0,99 | 0,79 |
| QIM-DC, 0,4 | bez zmian | 175 | 174 | 1 | 0 | 1,00 | 0,01 | 0,99 | 1,00 |
| QIM-DC, 0,8 | bez zmian | 175 | 174 | 1 | 0 | 1,00 | 0,01 | 0,99 | 1,00 |
| QIM-DC, 1,0 | bez zmian | 175 | 174 | 1 | 0 | 1,00 | 0,01 | 0,99 | 1,00 |
| QIM-DC, 1,0 | CRF 18 | 175 | 175 | 0 | 0 | 1,00 | 0,00 | 1,00 | 1,00 |
| QIM-DC, 1,0 | CRF 23 | 175 | 174 | 1 | 0 | 1,00 | 0,01 | 0,99 | 1,00 |
| QIM-DC, 1,0 | CRF 28 | 150 | 175 | 0 | 25 | 0,86 | 0,00 | 1,00 | 0,93 |
| QIM-DC, 1,0 | CRF 33 | 129 | 175 | 0 | 46 | 0,74 | 0,00 | 1,00 | 0,96 |
| QIM-DC, 0,1 | CRF 23 | 3 | 174 | 1 | 172 | 0,02 | 0,01 | 0,75 | 0,64 |
| QIM-DC, 0,4 | CRF 28 | 69 | 175 | 0 | 106 | 0,39 | 0,00 | 1,00 | 0,84 |
| para DCT, 1,0 | bez zmian | 175 | 155 | 20 | 0 | 1,00 | 0,11 | 0,90 | 1,00 |
| para DCT, 1,0 | CRF 23 | 169 | 154 | 21 | 6 | 0,97 | 0,12 | 0,89 | 0,98 |
| para DCT, 1,0 | CRF 28 | 44 | 157 | 18 | 131 | 0,25 | 0,10 | 0,71 | 0,83 |
| para DCT, 1,0 | CRF 33 | 21 | 154 | 21 | 154 | 0,12 | 0,12 | 0,50 | 0,55 |
| LSB, 0,1 | bez zmian | 0 | 175 | 0 | 175 | 0,00 | 0,00 | - | 0,61 |
| LSB, 0,4 | bez zmian | 46 | 175 | 0 | 129 | 0,26 | 0,00 | 1,00 | 0,74 |
| LSB, 0,8 | bez zmian | 125 | 175 | 0 | 50 | 0,71 | 0,00 | 1,00 | 0,89 |
| LSB, 0,8 | CRF 23 | 40 | 136 | 39 | 135 | 0,23 | 0,22 | 0,51 | 0,60 |

TPR = TP / (TP + FN) to odsetek wykrytych klatek stego,
FPR = FP / (FP + TN) to odsetek fałszywych alarmów,
precision = TP / (TP + FP) to odsetek alarmów, które są prawdziwe.
AUC to pole pod krzywą ROC: 1 oznacza idealne rozdzielenie klas, a 0,5 zgadywanie.

**Tabela 7.** Ten sam zamrożony próg na zbiorze `shifted_test` (inna rodzina klipów), 250 klatek
cover i 250 stego w każdym wierszu.

| detektor i zajętość | kanał | TP | TN | FP | FN | TPR | FPR | precision | AUC |
|---|---|---|---|---|---|---|---|---|---|
| QIM-DC, 0,1 | bez zmian | 132 | 225 | 25 | 118 | 0,53 | 0,10 | 0,84 | 0,75 |
| QIM-DC, 1,0 | bez zmian | 250 | 225 | 25 | 0 | 1,00 | 0,10 | 0,91 | 1,00 |
| QIM-DC, 1,0 | CRF 23 | 250 | 225 | 25 | 0 | 1,00 | 0,10 | 0,91 | 0,98 |
| QIM-DC, 1,0 | CRF 33 | 56 | 225 | 25 | 194 | 0,22 | 0,10 | 0,69 | 0,59 |
| para DCT, 1,0 | bez zmian | 250 | 163 | 87 | 0 | 1,00 | 0,35 | 0,74 | 1,00 |
| para DCT, 1,0 | CRF 23 | 250 | 160 | 90 | 0 | 1,00 | 0,36 | 0,74 | 0,95 |
| LSB, 0,4 | bez zmian | 90 | 250 | 0 | 160 | 0,36 | 0,00 | 1,00 | 0,76 |
| LSB, 0,8 | bez zmian | 100 | 250 | 0 | 150 | 0,40 | 0,00 | 1,00 | 0,77 |

![krzywe ROC](figures/roc.png)

**Interpretacja wyników detektora (dla wideo):**

1. **Próg ustalony na kalibracji daje FPR nie większy niż 0,10.** Dla QIM-DC próg wynosi od 0,066 do 0,076 w zależności od kanału. Na kalibracji alarm wywołało 17 ze 175 klatek cover, czyli FPR = 0,097, nie więcej niż docelowe 0,10. Dla pary DCT próg wynosi od 0,028 do 0,032, a dla LSB od 0,908 (bez zmian) do 0,965 (po H.264). FPR na kalibracji mieści się w przedziale 0,091-0,097.
2. **TPR na `same_test` rośnie z zajętością.** Bez kompresji dla QIM-DC wynosi 0,42 / 1,00 / 1,00, a dla LSB 0,00 / 0,26 / 0,71 przy zajętości 0,1 / 0,4 / 0,8. Większa wiadomość zostawia silniejszy ślad.
3. **FPR na `same_test` różni się od FPR na kalibracji.** Dla QIM-DC wynosi 0,01 (1 klatka ze 175) zamiast 0,097, dla pary 0,11, a dla LSB 0,00. Próg gwarantuje FPR tylko na zbiorze kalibracyjnym.
4. **Na `shifted_test` niezmieniony próg przestaje gwarantować FPR**, i to w obu kierunkach:
   - **para DCT: fałszywe alarmy rosną** z ok. 0,10 do 0,35 (87 z 250 klatek cover). Klipy z rodziny B mają inne statystyki współczynników, a detektor reaguje na właściwości źródła, a nie tylko na osadzanie (rozjazd źródeł),
   - **LSB: fałszywe alarmy spadają do 0**, a TPR przy zajętości 0,4 rośnie z 0,26 do 0,36. Próg z innej rodziny też jest więc "nie na miejscu", tylko w drugą stronę,
   - **QIM-DC: próg przenosi się dobrze** (FPR 0,10, czyli 25 z 250), bo faza DC typowego nośnika jest losowa niezależnie od treści. Po CRF 33 TPR spada jednak z 0,74 na `same_test` do 0,22, a AUC z 0,96 do 0,59: zmiana źródła i silna kompresja razem psują detektor.
5. **Wysoki TPR nie wystarcza, aby uznać detektor za dobry.** Para DCT na `shifted_test` ma TPR 1,00, ale co trzeci cover jest fałszywym alarmem (precision 0,74). Gdyby stego występowało rzadko, większość alarmów byłaby fałszywa. Także wysokie AUC nie oznacza dobrej decyzji przy zamrożonym progu: para po CRF 23 na `shifted_test` ma AUC 0,95, ale FPR 0,36.
6. **Eksperyment ma ograniczony zasięg.** Dane są syntetyczne (24 klipy, CIF, 25 klatek), klatki nie są niezależnymi próbami, a detektory są proste i ukierunkowane (znają metodę i jej parametry). Nie wiemy, jak zadziałałyby detektory uniwersalne (rich models, sieci neuronowe), prawdziwe nagrania ani inne kodeki. Brak wykrycia nie dowodzi bezpieczeństwa.

**Wpływ kompresji H.264 na wykrywalność:**
- **Ślad QIM-DC przeżywa kompresję razem z danymi.** Przy zajętości 1,0 TPR wynosi 1,00 po CRF 18 i 23, 0,86 po CRF 28 i 0,74 po CRF 33 (AUC co najmniej 0,93) przy FPR równym 0. Skoro kopie bitów przeżywają (p = 0,23 przy CRF 33 to wciąż daleko od 0,5), to DC bloków nadal skupiają się przy punktach siatki, a właśnie to mierzy detektor.
- **Metoda pary DCT traci ślad szybciej** (CRF 28: TPR 0,25, AUC 0,83; CRF 33: AUC 0,55), ale razem ze śladem traci dane: przy CRF 33 jej BER wynosi 0,48.
- **Odporność i wykrywalność idą w parze.** W naszym eksperymencie nie ma ustawienia z pełną zajętością, w którym wiadomość jest czytelna, a prosty detektor nie działa. To samo, co pozwala bitom przetrwać kanał (silne, regularne przesunięcie DC), zostawia ślad, który też przetrwa.
- **Redundancja zwiększa ślad.** Wypełniamy kopiami wszystkie bloki (zajętość 1,0). Przy zajętości 0,1 po CRF 23 detektor QIM-DC prawie nie działa (TPR 0,02, AUC 0,64), ale wtedy na kopie zostaje 10 razy mniej bloków. Krótka wiadomość może więc wybierać między odpornością (dużo kopii) a trudniejszym wykryciem (mało zmienionych bloków).
- **LSB po H.264 przestaje być wykrywalne** (AUC 0,52-0,63), ale tylko dlatego, że kompresja niszczy również samą wiadomość (BER ok. 0,5, sekcja 6.1).

### 6.11 Walidacja na prawdziwych nagraniach

Wszystkie dotychczasowe wyniki pochodzą z klipów syntetycznych. Żeby sprawdzić, czy wnioski się przenoszą, powtórzyliśmy cały eksperyment (te same metody, zamrożone parametry, R, ziarna i kanały) na 4 standardowych sekwencjach testowych z kamery z kolekcji Xiph [19], po 50 klatek CIF:
- **akiyo** - prezenterka w studiu, kamera nieruchoma, mało ruchu,
- **foreman** - kamera z ręki, twarz i ruch,
- **mobile** - bardzo dużo drobnych szczegółów, powolny ruch kamery,
- **bus** - szybki ruch i przesuwanie kamery.

![walidacja](figures/walidacja.png)

**Tabela 8.** BER wiadomości po H.264: średnia z 4 nagrań x 3 ziarna oraz, dla porównania, z 4 klipów syntetycznych (tabela 2).

| metoda | R | dane | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|---|---|
| QIM-DC, delta = 96 | 1 | nagrania | 0,0026 | 0,038 | 0,152 | 0,327 |
| | 1 | syntetyczne | 0,0003 | 0,012 | 0,075 | 0,234 |
| | 3 | nagrania | 0,00003 | 0,0049 | 0,065 | 0,252 |
| | 5 | nagrania | 0 | 0,0008 | 0,030 | 0,203 |
| | 15 | nagrania | 0 | 0 | 0,0018 | 0,085 |
| | 15 | syntetyczne | 0 | 0 | 0,0001 | 0,020 |
| para DCT, alfa = 30 | 1 | nagrania | 0,017 | 0,127 | 0,336 | 0,478 |
| | 1 | syntetyczne | 0,0079 | 0,053 | 0,168 | 0,481 |
| | 15 | nagrania | 0 | 0,0006 | 0,103 | 0,437 |
| | 15 | syntetyczne | 0 | 0,00002 | 0,0089 | 0,456 |

**Co się potwierdza:**
- **Redundancja obniża BER także na nagraniach.** Dla QIM-DC przy CRF 23 BER spada z 0,038 (R = 1) do 0,0008 (R = 5) i do 0 (R = 15); przy CRF 28 z 0,152 do 0,0018 (R = 15). PSNR (37,3 dB) i SSIM nie zależą od R.
- **Model dwumianowy nadal trafnie opisuje wynik:** przy CRF 28 pomiar i model dają 0,065 / 0,065 (R = 3), 0,0082 / 0,0083 (R = 9) i 0,0018 / 0,0016 (R = 15); przy CRF 33: 0,252 / 0,252 i 0,085 / 0,085. Kopie mylą się niezależnie również na nagraniach.
- **QIM-DC ma niższy BER od pary DCT na każdym nagraniu i w każdym kanale**, przy podobnym PSNR (37,3 wobec 36,8 dB); przewaga utrzymuje się także przy równej blokowości.
- **Para DCT przy CRF 33 jest prawie losowa** (0,478 przy R = 1, 0,437 przy R = 15), tak jak na klipach syntetycznych. LSB po H.264 ma BER ok. 0,5.

**Co się zmienia:** nagrania z kamery są trudniejsze. Surowy BER pojedynczej kopii QIM-DC jest 3,3 razy większy niż na klipach syntetycznych przy CRF 23, 2,0 razy przy CRF 28 i 1,4 razy przy CRF 33. W praktyce potrzeba mniej więcej o jeden krok większego R: pojemność użyteczna (BER do 0,001) wynosi R = 3 przy CRF 18 i R = 5 przy CRF 23 (zamiast R = 1 i R = 3), a przy CRF 28 nie wystarcza nawet R = 15 (BER 0,0018). Najtrudniejsze w tym przypadku jest nagranie "mobile" z dużą ilością drobnych szczegółów (R = 15: BER 0,0064 przy CRF 28 i 0,146 przy CRF 33). Przyrost rozmiaru pliku przy CRF 23 wynosi od 18% (mobile) do 165% (akiyo, nieruchome tło, które bez wiadomości koder kompresuje bardzo dobrze).

**Nowy przypadek, w którym metoda zawodzi: obcinanie wartości pikseli.** Na nagraniu "bus" QIM-DC ma BER 0,0011 już w kanale bez zmian, czyli bez żadnej kompresji. Na klipach syntetycznych ten BER wynosił zawsze 0. Przyczyna: w blokach z pikselami bliskimi 0 lub 255 przesunięcie średniej jasności wychodzi poza zakres, piksele są obcinane do 0 lub 255, więc DC nie trafia w punkt siatki. Wszystkie 100 błędnych bitów z jednego przebiegu (ziarno 2026) leży w blokach, w których po osadzeniu wystąpiło obcięcie (takie bloki to ok. 4% wszystkich bloków tego nagrania). Głosowanie naprawia ten błąd już przy R = 3 (BER 0). Para DCT ma ten sam problem w mniejszej skali (0,00008 na "bus", 0,00005 na "mobile").

**Wniosek z walidacji:** jakościowe wnioski z klipów syntetycznych przenoszą się na nagrania z kamery (redundancja działa, model dwumianowy jest trafny, QIM-DC jest lepsza od pary DCT, przy CRF 33 granica pozostaje), ale liczby nie: na prawdziwych nagraniach BER jest od 1,4 do 3,3 razy większy i trzeba więcej kopii. Cztery krótkie sekwencje CIF to nadal mała próba.

### 6.12 Widoczność a odporność: porównanie przy tej samej blokowości

Wideo porównawcze pokazało, że QIM-DC przy delta = 96 na gładkich obszarach jest **bardziej widoczna** niż para DCT: zmiana średniej jasności całych bloków tworzy widoczną siatkę bloków 8x8. Tego nie oddaje SSIM, który dla QIM-DC jest wyższy (0,95 wobec 0,90): SSIM silnie karze drobny wzór dodawany przez parę DCT, a słabo reaguje na przesunięcie jasności całych bloków. 
Dlatego mierzymy też **blokowość**: o ile średni skok jasności na granicach bloków 8x8 jest większy niż wewnątrz bloków, jako przyrost względem nośnika (`stegvid.metrics.blockiness`; w poziomach jasności 0-255). Liczymy ją tuż po osadzeniu i po kompresji CRF 23.

Żeby porównać metody przy tej samej widoczności, na zbiorze deweloperskim wybraliśmy deltę QIM-DC o blokowości najbliższej parze DCT przy alfa = 30: **delta = 64** (1,76 wobec 1,78). Na tym punkcie pracy powtórzyliśmy pomiary dla R = 1, 3, 5, 9, 15 na klipach syntetycznych i na nagraniach.

![widoczność](figures/widocznosc.png)

**Tabela 9.** Widoczność i BER wiadomości. Klipy syntetyczne (4 klipy x 3 ziarna); w ostatnim wierszu każdej metody dla porównania nagrania z kamery.

| punkt pracy | blokowość przed kanałem | blokowość po CRF 23 | PSNR [dB] | BER CRF 23, R = 1 | BER CRF 28, R = 1 | BER CRF 28, R = 15 | BER CRF 33, R = 15 |
|---|---|---|---|---|---|---|---|
| QIM-DC, delta = 96 (równy PSNR) | 3,30 | 0,70 | 37,4 | 0,012 | 0,075 | 0,0001 | 0,020 |
| QIM-DC, delta = 64 (równa blokowość) | 2,18 | 0,31 | 40,5 | 0,044 | 0,149 | 0,0048 | 0,093 |
| para DCT, alfa = 30 | 2,02 | 0,37 | 39,0 | 0,053 | 0,168 | 0,0089 | 0,456 |
| nagrania: QIM-DC, delta = 64 | 0,99 | 0,10 | 40,7 | 0,112 | 0,263 | 0,029 | 0,291 |
| nagrania: para DCT, alfa = 30 | 1,43 | 0,32 | 36,8 | 0,127 | 0,336 | 0,103 | 0,437 |

**Wnioski:**
- **Przy równym PSNR QIM-DC jest odporniejsza, ale bardziej widoczna.** Delta = 96 ma o ok. 60% większą blokowość niż para DCT (3,30 wobec 2,02 przed kanałem).
- **Przy równej blokowości przewaga QIM-DC przy umiarkowanej kompresji znika.** Na lewym wykresie obie metody leżą prawie na tej samej krzywej BER (blokowość) po CRF 23: delta = 64 daje BER 0,044, a para DCT 0,053. Wynik "QIM-DC ma niższy BER przy tym samym PSNR" z sekcji 6.2 wynikał więc w dużej części z tego, że PSNR słabo karze blokowość.
- **Przewaga QIM-DC zostaje przy silnej kompresji i na nagraniach.** Przy CRF 33 i R = 15 delta = 64 ma BER 0,093, a para DCT 0,456; para jest tam prawie losowa w każdym punkcie pracy. Na nagraniach z kamery delta = 64 jest wręcz mniej widoczna niż para (0,99 wobec 1,43) i ma niższy BER w każdym kanale (przy CRF 28 i R = 15: 0,029 wobec 0,103).
- **Mniej widoczne osadzanie kosztuje pojemność.** Przy delta = 64 trzeba więcej kopii: dla BER do 0,001 przy CRF 23 R = 9 zamiast R = 3 (klipy syntetyczne). Redundancja pozwala więc wymienić widoczność na pojemność, bez utraty odporności.
- **Ograniczenie:** blokowość to prosta miara jednego rodzaju zniekształcenia.

### 6.13 Eksperymenty dodatkowe: najmniejsza delta i DC-QIM

Po sekcji 6.12 zostały dwa pytania:
- jak małej delty można użyć, jeśli słabszą odporność nadrobimy kopiami;
- czy pomaga DC-QIM, czyli QIM z kompensacją zniekształceń [1].

Oba eksperymenty są rozpoznawcze i stoją obok głównej modyfikacji: nie zmieniają metody bazowej ani jej parametrów, a badane wartości to przegląd, nie wybór na zbiorze deweloperskim. Dane są te same: 4 klipy syntetyczne i 4 nagrania z kamery, po 3 ziarna. Ponieważ "najmniejszą deltę" i "najlepsze a" odczytujemy z tych samych danych, na których je raportujemy, obie wartości są lekko optymistyczne: na nowych klipach granica może wypaść o stopień wyżej, a zysk z DC-QIM być mniejszy.

**Najmniejsza delta.** Kryterium jest takie samo jak dla pojemności użytecznej: średni BER wiadomości co najwyżej 0,001, przy R nie większym niż 15. Przejrzeliśmy delta = 32, 48, 64, 96 i 128. Wartości dla R = 1 pochodzą z eksperymentu głównego, a R = 9, 15 i 25 zmierzyliśmy bezpośrednio.

**Tabela 10.** Najmniejsza delta spełniająca kryterium. W nawiasie BER przy R = 15.

| dane | CRF 18 | CRF 23 | CRF 28 | CRF 33 |
|---|---|---|---|---|
| klipy syntetyczne | 32 (0) | 48 (0,0002) | 96 (0,0001) | brak (delta = 128: 0,0039) |
| nagrania z kamery | 48 (0) | 64 (0,0005) | 128 (0,0001) | brak (delta = 128: 0,017) |

- **Model dwumianowy znów jest trafny.** Na przykład dla delta = 64 przy CRF 28 na klipach syntetycznych przewiduje dla R = 15 BER 0,0046, a zmierzyliśmy 0,0048. Prognoza dla delta = 128 przy CRF 33 też się potwierdziła: zmierzyliśmy 0,014 dla R = 9 (model: 0,013) i 0,0039 dla R = 15 (model: 0,0035).
- **Przy CRF 23 punkt równej widoczności (delta = 64) wystarcza także na nagraniach**, jeśli użyjemy R = 15. Na klipach syntetycznych wystarcza nawet delta = 48. Nagrania potrzebują o jeden stopień większej delty niż klipy syntetyczne (w kanałach CRF 18-28).
- **Przy CRF 33 nie wystarcza żadna delta do 128 przy R do 15.** Na klipach syntetycznych kryterium spełnia dopiero delta = 128 z R = 25 (BER 0,0005); na nagraniach nawet to nie wystarcza (0,0041).

**DC-QIM.** Krok siatki zwiększamy do delta / a i przesuwamy współczynnik tylko o ułamek a drogi do punktu siatki: `c' = c + a * (q(c) - c)`; a = 1 to podstawowa QIM-DC. Przy kroku delta / a średnie zniekształcenie jest w przybliżeniu takie samo jak w podstawowej QIM z krokiem delta, więc porównujemy przy tym samym PSNR. Sprawdziliśmy a od 1,0 do 0,5 co 0,1, przy zniekształceniu jak dla delta = 96 i delta = 64.

![dcqim](figures/dcqim.png)

**Tabela 11.** DC-QIM przy zniekształceniu jak w QIM-DC z delta = 96. Kolumny CRF 23 i CRF 28: BER na klipach syntetycznych przy R = 1. Ostatnia kolumna: nagrania z kamery, CRF 33, R = 15 - jedyny przypadek, w którym kompensacja coś dała.

| a | krok siatki | PSNR [dB] | blokowość | BER CRF 23 | BER CRF 28 | nagrania: BER CRF 33, R = 15 |
|---|---|---|---|---|---|---|
| 1,0 (QIM-DC) | 96 | 37,4 | 3,30 | 0,012 | 0,075 | 0,085 |
| 0,9 | 107 | 37,2 | 3,28 | 0,012 | 0,079 | 0,080 |
| 0,8 | 120 | 37,3 | 3,28 | 0,016 | 0,090 | 0,078 |
| 0,7 | 137 | 37,2 | 3,25 | 0,025 | 0,108 | 0,087 |
| 0,6 | 160 | 37,3 | 3,20 | 0,056 | 0,147 | 0,103 |
| 0,5 | 192 | 37,2 | 3,16 | 0,170 | 0,243 | 0,142 |

- **Wynik jest negatywny.** W kanałach CRF 18-28 każde a < 1 podnosi BER. Przy a = 0,5 BER po CRF 23 rośnie z 0,012 do 0,170, a nawet bez kompresji pojawiają się błędy (0,013). Współczynnik nie trafia dokładnie w punkt siatki, więc samo osadzanie dodaje szum (tzw. szum własny), który przy umiarkowanej kompresji przeważa nad zyskiem z większego odstępu siatek.
- **Blokowość prawie się nie zmienia** (3,30 przy a = 1, 3,16 przy a = 0,5), bo z założenia porównujemy przy tym samym zniekształceniu. DC-QIM nie jest więc sposobem na mniej widoczną
  QIM-DC; mniejszą widoczność daje mniejsza delta.
- **Niewielki zysk tylko przy najsilniejszym szumie:** na nagraniach przy CRF 33 i R = 15 BER spada z 0,085 do 0,078 (a = 0,8), a przy zniekształceniu jak dla delta = 64 z 0,291 do 0,254 (a = 0,7). To zgodne z teorią [1]: dla szumu gaussowskiego optymalne a wynosi ok. DNR / (DNR + 1), gdzie DNR to stosunek zniekształcenia osadzania do mocy szumu kanału, więc przy słabym szumie jest bliskie 1. Zysk jest za mały, żeby zmienić wnioski; metoda bazowa zostaje przy a = 1.

## 7. Wnioski (w naszym eksperymencie)

1. **Odpowiedź na pytanie badawcze: tak, w zakresie CRF 18-28.** Redundancja czasowa z głosowaniem większościowym wyraźnie obniża BER po H.264, bez zmiany PSNR i SSIM: przy CRF 23 z 0,012 do 0,0007 dla R = 3 i do 0 od R = 9, przy CRF 28 z 0,075 do 0,0001 dla R = 15 (z 71 166 błędnych bitów na 950 400 do 7 na 63 360). W demonstracji wiadomość w ramce STG1 z HMAC przeżywa CRF 28 bez błędu i z poprawnym HMAC, choć pojedyncze kopie bitów są odczytywane błędnie w ok. 14% przypadków.
2. **Kosztem jest pojemność** - dokładnie R razy mniej bitów na klatkę. W punkcie pracy R = 3 daje niższy BER niż zwiększenie delta z 96 do 128, które kosztuje 2,4 dB PSNR.
3. **QIM-DC a para DCT to kompromis między odpornością a widocznością**. Przy tym samym PSNR QIM-DC ma niższy BER, ale tworzy widoczną siatkę bloków na gładkich obszarach. SSIM tego nie pokazał. Przy tej samej blokowości (delta = 64) obie metody są podobnie odporne na CRF 23, a QIM-DC wygrywa przy CRF 28-33 i na nagraniach z kamery. Mniejszą widoczność można kupić pojemnością: delta = 64 z większym R.
4. **Efekt jest przewidywalny** z modelu dwumianowego, bo losowe rozmieszczenie kopii daje praktycznie niezależne błędy. Pozwala to dobrać R do kanału przed wysłaniem wiadomości.
5. **Granica:** redundancja pomaga tylko wtedy, gdy pojedyncza kopia jest wyraźnie lepsza niż zgadywanie. Przy CRF 33 metoda pary DCT (p ok. 0,48) nie zyskuje prawie nic, a QIM-DC (p ok. 0,23) zyskuje, ale za mało: R = 15 zostawia BER 0,020, a na klipie "tekstura" 0,065. Potrzebne byłoby większe delta lub lepszy kod.
6. **Kod powtórzeniowy jest prosty, ale mało wydajny:** tam, gdzie korekcja jest potrzebna, wykorzystuje 11-37% teoretycznej pojemności kanału.
7. **Warstwa kryptograficzna spełnia swoje zadanie:** w 240 próbach HMAC odrzucił wszystkie 67 uszkodzonych ramek i nie przyjął ani jednej ramki ze złym kluczem. Bez redundancji ramka jest jednak krucha: jeden błędny bit wystarcza, by ją odrzucić (już przy CRF 18 połowa ramek z R = 1).
8. **Odporność i wykrywalność idą w parze.** Bez kompresji prosty detektor wykrywa obie metody DCT przy pełnym wypełnieniu (AUC 1,0). Ślad QIM-DC przeżywa kompresję razem z danymi (CRF 28: TPR 0,86 przy FPR 0), a metoda pary DCT traci ślad i dane jednocześnie. Redundancja, która wypełnia wszystkie bloki, zwiększa ślad. Próg ustalony na jednym źródle klipów nie musi pasować do innego (`shifted_test`: dla pary DCT FPR rośnie z ok. 0,10 do 0,35, dla LSB spada do 0).
9. **Wnioski przenoszą się na prawdziwe nagrania, liczby nie**: na 4 nagraniach z kamery redundancja, model dwumianowy i przewaga QIM-DC nad parą DCT się potwierdzają, ale surowy BER jest od 1,4 do 3,3 razy większy, więc potrzeba więcej kopii (przy CRF 23 R = 5 zamiast R = 3). Na nagraniach pojawia się też nowy błąd: obcinanie jasnych i ciemnych bloków, które głosowanie naprawia już przy R = 3.
10. **Eksperymenty dodatkowe**: przy CRF 23 wystarcza delta = 48 na klipach syntetycznych i 64 na nagraniach (z R = 15), przy CRF 33 nie wystarcza żadna delta do 128, a DC-QIM w naszym kanale nie pomaga - daje niewielki zysk tylko przy najsilniejszej kompresji.

## 8. Ograniczenia - czego projekt nie pozwala stwierdzić

- **Główne ryzyko i ograniczenie modyfikacji:** redundancja działa tylko wtedy, gdy pojedyncza kopia jest wyraźnie lepsza niż zgadywanie. Nazwaliśmy to ryzyko po pierwszym pomiarze, a pełny eksperyment je potwierdził.
- **Rzetelność statystyczna**: 4 klipy ewaluacji, bez przedziałów ufności i testów istotności; równa jakość obu metod ustalona na zbiorze deweloperskim, a na klipach ewaluacji różnica PSNR wynosi 1,6 dB; w eksperymencie z ramką długość wiadomości i R zmieniają się razem.
- **Dane:** eksperyment główny to 4 klipy syntetyczne CIF po 2 s; walidacja to tylko 4 krótkie nagrania CIF. Nie badaliśmy materiału HD, dłuższych sekwencji ani nagrań z telefonów. Walidacja pokazała, że liczby BER z klipów syntetycznych są zaniżone od 1,4 do 3,3 razy.
- **Jeden koder i jedna konfiguracja:** x264 z presetem *medium*, domyślny GOP, tryb CRF. Nie badaliśmy stałej przepływności (CBR), innych presetów, kodeków H.265 i AV1 ani wielokrotnego przekodowania, typowego dla serwisów internetowych. Wynik "przetrwał CRF 28" dotyczy konkretnego kodera, danych i parametrów, a nie metody w ogóle.
- **Brak innych rodzajów przekształceń.** Badaliśmy tylko przekształcenie sygnałowe (ponowną kwantyzację). Nie badaliśmy:
  - skalowania i kadrowania;
  - zmiany jasności, na którą DC jest szczególnie wrażliwy;
  - zmiany liczby klatek na sekundę (usunięcie i dodanie klatek sprawdziliśmy - następny punkt).
  Wyniki dla pozostałych przekształceń byłyby jednak raczej zbliżone.
- **Synchronizacja: metoda nie jest odporna na usunięcie ani dodanie klatek.** Pozycje bloków to permutacja z ziarna całej puli bloków nagrania, a wielkość tej puli zależy od liczby klatek. Po usunięciu lub dodaniu choćby jednej klatki, nawet ostatniej, odbiorca wylicza zupełnie inną permutację i odczyt kończy się komunikatem "zły nagłówek". Program nie przyjmuje wtedy błędnej treści, ale wiadomość jest tracona. Odporność wymagałaby np. osobnej permutacji dla każdej klatki i powtarzania nagłówka w wielu klatkach. Jest to materiał do przyszłych badań.
- **BER = 0 nie dowodzi odporności na wszystkie przekształcenia, a PSNR nie oznacza bezpieczeństwa ani niewykrywalności**.
- **Widoczność oceniamy miarami obiektywnymi** (PSNR, SSIM, blokowość). PSNR i SSIM okazały się mylące dla blokowości.
- **Wykrywalność:** przy pełnym wypełnieniu osadzanie QIM-DC jest wykrywalne nawet po CRF 33 prostym, ukierunkowanym detektorem. Projekt nie spełnia więc wymagania niewykrywalności wobec obserwatora, który zna metodę; nie badaliśmy też detektorów uniwersalnych (rich models, uczenie maszynowe). Wzrost rozmiaru pliku o dziesiątki lub setki procent to dodatkowy, łatwy ślad, którego detektor nie wykorzystywał.
- **Dane detektora:** 24 syntetyczne klipy po 25 klatek (7 klipów w kalibracji), w tym 2 będące początkami klipów eksperymentu głównego. Zbiór deweloperski zawiera generatory z rodziny B, więc `shifted_test` sprawdza zmianę źródła dla progu, ale nie dla wyboru cechy. Klatki tego samego klipu są do siebie podobne, więc 175 klatek nie jest 175 niezależnymi próbami. Liczby TPR i FPR mają przez to większą niepewność, niż sugeruje liczba klatek.
- **Brak szyfrowania:** ramka HMAC uwierzytelnia, ale nie szyfruje treści. Ziarno pozycji nie jest kluczem kryptograficznym.
- **Kod powtórzeniowy** to najprostszy kod korekcyjny; nie porównaliśmy go z kodami o lepszej sprawności.
- **DC-QIM sprawdziliśmy tylko rozpoznawczo**: przegląd a przy stałym zniekształceniu, bez doboru na zbiorze deweloperskim i bez łączenia z innymi zmianami. Wynik negatywny dotyczy tego kanału i tej konfiguracji, a nie DC-QIM w ogóle.
- **Najmniejszą deltę** wyznaczyliśmy przeglądem pięciu wartości (32, 48, 64, 96, 128), więc rzeczywista granica może leżeć między sąsiednimi wartościami. Delt większych niż 128 nie badaliśmy.

### 8.1 Możliwe kierunki rozwoju

- **Szyfrowanie treści.** Ramka STG1 tylko uwierzytelnia wiadomość (HMAC-SHA256), więc ktoś, kto zna pozycje bloków, odczyta ją wprost. Naturalnym następnym krokiem jest zastąpienie HMAC szyfrowaniem uwierzytelnionym (AEAD, np. ChaCha20-Poly1305 z RFC 8439). Ramka miałaby wtedy postać: znacznik i długość, jednorazowy numer (nonce, 12 B), szyfrogram, tag (16 B). Narzut wyniósłby 28 B zamiast obecnych 32 B tagu HMAC, więc pojemność by nie spadła. Klucz szyfrowania i ziarno pozycji warto wtedy wyprowadzać z jednego hasła funkcją wyprowadzania klucza (np. scrypt, a z niego HKDF), bo dziś ziarno to zwykła liczba (2026), a nie klucz kryptograficzny. Szyfrowanie nie zmieniłoby wyników eksperymentu: w pomiarach i tak osadzamy bity losowe, a o odporności decyduje kanał, nie treść. Zmieniłoby za to sytuację, w której ktoś pozna metodę i ziarno.
- **Zapisanie liczby powtórzeń R w nagłówku.** Dziś R nie jest przesyłane. Odbiorca wylicza je z długości ramki podanej w nagłówku i wielkości nośnika (tryb automatyczny: największe nieparzyste R, przy którym ramka się mieści), a jeśli nadawca wybrał R ręcznie (`--repeat`), odbiorca musi znać tę samą wartość z innego źródła - inaczej treść zostanie odczytana z błędnych pozycji i HMAC ją odrzuci. Wystarczyłby jeden dodatkowy bajt w nagłówku, który ma już silną ochronę (51 kopii); koszt to 8 x 51 = 408 bloków, ok. 0,5% nośnika 50 klatek CIF. **Co istotne - nadawca mógłby wtedy dobierać R do spodziewanego kanału (np. z modelu dwumianowego) zamiast zawsze wypełniać cały nośnik.** Mniejsze wypełnienie to mniej zmienionych bloków, czyli słabszy ślad dla detektora (TPR rośnie z zajętością) i mniejszy przyrost rozmiaru pliku. Dodanie tego parametru do nagłówka nie zmieniłoby jednak znacznie rezultatów eksperymentów (bo pomiary nie polegają na zawartości nagłówka).

## 9. Oprogramowanie

Instalacja i parametry zostały opisane w [README.md](README.md).
Eksperyment odtwarza się w czterech krokach:
1. `python wybor_parametrow.py` (parametry zapisane w `stegvid/parametry.py`);
2. `python weryfikacja_bazy.py`;
3. `python experiment.py`;
4. `python plots.py`.

Dodatkowe eksperymenty: `python ramka.py`, `python detektor.py` oraz walidacja na prawdziwych nagraniach: `python pobierz_nagrania.py`, `experiment.py --clips ...` i `python walidacja.py`, porównanie przy równej widoczności: `python widocznosc.py`, eksperymenty dodatkowe: `python minimalna_delta.py` i `python dcqim.py`. Podgląd klipów i wideo porównawcze tworzy `python podglad.py`.

Kontrola poprawności: `python testy.py` uruchamia testy kontraktowe wszystkich warstw systemu, w tym przypadki brzegowe ramki i funkcje detektora.

## 10. Źródła

Odnośniki do dokumentacji i publikacji.

1. B. Chen, G. W. Wornell, "Quantization index modulation: A class of provably good methods for digital watermarking and information embedding", IEEE Transactions on Information Theory 47(4), 2001. https://sia.mit.edu/wp-content/uploads/2015/04/2001-chen-wornell-it.pdf
2. C. Cachin, "An Information-Theoretic Model for Steganography", 2004. https://www.cachin.com/cc/papers/stego.pdf
3. R. J. Anderson, F. A. P. Petitcolas, "On the Limits of Steganography", IEEE JSAC 16(4), 1998. https://www.petitcolas.net/fabien/publications/jsac98-limsteg.pdf
4. W. Bender, D. Gruhl, N. Morimoto, A. Lu, "Techniques for Data Hiding", IBM Systems Journal, 1996. https://research.ibm.com/publications/techniques-for-data-hiding
5. Z. Wang, A. C. Bovik, H. R. Sheikh, E. P. Simoncelli, "Image Quality Assessment: From Error Visibility to Structural Similarity", IEEE Transactions on Image Processing 13(4), 2004. https://ece.uwaterloo.ca/~z70wang/publications/ssim.pdf
6. ITU-T H.264, "Advanced video coding for generic audiovisual services". https://www.itu.int/rec/T-REC-H.264
7. ITU-R BT.601-7, kodowanie składowych Y, Cb, Cr. https://www.itu.int/rec/R-REC-BT.601-7-201103-I/en
8. ITU-T T.81 (JPEG), blokowa DCT i kwantyzacja. https://www.w3.org/Graphics/JPEG/itu-t81.pdf
9. H. Krawczyk, M. Bellare, R. Canetti, "HMAC: Keyed-Hashing for Message Authentication", RFC 2104, 1997. https://www.rfc-editor.org/rfc/rfc2104.html
10. Y. Nir, A. Langley, "ChaCha20 and Poly1305 for IETF Protocols" (AEAD), RFC 8439, 2018. https://www.rfc-editor.org/rfc/rfc8439.html
11. F. A. P. Petitcolas, R. J. Anderson, M. G. Kuhn, "Attacks on Copyright Marking Systems", Information Hiding 1998. https://www.cl.cam.ac.uk/archive/rja14/Papers/ih98-attacks.pdf
12. J. Fridrich, J. Kodovsky, "Rich Models for Steganalysis of Digital Images", IEEE TIFS, 2012. https://ws.binghamton.edu/fridrich/Research/TIFS2012-SRM.pdf
13. A. Westfeld, A. Pfitzmann, "Attacks on Steganographic Systems", Information Hiding 1999, LNCS 1768. https://www2.htw-dresden.de/~westfeld/publikationen/ihw99.pdf
14. F. Y. Shih, "Digital Watermarking and Steganography: Fundamentals and Techniques", 2nd ed., CRC Press, 2017.
15. I. J. Cox, M. L. Miller, J. A. Bloom, J. Fridrich, T. Kalker, "Digital Watermarking and Steganography", 2nd ed., Morgan Kaufmann, 2008.
16. Dokumentacja FFmpeg: generatory obrazu lavfi https://ffmpeg.org/ffmpeg-filters.html#Video-Sources
  oraz koder libx264 i parametr CRF https://trac.ffmpeg.org/wiki/Encode/H.264
17. Dokumentacja SciPy, funkcja `scipy.fft.dctn` (DCT-II, normalizacja ortonormalna). https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.dctn.html
18. Pakiet imageio-ffmpeg (dołączona binarka ffmpeg). https://github.com/imageio/imageio-ffmpeg
19. Xiph.org Video Test Media (kolekcja "derf"): standardowe sekwencje testowe akiyo, foreman, mobile, bus w rozdzielczości CIF. https://media.xiph.org/video/derf/