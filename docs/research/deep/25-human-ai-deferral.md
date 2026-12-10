# 25. Deferral do człowieka i komplementarność człowiek–AI (deep)

Data: 2026-12-09. Pogłębienie `18-human-eval-judge.md`, `13-decision-theory-confidence.md`
i `01-selective-conformal.md`; uzupełnia `17` o drugi rodzaj odroczenia: nie model→LLM,
lecz model→człowiek. `websearch` działał; Firecrawl nie był używany (wymaga klucza API).
Linki pochodzą wyłącznie z wyników wyszukiwania. Nie czytałem pełnych prac, więc liczby
oznaczam „według abstraktu” lub „z tekstu wyniku”. Survey L2D jest już opisany w `01`.

## A. Learning to defer do człowieka

**1. Consistent Estimators for Learning to Defer to an Expert** H. Mozannar, D. Sontag (ICML 2020). https://proceedings.mlr.press/v119/mozannar20b.html
Co daje / jak użyć: koszt systemu = koszt klasyfikatora przy predykcji + koszt eksperta przy odroczeniu; autorzy dają spójny surrogate loss przez redukcję do cost-sensitive learningu, a Bayes-optimalny rejector odracza, gdy największy posterior modelu jest mniejszy niż `P(Y=M|x)`. To wzór na trzecią akcję Gate z osobnym `p_H` i `c_H`.
Zastrzeżenie: ekspert jest probabilistyczny i stacjonarny; realny człowiek zmienia się między przykładami.

**2. Exploiting Human-AI Dependence for Learning to Defer** Y. Wei i in. (ICML 2024). https://proceedings.mlr.press/v235/wei24a.html
Co daje / jak użyć: „dependent Bayes optimality”: deferuj, gdy `P(Y≠r, Y=M|x) > P(Y=r, M≠Y|x)`; wspólne sukcesy modelu i człowieka nie są zyskiem z odroczenia. Użyj tego przy szacowaniu wartości człowieka, inaczej przecenisz ją o przypadki, gdzie obaj trafiają.
Zastrzeżenie: wymaga tripletów (predykcja modelu, decyzja człowieka, prawda), czyli kosztownej adnotacji.

**3. Learning to Defer with Limited Expert Predictions** P. Hemmer i in. (AAAI 2023). https://arxiv.org/html/2304.07306
Co daje / jak użyć: trzy kroki – embedding, „expertise predictor” (binarnie: ekspert poprawny czy nie) i syntetyczne predykcje eksperta dla przykładów bez jego etykiety. To przepis na nasz problem: człowiek opisuje małą próbkę, resztę jego zachowania modelujemy.
Zastrzeżenie: CIFAR-100 ze sztucznym ekspertem i NIH z radiolożkami; przeniesienie na Gate wymaga własnego pomiaru.

**4. Cost-Sensitive Learning to Defer to Multiple Experts with Workload Constraints (DeCCaF)** autorzy nieustaleni w tej sesji (2024). https://arxiv.org/abs/2403.06906v3
Co daje / jak użyć: deferral ważony kosztem błędu typu I/II, przy tylko jednej predykcji eksperta na przykład i z ograniczeniem obciążenia pracą (constraint programming). Jeśli Gate kiedyś kieruje do człowieka, musi mieć limit odroczeń – to ten framework.
Zastrzeżenie: według abstraktu średnia redukcja kosztu błędu 8,4% na 9 syntetycznych analitykach fraudowych; liczby nie przenoszą się.

**5. Probabilistic Learning to Defer: Handling Missing Expert Annotations and Controlling Workload Distribution** C. Nguyen, T.-T. Do, G. Carneiro (ICLR 2025). https://proceedings.iclr.cc/paper_files/paper/2025/hash/78df0f831fbe5854349dbdfccde7ee5d-Abstract-Conference.html
Co daje / jak użyć: mixture-of-experts + EM obsługuje brakujące adnotacje ekspertów i wymusza zadaną dystrybucję pracy między człowieka a AI. Pokazuje, jak trenować, gdy nie każdy przykład ma odpowiedź człowieka.
Zastrzeżenie: eksperci mają tam 80–99% accuracy (z tekstu); człowiek przy 5 klasach może być dużo gorszy.

