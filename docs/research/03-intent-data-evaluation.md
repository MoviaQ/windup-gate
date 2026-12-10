# 03. Intencje, dane i uczciwa ewaluacja

## Po co ten plik

Tu są dwa pytania naraz: „czy nasza taksonomia i modele intencji są zgodne z
literaturą?” oraz „czy nasz sposób mierzenia nie przecenia wyników?”. Drugie jest
ważniejsze, bo dotyczy wszystkich eksperymentów w repo.

## Pojęcia

- **Intent classification**: przypisanie wypowiedzi/polecenia do jednej z intencji.
- **OOS (out-of-scope)**: wejście spoza znanych intencji. W CLINC150 to osobna
  klasa/przypadek, nie to samo co „inne znane zadanie”.
- **Multi-intent**: jedno wejście zawiera kilka intencji. Wymaga etykiet zbioru,
  nie jednej.
- **Few-shot**: kilka przykładów na klasę. Inna sytuacja niż pełny trening.
- **Grouped split**: parafrazy i warianty tej samej rodziny trafiają do jednego
  podziału. Bez tego test mierzy zapamiętywanie.
- **Leakage**: informacja z testu (albo jej bliski wariant) przenika do treningu
  lub decyzji projektowych.
- **Macro-F1 / micro-F1**: macro traktuje każdą klasę równo, micro liczy wszystkie
  przykłady łącznie (dla jednej etykiety micro-F1 ≈ accuracy).
- **Przedział Wilsona / bootstrap**: sposoby pokazania niepewności oszacowania
  przy małej próbie.

## A. Benchmarki i metody

### 1. An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction
S. Larson i in., EMNLP-IJCNLP 2019, arXiv 1909.02027.
Link: https://arxiv.org/abs/1909.02027
- Co daje: CLINC150: 150 intencji w 10 domenach + osobne przykłady OOS.
- Dla nas: wzorzec, że „nieznane” jest osobnym zjawiskiem od „znanej intencji”.
  Nasze `other` obecnie to miesza.
- Ostrożnie: dane po angielsku i z innej domeny; nie są bezpośrednio zastępstwem
  polskich poleceń.

### 2. MASSIVE: A 1M-Example Multilingual NLU Dataset with 51 Languages
J. FitzGerald i in., arXiv 2204.08582 (ACL 2023).
Link: https://arxiv.org/abs/2204.08582
- Co daje: równoległe wypowiedzi w 51 językach, 60 intencji, sloty.
- Dla nas: najlepsze publiczne źródło do sprawdzenia, czy drugi język w ogóle
  działa, i do porównania polskiego z innymi językami na tym samym zadaniu.
- Ostrożnie: domena wirtualnego asystenta, nie nasze pięć intencji.

### 3. CLI-related benchmarks: Banking77, HWU64, Snips
P. Casanueva i in. (Banking77, 2020), X. Liu i in. (HWU64, 2019),
A. Coucke i in. (Snips, arXiv 1805.10190).
- Co daje: standardowe zbiory intencji o różnej liczbie klas i domen.
- Dla nas: punkt odniesienia dla metod few-shot i OOD, jeśli będziemy porównywać
  z literaturą.
- Ostrożnie: brak linków do dwóch pierwszych w tej sesji; szukaj po tytule.
  Snips: https://arxiv.org/abs/1805.10190

### 4. A Survey of Intent Classification and Slot-Filling Datasets for Task-Oriented Dialog
S. Larson i in., arXiv 2207.13211.
Link: https://arxiv.org/abs/2207.13211
- Co daje: katalog zbiorów i ich ograniczeń.
- Dla nas: zanim dodamy nowy zbiór, sprawdź, czy już nie ma lepszego.

### 5. Efficient Few-Shot Learning Without Prompts (SetFit)
L. Tunstall i in., arXiv 2209.11055.
Link: https://arxiv.org/abs/2209.11055
- Co daje: fine-tuning encodera na parach zdań + lekka głowica; w paperze
  deklaruje przewagę nad kilkoma metodami few-shot.
- Dla nas: to jest metoda, którą WG-013 w rzeczywistości zasugerował, ale
  nie wykonał (u nas był zamrożony encoder + logreg). Jeśli wracamy do
  embeddingów, to najpierw prawdziwy SetFit.
