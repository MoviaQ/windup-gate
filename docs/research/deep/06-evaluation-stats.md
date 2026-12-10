# 06. Ocena przy małych próbkach: testy, przedziały, raportowanie

Data: 2026-12-08. Uzupełnia `03-intent-data-evaluation.md` (C–E) i `reports/calibration-validation.md`.
Wyszukiwanie: `websearch` działał; Firecrawl nie był używany (wymaga klucza API). Wszystkie linki pochodzą z wyników wyszukiwania.
Liczby z prac, których nie czytałem w całości, są oznaczone „według abstraktu”.

## A. Porównanie dwóch systemów na tych samych przykładach

**1. Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms** T. Dietterich (1998). https://web.engr.oregonstate.edu/%7etgd/publications/dietterich-approximate-statistical-tests-nc1998.pdf
Co daje: przegląd testów dla klasyfikatorów; McNemar ma niski odsetek fałszywych trafień, gdy algorytm da się uruchomić raz. Jak użyć: tabela 2×2 na wspólnych przykładach, test na parach niezgodnych; przy wielokrotnym treningu 5×2 CV.
Uwaga: McNemar zakłada małą zmienność z treningu i losowości; przy powtarzalnym treningu to może nie zachodzić.

**2. Model Evaluation 4: Comparing Classifiers (slajdy)** S. Raschka (2018). https://sebastianraschka.com/pdf/lecture-notes/stat479fs18/11_eval-algo_slides.pdf
Co daje: praktyczną regułę, kiedy przybliżenie χ² w McNemarze zawodzi. Jak użyć: przy n=20–50 i kilkunastu parach niezgodnych policz dokładny p-value z rozkładu dwumianowego.
Uwaga: to materiał dydaktyczny; według slajdów przybliżenie χ² jest sensowne dopiero przy dużych komórkach niezgodnych (>50).

**3. Exact Paired-Permutation Testing for Structured Test Statistics** R. Zmigrod, T. Vieira, R. Cotterell (NAACL 2022). https://arxiv.org/html/2205.01416v2
Co daje: dokładny algorytm parowanego testu permutacyjnego dla addytywnych statystyk (np. różnicy accuracy) zamiast Monte Carlo. Jak użyć: gdy p z Monte Carlo jest niestabilne przy małej próbie, policz dokładne p albo użyj ich kodu.
Uwaga: według abstraktu ok. 10× szybszy od Monte Carlo z 20 000 prób, ale wymaga statystyki o określonej strukturze.

**4. The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing** R. Dror, G. Baumer, S. Shlomov, R. Reichart (ACL 2018). https://aclanthology.org/P18-1128/
Co daje: drzewo wyboru testu (parametryczny vs nieparametryczny, sampling-free vs sampling-based) i przegląd nadużyć w NLP. Jak użyć: najpierw ustal, czy dane są parowane i czy znasz rozkład statystyki; test wybierz na końcu.
Uwaga: autorzy zwracają uwagę, że przykłady w korpusach nie są niezależne; nasze parafrazy i grupy łamią to założenie.

**5. With Little Power Comes Great Responsibility** D. Card, P. Henderson, U. Khandelwal, R. Jia, K. Mahowald, D. Jurafsky (EMNLP 2020). https://aclanthology.org/2020.emnlp-main.745
Co daje: analizę mocy dla typowych porównań w NLP; małe zbiory testowe są powszechnie niedostatecznie mocne. Jak użyć: przed eksperymentem policz MDE dla swojego n; brak istotności nie jest dowodem braku różnicy.
Uwaga: według abstraktu typowe 2000 zdań w MT ma ok. 75% mocy dla 1 punktu BLEU; przy n=50 jest znacznie gorzej.

**6. Accounting for Variance in Machine Learning Benchmarks** X. Bouthillier i in. (MLSys 2021). https://arxiv.org/abs/2103.03098
Co daje: rozkład wariancji benchmarku na źródła (podział danych, inicjalizacja, hiperparametry) i zalecenie raportowania CI. Jak użyć: przy małych danych powtarzaj eksperyment na wielu losowych podziałach grupowych i raportuj średnią, SD i P(A>B) z bootstrapem.
Uwaga: według abstraktu wariancja z podziału danych dominuje nad inicjalizacją; autorzy pokazują też przypadek 51× tańszej estymacji.

## B. Przedziały ufności i niepewność

