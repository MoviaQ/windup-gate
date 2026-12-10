# 13. Teoria decyzji i pewność LLM — pogłębienie

Data: 2026-12-08. Uzupełnienie plików 01 i 04. Czytałem abstrakty i fragmenty z wyszukiwania, nie pełne prace; liczby z prac oznaczam „według abstraktu”. Firecrawl był niedostępny bez klucza API, więc korzystałem z websearch. Linki pochodzą z wyników wyszukiwania.

## H1 jako oczekiwana użyteczność

H1 („koszt −20%, jakość co najwyżej −2 pp”) to szczególny przypadek reguły decyzyjnej:

- akcje: `A` = lokalna odpowiedź Gate, `D` = LLM; dla żądania x: `p_A(x)`, `p_D(x)` = P(odpowiedź poprawna | akcja, x); `V` = zysk z poprawnej, `K` = kara za błędną, `c_A < c_D` = koszty (czas, tokeny, pieniądze).
- `EU(a|x) = p_a(x)·V − (1 − p_a(x))·K − c_a`.
- odroczyć opłaca się, gdy `(p_D − p_A)·(V + K) > c_D − c_A`: LLM musi być wystarczająco lepszy, by pokryć różnicę kosztów. Gdy `p_D ≈ p_A`, żaden próg nie pomoże.
- wartość Gate to wartość informacji: `VOI(s) = E_s[max_a EU(a|s)] − max_a EU(a)`; jeśli sygnał `s` nie zmienia akcji, VOI = 0 mimo wysokiego accuracy.

H1 = `EU(π_Gate) − EU(π_LLM) ≥ 0` przy ograniczeniu jakości. Wersja 2 pp / 20% znaczy „maksymalizuj oszczędność pod warunkiem jakość ≥ LLM − 2 pp” i brakuje jej kursu wymiany jakości na koszt; podaj go jawnie albo raportuj krzywą.

Co mierzyć (jabłka vs gruszki): te same przykłady i ta sama wersja LLM w obu ramionach (paired); jakość końcowa w jednej skali, nie macro-F1 intencji; `p̂` kalibrowane na innym zbiorze (Brier + krzywa niezawodności, nie tylko ECE); koszt all-in (Gate + tokeny + ponowienia + p95); krzywa (jakość, koszt) z baseline losowym i oracle; próg dobrany held-out; wrażliwość na `K/V` i `c_D/c_A`; rozkład zysku `P(D)·(Δjakość|D) − P(D)·Δkoszt − koszt_Gate`.

## Teoria decyzji i kosztów

### 1. The Foundations of Cost-Sensitive Learning
Charles Elkan, IJCAI 2001. https://ijcai.org/proceedings/2001/133
- Co daje: decyzję według minimalnego oczekiwanego kosztu z macierzą kosztów; pokazuje, że macierz musi być spójna (ten sam baseline dla wszystkich komórek).
- Jak użyć: wpisz koszt błędu, odrzucenia i LLM do jednej macierzy; próg wynika z kosztów, nie z 0,5. Ostrożnie: wymaga sensownych prawdopodobieństw; to teoria decyzji, nie gwarancja ich estymacji.

### 2. Optimal Strategies for Reject Option Classifiers
V. Franc, D. Prusa, V. Voracek, JMLR 2023. https://www.jmlr.org/papers/v24/21-0048.html
- Co daje: dowód, że trzy modele odrzucenia (kosztowy, bounded-improvement, bounded-abstention) dają tę samą strategię Bayesa; definiuje „proper uncertainty score”.
- Jak użyć: score Gate ma znaczenie tylko wtedy, gdy właściwie porządkuje niepewność; raportuj selektywne ryzyko i pokrycie razem. Ostrożnie: na 50 przykładach estymacja score jest niepewna.

### 3. Value of Information Lattice (VOILA)
M. Bilgic, L. Getoor, JAIR 2011. https://www.jair.org/index.php/jair/article/view/10706
- Co daje: formalną wartość informacji `EVI(S|s) = EMC(s) − Σ P(s'|s)·EMC(s∪s')` i zysk `EVI − koszt`; pokazuje, że zachłanne nabywanie cech może się cofać.
- Jak użyć: licz VOI osobno dla intencji, języka i innych sygnałów; drogi sygnał kupuj tylko gdy EVI > koszt. Ostrożnie: wymaga modelu probabilistycznego; u nas to przybliżenie.

