# Redundancja czasowa a odporność steganografii w wideo na kompresję H.264

**Raport techniczny - mini-projekt na przedmiot Cyfrowe znaki wodne i steganografia**
Zespół: Kamil Pustelnik, Adam Pliszka. Listopad 2026.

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

