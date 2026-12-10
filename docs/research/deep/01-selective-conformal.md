# 01b. Selektywna predykcja, conformal i kalibracja przy abstencji

Data: 2026-12-08. Pogłębienie plików `01` i `02`; nie powtarzam szczegółowo opisanych tam pozycji. Źródła: wyniki `websearch`. Nie czytałem pełnych tekstów, więc liczby z prac oznaczam „według abstraktu” lub „z wyniku wyszukiwania”. Linki tylko te, które faktycznie pojawiły się w wynikach.

## A. Metryka i wybór progu
### 1. On the Foundations of Noise-free Selective Classification
R. El-Yaniv, Y. Wiener, *JMLR* 2010. https://jmlr.org/papers/v11/el-yaniv10a.html
Co: formalizuje selektywny klasyfikator `(f, g)`, coverage `Φ = E[g(X)]` i selective risk `R = E[ℓ(f(X),Y)·g(X)] / Φ` oraz krzywą risk-coverage.
Dla Gate: to definicja metryk do raportu; AURC jest tylko streszczeniem krzywej. Zastrzeżenie: analiza w settingu realizable (bez szumu etykiet), którego nasze dane nie spełniają.

### 2. Optimal Strategies for Reject Option Classifiers
V. Franc, D. Průša, V. Voříšek, *JMLR* 2023. https://jmlr.org/papers/volume24/21-0048/21-0048.pdf
Co: porządkuje dwa cele: bounded improvement (ryzyko ≤ r, maksymalizuj coverage) i bounded abstention (coverage ≥ c, minimalizuj ryzyko); podaje optymalne strategie i plug-in reguły.
Dla Gate: `min_score` + `margin` to jeden selektor; trzeba jawnie wybrać cel, np. „≤5% błędu przy maksymalnym coverage”. Zastrzeżenie: optymalność przy znanym rozkładzie, którego z 150–350 przykładów nie znamy.

### 3. Overcoming Common Flaws in the Evaluation of Selective Classification Systems
J. Traub i in., NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/hash/047c84ec50bd8ea29349b996fc64af4b-Abstract-Conference.html
Co: AURC nie spełnia pięciu wymagań metryki selektywnej (m.in. nadmiernie waży błędy o wysokiej pewności); autorzy proponują AUGRC, pole pod generalized risk-coverage.
Dla Gate: nie raportować samego AURC; dawać krzywą, partial AURC przy docelowym coverage i AUGRC. Zastrzeżenie: benchmark obrazów; według abstraktu ranking metod zmienia się na 5 z 6 zbiorów.

## B. Conformal: gwarancje i mała próbka
### 4. Uncertainty Sets for Image Classifiers using Conformal Prediction (APS/RAPS)
A. N. Angelopoulos, S. Bates, M. Jordan, J. Malik, ICLR 2021. https://arxiv.org/html/2009.14193v5
Co: APS buduje zbiory etykiet z kumulatywnego softmaxu, RAPS dodaje karę za rozmiar zbioru; pokrycie marginalne trzyma się niezależnie od jakości modelu.
Dla Gate: naturalny format przy 5 klasach: singleton = pewna decyzja, zbiór wielu etykiet = niejednoznaczność, zbiór pusty = nowość. Zastrzeżenie: według fragmentu pracy w wynikach wyszukiwania na ImageNet przy α=10% APS dawał średnio 19 etykiet, RAPS 2; przy słabym modelu i n=150 zbiory mogą być bezużytecznie duże.

### 5. Class-Conditional Conformal Prediction with Many Classes
T. Ding i in., NeurIPS 2023. https://arxiv.org/html/2306.09335v1
Co: classwise (Mondrian) conformal daje pokrycie warunkowe per klasa, ale wymaga co najmniej `1/α − 1` punktów kalibracyjnych na klasę; przy braku danych proponuje grupowanie klas o podobnych score'ach.
Dla Gate: przy 5 klasach i α=0,1 potrzeba ~9 przykładów na klasę, przy α=0,05 już 19; 150 przykładów to granica. Zastrzeżenie: klasy z niedoborem są zawsze w zbiorze, więc zbiory bywają nieinformacyjne.

