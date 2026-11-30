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

- **Kanał A jest aktywny, ale nie wrogi**. Ponowna kompresja zmienia dane, choć nikt