- Ostrożnie: wymaga więcej zależności i czasu; wynik zależy od encodera i liczby
  przykładów.

### 6. Bag of Tricks for Efficient Text Classification
A. Joulin, E. Grave, P. Bojanowski, T. Mikolov, arXiv 1607.01759.
Link: https://arxiv.org/abs/1607.01759
- Co daje: prosty liniowy klasyfikator tekstu jest szybki i często blisko
  mocniejszych modeli na klasyfikacji.
- Dla nas: uzasadnia, czemu TF-IDF + logreg to nie „zabawka”, tylko uczciwy
  baseline; nie ma powodu przepraszać za niego.

### 7. Benchmarking Zero-shot Text Classification: Datasets, Evaluation and Entailment Approach
W. Yin, J. Hay, D. Roth, EMNLP-IJCNLP 2019, arXiv 1909.00161.
Link: https://arxiv.org/abs/1909.00161
- Co daje: zero-shot klasyfikacja jako zadanie NLI (czy opis etykiety wynika z
  tekstu).
- Dla nas: opcja, gdy pojawi się nowa intencja bez danych. Nie jest to jednak
  wykonanie zadania i nie daje pewności.

### 8. Few-shot Learning for Multi-label Intent Detection
Y. Hou i in., AAAI 2020, arXiv 2010.05256.
Link: https://arxiv.org/abs/2010.05256
- Co daje: formalizuje multi-label intent detection w few-shot.
- Dla nas: bezpośrednie wsparcie dla WG-014; zwróć uwagę na metryki i na to,
  że etykiety mogą współwystępować.

### 9. Multi-ConvFit (multi-label intent detection)
EMNLP 2022.
Link: https://aclanthology.org/anthology-files/pdf/emnlp/2022.emnlp-main.512.pdf
- Co daje: jedna z metod reprezentacji dla wielu intencji.
- Dla nas: punkt odniesienia, jeśli multi-label wejdzie do implementacji.

### 10. Open Intent Discovery through Unsupervised Semantic Clustering and Dependency Parsing
P. Liu i in., arXiv 2104.12114.
Link: https://arxiv.org/abs/2104.12114
- Co daje: jak odkrywać nowe intencje bez etykiet.
- Dla nas: droga do wykrywania nowych intencji w praktyce, gdy pojawią się
  prawdziwe dane; na razie tylko kontekst.

### 11. Energy-based Unknown Intent Detection with Data Manipulation
Y. Ouyang i in., Findings ACL 2021, arXiv 2107.12542.
Link: https://arxiv.org/abs/2107.12542
- Co daje: energia jako sygnał OOD dla intencji.
- Dla nas: konkretny tani baseline do porównania z maksymalnym score/entropią.

### 12. Learning Discriminative Representations and Decision Boundaries for Open Intent Detection
H. Zhang i in., *IEEE/ACM TASLP* (2023).
Link: https://hanleizhang.github.io/files/TASLP23-DA-ADB/DA-ADB.pdf
- Co daje: reprezentacje + granice decyzyjne dla wykrywania nieznanych intencji.
- Dla nas: przykład bardziej złożonej metody; sensowna dopiero, gdy prosty
  baseline OOD okaże się niewystarczający.

## B. Dane, etykiety i statystyka

### 13. Pervasive Label Errors in Test Sets Destabilize Machine Learning Benchmarks
C. G. Northcutt, A. Athalye, J. Mueller, NeurIPS Datasets & Benchmarks 2021,
arXiv 2103.14749.
Link: https://arxiv.org/abs/2103.14749
- Co daje: w 10 popularnych zbiorach testowych znalazł błędy etykiet; ich
  poprawienie zmienia rankingi modeli.
- Dla nas: nasze etykiety też wymagają przeglądu, a test nie jest „święty” tylko
  dlatego, że jest testem. Najpierw jednak przegląd, potem zamrożenie.

### 14. Leakage and the Reproducibility Crisis in Machine-Learning-Based Science
S. Kapoor, A. Narayanan, *Patterns* (2023).
Link: https://www.cell.com/patterns/fulltext/S2666-3899(23)00159-9
- Co daje: katalog typów leakage, m.in. przeciek grup/parafraz i dostrajanie na
  zbiorze ocenianym.