### 6. Predictive Inference with the Jackknife+
R. F. Barber, E. J. Candès, A. Ramdas, R. J. Tibshirani, *Annals of Statistics* 2021. https://projecteuclid.org/journals/annals-of-statistics/volume-49/issue-1/Predictive-inference-with-the-jackknife/10.1214/20-AOS1965.pdf
Co: jackknife+ i CV+ używają modeli leave-one-out (K-fold) i dają gwarancję `1 − 2α`, słabszą niż split conformal `1 − α`, ale nie marnują połowy danych na kalibrację.
Dla Gate: uczciwa alternatywa, gdy 150 przykładów jest zbyt cenne na podział train/calibration; w 01 zapisano ją jako opcję. Zastrzeżenie: gwarancja słabsza, a dla klasyfikacji trzeba dobrać konstrukcję zbiorów.

### 7. Adaptive Conformal Inference Under Distribution Shift (ACI)
I. Gibbs, E. Candès, NeurIPS 2021. https://proceedings.neurips.cc/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html
Co: aktualizuje poziom `α_{t+1} = α_t + γ(α − err_t)` i dowodzi długookresowej częstości pokrycia bez założeń o rozkładzie danych.
Dla Gate: nadaje się do monitorowania dryfu w czasie (nowe intencje, nowi użytkownicy), nie do jednorazowego raportu na zamrożonym teście. Zastrzeżenie: gwarancja dotyczy średniej po czasie, nie każdego przykładu; wymaga sprzężenia zwrotnego i doboru γ.

### 8. A Tutorial on Distribution-Free Uncertainty Quantification Using Conformal Prediction
T. Kaiser, P. Herzog, 2025. https://journals.sagepub.com/doi/full/10.1177/25152459251380452
Co: tabela realizowanego pokrycia przy nominalnym 90%: n=50 → 0,81–0,99; n=100 → 0,84–0,96; n=250 → 0,86–0,94; n=500 → 0,87–0,93 (z tabeli 2, nie czytałem całości).
Dla Gate: przy ~150 kalibracyjnych „90%” może realnie znaczyć 0,85–0,95. Zastrzeżenie: zakres opisuje zmienność losowania kalibracji, nie błąd modelu.

### 9. Universal distribution of the empirical coverage in split conformal prediction
Autorzy nieustaleni w tej sesji, arXiv 2303.02770 (2023–2024). https://arxiv.org/html/2303.02770
Co: przy wymienialności pokrycie na nieskończonej partii ma rozkład `Beta(⌈(1−α)(n+1)⌉, ⌊α(n+1)⌋)`; podaje kryterium minimalnego n kalibracji.
Dla Gate: dla n=150 i α=0,1 to `Beta(136, 15)`: średnia ≈0,901, SD ≈0,024 (obliczenie własne z wzoru), więc ±2 SD to ~0,85–0,95. Zastrzeżenie: wymienialność; przy parafrazach jest wątpliwa.

## C. Selektywność, OOD i kalibracja razem
### 10. Augmenting Softmax Information for Selective Classification with Out-of-Distribution Data (SCOD)
Xia & Bouganis, ACCV 2022. https://openaccess.thecvf.com/content/ACCV2022/papers/Xia_Augmenting_Softmax_Information_for_Selective_Classification_with_Out-of-Distribution_Data_ACCV_2022_paper.pdf
Co: definiuje SCOD (odrzucaj OOD i trudne ID); pokazuje, że cele OOD detection (`OOD | ID✗, ID✓`) i SCOD (`OOD, ID✗ | ID✓`) są różne, i proponuje SIRC.
Dla Gate: `other` pełni dziś rolę klasy i sygnału nowości; to dwa cele, których jeden score może nie obsłużyć. Zastrzeżenie: obrazy; u nas nowość to nowa intencja, nie nowy piksel.

### 11. Plugin estimators for selective classification with out-of-distribution detection
Narasimhan i in., arXiv 2301.12386 (2023–2024). https://arxiv.org/html/2301.12386v4
Co: statystyczne sformułowanie SCOD; rozwiązanie Bayes-optymalne łączy score selekcyjny z OOD przez próg zależny od przykładu i iloraz gęstości ID/OOD; plug-in estymatory z ID-only lub z próbką OOD.
Dla Gate: uzasadnia, że sam max score nie wystarczy, gdy `other` ma być odrzucane razem z niepewnymi znanymi klasami. Zastrzeżenie: wymaga reprezentatywnych OOD; nasze 350 przykładów napisali agenci.

