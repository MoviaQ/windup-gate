# 01. Selektywna predykcja, abstencja, conformal

## Po co ten plik

`Policy` w Gate podejmuje dokładnie decyzję „przyjąć predykcję czy oddać dalej”.
To w literaturze nazywa się *selective classification* albo *reject option*.
Ten plik zbiera teorię, która mówi, jak taką decyzję mierzyć i kiedy jej ufać.

## Pojęcia

- **Selektywny klasyfikator**: para (model, reguła selekcji). Reguła zwraca
  `accept` albo `reject` dla każdego wejścia.
- **Coverage (pokrycie)**: udział wejść przyjętych, `n_accepted / n`.
- **Selective risk (ryzyko selektywne)**: błąd wśród przyjętych. To nie to samo
  co zwykłe accuracy: można mieć 100% poprawności przy coverage 2%.
- **Krzywa ryzyko/pokrycie (risk-coverage)**: dla każdego progu rysujemy
  (coverage, błąd przyjętych). Jest lepsza niż jedna liczba, bo pokazuje cały
  kompromis. Pole pod krzywą (AURC) pozwala porównać selektory **tylko na tym
  samym zbiorze i podziale**; między zbiorami o różnej trudności AURC nie jest
  porównywalne. Raportuj krzywą z przedziałem ufności i „excess AURC” względem
  losowego albo najlepszego selektora, nie sam poziom.
- **Reject ambiguity vs reject novelty**: odrzucenie z powodu niejasności
  (wiele klas podobnych) to inny problem niż odrzucenie z powodu nieznanej klasy
  (OOD). Klasyczny survey rozróżnia te dwa powody.
- **Conformal prediction**: zamiast jednej etykiety zwraca zbiór etykiet z
  gwarancją pokrycia przy założeniu wymienialności (exchangeability) danych.
  **Conformal risk control** rozszerza to na dowolną monotoniczną stratę, np.
  oczekiwany błąd wśród przyjętych predykcji.

## Papiery

### 1. Machine Learning with a Reject Option: A Survey
Hendrickx i in., *Machine Learning* (2024), arXiv 2107.11277.
Link: https://arxiv.org/abs/2107.11277
- Co daje: porządkuje całe pole: powody odrzucenia (niejasność vs nowość), rodzaje
  kosztów, metody i metryki.
- Dla nas: ramy pojęciowe do `Policy`. Pokazuje, że `min_score` + `margin` to
  jeden z prostych selektorów, a nie definicja problemu.
- Ostrożnie: survey, nie dowód działania na naszych danych.

### 2. On Optimum Recognition Error and Reject Tradeoff
C. K. Chow, *IEEE Transactions on Information Theory* (1970).
- Co daje: klasyczny wynik: przy znanych prawdopodobieństwach a posteriori
  optymalna reguła odrzucenia opiera się na maksymalnym prawdopodobieństwie.
- Dla nas: uzasadnia, czemu próg na score jest naturalnym pierwszym wyborem.
  Nie uzasadnia, że nasze score jest prawdziwym prawdopodobieństwem.
- Uwaga: nie podano linku, bo nie był sprawdzany w tej sesji; szukaj po tytule.

### 3. Selective Classification for Deep Neural Networks
Y. Geifman, R. El-Yaniv, NeurIPS 2017, arXiv 1705.08500.
Link: https://arxiv.org/abs/1705.08500
- Co daje: praktyczna metoda budowy selektywnego klasyfikatora i analiza
  risk-coverage dla sieci.
- Dla nas: wzór na raport: krzywa, AURC, liczebność przyjętych i błędy,
  a nie pojedynczy punkt.

### 4. SelectiveNet: A Deep Neural Network with an Integrated Reject Option
Y. Geifman, R. El-Yaniv, ICML 2019, arXiv 1901.09192.
Link: https://arxiv.org/abs/1901.09192
- Co daje: trening sieci z wbudowaną głowicą odrzucenia i ograniczeniem na
  pokrycie.
- Dla nas: pokazuje, że odrzucenie można optymalizować razem z klasyfikacją.
  My na razie mamy odrzucenie jako osobną regułę po modelu; to prostsze i
  łatwiejsze do wyjaśnienia. Nie trzeba tego zmieniać.

### 5. A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification
A. N. Angelopoulos, S. Bates, arXiv 2107.07511 (monografia 2023).
Link: https://arxiv.org/abs/2107.07511
- Co daje: przystępne wprowadzenie: wymienialność, split conformal, koszyki
  predykcji, gwarancje i ich ograniczenia.
- Dla nas: jeśli kiedyś będziemy chcieli gwarancji, a nie tylko progu, to jest
  punkt startu. Gwarancja jest „z prawdopodobieństwem 1−α po losowaniu danych
  kalibracyjnych”, a nie „ten konkretny przykład jest poprawny”.
- Ostrożnie: przy 50 przykładach kalibracyjnych α musi być duże, inaczej zbiór
  predykcji będzie ogromny.

### 6. Conformal Risk Control
A. N. Angelopoulos, S. Bates, A. Fisch, L. Lei, T. Schuster, arXiv 2208.02814 (2022).
Link: https://arxiv.org/abs/2208.02814
- Co daje: kontrola oczekiwanej straty, np. odsetka błędów wśród przyjętych
  predykcji, przy monotonicznym parametrze progowym.
