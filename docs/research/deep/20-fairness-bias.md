# 20. Sprawiedliwość, obciążenie i odporność na dialekt/rejestr

Data: 2026-12-09. Pogłębienie do `03-intent-data-evaluation.md` i `deep/03-polish-nlp.md`. `websearch` był dostępny; linki pochodzą wyłącznie z wyników tej sesji. Liczby oznaczam „według abstraktu”, gdy nie czytałem pełnej pracy.

## 0. Jak czytać ten plik

Gate klasyfikuje polskie polecenia na pięć intencji i nie ma danych o płci, wieku ani pochodzeniu użytkowników. Audyt „na grupach” nie może więc dziś twierdzić nic o ludziach; może sprawdzić odporność decyzji na wariant językowy i to, czy abstencja nie różnicuje pokrycia. Metryki sprawiedliwości (matematyka relacji predykcja–etykieta–grupa), obciążenie modelu (błąd mierzalny z etykietami) i odporność (ta sama intencja, inna powierzchnia) to trzy różne rzeczy.

## 1. Metryki sprawiedliwości

### Fairness and Machine Learning (Barocas, Hardt, Narayanan, MIT Press 2023)
Link: https://www.fairmlbook.org/
- Co daje: niezależność (demographic parity), separację (equalized odds) i suficjencję (kalibracja) oraz dowód, że nie da się ich spełnić naraz.
- Jak użyć: wybierz kryterium zależnie od decyzji; dla Gate najpierw recall per wariant, bo koszt odrzucenia jest większy niż koszt „przyjąć”.
- Zastrzeżenie: kryteria statystyczne nie ujawniają mechanizmu różnicy; to nie test prawny.

### Multicalibration: Calibration for the (Computationally-Identifiable) Masses (Hébert-Johnson i in., ICML 2018)
Link: https://proceedings.mlr.press/v80/hebert-johnson18a.html
- Co daje: kalibrację nie tylko globalnie, ale na każdej podgrupie z zadanej klasy, także przecinającej się.
- Jak użyć: jeśli Gate zwraca score, licz kalibrację per wariant (np. „pan” vs „ty”), nie tylko accuracy.
- Zastrzeżenie: wymaga zdefiniowania grup; przy małych grupach gwarancja niewiele mówi.

## 2. Obciążenie w NLU i klasyfikacji intencji

### Benchmarking Intersectional Biases in NLP (NAACL 2022)
Link: https://aclanthology.org/2022.naacl-main.263.pdf
- Co daje: obciążenie po przecięciu osi bywa większe niż pojedynczo, a debiasing zachowuje accuracy, ale nie usuwa nierówności downstream.
- Jak użyć: jeśli kiedyś będą realne grupy, testuj przecięcia (płeć × wiek), nie tylko osie osobno.
- Zastrzeżenie: zadania i dane angielskie (według abstraktu); u nas to wzór projektowy.

## 3. Dialekt, rejestr i forma grzecznościowa

### The Dialect Tax: Dialectal Biases Persist throughout the Language Modeling Pipeline (EMNLP 2026)
Link: https://aclanthology.org/2026.emnlp-main.701.pdf
- Co daje: luka dialektowa powstaje na wielu etapach; nawet tokenizer znakowy nie usuwa asymetrii wejścia i wyjścia (według abstraktu).
- Jak użyć: nie zakładaj, że `char_wb` sam naprawi dialekt; porównuj ten sam intent w wersji standardowej i dialektalnej.
- Zastrzeżenie: dialekty angielskiego, nie polskie.

### Transferring BERT Capabilities from High-Resource to Low-Resource Languages Using Vocabulary Matching (LREC-COLING 2024)
Link: https://aclanthology.org/2024.lrec-main.1456.pdf
- Co daje: modele BERT dla śląskiego i kaszubskiego; zero-shot HerBERT 33,03/34,69, a fine-tuned z dopasowanym tokenizerem 60,27/59,13 (według tabeli w wynikach).
- Jak użyć: traktuj śląski/kaszubski jako osobny shift rozkładu (OOD) do testu odporności, nie jako zwykłe polecenie.
- Zastrzeżenie: to MLM accuracy, nie intencje; status tych języków i ortografia są sporne.

### Has madam read Wilson (2016)? A procedural account of the T/V forms in Polish (Piskorska, Pragmatics 2023)
Link: https://www.benjamins.com/catalog/prag.21073.pis
- Co daje: ty/wy/pan jako formy adresatywne kodujące relację społeczną proceduralnie, nie leksykalnie.
- Jak użyć: zbuduj pary „Przetłumacz to” / „Niech pan przetłumaczy” / „Możecie przetłumaczyć” z tą samą intencją i sprawdź, czy etykieta i fallback się nie zmieniają.
- Zastrzeżenie: praca pragmatyczna, nie o klasyfikatorach.

## 4. Selektywna klasyfikacja i abstencja

### Fair Selective Classification via Sufficiency (Lee i in., ICML 2021)
Link: http://proceedings.mlr.press/v139/lee21b
- Co daje: selektywna klasyfikacja może powiększać nierówności między grupami; suficjencja ma zapewnić poprawę precyzji we wszystkich grupach.
- Jak użyć: raportuj osobno pokrycie i accuracy selektywną per wariant; globalne risk–coverage ukrywa różnice.
- Zastrzeżenie: metoda wymaga grup i danych treningowych; nam wystarczy z niej zasada pomiaru.