### 12. Classification with Reject Option: Distribution-free Error Guarantees via Conformal Prediction
Autorzy nieustaleni w tej sesji, 2025. https://www.alphaxiv.org/abs/2506.21802
Co: mapuje conformal prediction na reject option: singleton → accept, pusty zbiór → novelty rejection, zbiór >1 etykieta → ambiguity rejection.
Dla Gate: pozwala rozdzielić accept / ambiguity / novelty; w Gate odpowiada to local+assist (accept) vs fallback (reject), z osobnym powodem fallbacku. Zastrzeżenie: gwarancja marginalna, nie na przykład; puste zbiory zależą od score; nie czytałem pełnej pracy.

### 13. Calibrated Selective Classification
A. Fisch i in., *TMLR* 2022. https://arxiv.org/html/2208.12084
Co: definiuje selective calibration (kalibracja na zaakceptowanym podzbiorze, nie globalnie) i proponuje S-MMCE z ograniczeniem coverage, odporny na shift.
Dla Gate: po włączeniu progu globalne ECE przestaje być właściwą metryką; raportuj selektywny Brier/ECE na przyjętych. Zastrzeżenie: wymaga wielu przyjętych przykładów; przy niskim coverage to garść punktów.

### 14. What Does It Take to Build a Performant Selective Classifier?
Autorzy nieustaleni w tej sesji, NeurIPS 2025. https://arxiv.org/html/2510.20242v2
Co: dekomponuje lukę selektywnej klasyfikacji na pięć źródeł; monotoniczna kalibracja (temperature scaling) poprawia ECE, ale nie ranking/AURC; ensemble zmienia ranking.
Dla Gate: nie zakładać, że kalibracja poprawi selektywność; kalibrację i ranking raportować osobno. Zastrzeżenie: duże sieci i obrazy; liczby nie przenoszą się na TF-IDF + logreg.

### 15. How to Fix a Broken Confidence Estimator
L. F. Cattelan, D. Silva, UAI 2024. https://proceedings.mlr.press/v244/cattelan24a.html
Co: na 84 pretrained ImageNet classifiers pokazuje, że normalizacja logitów p-normą i max logit naprawia „zepsuty” confidence estimator; SC performance staje się prawie zdeterminowana przez accuracy.
Dla Gate: zanim uznamy score za właściwy sygnał, porównać tanie warianty: max prob, max logit, p-norm, entropia, energia. Zastrzeżenie: obrazy (według abstraktu); na tekście i 5 klasach trzeba powtórzyć.

## D. Koszt, deferral i abstencja LLM
### 16. Classification with Rejection Based on Cost-sensitive Classification
N. Charoenphakdee, Z. Cui, Y. Zhang, M. Sugiyama, ICML 2021. https://proceedings.mlr.press/v139/charoenphakdee21a.html
Co: redukuje klasyfikację z odrzuceniem do cost-sensitive classification z kosztem odrzucenia `c`; pozwala użyć dowolnej calibrated loss zamiast estymować posterior.
Dla Gate: koszt fallbacku trzeba zdefiniować jawnie; wybór progu jest decyzją kosztową, nie „naukową”. Zastrzeżenie: `c` jest stały, a w Gate zależy od LLM i zadania; nie mamy go zmierzonego.

### 17. Learning to Defer: A Survey
J. Strong i in., preprint 2025. https://zenodo.org/records/17843044
Co: taksonomia L2D: score-based vs predictor-rejector, one-stage/two-stage/post-hoc, surrogate losses, rozszerzenia na wielu ekspertów, regresję, budżety i fairness.
Dla Gate: nazywa to, co robi Gate (deferral do LLM), i pokazuje braki: etykiety eksperta w treningu i kontrolę obciążenia. Zastrzeżenie: preprint bez recenzji; nie daje gotowej metody na nasze dane.

### 18. AbstentionBench
P. Kirichenko, M. Ibrahim, K. Chaudhuri, S. J. Bell, NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/fb122bfc3f0127a94ded048b5b03496f-Abstract-Datasets_and_Benchmarks_Track.html
Co: 20 zbiorów i 20 LLM; abstencja jest nierozwiązana, scaling mało pomaga, a reasoning fine-tuning pogarsza ją średnio o 24% (według abstraktu).
Dla Gate: fallback do LLM nie gwarantuje, że LLM sam się wycofa; wartość Gate to moment, w którym nie należy pytać LLM. Zastrzeżenie: benchmark LLM i zadań otwartych, nie klasyfikatora intencji.