- Dla nas: to najbardziej pasująca teoria do `Policy`: wybierz docelowy błąd
  selektywny λ (np. 0,05) i poziom ufności 1 − δ, a potem wyznacz próg na
  zbiorze kalibracyjnym.
- Ostrożnie: wymaga danych wymienialnych i osobnego zbioru kalibracyjnego.
  Nasze syntetyczne dane nie są próbą z rozkładu użytkowników.

### 7. Conformal Prediction for Natural Language Processing: A Survey
M. Campos i in., *TACL* (2024).
Link: https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00715/125278/
- Co daje: przegląd zastosowań w NLP, w tym klasyfikacja i zadania dialogowe.
- Dla nas: pokazuje typowe praktyki raportowania i pułapki (koszyki zbyt duże,
  wymienialność naruszona przez duplikaty/parafrazy).
- Ostrożnie: to survey; nie daje gotowego przepisu na naszą politykę.

### 8. Consistent Estimators for Learning to Defer to an Expert
H. Mozannar, D. Sontag, ICML 2020, arXiv 2006.01862.
Link: https://arxiv.org/abs/2006.01862
- Co daje: formalizuje „model decyduje, czy sam przewidzieć, czy oddać
  ekspertowi” i podaje spójne funkcje straty.
- Dla nas: to matematyczny opis tego, co robi Gate: mały model + ekspert (LLM).
  Pokazuje, że odrzucenie powinno zależeć od jakości eksperta i kosztu, a nie
  tylko od pewności modelu.
- Ostrożnie: wymaga modelu eksperta w danych treningowych. My go nie mamy.

## Co to znaczy dla WindUp Gate

1. Obecny `fallback` to `reject`, a `assist`/`local` to `accept`. To dobra
   architektura, ale raport liczy tylko jeden punkt progu.
2. Zamiast dobierać `min_score` i `margin` na siatce i raportować najlepszy punkt,
   policz krzywą ryzyko/pokrycie i podaj liczebności.
3. Docelowo: wyznacz próg przez conformal risk control na osobnym zbiorze
   kalibracyjnym. To daje jawną gwarancję w granicach założeń, a nie „wygląda dobrze”.
4. Odróżniaj odrzucenie z niejasności od odrzucenia z powodu nowej intencji.
   Pierwsze danych dostarcza rozkład klas, drugie wymaga OOD.

## Propozycja małego eksperymentu (bez zmian w aplikacji)

Cel: policzyć selektywne ryzyko uczciwie, bez dobierania progu na tym samym
zbiorze, na którym go oceniamy.

1. **Cross-fitting na `train`** (150 przykładów, 75 grup): 5-fold GroupKFold po
   `group_id`. Każdy przykład dostaje score i margin z modelu, który go nie
   widział. To daje 150 out-of-fold predykcji do kalibracji.
   To jest **przybliżenie** (cross-conformal), nie dokładna gwarancja: OOF score
   pochodzą z modeli trenowanych na 80% danych, a próg stosujesz potem do modelu
   na 100%. Dokładna gwarancja wymaga osobnego zbioru kalibracyjnego ocenianego
   tym samym modelem. Alternatywy o lepszych własnościach: CV+ i jackknife+
   (Barber, Candès, Ramdas, Tibshirani, *Annals of Statistics* 2021).
2. **Selektory**: maksymalny score, margin, entropia, energia (jeśli dostępna).
3. **Krzywa ryzyko/pokrycie** na out-of-fold, AURC i excess AURC względem
   losowego selektora. Tylko w obrębie tego zbioru.
4. **Próg**: conformal risk control z celem selektywnego błędu **λ = 0,05**
   i poziomem ufności **1 − δ = 0,8** (czyli δ = 0,2). To nie jest α z klasycznej
   conformal prediction: λ jest celem straty, δ prawdopodobieństwem jej
   przekroczenia.
5. **Sprawdzenie założeń**: brak grup między foldami; porównaj rozkład score
   out-of-fold i walidacyjny (np. test KS). To tylko sanity check: brak różnicy
   nie dowodzi wymienialności (test ma własną moc), a różnica ją podważa.
   Zapisz, czego test nie sprawdza.
6. **Zamroź próg i oceń na `validation`** (50 przykładów, 25 grup): coverage,
   liczba przyjętych, błędy i przedział Wilsona. To nadal eksploracja, bo
   walidacja była użyta w WG-010.
7. **Finalna liczba**: dopiero na `test`, raz, po zamrożeniu protokołu.

Oczekiwanie: przy 150 out-of-fold przykładach i λ = 0,05 próg nadal będzie
ostrożny, a coverage niski. To nie wada metody, to uczciwa informacja o braku
danych i o tym, że 5% błędu przy wysokiej ufności wymaga większej próbki.
Nie dziel walidacji na połówki na poziomie przykładów: 50 przykładów to 25 grup
po 2 parafrazy, więc podział musi być na grupach (12/13 grup, ~24/26 przykładów).
To za mało, żeby cokolwiek rozstrzygnąć.

## Pytania otwarte

- Czy `margin` wnosi coś ponad maksymalny score na naszych danych?
- Czy OOD da się wykryć tanio z samego score (entropia, energia), czy potrzebny
  jest osobny model?
- Jak raportować `other`: jako klasę, czy jako sygnał do odrzucenia?