### Selective classification under imbalance in multiclass settings: A novel metric for bias-aware risk–coverage evaluation (ScienceDirect 2026)
Link: https://www.sciencedirect.com/science/article/abs/pii/S1532046426001085
- Co daje: klasyczne AURC/AUGRC mogą faworyzować strategie nadmiernie odrzucające klasy mniejszościowe; autorzy proponują metryki uśrednione per klasa.
- Jak użyć: raportuj pokrycie i recall per klasa (zwłaszcza rzadkie `code_help` i `detect_language`), nie jeden AURC.
- Zastrzeżenie: dane medyczne wieloklasowe; to argument o metryce, nie o naszych danych.

## 5. Gdy grup nie ma w danych

### Fairness Under Unawareness: Assessing Disparity When Protected Class Is Unobserved (FAT* 2019)
Link: https://doi.org/10.1145/3287560.3287594
- Co daje: naiwne imputowanie brakującej klasy chronionej z proxy może zniekształcić oszacowanie disparity.
- Jak użyć: jeśli zgadujesz płeć z tekstu, traktuj to jako oszacowanie z błędem, nigdy jako prawdę o użytkowniku.
- Zastrzeżenie: wyroki i dane amerykańskie; w UE inferencja płci bywa dodatkowo ograniczona prawem.

### Improving Group Fairness Assessments with Proxies (ACM Journal on Responsible Computing, 2024)
Link: https://dl.acm.org/doi/full/10.1145/3677175
- Co daje: wysoka accuracy proxy nie wystarcza; liczy się „partibility”, a z summary tables da się estymować disparity jako zakres, gdy proxy jest częściowo informacyjne.
- Jak użyć: przy braku grup raportuj przedział/bound i wskaż, które wartości proxy są pewne.
- Zastrzeżenie: estymuje metryki macierzy pomyłek przy założeniach o proxy; nie zastępuje zebrania danych.

## 6. Statystyka małych grup

### Size-adaptive Hypothesis Testing for Fairness (NeurIPS 2025)
Link: https://proceedings.neurips.cc/paper_files/paper/2025/hash/8cdc8e07038dcd423d382048b7063d07-Abstract-Conference.html
- Co daje: dla dużych podgrup test Walda z kontrolą błędu I rodzaju, dla małych bayesowski estimator Dirichlet–multinomial z credible intervals.
- Jak użyć: przy małych grupach podaj przedział i werdykt „za mało danych”, nie „bias” ani „brak biasu”.
- Zastrzeżenie: asymptotyka i założenia bayesowskie; przedziały przy małych grupach pozostaną szerokie.

### Bias or Insufficient Sample Size? Improving Reliable Estimation of Algorithmic Bias for Minority Groups (LAK 2025)
Link: https://dl.acm.org/doi/10.1145/3706468.3706540
- Co daje: małe grupy dają ogromną zmienność oszacowania różnicy FPR; pojedyncza liczba może wyglądać jak dowód biasu; autorzy zalecają CI, co najmniej dwie metryki i wystarczające n.
- Jak użyć: bezpośredni argument, by audyt Gate raportował przedziały i liczność w każdej komórce.
- Zastrzeżenie: kontekst learning analytics; zasada statystyczna się przenosi.

## 7. Minimalny audyt Gate na grupach (skoro nie ma realnych danych)

Cel: sprawdzić, czy ta sama intencja daje tę samą decyzję przy zmianie formy, oraz czy abstencja nie różnicuje pokrycia. To nie jest audyt demograficzny. Grupy definiuj jako osie wariantów, nie ludzi: forma adresatywna (ty / wy / pan / pani), polskie znaki (pełny zapis vs ASCII-izacja, `zażółć` → `zazolc`), rejestr i długość (krótkie polecenie vs zdanie z „proszę”), dialekt (śląski/kaszubski jako OOD, tylko test) i rzadka klasa (`code_help`, `detect_language` vs reszta).

Metoda: 20–30 par kontrfaktycznych na oś. Para = ten sam intent i ta sama treść, zmieniona tylko forma; etykietę pary ustala człowiek. Pary są kontrolą same dla siebie, więc nie potrzebują demografii.

Raport per wariant (tabela):
1. n, accuracy, Wilson/Newcombe 95% CI;
2. pokrycie (1 − abstention) i accuracy selektywna;
3. recall per klasa, szczególnie `other`/fallback;
4. flip rate: procent par, gdzie warianty dają inną etykietę;
5. kalibracja: base rate, średni score, Brier lub krzywa niezawodności;
6. werdykt: `ok` / `różnica z przedziałem` / `za mało danych`.

Zasady czytania: przedział obejmujący 0 to „brak dowodu różnicy”, nie „brak różnicy”; przy n=50 widać tylko różnice ~15–24 pp (`deep/06`), więc audyt wykrywa katastrofy, nie drobny bias; próg decyzyjny wybierz na validation i zapisz przed wynikiem; brak przykładów dla grupy to „brak danych o X”, nie zgadywanie z proxy; proxy (np. płeć z imienia) to oszacowanie z przedziałem, nie etykieta użytkownika.

Czego ten audyt nie powie: nic o realnych użytkownikach i dyskryminacji we wdrożeniu (brak danych), nic o LLM po fallbacku (inny system) i nic o wieku/płci, jeśli nie zbierzesz danych za zgodą.

Kryterium sukcesu (pre-register): dla każdej osi brak istotnego spadku recall w żadnej klasie przy wzroście abstencji, a flip rate opisany z przedziałem; reszta to „za mało danych”, nie „fair”.

## 8. Luki

- Brak polskiego benchmarku intencji z grupami demograficznymi; śląski/kaszubski to shift językowy, nie tożsamość użytkownika.
- Nie wiemy, czy polskie formy „pan/pani” zmieniają decyzję Gate; to pierwszy eksperyment do wykonania.
- Wszystkie liczby w tym pliku pochodzą z prac o innych zadaniach, językach lub modelach i wymagają powtórzenia na naszych danych.