## E. Ryzyko raportowania
### 19. False sense of safety in selective signal classification
J. Zhou, M. Wang, arXiv 2606.15153 (2026). https://arxiv.org/html/2606.15153
Co: audyt certyfikatów ryzyka: niecertyfikowany próg empiryczny przekracza deklarowany budżet w do 73% prób; Hoeffding, Clopper–Pearson i betting dają różne kompromisy; pogrupowane wdrożenie łamie wymienialność.
Dla Gate: nie pisać „risk-controlled 5%” o progu dobranym na tych samych danych; albo jawny bound z δ, albo „wynik eksploracyjny”. Zastrzeżenie: detektory sygnałów, nie tekst; wniosek o certyfikacji jest ogólny.

## Praktyczne przepisy przy n < 300

- Ustal `α`, `δ` i `λ` **przed** eksperymentem i zapisz, której wielkości dotyczą: marginalnego pokrycia czy selektywnego ryzyka.
- CRC wymaga `n ≥ B/α − 1`; dla `α=0,05`, `B=1` to 19 przykładów — warunek konieczny, nie komfort. Przy n=150 efektywny cel `α* = ((n+1)/n)α − 1/n ≈ 0,0437`, a dolna granica gwarancji `α − 2/(n+1) ≈ 0,0368` (α=0,05; wzory z wyniku wyszukiwania o CRC w segmentacji).
- Przy n<300 nie raportuj pokrycia jako stabilnego: nawet nominalne 0,90 ma rozrzut kilku punktów procentowych (pozycja 8).
- Nie rób classwise conformal przy 5 klasach bez sprawdzenia `1/α − 1` na klasę; użyj clustered CP albo jednego progu plus opisu per klasa.
- Dziel na grupach (`group_id`), nie na przykładach; parafrazy w obu podziałach łamią wymienialność.
- Powtórz procedurę na 10–20 losowych podziałach i podaj medianę oraz rozstęp, nie jeden punkt.
- Przy selektywnym ryzyku efektywne n to liczba przyjętych, nie 150; zawsze podawaj licznik przyjętych i błędów.
- Dla OOD podaj AUROC i AUPRC z przedziałem ufności oraz prewalencją; nie porównuj AUROC między różnymi zbiorami OOD.

## Typowe błędy raportowania

- Dobór progu i ocena na tych samych danych.
- Najlepszy punkt bez krzywej, liczby przyjętych i liczby błędów.
- AURC między zbiorami o różnej trudności albo jako jedyna metryka.
- „Risk-controlled” bez finite-sample bound i bez δ.
- Coverage bez jakości albo accuracy na przyjętych nazwane „accuracy modelu”.
- ECE po selekcji bez sprawdzenia selective calibration.
- Gwarancja conformal czytana jako „ten konkretny przykład jest poprawny”.
- Założenie wymienialności przy duplikatach i parafrazach; zmiana α po wynikach; AUROC OOD bez AUPRC.

## Co to znaczy dla WindUp Gate

1. Polityka powinna mieć dwa stopnie: novelty (`other`/OOD) → ambiguity (`margin` wśród znanych) → accept; raportować osobno.
2. `min_score` + `margin` traktować jako jeden z selektorów do porównania, nie jako mechanizm gwarancji.
3. Najpierw rozdzielić `other` na `out_of_scope`, `needs_history`, `complex`, `ambiguous`; OOD AUROC na mieszance będzie mylące, bo `other` nie jest jednorodnym OOD.
4. Przy n=50–150 nie ogłaszać „5% selektywnego błędu”; raportować eksploracyjnie z przedziałem i powtórzeniami.
5. Bez baseline'u LLM koszt fallbacku jest niezidentyfikowany, więc cost-sensitive abstention pozostaje ćwiczeniem.

## Pytania otwarte

- Czy `margin` bije max score w rankingu selekcyjnym, czy tylko w kalibracji?
- Ile z `other` to nowość, a ile niejednoznaczność? To wymaga audytu człowieka.
- Jaki `λ` jest sensowny przy realnym koszcie LLM? Pomiary dopiero po baseline.