## B. Komplementarność i wydajność zespołu

**6. When combinations of humans and AI are useful: A systematic review and meta-analysis** M. Vaccaro, A. Almaatouq, T. Malone (Nature Human Behaviour 2024). https://www.nature.com/articles/s41562-024-02024-1
Co daje / jak użyć: 106 eksperymentów, 370 efektów: zespół człowiek–AI wypada gorzej niż najlepszy z członków (Hedges g = −0,23; 95% CI −0,39 do −0,07), lepiej niż sam człowiek (g = 0,64); gdy AI jest lepsze od człowieka, kombinacja traci (g = −0,54), gdy człowiek jest lepszy – zyskuje (g = 0,46). Główna metryka eksperymentu z człowiekiem: zespół kontra `max(człowiek, AI)`.
Zastrzeżenie: badania 2020–2023, głównie decyzje w laboratorium; liczby według abstraktu.

**7. Does the Whole Exceed its Parts? The Effect of AI Explanations on Complementary Team Performance** G. Bansal i in. (CHI 2021). https://dl.acm.org/doi/10.1145/3411764.3445717
Co daje / jak użyć: ponad 1500 uczestników w 3 zadaniach; wyjaśnienia nie zwiększyły przewagi komplementarnej nad samą pewnością modelu, za to zwiększyły szansę przyjęcia rekomendacji niezależnie od jej poprawności. Jeśli Gate pokazuje wynik człowiekowi, ten efekt trzeba uwzględnić.
Zastrzeżenie: crowdworkerzy, nie eksperci; wzorzec zgadza się jednak z innymi pracami.

## C. Odpowiednia zależność, over- i under-reliance

**8. Appropriate Reliance on AI Advice: Conceptualization and the Effect of Explanations** M. Schemmer i in. (CHI 2023). https://arxiv.org/html/2302.02187v3
Co daje / jak użyć: definiuje RAIR (relative AI reliance) i RSR (relative self-reliance) z decyzji przed i po radzie; w eksperymencie wyjaśnienia podniosły RAIR z ~29,6% do ~38,9%, nie zmieniając RSR (~70%). Raportuj te dwie liczby zamiast jednej „zgodności z AI”.
Zastrzeżenie: wymaga protokołu judge–advisor (decyzja → rada → decyzja) i wielu przypadków, gdzie człowiek i AI się różnią.

**9. Exploring automation bias in human–AI collaboration: a review and implications for explainable AI** autorzy nieustaleni w tej sesji (AI & Society 2025). https://link.springer.com/article/10.1007/s00146-025-02422-7
Co daje / jak użyć: przegląd 35 prac (2015–2025): over-reliance zależy od zaufania, trudności, obciążenia i ekspertyzy; XAI często nie poprawia trafności, a bywa heurystyką wzmacniającą złe zaufanie. Projektuj interakcję tak, by wymuszała weryfikację, nie kolejny ładny opis.
Zastrzeżenie: przegląd, nie eksperyment; autorzy nieustaleni w tej sesji.

**10. Explanations Can Reduce Overreliance on AI Systems During Decision-Making** Vasconcelos i in. (2023). https://arxiv.org/html/2212.06823v2
Co daje / jak użyć: 5 badań, N=731; wyjaśnienia redukują over-reliance, gdy obniżają koszt weryfikacji, a nie gdy są tylko „ładniejsze” (rama koszt–korzyść). Chcesz, by człowiek sprawdzał Gate – obniż koszt sprawdzenia, nie dodawaj tekstu.
Zastrzeżenie: labirynt i symulowane AI, nie polskie polecenia; według abstraktu.

