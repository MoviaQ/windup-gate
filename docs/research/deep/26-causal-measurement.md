# 26. Pomiar przyczynowy wartości Gate: offline i online

Data: 2026-12-09. Uzupełnia `00-synthesis.md` (H1), `deep/05` i `deep/06`.
Wyszukiwanie: `websearch` działał dla większości zapytań (trzy zapytania chwilowo nie odpowiedziały; dwa powtórzone się udały). Firecrawl nie był używany. Nie czytałem pełnych prac; liczby z abstraktów oznaczam „według abstraktu”. Linki pochodzą wyłącznie z wyników wyszukiwania.
H1 to pytanie o efekt interwencji („co się zmieni, gdy wstawię Gate?”), a nie o korelację („czy Gate zgadza się z etykietami?”). Zwykłe accuracy odpowiada na to drugie i tylko opisuje predykcję na ustalonej próbce. Żeby odpowiedzieć na pierwsze, potrzebna jest kontrfaktyczna porównywarka: randomizacja albo logi z zapisanymi prawdopodobieństwami akcji, jedna metryka decyzyjna (koszt na rozwiązane zadanie), guardrail jakości i moc policzona przed eksperymentem.

## A. Podstawy eksperymentu online

**1. Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing (Kohavi, Tang, Xu, 2020).** https://experimentguide.com/
Co daje: kompletny warsztat eksperymentu: OEC (jedna metryka celu), guardrails, testy A/A, SRM, carryover, moc i typowe pułapki organizacyjne.
Jak użyć: OEC Gate = koszt na rozwiązane zadanie; guardrail = jakość końcowa (non-inferiority 2 pp), p95 opóźnienia, odsetek błędów; przed A/B uruchom A/A.
Uwaga: książka o produktach webowych w skali; nie rozwiązuje naszego małego n; nie czytałem całości.
## B. Interferencja: gdy Gate dzieli zasób z wieloma użytkownikami

**2. Beyond A/B Testing: A Practical Introduction to Switchback Experiments (Bojinov, 2025).** https://www.ibojinov.com/post/beyond-a-b-testing-a-practical-introduction-to-switchback-experiments
Co daje: przystępne wyjaśnienie switchbacku: jednostka (np. miasto) na przemian dostaje A i B w losowych okresach, więc problem interference zamienia się w problem carryover.
Jak użyć: jeśli Gate ma wspólny cache, kolejkę albo stan między sesjami, randomizuj bloki czasu, nie pojedyncze żądania; wybierz długość okresu, liczbę przełączeń i losową kolejność.
Uwaga: wpis blogowy, nie dowód; okres musi być dłuższy niż pamięć stanu, inaczej efekt przecieka między blokami.
**3. Design and Analysis of Switchback Experiments (Bojinov, Simchi-Levi, Zhao, 2022).** https://pubsonline.informs.org/doi/abs/10.1287/mnsc.2022.4583
Co daje: optymalny projekt switchbacku dla założonego rzędu carryover m, dokładne p-value z randomizacji i przedziały ufności z twierdzenia granicznego dla skończonej populacji; procedurę oszacowania m z danych.
Jak użyć: zmierz, jak długo utrzymuje się efekt (cache, rozgrzany model, kolejka), oszacuj m, dobierz długość bloku i raportuj CI, nie punkt.
Uwaga: gdy m jest porównywalne z horyzontem T, wariancja może uniemożliwić wniosek; metoda nie korzysta z kowariantów.

## C. Czułość metryk

