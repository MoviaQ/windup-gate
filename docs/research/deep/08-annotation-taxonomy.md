# 08. Adnotacja, taksonomia i human-in-the-loop

Data: 2026-12-08. Kontekst: `docs/research/00-synthesis.md`, `docs/research/03-intent-data-evaluation.md`, `docs/taxonomy.md`, `docs/data-review.md`.
Metoda: websearch działało przy pojedynczych zapytaniach (kilka naraz dostawało HTTP 429); Firecrawl nie był używany.
Linki pochodzą wyłącznie z wyników wyszukiwania tej sesji. Liczby opisane „według abstraktu" pochodzą z abstraktu w wyniku, nie z pełnej pracy.

## A. Etykiety, hierarchia, guidelines, card sorting

### 1. Handbook of Linguistic Annotation
N. Ide, J. Pustejovsky (red.), Springer 2017. https://link.springer.com/book/10.1007/978-94-024-0881-2
Co daje / jak użyć: pełny cykl projektu adnotacji (model zjawiska → schemat → format → ocena → iteracja); użyć do struktury guidelines v2 i decyzji, czy `other` ma być hierarchią czy płaską etykietą. Zastrzeżenie: książka przeglądowa, nie konkretna metoda; wymaga czasu.

### 2. Annotation Handbook
arXiv 2310.11780, 2023. https://arxiv.org/pdf/2310.11780
Co daje / jak użyć: minimalny szablon guidelines (opis zadania, opis etykiet, przykłady) i rada, by testować je na próbce i zbierać uwagi annotatorów; bezpośrednio do `annotation-guidelines-v2`. Zastrzeżenie: ogólny podręcznik, nie o intencjach; checklisty dopasować, nie kopiować.

### 3. Designing Annotation Schemes: From Theory to Model
J. Pustejovsky, H. Bunt, A. Zaenen, w Handbook of Linguistic Annotation. https://jamespusto.com/wp-content/uploads/2018/08/AnnotationHandbookChapter2-FINAL.pdf
Co daje / jak użyć: cykl MATTER i podcykl MAMA (Model-Annotate-Model-Annotate) - schemat dojrzewa na danych; uzasadnia pilotaż 20-30 przykładów przed pełnym etykietowaniem. Zastrzeżenie: przykład TimeML, nie intencji; przenosić metodę, nie szczegóły.

### 4. Card Sorting: Uncover Users' Mental Models
Nielsen Norman Group, 2024. https://www.nngroup.com/articles/card-sorting-definition/
Co daje / jak użyć: open sort ujawnia modele myślowe, closed sort waliduje istniejące kategorie; przy przebudowie taksonomii dać 30-50 przykładów jako karty, potem zamknięty sort na pięciu etykietach. Zastrzeżenie: przy jednym uczestniku to własna organizacja, nie model użytkowników; ponad 50 kart męczy i tworzy „Misc".

## B. Zgodność annotatorów (IAA)

### 5. Inter-Coder Agreement for Computational Linguistics
R. Artstein, M. Poesio, 2008. https://aclanthology.org/J08-4004/
Co daje / jak użyć: matematyka i porównanie kappa, pi, alfa; zaleca raportować metodę, liczbę koderów, niezależność i macierz pomyłek, nie jeden współczynnik - to rama raportu IAA dla curated-v2. Zastrzeżenie: autorzy sami piszą, że interpretacja progów jest niejednoznaczna; 0,8 to ich sugestia, nie prawo.

### 6. Computing Krippendorff's Alpha-Reliability
K. Krippendorff, 2011 (lit. zaktualizowana 2013). https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf
Co daje / jak użyć: alfa przez macierz koincidencji; obsługuje wielu koderów, braki i różne skale - główna miara, gdy część przykładów ma jedną etykietę. Zastrzeżenie: własna implementacja łatwo psuje wynik; użyć sprawdzonej biblioteki.