**11. Underreliance Harms Human-AI Collaboration More Than Overreliance in Medical Imaging** autorzy nieustaleni w tej sesji (2024). https://doi.org/10.31219/osf.io/4wv8j
Co daje / jak użyć: 125 uczestników (radiolodzy i nowicjusze), 50 przypadków CT; pomijanie poprawnej rady AI szkodziło wydajności bardziej niż przyjmowanie błędnej, a XAI zmniejszało under-reliance. Przed dodaniem człowieka sprawdź, czy problemem nie jest ignorowanie AI.
Zastrzeżenie: według abstraktu; rada AI była sztucznie generowana.

## D. Predykcja, rada i ludzki osąd

**12. Human Decisions and Machine Predictions** J. Kleinberg, H. Lakkaraju, J. Leskovec, J. Ludwig, S. Mullainathan (QJE 2018). https://doi.org/10.1093/qje/qjx032
Co daje / jak użyć: rozdziela `data → prediction` od `prediction → decision` na decyzjach sędziów o areszcie; według abstraktu symulacja daje do 24,7% mniej przestępstw przy tym samym odsetku aresztów albo do 41,9% mniej aresztów bez wzrostu przestępczości. Lekcja: oceniaj decyzje i ich koszt, nie accuracy predykcji.
Zastrzeżenie: wymaga założeń kontrfaktycznych i quasi-losowego przydziału sędziów; liczb nie przenoś.

**13. A meta-analysis of the weight of advice in decision-making** autorzy nieustaleni w tej sesji (Current Psychology 2022). https://link.springer.com/article/10.1007/s12144-022-03573-2
Co daje / jak użyć: 53 artykuły, 129 zbiorów, 346 efektów: ludzie przesuwają ocenę średnio o 39% w stronę rady; najsilniejszy moderator to informacja o jakości doradcy. W eksperymencie z Gate mierz, ile człowiek waży radę, zamiast zakładać przyjęcie lub odrzucenie.
Zastrzeżenie: autorzy nieustaleni w tej sesji; zadania szacunkowe, nie klasyfikacja intencji.

**14. The relative influence of advice from human experts and statistical methods on forecast adjustments** D. Önkal i in. (2009). https://onlinelibrary.wiley.com/doi/10.1002/bdm.637
Co daje / jak użyć: ta sama rada opisana jako pochodząca od człowieka eksperta albo od metody statystycznej: statystyczna była dyskontowana mocniej, a przy dwóch różnych źródłach człowiek dostawał więcej uwagi. Etykieta „LLM” kontra „człowiek” zmieni sposób użycia identycznej rady.
Zastrzeżenie: prognozy cen akcji; wynik z 2009 r. może się nie przenosić na dzisiejsze zaufanie do modeli.

## E. Modelowanie ekspertyzy i zaszumione etykiety

**15. Designing Closed Human-in-the-loop Deferral Pipelines** autorzy nieustaleni w tej sesji (2022). https://arxiv.org/html/2202.04718
Co daje / jak użyć: gdy ten sam omylny człowiek daje etykiety treningowe i jest ekspertem przy deferralu, nie ma oracle; autorzy pokazują propagację błędu i obciążenia grup oraz proponują prior podobieństwa ekspert–przykład, by zainicjować deferrer. U nas: trzymaj mały, niezależnie oznaczony gold set.
Zastrzeżenie: analiza teoretyczna + dwa zadania; autorzy nieustaleni w tej sesji.

**16. Expert-Agnostic Learning to Defer (EA-L2D)** autorzy nieustaleni w tej sesji (2025). https://arxiv.org/html/2502.10533v2
Co daje / jak użyć: modeluje accuracy eksperta per klasa jako Beta-Binomial (posterior mean i wariancja), więc nowego człowieka opisuje kilka przykładów, a deferrer widzi niepewność tej estymaty. Dokładnie to, czego potrzeba przy jednym człowieku i małej próbce.
Zastrzeżenie: preprint; oceny na syntetycznych ekspertach i danych medycznych.