**4. Improving the sensitivity of online controlled experiments by utilizing pre-experiment data (Deng, Xu, Kohavi, Walker, 2013).** https://exp-platform.com/cuped
Co daje: CUPED: dane sprzed eksperymentu jako kowariat zmniejszają wariancję bez zmiany estymowanego efektu; według abstraktu na Bing około 50% mniej wariancji, czyli moc jak przy połowie ruchu.
Jak użyć: dla każdego żądania zapisz metrykę sprzed ekspozycji (np. historyczny koszt lub czas), policz kowariat przed przypisaniem i porównuj skorygowane średnie.
Uwaga: kowariat musi być niezależny od leczenia i mierzony przed nim; zysk zależy od korelacji, a przy małej próbce estymacja θ sama dodaje szum.
**5. Applying the Delta Method in Metric Analytics: A Practical Guide with Novel Ideas (Deng i in., 2018).** https://arxiv.org/html/1803.06336v4
Co daje: praktyczne wzory na błąd standardowy metryk ilorazowych (np. koszt na rozwiązane zadanie), percentyli i metryk klastrowych; pokazuje, dlaczego naiwny t-test na ilorazie jest zły.
Jak użyć: jeśli Gate raportuje „coverage = rozwiązane/wszystkie” albo „koszt/zadanie”, licz SE metodą delty albo bootstrapem po klastrze (zadanie, sesja), nie na surowych obserwacjach.
Uwaga: przybliżenie asymptotyczne; przy n = 20–50 raportuj bootstrap i sprawdź pokrycie na symulacji.

## D. Testy sekwencyjne i podglądanie

**6. Peeking at A/B Tests (Johari, Koomen, Pekelis, Walsh, 2017).** https://dl.acm.org/doi/10.1145/3097983.3097992
Co daje: zawsze ważne p-value i przedziały ufności (mSPRT); ciągłe podglądanie przy stałej próbce potrafi według abstraktu zawyżyć odsetek fałszywych trafień 5–10×, a metoda tego unika.
Jak użyć: jeśli decyzję o Gate podejmujesz na bieżąco z dashboardu, używaj sekwencyjnych CI albo zapisz z góry n i nie patrz wcześniej.
Uwaga: testy sekwencyjne mają mniejszą moc niż ustalone n, gdy n jest znane; wymaga wyboru dystrybucji mieszającej.
## E. Wiele metryk i guardrail

**7. Risk-Aware Product Decisions in A/B Tests with Multiple Metrics (Spotify Engineering, 2024).** https://engineering.atspotify.com/2024/3/risk-aware-product-decisions-in-a-b-tests-with-multiple-metrics
Co daje: jawny podział metryk na sukces, guardrail, deteriorację i jakość testu; reguła decyzyjna: wyślij, gdy sukces jest istotnie lepszy, a każdy guardrail istotnie nie gorszy o margines.
Jak użyć: dla Gate: sukces = redukcja kosztu; guardrail = jakość z testem non-inferiority 2 pp i p95 czasu; jakość testu = SRM i pre-exposure bias. Guardraili nie koryguje się jak testów wielokrotnych, ale koryguje się moc.
Uwaga: blog; wersja formalna (Schultzberg i in., 2026, ScienceDirect) opiera się na symulacjach Monte Carlo.
**8. Online multiple testing with e-values (Xu, Ramdas, 2024).** https://proceedings.mlr.press/v238/xu24a/xu24a.pdf
Co daje: kontrolę FDR, gdy hipotezy napływają strumieniem (kolejne eksperymenty), bez znanej z góry liczby testów; e-LOND osiąga poziomy LOND przy dowolnej zależności.
Jak użyć: jeśli zespół uruchamia wiele eksperymentów Gate, ustal rodzinę i kontroluj FDR na poziomie strumienia, nie pojedynczego testu.
Uwaga: FDR ≠ FWER; wybór rodziny jest decyzją merytoryczną, nie statystyczną.

## F. Bayesian

**9. Why Spotify Is Not Using Bayesian A/B Testing (Spotify Engineering, 2026).** https://engineering.atspotify.com/2026/9/why-spotify-is-not-using-bayesian-a-b-testing
Co daje: rozdziela „nie dbam o FPR” od konfiguracji z ograniczonym FPR (np. zatrzymanie na Bayes factor); pokazuje, że płaski prior nie shrinkuje i nie naprawia winner's curse.
Jak użyć: przed przyjęciem wyniku bayesowskiego sprawdź, czy narzędzie ma gwarancję przy opcjonalnym zatrzymaniu, czy tylko ładną interpretację posterioru; porównaj decyzję przy kilku priorach.
Uwaga: to stanowisko zespołu, nie twierdzenie matematyczne; argumenty o martingale są poprawne, ale wybór narzędzia zależy od celu.

