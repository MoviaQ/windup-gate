# 02. Kalibracja, niepewność i OOD

## Po co ten plik

`Prediction.score` w Gate jest opisane jako „niekalibrowana estymata
prawdopodobieństwa”. WG-010 skalibrował część modeli. Ten plik wyjaśnia, co
kalibracja daje, czego nie daje i jak o niej raportować bez przeceniania.

## Pojęcia

- **Kalibracja**: jeśli model mówi 0,8, to wśród takich przypadków około 80% ma
  być poprawnych. To własność statystyczna rozkładu, nie gwarancja dla jednego
  przykładu.
- **ECE** (expected calibration error): średnia różnica między pewnością a
  trafnością, liczona w koszykach. Silnie zależy od liczby koszyków i wielkości
  próby.
- **Brier score** i **log loss**: właściwe funkcje oceny (proper scoring rules).
  Karzą zarówno złą pewność, jak i zły rozkład prawdopodobieństw. Mniej podatne
  na manipulację niż accuracy.
- **Reliability diagram**: tabela koszyków: średnia pewność vs trafność.
- **OOD** (out-of-distribution): wejście z innego rozkładu niż treningowy. W
  intencjach: nowa intencja, nieznany język, zupełnie inny typ zadania.
- **Aleatoric vs epistemic**: szum nieusuwalny vs brak wiedzy modelu. Kalibracja
  i ensembles dotyczą głównie drugiego.

## Papiery

### 1. On Calibration of Modern Neural Networks
C. Guo, G. Pleiss, Y. Sun, K. Q. Weinberger, ICML 2017, arXiv 1706.04599.
Link: https://arxiv.org/abs/1706.04599
- Co daje: pokazuje, że współczesne sieci bywają źle skalibrowane, i porównuje
  metody kalibracji, w tym isotonic i temperature scaling. Sigmoid/Platt to
  klasyczna metoda binarna, do której nasz OVR się odwołuje.
- Dla nas: temperatura jest prostym baseline'em dla klasyfikatora wieloklasowego.
  Nasz sigmoid na OVR to inny wariant; warto porównać, a nie założyć, że jeden jest
  lepszy.
- Ostrożnie: to sieci neuronowe na dużych danych; nasz TF-IDF + logreg ma inną
  charakterystykę.

### 2. Strictly Proper Scoring Rules, Prediction, and Estimation
T. Gneiting, A. E. Raftery, *JASA* (2007).
Link: https://www.tandfonline.com/doi/abs/10.1198/016214506000001437
- Co daje: teoria właściwych funkcji oceny i tego, kiedy są strictly proper.
- Dla nas: uzasadnia raportowanie Brier/log loss obok ECE. Jeśli wybieramy jedną
  liczbę do porównania kalibracji, to właściwa funkcja oceny, nie ECE z jednym
  podziałem na koszyki.

### 3. Revisiting the Calibration of Modern Neural Networks
M. Minderer i in., NeurIPS 2021.
- Co daje: pokazuje, że obraz „sieci są źle skalibrowane” zależy od zadania,
  architektury i sposobu pomiaru; dokładność i kalibracja zmieniają się razem.
- Dla nas: nie traktuj ECE z jednego przebiegu jako trwałej własności modelu.
- Uwaga: brak sprawdzonego linku w tej sesji; szukaj po tytule.

### 4. Evaluating Model Calibration in Classification
J. Vaicenavicius i in., AISTATS 2019.
- Co daje: analizuje, jak estymatory ECE się mylą i jak to ograniczyć.
- Dla nas: przy 50 przykładach ECE jest bardzo zaszumione. Podaj liczebność
  koszyków i przedział ufności albo nie porównuj ECE między wariantami.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 5. Beyond Sigmoids: How to Obtain Well-Calibrated Probabilities from Binary Classifiers with Beta Calibration
M. Kull, M. Perello-Nieto, M. Kängsepp, T. Silva Filho, H. Song, P. Flach,
*Electronic Journal of Statistics* (2019).
- Co daje: beta calibration jako elastyczna alternatywa dla sigmoidu.
- Dla nas: ewentualny wariant, jeśli sigmoid na OVR okaże się zbyt sztywny.
  Najpierw porównanie na osobnych danych, potem decyzja.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 6. A Survey of Uncertainty in Deep Neural Networks