### 7. K-Alpha Calculator
M. Marzi i in., 2024. https://pmc.ncbi.nlm.nih.gov/articles/PMC11636850/
Co daje / jak użyć: działający kalkulator alfy i szablon opisu metody; policzyć alfę dla próbki podwójnie etykietowanej i wkleić opis do raportu. Zastrzeżenie: narzędzie, nie interpretacja; próg zależy od zadania.

### 8. High agreement but low kappa: I. The problems of two paradoxes
A. Feinstein, D. Cicchetti, 1990. <https://doi.org/10.1016/0895-4356(90)90158-L>
Co daje / jak użyć: pokazuje, że kappa spada przy niezrównoważonych brzegach mimo wysokiej zgodności; przy rzadkim `other` nie raportować samej kappy - dodać zgodność surową i indeksy prevalence/bias. Zastrzeżenie: według abstraktu; przykład binarny 2x2, nie wieloklasowy.

### 9. Bias, prevalence and kappa
J. Byrt i in., 1993. <https://doi.org/10.1016/0895-4356(93)90018-V>
Co daje / jak użyć: rozkłada kappę na zgodność obserwowaną, bias i prevalence, proponuje PABAK; raportować kappa + PABAK + macierz pomyłek. Zastrzeżenie: PABAK to inna miara, nie „poprawiona prawda"; nie zastępuje kappy.

### 10. Measuring inter-rater reliability for nominal data - which coefficients and confidence intervals are appropriate?
A. Zapf, S. Castell, L. Morawietz, A. Karch, BMC Med Res Methodol 2016. https://pmc.ncbi.nlm.nih.gov/articles/PMC4974794/
Co daje / jak użyć: symulacja - asymptotyczny CI dla Fleiss K ma złe pokrycie, bootstrap dla K i alfy jest bliski nominalnemu (przy N=200); raportować alfę z bootstrapowym CI, nie sam punkt. Zastrzeżenie: N=200 to scenariusz symulacji, nie gwarancja dla 60 przykładów.

## C. Adjudykacja, gold standard, disagreement jako sygnał

### 11. Interrater Disagreement Resolution: A Systematic Procedure to Reach Consensus in Annotation Tasks
Y. Oortwijn, T. Ossenkoppele, A. Betti, HumEval 2021. https://aclanthology.org/2021.humeval-1.15/
Co daje / jak użyć: procedura: zgoda co do pojęć → niezależne etykiety → porównanie → kategoryzacja źródła sporu (luka w guidelines, różnica ekspertyzy, błąd, prawdziwa niejednoznaczność) → decyzja; gotowa rama adjudykacji. Zastrzeżenie: zakłada cel „ground truth"; przy badaniu rozkładu interpretacji może to być niewłaściwe.

### 12. Truth Is a Lie: Crowd Truth and the Seven Myths of Human Annotation
L. Aroyo, C. Welty, AI Magazine 2015. https://doi.org/10.1609/aimag.v36i1.2564
Co daje / jak użyć: argument, że jeden „gold standard" i minimalizowanie sporu myli jakość z jednomyślnością, a disagreement bywa sygnałem niejednoznaczności; użyć przy decyzji, co robić z 12 wątpliwościami z `data-review.md`. Zastrzeżenie: pozycja teoretyczna; nie daje gotowej metryki do małego zbioru.

### 13. Learning from Disagreement: A Survey
A. Uma, T. Fornaciari, D. Hovy, S. Paun, B. Plank, M. Poesio, JAIR 2021. https://jair.org/index.php/jair/article/view/12752
Co daje / jak użyć: przegląd metod uczenia z miękkich etykiet; według abstraktu przy dużych zbiorach z wieloma ocenami na przykład lepsze bywa uczenie wprost na soft labels niż na agregacie - wskazówka, by nie wyrzucać sporów, tylko je zapisywać. Zastrzeżenie: nasz zbiór jest mały; wyników nie przenosić bez replikacji.

### 14. The "Problem" of Human Label Variation: On Ground Truth in Data, Modeling and Evaluation
B. Plank, EMNLP 2022. https://aclanthology.org/2022.emnlp-main.731/
Co daje / jak użyć: porządkuje pojęcia „disagreement", „subjectivity", „multiple plausible answers" i pokazuje, że dotyczy to danych, modelowania i ewaluacji; do sekcji o znanych ograniczeniach karty danych. Zastrzeżenie: position paper, nie empiria dla pięciu intencji.