**7. Approximate is Better than "Exact" for Interval Estimation of Binomial Proportions** A. Agresti, B. Coull (1998). https://alanagresti.com/articles/agresti_coull_1998.pdf
Co daje: porównanie przedziału Walda, Wilsona i Cloppera–Pearsona. Jak użyć: domyślnie raportuj Wilsona; Cloppera–Pearsona wybierz, gdy potrzebna jest gwarancja pokrycia, akceptując szerszy przedział.
Uwaga: według abstraktu przedział „exact” jest zbyt konserwatywny, a Walda zbyt wąski przy małym n; Wilson jest blisko nominalnego pokrycia już przy bardzo małych próbach.

**8. Bootstrap Methods for Standard Errors, Confidence Intervals, and Other Measures of Statistical Accuracy** B. Efron, R. Tibshirani (1986). http://www.nielsen.sites.oasis.unc.edu/soci709/cdocs/efron.pdf
Co daje: standardowe błędy i przedziały bootstrapowe (percentylowe, BCa) dla statystyk bez wzoru analitycznego. Jak użyć: dla F1, różnicy accuracy, kosztu czasu/tokenów: resample przykładami (albo grupami) 1000–10 000 razy i podaj 2,5–97,5 percentyl.
Uwaga: bootstrap zakłada wymienialność jednostek; przy parach/parafrazach próbkuj całe grupy, inaczej przedział będzie za wąski.

**9. The New Statistics: Why and How** G. Cumming (2014). https://journals.sagepub.com/doi/full/10.1177/0956797613504966
Co daje: argument za raportowaniem wielkości efektu i przedziałów zamiast wyłącznie p-value. Jak użyć: dla każdego porównania podaj różnicę (pp, F1, tokeny) z 95% CI; p-value traktuj jako dodatek.
Uwaga: to stanowisko metodologiczne, nie test; do decyzji o równoważności nadal potrzebujesz marginesu i TOST.

## C. Dobór modelu i wielokrotne porównania

**10. On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation** G. C. Cawley, N. L. C. Talbot (2010). http://www.jmlr.org/papers/volume11/cawley10a/cawley10a.pdf
Co daje: dowód, że dobór hiperparametrów (i progów) na tym samym zbiorze, na którym raportujesz, daje optymistyczne obciążenie. Jak użyć: próg wybieraj na jednym zbiorze, raportuj na innym; albo trzymaj dobór w wewnętrznej pętli zagnieżdżonej walidacji.
Uwaga: obciążenie może być porównywalne z różnicą między algorytmami; przy n=50 wariancja kryterium wyboru jest duża.

**11. Holm–Bonferroni method** S. Holm (1979); omówienie w Wikipedii, dostęp 2026. https://en.wikipedia.org/wiki/Holm%E2%80%93Bonferroni_method
Co daje: kontrolę FWER przy wielu porównaniach; procedurę krokową zawsze co najmniej tak mocną jak Bonferroni. Jak użyć: zdefiniuj rodzinę testów przed analizą, posortuj p i porównuj z α/(m−k+1).
Uwaga: FWER jest konserwatywny; przy eksploracji rozważ Benjamini–Hochberg (FDR) i jasno to nazwij.

## D. Moc, MDE, równoważność

**12. Minimum Detectable Effect: formula and calculator** MetricGate (strona narzędziowa, dostęp 2026). https://metricgate.com/docs/minimum-detectable-effect
Co daje: wzór MDE ≈ (z₁₋α/₂+z₁₋β)·√(2·p̄(1−p̄)/n) dla dwóch proporcji; przy 95%/80% stała to ok. 2,8. Jak użyć: podstaw n=50, p̄≈0,8 i zobacz, jakiej różnicy nie wykryjesz.
Uwaga: to przybliżenie dla dwóch niezależnych proporcji; dla McNemara licz moc na parach niezgodnych, nie z tego wzoru.

**13. Understanding Equivalence and Noninferiority Testing** E. Walker, A. S. Nowacki (J Gen Intern Med 2011, online 2010). https://pmc.ncbi.nlm.nih.gov/articles/PMC3019319/
Co daje: definicję marginesu równoważności δ, TOST i różnicę między równoważnością a non-inferiority. Jak użyć: dla H1 „co najwyżej 2 pp gorzej” postaw H0: różnica ≤ −2 pp i sprawdź, czy jednostronny dolny bound (lub 90% dwustronne CI) leży powyżej marginesu.
Uwaga: margines wybieraj przed danymi; zbyt duży margines uczyni test trywialnym.