J. Gawlikowski i in., *Artificial Intelligence Review* (2023), arXiv 2107.03342.
Link: https://arxiv.org/abs/2107.03342
- Co daje: mapę metod: Bayesian, ensembles, MC dropout, evidential, OOD,
  metryki i wyzwania.
- Dla nas: słownik pojęć i lista pytań, zanim wybierzemy następny eksperyment
  z niepewnością.
- Ostrożnie: większość metod jest droga albo wymaga danych, których nie mamy.

### 7. Deep Ensembles: A Loss Landscape Perspective
S. Fort, H. Hu, B. Lakshminarayanan, arXiv 1912.02757 (2019).
Link: https://arxiv.org/abs/1912.02757
- Co daje: dlaczego ensembles dają lepszą niepewność: różne rozwiązania w
  przestrzeni funkcji.
- Dla nas: jeśli kiedyś będziemy mieli więcej danych, ensemble trzech prostych
  modeli może być tanim sposobem na lepszy OOD i kalibrację niż jeden model.
- Ostrożnie: koszt razy trzy; na 150 przykładach nie ma gwarancji poprawy.

### 8. A Baseline for Detecting Misclassified and Out-of-Distribution Examples in Neural Networks
D. Hendrycks, K. Gimpel, ICLR 2017.
- Co daje: prosty baseline: maksymalne softmax, entropia, itd. do wykrywania
  błędów i OOD.
- Dla nas: to jest pierwszy eksperyment OOD, który powinniśmy zrobić, zanim
  dodamy cokolwiek złożonego.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 9. A Survey on Out-of-Distribution Detection in NLP
H. Lang i in. (2023).
Link: https://par.nsf.gov/servlets/purl/10526541
- Co daje: przegląd metod i metryk OOD dla tekstu, z intencjami jako częstym
  zastosowaniem.
- Dla nas: pokazuje, że AUROC/AUPRC i jakość detekcji nowych intencji to
  osobny raport niż klasyfikacja.

## Co to znaczy dla WindUp Gate

1. **Kalibracja to nie detekcja nieznanego.** Skalibrowany model nadal może dać
   0,9 dla nowej intencji, bo softmax rozkłada masę na znane klasy.
2. **ECE to nie metryka decyzyjna.** Do porównania wariantów używaj Brier/log
   loss z przedziałami, a ECE pokazuj jako ilustrację z liczebnościami.
   Przy `n=50` przedział Wilsona dla accuracy 0,8 ma szerokość ~22 pp (plik 03,
   sekcja o mocy), więc ECE z 10 koszyków jest jeszcze bardziej zaszumione.
3. **Kalibruj na danych, których nie widział model, ale nie na tych samych, na
   których wybierasz próg.** Inaczej dostajesz znów optymistyczny wynik.
4. **Po kalibracji progi trzeba wyznaczyć od nowa.** Score się zmienia.
5. **Dla `other`: raportuj AUROC/AUPRC detekcji OOD** (max score, entropia,
   energia), a nie tylko accuracy pięciu klas. Przy rzadkiej klasie pozytywnej
   AUPRC jest ważniejsze niż samo AUROC; patrz Davis & Goadrich w pliku 03.
6. **Zapisuj `score_kind` i wersję kalibratora** przy każdym artefakcie; już to
   robimy i to dobra praktyka.

## Propozycja małego eksperymentu

Na tym samym, grupowym podziale co WG-010:

1. Porównaj: brak kalibracji, sigmoid OVR, temperature scaling, beta (jeśli
   sensowna). Dopasuj wyłącznie na `train`, oceniaj na `validation`.
2. Raportuj Brier, log loss i reliability diagram z liczebnościami koszyków.
3. Policz AUROC/AUPRC dla `other` vs nie-`other` na maksymalnym score.
4. Zapisz, czy zmiana kalibracji zmienia ranking selektorów z pliku 01.

## Pytania otwarte

- Czy `score` po kalibracji jest lepszy od `margin` do selektywnej decyzji?
- Czy OOD lepiej wykrywać z entropii, energii, czy osobnego modelu?
- Ile danych kalibracyjnych potrzebujemy, żeby próg nie był skrajnie ostrożny?