## D. Kontrola jakości, active learning, weak supervision, dane syntetyczne

### 15. Learning Whom to Trust with MACE
D. Hovy, T. Berg-Kirkpatrick, A. Vaswani, E. Hovy, NAACL 2013. https://aclanthology.org/N13-1132/
Co daje / jak użyć: nienadzorowany model, który równocześnie szacuje wiarygodność annotatorów i ukryte etykiety; użyć, gdy zbiera się 2-3 etykiety na przykład od różnych osób i chce się wykryć kogoś, kto zgaduje. Zastrzeżenie: model zakłada, że „spamujący" etykietuje niezależnie od prawdy; przy małej próbce parametry są niestabilne.

### 16. Confident Learning: Estimating Uncertainty in Dataset Labels
C. Northcutt, L. Jiang, I. Chuang, JAIR 2021. https://jair.org/index.php/jair/article/view/12125
Co daje / jak użyć: metoda znajdowania potencjalnych błędów etykiet przez out-of-sample prawdopodobieństwa i progowanie per klasa (`cleanlab`); tania lista podejrzeń do kolejki adjudykacji. Zastrzeżenie: wymaga przekrojowego treningu i wiarygodnych prawdopodobieństw; wynik to podejrzenie, nie dowód błędu.

### 17. Active Learning Literature Survey
B. Settles, 2009. https://research.cs.wisc.edu/techreports/2009/TR1648.pdf
Co daje / jak użyć: przegląd strategii, w tym uncertainty sampling (least confident, margin, entropy) i query-by-committee; użyć do wyboru przykładów do adjudykacji i do generowania trudnych kandydatów, nie do szacowania IAA. Zastrzeżenie: uncertainty sampling obciąża próbkę ku trudnym przypadkom - nie raportować na niej zgodności całego zbioru.

### 18. Snorkel: Rapid Training Data Creation with Weak Supervision
A. Ratner, S. Bach, H. Ehrenberg, J. Fries, S. Wu, C. Ré, VLDB 2017. https://arxiv.org/abs/1711.10160
Co daje / jak użyć: labeling functions (reguły, słowniki, słabe klasyfikatory) z nieznaną dokładnością; model generatywny estymuje etykiety, potem trenuje się klasyfikator; sensowne do wstępnego oznaczania dużego basenu bez etykiet (np. MASSIVE po polsku), z audytem człowieka. Zastrzeżenie: wyjście to prawdopodobieństwa, nie prawda; potrzebny mały, ręcznie sprawdzony gold set do walidacji.

### 19. Synthetic Data Generation with Large Language Models for Text Classification: Potential and Limitations
Z. Li i in., EMNLP 2023. https://arxiv.org/abs/2310.07849
Co daje / jak użyć: według abstraktu modele trenowane na danych realnych wygrywają z syntetycznymi (RoBERTa: średnio +16,9 Macro-F1 nad zero-shot i +6,7 nad few-shot); few-shot syntetyka jest lepsza od zero-shot, a zadania subiektywne tracą najbardziej; użyć LLM do generowania kandydatów trudnych przypadków, nie do nadawania prawdy. Zastrzeżenie: tylko GPT-3.5 w eksperymentach autorów; angielski.

## E. Wersjonowanie danych, data statements, interfejsy

### 20. Versioning Data and Models (DVC)
Data Version Control, dokumentacja. https://doc.dvc.org/example-scenarios/versioning-data-and-models
Co daje / jak użyć: metafile `.dvc` w Git wskazują wersję dużych danych, a `dvc checkout` przywraca snapshot; wzorzec dla `data/curated-v2/` bez nadpisywania v1. Zastrzeżenie: to narzędzie, nie polityka; przy 250-500 przykładach wystarczy też manifest + hash w Git.