## G. Quasi-eksperymenty i propensity

**10. Difference-in-Differences Designs: A Practitioner's Guide (Baker, Callaway, Cunningham, Goodman-Bacon, Sant'Anna, 2026).** https://www.aeaweb.org/articles?id=10.1257/jel.20251650
Co daje: ramy dla DiD: kanoniczne 2×2, kowarianty, wagi, wiele okresów i staggered treatment; ostrzega przed naiwnym TWFE.
Jak użyć: jeśli Gate wdrażasz stopniowo (zespoły, dni), porównaj zmianę przed/po z grupą jeszcze nietraktowaną; sprawdź pre-trendy i raportuj wrażliwość na parallel trends.
Uwaga: parallel trends nie da się udowodnić; w staggered design różne wagi mogą dać sprzeczne wyniki.
**11. An Introduction to Propensity Score Methods for Reducing the Effects of Confounding in Observational Studies (Austin, 2011).** https://pmc.ncbi.nlm.nih.gov/articles/PMC3144483
Co daje: definicję propensity score i cztery metody (matching, stratyfikacja, IPTW, korekta o PS); warunek ignorowalności.
Jak użyć: gdy Gate loguje decyzje starej polityki, oszacuj PS wyboru akcji, przewaguj do rozkładu docelowego i raportuj balans oraz overlap przed efektem.
Uwaga: tylko zaobserwowane konfutory; brak overlap oznacza, że wynik jest ekstrapolacją.

## H. Off-policy evaluation

**12. A Review of Off-Policy Evaluation in Reinforcement Learning (2022).** https://arxiv.org/html/2212.06355
Co daje: formalne warunki OPE (consistency, unconfoundedness, positivity) i trzy estymatory: importance sampling, SNIPS, doubly robust.
Jak użyć: potraktuj log Gate jako dane od „polityki zachowawczej”: dla każdego żądania zapisz prawdopodobieństwo podjętej akcji; oceń nowy próg wzorem SNIPS/DR.
Uwaga: OPE jest tylko tak dobre jak zapisane prawdopodobieństwa i wsparcie; poza wsparciem estymator kłamie z małą wariancją.
**13. Counterfactual Learning and Evaluation for Recommender Systems: Foundations, Implementations, and Recent Advances (Saito, Joachims, 2021).** https://dl.acm.org/doi/fullHtml/10.1145/3460231.3473320
Co daje: praktyczny tutorial OPE/OPL z Open Bandit Pipeline: jak z logów zrobić „offline A/B”, jak dobrać estymator i jak sprawdzić go na danych z randomizacją.
Jak użyć: zbuduj mały symulator: polityka losowa → log → oceń próg Gate → porównaj OPE z prawdziwym wynikiem; dopiero potem ufaj OPE.
Uwaga: tutorial rekomendacyjny; w Gate akcje są dwie (lokalnie/LLM), więc ważenie jest prostsze, ale wciąż wymaga wsparcia.

## I. Opóźnione wyniki

**14. Evaluating the Surrogate Index as a Decision-Making Tool Using 200 A/B Tests at Netflix (Zhang i in., 2024).** https://arxiv.org/html/2311.11922v2
Co daje: 1098 ramion eksperymentów; 14-dniowy surrogat był według abstraktu ~95% zgodny z efektem 63-dniowym, a przy testach, które naprawdę wdrożono, recall wyniósł 79% i 65%.
Jak użyć: jeśli wynik Gate jest opóźniony, najpierw zmierz na przeszłych eksperymentach, jak często szybka metryka daje tę samą decyzję co długoterminowa; podaj ten odsetek, nie samo „koreluje”.
Uwaga: to zgodność decyzji, nie dowód przyczynowości surrogatu; metryki Netflix mogą nie przenieść się na Gate.