### 4. Rethinking and recomputing the value of machine learning models
B. Sayin, J. Yang, X. Chen, A. Passerini, F. Casati, 2022/2025 (AI Review). https://link.springer.com/article/10.1007/s10462-025-11242-6
- Co daje: metrykę „value” łączącą poprawność, koszt błędu i koszt odrzucenia; według abstraktu accuracy/F1 często źle rankują modele, a kalibracja mocno zmienia wartość.
- Jak użyć: prawie gotowa definicja H1; podstaw `V_r = 0` (LLM jako domyślna ścieżka), `k = K/V` i sprawdź kilka wartości k. Ostrożnie: k i V_r są subiektywne, więc raportuj wrażliwość.

### 5. Calibrating Predictions to Decisions: A Novel Approach to Multi-Class Calibration
S. Zhao, M. P. Kim, R. Sahoo, T. Ma, S. Ermon, NeurIPS 2021. https://arxiv.org/abs/2107.05719
- Co daje: „decision calibration” — predykcja ma być wystarczająca dla decydentów, nie dla wszystkich reguł; próbka rośnie wielomianowo od liczby akcji i klas, nie wykładniczo.
- Jak użyć: przy dwóch akcjach (local vs LLM) sprawdzaj kalibrację względem tej decyzji, nie pełnego rozkładu klas. Ostrożnie: gwarancja jest średnia po populacji, nie dla jednego przykładu.

### 6. When Does Confidence-Based Cascade Deferral Suffice?
W. Jitkrittum, N. Gupta, A. K. Menon, H. Narasimhan, A. S. Rawat, S. Kumar, NeurIPS 2023. https://arxiv.org/abs/2307.02764
- Co daje: Bayes-optymalną regułę odroczenia `r*(x) = 1[p_D − p_A > c]` oraz analizę, kiedy pewność bieżącego modelu nie wystarcza (specjaliści, szum etykiet, shift).
- Jak użyć: to dosłowny wzór na H1 dla dwóch wykonawców; użyj go zamiast progu na samym score. Ostrożnie: `p_A`, `p_D` są nieznane; trzeba je estymować i kalibrować.

### 7. UCCI: Calibrated Uncertainty for Cost-Optimal LLM Cascade Routing
Varun Kotte, 2026. https://arxiv.org/abs/2605.18796
- Co daje: kalibrację niepewności (isotonic) → prawdopodobieństwo błędu → próg przez minimalizację kosztu z ograniczeniem jakości; według abstraktu 31% oszczędności przy micro-F1 0,91 i ECE 0,12→0,03 na 75 tys. zapytań NER (modele 4B/12B, H100).
- Jak użyć: najbliższy szablon H1: próg z ograniczeniem, nie z siatki; raportuj ECE i koszt end-to-end. Ostrożnie: produkcja NER po angielsku; liczby przeniosą się tylko z pomiarem.

## Pewność LLM

### 8. Language Models (Mostly) Know What They Know
S. Kadavath i in., 2022. https://arxiv.org/abs/2207.05221
- Co daje: `P(True)` — model ocenia prawdopodobieństwo, że jego własna odpowiedź jest poprawna; few-shot pomaga, zero-shot jest słabo skalibrowany.
- Jak użyć: sygnał do progu, ale kalibrowany na naszych danych. Ostrożnie: self-evaluation myli się na własnych odpowiedziach; duże modele są lepsze, małe słabe.

### 9. Self-Consistency Improves Chain of Thought Reasoning in Language Models
X. Wang, J. Wei, D. Schuurmans, Q. Le, E. Chi, S. Narang, A. Chowdhery, D. Zhou, 2022. https://arxiv.org/abs/2203.11171
- Co daje: próbkowanie wielu ścieżek rozumowania i wybór najczęstszej odpowiedzi; według abstraktu GSM8K +17,9 pp, SVAMP +11,0, AQuA +12,2, StrategyQA +6,4, ARC-c +3,9.
- Jak użyć: zgodność próbek to sygnał pewności, nie darmowy zysk jakości; mierz ją jako cechę routera. Ostrożnie: koszt rośnie liniowo z liczbą próbek; zysk dotyczy rozumowania.

### 10. Detecting hallucinations in large language models using semantic entropy
S. Farquhar i in., Nature 2024. https://www.nature.com/articles/s41586-024-07421-0
- Co daje: semantic entropy — entropia po klasach znaczeń (bidirectional entailment), nie po tokenach; według abstraktu średni AUROC 0,790 vs 0,691 naiwnej entropii, 0,698 `P(True)` i 0,687 embeddingów na 30 kombinacjach zadanie×model.
- Jak użyć: dla odpowiedzi otwartych lepszy sygnał niż prawdopodobieństwa tokenów; próbkuj odpowiedzi i klastruj znaczenia. Ostrożnie: wykrywa konfabulacje, nie błędy systematyczne; wymaga wielu próbek i modelu entailment, więc jest drogie.