### 21. Data Statements for Natural Language Processing
E. Bender, B. Friedman, TACL 2018. https://aclanthology.org/Q18-1041/
Co daje / jak użyć: schema opisu danych: uzasadnienie doboru, wariant języka, demografia mówiących i annotatorów, pochodzenie; uzupełnić `docs/dataset-card.md` o to, czego tam brakuje (kto etykietował, jakim narzędziem, jaka wersja guidelines). Zastrzeżenie: to praktyka dokumentacyjna, nie poprawia jakości danych sama z siebie.

### 22. Human-in-the-Loop Machine Learning, rozdz. 11: Interfaces for data annotation
R. Monarch, Manning 2021. https://livebook.manning.com/learn/human-in-the-loop-machine-learning/chapter-11
Co daje / jak użyć: zasady interfejsu: stabilny kompaktowy układ, skróty klawiszowe, widoczne instrukcje bez przewijania, minimalizacja ruchu oczu; przy 250 przykładach wystarczy prosty single-select z hotkeyami i flagą „niepewne". Zastrzeżenie: rozdział ogólny; nie pokazuje wyników eksperymentów z naszym typem danych.

## F. curated-v2 krok po kroku (synteza, nie źródło)

1. Zamroź v1: zapisz seed, manifest, fingerprinty i listę raportów, które przestaną być ważne (WG-007, WG-010, WG-013). Nie edytuj `data/curated/`.
2. Najpierw taksonomia: rozdziel `other` na `out_of_scope`, `needs_history`, `multi_intent` (decyzja Macieja). Inaczej `other` znowu zmiesza zjawiska.
3. Napisz guidelines v2: definicje, 2-3 przykłady graniczne na klasę (z `data-review.md`), reguły negacji, język polecenia vs tekstu docelowego, literówki, `requires_history`.
4. Pilot na 20-30 grupach: dwie niezależne etykiety, policz zgodność, omów spory, popraw guidelines. Dopiero potem skaluj.
5. Pełne etykietowanie 250 (lub 500): losowa kolejność, bez podglądania predykcji modelu, przerwy; uzasadnienie zapisuj tylko dla trudnych przypadków.
6. Podwójna adnotacja próbki i policzenie IAA (patrz G).
7. Adjudykacja każdego sporu z zapisaną przyczyną: luka w guidelines / prawdziwa niejednoznaczność / błąd. Luka → popraw guidelines i sprawdź, czy nie trzeba przejrzeć już oznaczonych.
8. Zamknij v2: nowy seed, manifest, fingerprinty, nowy podział grupowy, nowy zapieczętowany `test`; uruchom walidator.
9. Zaktualizuj kartę danych i data statement oraz dopisz, co syntetyczne, kto etykietował i jaka wersja guidelines.
10. Porównaj v1 vs v2 bez nadpisywania: lista zmienionych etykiet i uzasadnień to wynik, nie tylko nowe pliki.

## G. Ile podwójnego etykietowania przy 250-500

- Minimum z protokołu (20% i ≥60) przy 250 daje 50 - za mało. Sensownie 60-75 (24-30%), przy 500: 100 (20%).
- Próbka warstwowa: wszystkie 12 wątpliwości z `data-review.md`, po ~12-15 na klasę, wszystkie graniczne `other`.
- Przy 60-100 jednostkach CI alfy/kappy jest szerokie: raportuj przedział, nie punkt. Według abstraktu Armstrong i in. (2020), https://journals.sagepub.com/doi/10.1177/1071181320641329 IRRs liczone z 10/25/40% zbioru bywają wystarczające, ale zależy to od N i metody.
- Kappa per klasa przy 12-20 przykładach na klasę jest bezużyteczna; per klasa raportuj surową zgodność i liczbę, a kappa/alfa łącznie.
- Nie łącz pełnej adjudykacji z próbką do IAA: sporne przykłady są z definicji trudniejsze i zaniżą zgodność. Najpierw losowa próbka do pomiaru, potem osobno kolejka sporów.
- Lepiej 60-100 naprawdę niezależnych etykiet niż 500 powtórzonych po łebkach przez tę samą osobę chwilę później.