## J. Kontrola jakości danych

**15. Automated Sample Ratio Mismatch (SRM) detection and analysis (Vermeer, Anderson, Acebal, 2022).** https://dl.acm.org/doi/fullHtml/10.1145/3530019.3534982
Co daje: SRM jako pierwszy test jakości: gdy liczebności grup odbiegają od założeń, wynik jest niewiarygodny; automatyzację wykrywania i diagnozy przyczyn.
Jak użyć: przed każdą analizą Gate porównaj planowane i zaobserwowane liczby żądań testem χ²; przy bardzo małym p (typowo 0,001) odrzuć wynik, nie interpretuj.
Uwaga: SRM wskazuje problem, nie jego przyczynę; jego brak nie dowodzi poprawności danych.

## K. Co to znaczy dla Gate

- Accuracy na etykietach intencji mierzy zgodność predykcji z etykietą, a nie efekt wstawienia Gate do systemu. To pytanie o korelację, nie o interwencję.
- Brak kontrfaktycznej drugiej strony: dla jednego żądania widzisz tylko wynik akcji, którą podjęto (lokalny specjalista albo LLM). Bez randomizacji lub zapisanych prawdopodobieństw nie wiesz, co stałoby się inaczej.
- Próg jest częścią polityki, nie danych. Dobrany i oceniony na tym samym zbiorze daje wynik optymistyczny (`06`, Cawley & Talbot).
- Accuracy nie zawiera kosztu Gate (czas, energia, koszt startu) ani kary za błędny routing, która płaci podwójnie.
- Etykieta intencji ≠ sukces zadania. Gate może dobrze rozpoznać intencję i nadal nie poprawić odpowiedzi, jeśli LLM na tych samych przykładach jest równie dobry (nasycenie).
- Przy n = 50 MDE to 15–24 pp (`06`); porównanie 84% vs 86% nie może odpowiedzieć na H1 z marginesem 2 pp.

## L. Minimalny, uczciwy pomiar wartości Gate

1. Pre-register: pytanie, metryka celu (koszt na rozwiązane zadanie), guardrail (jakość, margines 2 pp, jednostronny), n i reguła zatrzymania.
2. Loguj każde żądanie: kontekst, decyzję Gate, confidence, prawdopodobieństwa akcji (propensities), finalną odpowiedź, wynik, tokeny, czas, energię.
3. Offline: policz SNIPS/DR z prawdopodobieństwami; raportuj dolny bound (LCB), wsparcie i efektywną liczbę próbek. Waliduj OPE na małym losowym wycinku, gdzie znasz prawdę.
4. Online: losowo przypisuj żądania do „Gate” i „sam LLM”, warstwowo po intencji; jeśli Gate dzieli stan, użyj switchbacku. A/A przed A/B.
5. Analiza: pary na zadaniu, bootstrap CI, CUPED z okresu sprzed eksperymentu, zawsze ważne CI albo ustalone n bez podglądania.
6. Raportuj: efekt i CI, MDE, SRM, ile wyników opóźnionych, co pominięto. Trzy wyniki bez mieszania: potwierdzone / obalone / nierozstrzygnięte.

## Podsumowanie

- H1 jest hipotezą przyczynową: trzeba porównać polityki, nie policzyć accuracy.
- Najtańsza uczciwa ścieżka: logi z propensities → OPE z LCB → mały RCT (switchback, gdy współdzielony stan).
- Zwykłe porównanie accuracy nie dowodzi wartości Gate: brak kontrfaktycznej drugiej strony, kosztu, progu wybranego na zewnątrz i mocy przy n = 50.
- Guardrail jakości testuj jak non-inferiority, sukces kosztu jak superiority; poprawki mnogości i testy sekwencyjne stosuj w ustalonej rodzinie.
- Przy obecnych danych H1 pozostaje nierozstrzygalna; ten plik opisuje, czym można ją rozstrzygnąć.