**14. Draft guideline on non-inferiority and equivalence comparisons in clinical trials** EMA (draft). https://www.ema.europa.eu/system/files/documents/scientific-guideline/draft-guideline-non-inferiority-equivalence-comparisons-en.pdf
Co daje: ramy uzasadnienia marginesu (assay sensitivity, stałość efektu kontroli), pre-specyfikacji i kontroli błędu przy wielu marginesach. Jak użyć: wzorzec dla protokołu H1: margines 2 pp musi mieć uzasadnienie „co jest akceptowalną stratą”, nie tylko wygodę.
Uwaga: to regulacja dla badań klinicznych; przenosimy logikę, nie wymogi formalne.

## E. Protokół, przeciek, powtarzalność, zgodność

**15. Preregistration Is Hard, And Worthwhile** B. A. Nosek i in. (2019). https://osf.io/preprints/psyarxiv/wu3vs/download?format=pdf
Co daje: uzasadnienie pre-rejestracji: oddzielenie analizy planowanej od eksploracyjnej i ograniczenie nieuświadomionej elastyczności. Jak użyć: przed eksperymentem zapisz H1, metrykę, próg decyzyjny, zbiór do decyzji i zbiór do raportu; potem raportuj odchylenia.
Uwaga: nie poprawia projektu ani małego n; sama nie zapobiega przeciekowi.

**16. Leakage and the reproducibility crisis in machine-learning-based science** S. Kapoor, A. Narayanan (Patterns 2023). https://pubmed.ncbi.nlm.nih.gov/37720327
Co daje: taksonomię ośmiu typów przecieku i model info sheets jako listę kontrolną. Jak użyć: przed raportem wypisz, co widział trening, a co nie: grupy/parafrazy, dobór cech, dobór progów, imputację, datę podziału.
Uwaga: według abstraktu przeciek dotyczył 294 prac w 17 dziedzinach; to nie dowód o naszych danych, ale lista możliwych błędów.

**17. A Survey on Data Contamination for Large Language Models** Y. Cheng, Y. Chang, Y. Wu (2025, według omówienia w wynikach wyszukiwania). https://arxiv.org/html/2502.14425v2
Co daje: definicje zanieczyszczenia benchmarku, metody detekcji i strategie unikania. Jak użyć: zanim wynik na publicznym benchmarku uzna się za niezależny, sprawdź nakładanie n-gramów/deduplikację i datę danych; trzymaj prywatny, odłożony zbiór.
Uwaga: detekcja jest niepewna; brak wykrytego zanieczyszczenia nie dowodzi jego braku.

**18. The Machine Learning Reproducibility Checklist** J. Pineau i in. (2020/2021). https://www.cs.mcgill.ca/~jpineau/ReproducibilityChecklist
Co daje: listę tego, co musi być w raporcie: podziały, hiperparametry, liczba uruchomień, błędy losowe, koszt obliczeń. Jak użyć: wypełniaj przy każdym raporcie; brak pozycji traktuj jak brak wyniku, nie drobiazg.
Uwaga: lista poprawia raportowanie, nie poprawność wniosków.

**19. A Coefficient of Agreement for Nominal Scales** J. Cohen (1960). https://journals.sagepub.com/doi/10.1177/001316446002000104
Co daje: kappę: zgodność po odjęciu trafień przypadkowych dla dwóch annotatorów i etykiet nominalnych. Jak użyć: przy podwójnym etykietowaniu min. 20% próbki (≥60 przykładów) podaj κ z CI bootstrapowym, per klasa i dla całości.
Uwaga: κ zależy od rozpowszechnienia klas (paradoks kappa); wysoka wartość to spójność procesu, nie poprawność etykiet.

**20. Answering the Call for a Standard Reliability Measure for Coding Data** A. F. Hayes, K. Krippendorff (2007). https://www.asc.upenn.edu/sites/default/files/2021-03/Answering%20the%20Call%20for%20a%20Standard%20Reliability%20Measure%20for%20Coding%20Data.pdf
Co daje: alpha Krippendorffa jako ogólną miarę rzetelności: dowolna liczba annotatorów, braki, różne skale. Jak użyć: gdy jest >2 annotatorów albo części etykiet brakuje, licz alpha zamiast kappy; podaj liczbę jednostek i CI.
Uwaga: nawet α > 0,8 nie oznacza poprawnych etykiet; to spójność. Przedziały dla kappa też zależą od prevalencji: https://pmc.ncbi.nlm.nih.gov/articles/PMC4974794 (bez kropki na końcu).