### 11. Just Ask for Calibration
K. Tian, E. Mitchell, A. Zhou, A. Sharma, R. Rafailov, H. Yao, C. Finn, C. Manning, 2023. https://arxiv.org/abs/2305.14975
- Co daje: werbalizowana pewność bywa lepiej skalibrowana niż prawdopodobieństwa warunkowe RLHF-LLM; według abstraktu często ~50% względnej redukcji ECE, a kilka kandydatów przed podaniem pewności pomaga.
- Jak użyć: jeśli LLM ma raportować pewność, proś o kilka odpowiedzi i pytaj po nich; potem kalibruj. Ostrożnie: TriviaQA/SciQ/TruthfulQA, krótkie fakty; nie przenoś na polskie zadania otwarte bez pomiaru.

### 12. Can LLMs Express Their Uncertainty?
M. Xiong i in., ICLR 2024. https://arxiv.org/abs/2306.13063
- Co daje: framework (prompt → próbkowanie → agregacja) i benchmark; werbalizowana pewność jest mocno przeszacowana; według abstraktu średnie ECE > 0,377 dla GPT-3/3.5/Vicuna, a GPT-4 ma średni AUROC tylko 62,7%.
- Jak użyć: nie ufaj jednej werbalizowanej liczbie; używaj wariancji między próbkami i agregacji. Ostrożnie: angielskie benchmarki z 2024; nowsze modele mogą się różnić.

### 13. Learning to Route LLMs with Confidence Tokens
Y. Chuang i in., ICML 2025. https://proceedings.mlr.press/v267/chuang25b.html
- Co daje: Self-REF — confidence tokens trenowane na poprawności własnych odpowiedzi; według abstraktu lepszy routing i rejection niż werbalizacja i prawdopodobieństwa tokenów.
- Jak użyć: pewność LLM powinna być trenowana na sprzężeniu „odpowiedź–poprawność”, nie tylko promptowana. Ostrożnie: wymaga danych z etykietami poprawności, których dla LLM nie mamy.

### 14. Conformal Language Modeling
V. Quach, A. Fisch, T. Schuster, A. Yala, J. H. Sohn, T. S. Jaakkola, R. Barzilay, ICLR 2024. https://arxiv.org/abs/2306.10193
- Co daje: zbiory odpowiedzi z gwarancją, że zawierają co najmniej jedną akceptowalną odpowiedź; można też oznaczyć poprawne fragmenty (np. zdania).
- Jak użyć: jeśli kiedyś raportujemy „z prawdopodobieństwem 1−α poprawna odpowiedź jest w zbiorze”, to jest ten framework; wymaga funkcji admission i zbioru kalibracyjnego. Ostrożnie: gwarancja dotyczy zbioru, nie pojedynczej odpowiedzi; przy małej kalibracji zbiory są duże.

## Co to znaczy dla WindUp Gate

1. H1 zapisz jako oczekiwaną użyteczność z jawnymi `V`, `K`, `c_A`, `c_D`; wersja 2 pp / 20% to ograniczenie, nie cała definicja.
2. Zbieraj wyniki sparowane: ten sam przykład, ten sam LLM, ta sama wersja promptu.
3. Oceniaj kalibrację i krzywą (jakość, koszt), nie jeden punkt progu.
4. Podaj kurs wymiany jakości na koszt i wrażliwość wyniku na jego zmianę.
5. Gate ma wartość tylko wtedy, gdy zmienia decyzję (VOI > 0), a nie gdy ma wysokie accuracy.

Podsumowanie:

- Koszt i jakość muszą być jedną użytecznością albo jawną krzywą, nie dwiema osobnymi liczbami.
- Routing opłaca się, gdy przewaga LLM w poprawności pokrywa różnicę kosztów.
- Pewność LLM (werbalizowana, P(True), self-consistency, semantic entropy) trzeba kalibrować i porównywać w tym samym zadaniu, nie przenosić między domenami.
- Konformal daje gwarancje na poziomie zbioru przy wymienialności; przy 50 przykładach będą luźne.
- Najpierw pomiar sparowany z LLM, potem decyzja o progu; bez tego H1 pozostaje nierozstrzygalne.