- Dla nas: lista kontrolna przed kolejnym raportem. Nasze grupowanie i odłożony
  `test` to dobre praktyki; dobieranie progów na walidacji i ocenianie na tej
  samej walidacji jest właśnie ryzykiem „tuning on test-like data”.

### 15. Synthetic Data Generation with Large Language Models for Text Classification: Potential and Limitations
Z. Li i in., EMNLP 2023.
Link: https://aclanthology.org/2023.emnlp-main.647/
- Co daje: bada, kiedy syntetyczne dane pomagają, a kiedy nie; wskazuje na
  znaczenie jakości, różnorodności i zgodności z rozkładem.
- Dla nas: uzasadnia, dlaczego „250 syntetycznych przykładów” nie rozwiązuje
  problemu danych, i dlaczego przegląd człowieka jest nadal potrzebny.

### 16. ChatGPT Outperforms Crowd Workers for Text-Annotation Tasks
F. Gilardi, M. Alizadeh, M. Kubli, *PNAS* (2023), arXiv 2303.15056.
Link: https://arxiv.org/abs/2303.15056
- Co daje: w czterech zadaniach adnotacyjnych ChatGPT był dokładniejszy niż
  crowdworkers według autorów.
- Dla nas: LLM może wspierać etykietowanie, ale: (a) to nie ten sam rozkład co
  nasi użytkownicy, (b) trzeba audytu człowieka na próbce, (c) etykiety z LLM
  mają własne uprzedzenia.

### 17. Datasheets for Datasets
T. Gebru i in., arXiv 1803.09010.
Link: https://arxiv.org/abs/1803.09010
- Co daje: standard opisu pochodzenia, procesu, wartości i ograniczeń danych.
- Dla nas: karta danych już istnieje; datasheet to dobry wzorzec, żeby jej nie
  skracać do samych liczności.

### 18. Model Cards for Model Reporting
M. Mitchell i in., FAT* 2019, arXiv 1810.03993.
Link: https://arxiv.org/abs/1810.03993
- Co daje: standard raportowania modelu: przeznaczenie, metryki per grupa,
  ograniczenia.
- Dla nas: raport modelu powinien zawierać nie tylko macro-F1, ale też zachowanie
  przy `other`, OOD, języku i małych próbach.

### 19. Statistical Comparisons of Classifiers over Multiple Data Sets
J. Demšar, *JMLR* 7 (2006).
Link: https://jmlr.org/papers/v7/demsar06a.html
- Co daje: dlaczego porównywanie średnich accuracy może mylić i jakich testów
  nieparametrycznych używać.
- Dla nas: przy jednym zbiorze i 50 przykładach najlepszy jest test parami
  (McNemar) albo bootstrap przedziału różnicy. Nie ogłaszaj rankingu na
  podstawie samej różnicy 0,02.

### 20. Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms
T. Dietterich, *Neural Computation* (1998).
- Co daje: analiza testów istotności dla klasyfikatorów (m.in. McNemar).
- Dla nas: uzasadnienie, czemu McNemar na wspólnych przykładach jest lepszy niż
  porównanie dwóch niezależnych proporcji.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 21. On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation
G. C. Cawley, N. L. C. Talbot, *JMLR* 11 (2010).
Link: https://jmlr.org/papers/v11/cawley10a.html
- Co daje: dobór hiperparametrów (a więc i progów) jest częścią uczenia; wynik
  najlepszego wariantu jest optymistycznie obciążony, czasem tak samo mocno jak
  różnice między modelami.
- Dla nas: to formalne uzasadnienie, czemu WG-010 nie jest niezależną oceną.
  Próg wybrany na walidacji jest „wytrenowanym parametrem”, nie obserwacją.
- Ostrożnie: autorzy pokazują też, że nie zawsze potrzebna jest pełna zagnieżdżona
  procedura; zależy od wariancji kryterium wyboru. Przy 50 przykładach wariancja
  jest duża, więc ostrożność jest uzasadniona.