## F. Adnotacja i eskalacja jako deferral

**17. Collaborative Adaptive Labeling with Imperfect Labelers and Selective Expert Escalation** XR, J. Wang i in. (warsztat ICML 2026). https://jswangberkeley.github.io/papers/2026-collaborative-adaptive-labeling-icml-workshop.pdf
Co daje / jak użyć: akcje GOLD (ekspert), SILVER (tani etykieciarz lub sędzia AI), NONE (odroczenie w tej rundzie) pod budżetem; etykieta srebrna jest tanim sygnałem diagnostycznym, kiedy eskalując do złota, a adaptacyjny zbiór etykiet wymaga korekty w estymatorze. To wzór na „adnotację jako deferral”.
Zastrzeżenie: warsztat, nie pełna recenzja; autorzy częściowo nieustaleni w tej sesji.

**18. LLM Performance Predictors: Learning When to Escalate in Hybrid Human-AI Moderation Systems** autorzy nieustaleni w tej sesji (2026). https://arxiv.org/html/2601.07006v1
Co daje / jak użyć: meta-model przewiduje poprawność LLM (log-prob, entropia, wskaźniki przypisania niepewności) i eskaluje do człowieka przy progu minimalizującym oczekiwany koszt `C(τ) = c_mis·FP + (c_rev−c_mis)·TN + c_rev·FN`. Gotowy szablon polityki „LLM, a gdy ryzyko – człowiek”.
Zastrzeżenie: według tekstu przyjęto `c_rev/c_mis ≈ 0,64`; oszczędności (np. $132→$38) dotyczą moderacji OpenAI, nie Gate; preprint 2026.

## Co to znaczy dla WindUp Gate

1. **Tak, ale jako trzecia akcja z własnym kosztem.** Polityka: `local`, `llm`, `human`;
   reguła to to samo EU z `c_H >> c_D >> c_A`. Człowiek opłaca się przy wysokim `V+K`,
   nie przy samej niepewności.
2. **Człowiek nie jest oracle.** `p_H(x)` zmienia się per klasa i per przykład; przy
   5 klasach i małej próbce modeluj ją per klasa z Beta-Binomial i shrinkage (jak EA-L2D).
3. **Człowiek, który widzi radę, to inny człowiek.** Protokół: decyzja w ciemno →
   rada → decyzja finalna (JAS); raportuj RAIR/RSR i odsetek zmiany decyzji.
4. **Zamknięta pętla.** Jeśli etykiety człowieka są też prawdą ewaluacyjną, błąd się
   propaguje (pozycja 15). Potrzebny mały, niezależny gold set.
5. **Metryka główna: zespół kontra najlepszy członek** (pozycja 6), nie „zespół > człowiek”.
   Raportuj augmentation i synergy osobno.
6. **Minimalny eksperyment offline (bez UI):** 60–100 przykładów z walidacji,
   warstwowanych po pewności Gate (pewne / niepewne / `other`); dla każdego: Gate + score,
   odpowiedź LLM i zaślepiona odpowiedź człowieka. Porównaj polityki: zawsze LLM,
   zawsze człowiek, Gate→LLM, Gate→człowiek tylko na fallbacku. Raportuj accuracy, koszt
   (czas·stawka + cena), odsetek deferrali i bootstrap CI po grupach. Przy n≈50 MDE to
   15–24 pp, więc to pilot: gdy CI obejmuje 0, wynik jest **nierozstrzygnięty**.
7. **Kryterium falsyfikacji:** jeśli na regionie fallbacku LLM ≥ człowiek, deferral do
   człowieka to koszt bez zysku. Jeśli człowiek wygrywa tylko w jednej klasie, reguła musi
   być klasowa, nie globalna.