## F. Przepisy: pytanie → test → co raportować (n = 20–250)

| Pytanie | n | Test / metoda | Raportuj |
|---|---:|---|---|
| Jak dokładna jest jedna metoda? | 20–250 | Wilson 95%; Clopper–Pearson, gdy potrzebna gwarancja | k/n, CI, n |
| Czy A różni się od B? | 20–250 | 20–50: dokładny McNemar + bootstrap; 50–250: McNemar z korekcją, 5×2 CV gdy można trenować wielokrotnie | b, c, Δ pp, 95% CI, p, MDE |
| Czy A nie jest gorszy o >2 pp / czy jest równoważny? | 50–250 | jednostronny non-inferiority (50–250) lub TOST (100–250) | Δ i 90% CI vs margines |
| Czy A bije baseline? | 50–250 | McNemar na wspólnych predykcjach out-of-fold; Holm przy wielu testach | Δ, CI, p_holm |
| Jaka jest niepewność F1? | 50–250 | bootstrap po grupach (nie po zdaniach) | F1, 95% CI |
| Czy dobór progu się przetrenował? | 100–250 | nested CV albo osobny zbiór do wyboru i raportu | wynik zewnętrzny ± CI |
| Czy annotatorzy się zgadzają? | ≥60 podwójnie | κ (2 osoby) lub α (>2 lub braki) + bootstrap CI | κ/α, CI, liczba pozycji |

Zasady niezależne od n:
- n < 20 albo klasa ma 1–2 przykłady: nie porównuj. Podaj k/n z Clopper–Pearsonem i napisz „nie rozstrzyga”.
- Jedna metoda, jeden zbiór: nie ma czego testować. Test istotności dotyczy różnicy, nie poziomu.
- Różne zbiory lub różne podzbiory przykładów: McNemar nie pasuje. Wróć do wspólnej próby albo raportuj osobno.
- p > 0,05 nie znaczy „brak różnicy”. Znaczy „nie wykryto różnicy przy tym n”; do twierdzenia o braku różnicy potrzebny jest TOST.
- Przy >1 porównaniu ustal rodzinę testów przed analizą i użyj Holma w obrębie rodziny.
- Przy danych skorelowanych (grupy, parafrazy) próbkuj/permutuj grupy, nie pojedyncze przykłady.

## G. Minimalny raport z jednego porównania

1. n, liczba grup, definicja metryki, wersja i fingerprint danych.
2. Dla każdej metody: wartość punktowa i 95% CI (Wilson albo bootstrap).
3. Różnica z 95% CI, kierunek i jednostka (pp, F1, tokeny, sekundy).
4. Test: nazwa, jednostronny/dwustronny, dokładny/przybliżony, czy parowany.
5. Wszystkie porównania (także nieistotne), z oznaczeniem „pre-registered” vs „eksploracyjne”; ograniczenia: co mogło przeciec, czego nie mierzono, czego test nie dowodzi.

## H. Czego nie robić

- Nie porównuj 84% vs 86% przy n=50 bez CI: MDE jest wtedy wielokrotnie większe niż ta różnica.
- Nie wybieraj progu na walidacji i nie raportuj tej samej walidacji jako niezależnej oceny.
- Nie mieszaj danych syntetycznych z realnymi w jednej tabeli bez oznaczenia.
- Nie raportuj tylko p albo tylko średniej z 3 seedów.
- Nie licz zdań jako niezależnych, jeśli pochodzą z tej samej grupy/parafrazy.
- Nie używaj publicznego benchmarku jako zamiennika własnej domeny: contamination i różny rozkład to nie teoria.

## Dla WindUp Gate

- Obecny `reports/calibration-validation.md` ma dobre zastrzeżenia; brakuje McNemara/bootstrapu na różnicach i TOST dla H1.
- Przy walidacji 50 przykładów raportuj CI przy każdym progu, a decyzję o progu podejmuj tylko na osobnym zbiorze.
- H1 (2 pp) jest hipotezą równoważności/non-inferiority. Przed jej testem policz n; przy n=50 to nie ma szans.
- Każdy raport powinien mieć sekcję „co sprawdzono i co mogło przeciec” według listy Kapoora.