### 22. Nested Cross-Validation When Selecting Classifiers Is Overzealous for Most Practical Applications
J. Wainer, G. Cawley (2021).
- Co daje: krytykę automatycznego stosowania zagnieżdżonej walidacji.
- Dla nas: równowaga: nie dokładaj zagnieżdżonej procedury wszędzie, ale przy
  wyborze progów na małej walidacji ona naprawdę coś zmienia.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 23. The Relationship Between Precision-Recall and ROC Curves
J. Davis, M. Goadrich, ICML 2006.
Link: https://ftp.cs.wisc.edu/machine-learning/shavlik-group/davis.icml06.pdf
- Co daje: kiedy krzywa precision-recall jest bardziej informacyjna niż ROC
  (silna niezrównoważoność klas).
- Dla nas: przy OOD `other` vs reszta klasa pozytywna jest rzadka; AUPRC jest
  wtedy uczciwsze niż samo AUROC.

### 24. Counting on Consensus: Selecting the Right Inter-annotator Agreement Metric for NLP Annotation and Evaluation
arXiv 2603.06865 (2026).
Link: https://arxiv.org/html/2603.06865v2
- Co daje: porównanie kappa/alpha i tego, kiedy która miara jest sensowna.
- Dla nas: przy przeglądzie etykiet nie wystarczy „Maciej obejrzał”. Warto
  podwójnie oznaczyć próbkę ( człowiek + człowiek albo człowiek + agent) i podać
  zgodność. Klasyka: Cohen’s kappa dla dwóch annotatorów, Krippendorff’s alpha
  przy wielu annotatorach lub brakach.
- Ostrożnie: wysoka zgodność nie znaczy, że etykiety są poprawne; znaczy, że
  proces jest spójny.

### 25. Active Learning Literature Survey
B. Settles (2009).
Link: https://research.cs.wisc.edu/techreports/2009/TR1648.pdf
- Co daje: przegląd strategii aktywnego uczenia, w tym uncertainty sampling.
- Dla nas: sposób na tanie zdobycie etykiet: pytać o przykłady, które model
  najbardziej myli, zamiast pisać kolejne losowe syntetyczne zdania.

### 26. Learning from Noisy Labels with Deep Neural Networks: A Survey
H. Song i in., arXiv 2007.08199.
Link: https://arxiv.org/abs/2007.08199
- Co daje: taksonomia szumu etykiet i metod odpornych.
- Dla nas: błędy etykiet w małym zbiorze mogą być większym problemem niż słaby
  model; proste filtrowanie/cross-check może pomóc.

## C. Protokół przeglądu etykiet (konkret)

1. **Nowa wersja**: `data/curated-v2/`, nie edycja `curated` w miejscu. Zmiana
   etykiet unieważnia fingerprinty i raporty z WG-007/010/013.
2. **Wytyczne**: definicje klas z taksonomii, przykłady graniczne, zasada dla
   `other` (po rozdzieleniu na podtypy).
3. **Podwójne etykietowanie próbki**: min. 20% i min. 60 przykładów, wszystkie
   klasy. Druga osoba nie widzi pierwszej etykiety.
4. **Miara zgodności**: Cohen’s kappa dla dwóch annotatorów; Krippendorff’s
   alpha przy wielu annotatorach albo brakach. Raport per klasa + lista sporów.
5. **Adjudykacja**: dyskusja albo trzecia etykieta; zapis decyzji.
6. **Zamrożenie**: manifest, fingerprinty, nowy podział grup, nowy `test`.
   Lista raportów do powtórzenia: WG-007, WG-010, WG-013.
7. **Karta danych**: aktualizacja datasheetu z nową wersją.

## D. Ile różnicy w ogóle widać (analiza mocy)

Policzone dla ilustracji (Wilson 95%, dokładny McNemar, n=50):

- Accuracy 0,8 przy `n=20`: przedział 0,58–0,92; `n=50`: 0,67–0,89;
  `n=100`: 0,71–0,87; `n=250`: 0,75–0,85.
- McNemar przy `n=50` i mocy 80%: z 8–20 niezgodnych par wykrywa się różnice
  accuracy rzędu 15–24 pp.
- Wniosek: obecne porównania typu 84% vs 86% nic nie rozstrzygają. Albo zbierz
  więcej danych (`n` ≥ 250–500 na ocenę), albo raportuj je jako eksplorację
  i nie wybieraj zwycięzcy.
- Dla F1 przedziały są jeszcze szersze niż dla accuracy.

To nie zastępuje pełnej analizy mocy dla konkretnego testu, ale pokazuje rząd
wielkości.

## E. Skąd wziąć niezależne dane (opcje)

- **MASSIVE po polsku**: publiczne, równoległe, 60 intencji. Mapować na nasze
  pięć klas albo mierzyć oryginalne intencje. To test transferu, nie
  reprezentatywna próba naszych użytkowników.
- **Publiczne polskie instrukcje** z otwartych modeli/korpusów: sprawdzić
  licencję i pochodzenie przed użyciem.
- **`data/private/`**: jeśli Maciej ma własne wiadomości, z anonimizacją i zgodą.
- **Nowe dane od użytkowników**: wymagają zgody, retencji i zasad; poza zakresem.
- Nie etykietuj `test` nowymi regułami. Nowa wersja danych = nowy test.

## Co to znaczy dla WindUp Gate

1. **`other` rozdzielić.** Osobno OOS, osobno historia, osobno wiele intencji.
   Inaczej OOD i „trudne zadanie” są jedną klasą i metryki tracą sens.
2. **Publiczne benchmarki jako sanity check, nie jako zamiennik.** CLINC150 OOS
   i MASSIVE (polski) pozwalają sprawdzić, czy metoda nie jest zepsuta, ale nie
   mierzą naszej domeny.
3. **Grupowanie podziałów jest dobre.** Do niego dodać deduplikację semantyczną
   (nie tylko Jaccard) przed kolejnym testem.
4. **Raportuj przedziały.** Przy 50 przykładach różnice poniżej ~15 pp mogą
   być szumem (sekcja D). Wilson dla proporcji, bootstrap dla F1, McNemar parami.
5. **Pre-register protokół.** Cel, próg, metryka, zbiór do decyzji i zbiór do
   raportu zapisane przed uruchomieniem.
6. **Nie używaj `test` do iteracji.** To już w zasadach; warto trzymać.
7. **Przegląd etykiet z miarą zgodności.** Podwójnie oznacz próbkę (np. 20%),
   podaj Cohen’s kappa albo Krippendorff’s alpha i listę sporów. To odróżnia
   „etykiety są spójne” od „jedna osoba je napisała”.
8. **Wybór progu traktuj jak trening parametru.** Jeśli chcesz niezależnej
   liczby, wybierz próg na jednym zbiorze, a raportuj na innym; albo użyj
   zagnieżdżonej procedury. To ten sam wniosek co Cawley & Talbot.

## Propozycja kolejności

1. H1 i protokół oceny (plik 00).
2. `curated-v2`: audyt etykiet z IAA + niezależne dane + nowy podział i test.
3. Podział `other` na podtypy i raport OOD: max score, entropia, energia;
   AUROC/AUPRC.
4. Minimalny baseline LLM.
5. Multi-label (WG-014), potem SetFit i kolejne modele.

## Historia rozmowy (poza obecnym zakresem)

`requires_history` sygnalizuje potrzebę kontekstu, ale Gate go nie ma. Literatura
pokazuje, że historia poprawia rozpoznanie intencji, ale zmienia kontrakt
(trzeba stanu rozmowy i decyzji, ile tur wchodzi do wejścia):
- CASA-NLU: Context-Aware Self-Attentive NLU (EMNLP-IJCNLP 2019),
  https://aclanthology.org/D19-1127/
- LARA: Linguistic-Adaptive Retrieval-Augmentation for Multi-Turn Intent
  Classification (EMNLP 2024 Industry), https://aclanthology.org/2024.emnlp-industry.82/

Wniosek: to osobne zadanie, nie „dodamy pole do promptu”. Na razie jawne
`requires_history=True` → fallback jest uczciwą decyzją.

## Pytania otwarte

- Czy `other` ma być klasą, czy sygnałem odrzucenia?
- Czy `requires_history` to etykieta, cecha, czy osobny detektor?
- Który publiczny benchmark najbliżej przypomina polskie polecenia?
