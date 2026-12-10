# 21. Wyjaśnialność i zakwestionowanie decyzji Gate

Data: 2026-12-09. Uzupełnienie plików 00, 01 i deep/13 o wątek wyjaśnień i contestability. Czytałem abstrakty i fragmenty z wyników wyszukiwania, nie pełne prace; liczby oznaczam „według abstraktu”. Firecrawl był zablokowany bez klucza API, więc korzystałem z websearch. Linki pochodzą wyłącznie z wyników wyszukiwania.

## Po co ten plik

Gate zwraca decyzję (local/assist/fallback) z powodem, ale użytkownik widzi dziś głównie JSON. Wyjaśnienie pomaga tylko wtedy, gdy odpowiada na pytanie użytkownika, jest wierne temu, co policzył model, i pozwala decyzję zakwestionować. Poniżej dowody na to, co pokazywać, co logować i czego nie obiecywać.

## 1. Metody wyjaśnień dla klasyfikatorów tekstu

- **LIME: „Why Should I Trust You?”** (Ribeiro, Singh, Guestrin, 2016) — https://arxiv.org/abs/1602.04938
  Co daje: interpretowalny model liniowy uczony lokalnie wokół jednej predykcji; dla tekstu usuwa słowa i pokazuje, które zmieniają wynik. Jak użyć: przy błędzie Gate pokaż kilka słów o największym wpływie, nie heatmapę całego zdania.
  Ostrożnie: próbkowanie jest losowe, wyjaśnienie bywa niestabilne i nie jest z definicji wierne modelowi.
- **SHAP: A Unified Approach to Interpreting Model Predictions** (Lundberg, Lee, 2017) — https://arxiv.org/abs/1705.07874
  Co daje: jedną rodzinę przypisań opartą na wartościach Shapleya, z aksjomatami spójności; dla modelu liniowego wkład cechy to współczynnik × (wartość − średnia), zakładając niezależność cech (według dokumentacji SHAP). Jak użyć: pokaż wkład tokenów do logitu klasy i sumę do wyniku; globalnie najważniejsze tokeny licz na `train`.
  Ostrożnie: przy zależnych cechach wynik zależy od przyjętej „gry” (interwencyjnej albo warunkowej), więc nie ma jednego prawdziwego wyjaśnienia.
- **Integrated Gradients** (Sundararajan, Taly, Yan, 2017) — https://arxiv.org/abs/1703.01365
  Co daje: przypisanie jako całka gradientu po odcinku od baseline'u do wejścia; spełnia aksjomat kompletności (suma wkładów równa zmianie wyniku). Jak użyć: jako sanity check wyjaśnień modelu liniowego, dla którego IG da się policzyć jawnie.
  Ostrożnie: wynik zależy od wyboru baseline'u, a „gradient” jest dla użytkownika mniej zrozumiały niż słowa.
- **Evaluating the visualization of what a DNN has learned** (Samek i in., 2015) — https://arxiv.org/abs/1509.06321
  Co daje: ocenę heatmap przez zaburzanie regionów wejścia i pomiar spadku wyniku (AOPC), zamiast oceny „na oko”. Jak użyć: sprawdź, czy usunięcie tokenów wskazanych jako ważne obniża prawdopodobieństwo klasy bardziej niż usunięcie losowych.
  Ostrożnie: zaburzony tekst schodzi z rozkładu danych, więc spadek może mierzyć dziwność, a nie ważność.

## 2. Wierność i ocena wyjaśnień

- **Towards Faithfully Interpretable NLP Systems** (Jacovi, Goldberg, 2020) — https://arxiv.org/abs/2004.03685
  Co daje: rozdziela wierność (faithfulness) od prawdopodobieństwa, że wyjaśnienie wygląda sensownie (plausibility); proponuje oceniać wierność bez ludzkiego osądu i w skali stopniowej, nie binarnej. Jak użyć: w Gate mierz wierność perturbacją, a zrozumiałość osobnym testem z ludźmi.
  Ostrożnie: nie ma doskonałej prawdy odniesienia dla wyjaśnienia; metryki są proxy.
- **Towards A Rigorous Science of Interpretable Machine Learning** (Doshi-Velez, Kim, 2017) — https://ar5iv.labs.arxiv.org/html/1702.08608
  Co daje: taksonomię oceny: application-grounded (prawdziwi ludzie, prawdziwe zadanie), human-grounded (ludzie, uproszczone zadanie) i functionally-grounded (proxy, bez ludzi). Jak użyć: dla Gate najpierw human-grounded test „czy użytkownik potrafi przewidzieć decyzję z wyjaśnienia”, potem application-grounded.
  Ostrożnie: sparsity albo „ładny wykres” to proxy, nie dowód zrozumiałości.
- **Sanity Checks for Saliency Maps** (Adebayo i in., 2018) — https://proceedings.neurips.cc/paper_files/paper/2018/file/294a8ed24b1ad22ec2e7efea049b8737-Paper.pdf
  Co daje: test, czy wyjaśnienie w ogóle zależy od modelu: randomizacja wag i etykiet powinna zniszczyć wyjaśnienie; część metod tego nie przechodzi. Jak użyć: każdą metodę wyjaśnień pokazywaną użytkownikowi przepuść przez ten test przed wdrożeniem.
  Ostrożnie: eksperymenty są obrazowe, a późniejsza praca dyskutuje szczegóły metodologii; lekcja „sprawdź inwariancję” przenosi się na tekst.

## 3. Globalne vs lokalne i kiedy wyjaśnienie szkodzi

- **Interpreting Interpretability** (Kaur i in., 2020) — https://dl.acm.org/doi/10.1145/3313831.3376219
  Co daje: według abstraktu badanie 11 data scientistów + ankieta 197 osób: użytkownicy nadmiernie ufają narzędziom interpretowalności i źle rozumieją ich osie. Jak użyć: testuj wyjaśnienia na osobach spoza zespołu i sprawdzaj, czy naprawdę rozumieją skalę.
  Ostrożnie: GAM/SHAP, dane tabelaryczne, jedna firma; wynik przenosi się jako ostrzeżenie, nie jako pomiar.
- **Does the Whole Exceed its Parts?** (Bansal i in., 2021) — https://arxiv.org/abs/2006.14779
  Co daje: według abstraktu na trzech zadaniach wyjaśnienia zwiększyły skłonność do przyjęcia rekomendacji AI niezależnie od jej poprawności, bez poprawy ponad samą pewność. Jak użyć: nie pokazuj wyjaśnienia jako ozdobnika przy każdej decyzji; mierz over-reliance po jego dodaniu.
  Ostrożnie: crowdsourcing i zadania tekstowe, nie decyzje wysokiej stawki.
- **Stop Explaining Black Box Machine Learning Models for High Stakes Decisions** (Rudin, 2019) — https://arxiv.org/abs/1811.10154
  Co daje: argument, że wyjaśnienia post-hoc są z natury przybliżeniem, więc lepiej używać modeli interpretowalnych z góry. Jak użyć: Gate ma TF-IDF + regresję logistyczną, czyli model liniowy — pokazuj jego własne współczynniki zamiast LIME na nim.
  Ostrożnie: interpretowalność zależy od domeny; liniowy model nadal wymaga ostrożności przy skorelowanych tokenach.

## 4. Prawo, contestability i nadzór człowieka

- **Why a Right to Explanation of Automated Decision-Making Does Not Exist in the GDPR** (Wachter, Mittelstadt, Floridi, 2017) — https://academic.oup.com/idpl/article/7/2/76/3860948
  Co daje: według abstraktu GDPR nie daje prawa do wyjaśnienia konkretnej decyzji; daje „prawo do informacji” (art. 13–15) o logice, znaczeniu i przewidywanych skutkach, a art. 22 jest wąski i niejednoznaczny. Jak użyć: nie nazywaj swojego wyjaśnienia „prawnym prawem do wyjaśnienia”; zaprojektuj je jako użyteczną informację.
  Ostrożnie: to analiza prawna, a nie wyrok sądu; późniejsze wytyczne EDPB częściowo zmieniają obraz.
- **Meaningful Information and the Right to Explanation** (Selbst, Powles, 2017/2018) — http://proceedings.mlr.press/v81/selbst18a/selbst18a.pdf
  Co daje: przeciwna interpretacja: „meaningful information about the logic involved” to prawo do wyjaśnienia co najmniej systemu, a nie tylko suchej informacji ex ante. Jak użyć: rozdziel dokumentację systemu (globalną) od wyjaśnienia pojedynczej decyzji (lokalnego).
  Ostrożnie: obie interpretacje współistnieją; Recital 71 nie jest wiążący.
- **Counterfactual Explanations without Opening the Black Box** (Wachter, Mittelstadt, Russell, 2018) — https://arxiv.org/abs/1711.00399
  Co daje: bezwarunkowe kontrfaktyczne wyjaśnienia (najmniejsza zmiana, która dałaby inny wynik) jako pomoc w zrozumieniu, zakwestionowaniu i zmianie przyszłości. Jak użyć: przy fallbacku pokaż, jaka zmiana (etykieta, score, tekst docelowy) zmieniłaby trasę.
  Ostrożnie: kontrfakt może być nieakcjowalny albo wrażliwy (np. wiek, język) — trzeba jawnie ograniczać dopuszczalne zmiany.
- **Contestable AI by Design** (Alfrink i in., 2023) — https://link.springer.com/article/10.1007/s11023-022-09611-z
  Co daje: framework contestability: system ma być otwarty i responsywny na interwencję człowieka przez cały cykl życia; wyjaśnienie powinno zawierać sposób zakwestionowania i kontekst organizacyjny, a decyzje muszą być odtwarzalne z rekordów (stan modelu, wejście, reguły). Jak użyć: potraktuj to jako listę wymagań dla rekordu decyzji i ścieżki odwołania w Gate.
  Ostrożnie: to rama pojęciowa, nie dowód empiryczny; contestation to dialog, nie sam „human in the loop”.
- **What’s the Appeal? Perceptions of Review Processes for Algorithmic Decisions** (Lyons i in., 2022) — https://dl.acm.org/doi/10.1145/3491102.3517606
  Co daje: według abstraktu ludzie wolą przegląd przez człowieka, z możliwością uczestnictwa (nowe informacje i zastrzeżenia) i szybki; taki proces oceniają jako najsprawiedliwszy. Jak użyć: ścieżka odwołania od fallbacku powinna mieć recenzenta-człowieka, formularz „co się nie zgadza” i termin odpowiedzi.
  Ostrożnie: scenariusz kredytowy, próbka MTurk; nie przenoś liczb, przenieś kierunek.
- **How do we ensure individual rights in our AI systems?** (ICO, UK GDPR) — https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/artificial-intelligence/guidance-on-ai-and-data-protection/how-do-we-ensure-individual-rights-in-our-ai-systems/
  Co daje: zabezpieczenia art. 22(3): interwencja człowieka, wyrażenie swojego stanowiska, zakwestionowanie decyzji i uzyskanie wyjaśnienia; przegląd musi mieć władzę zmiany decyzji. Jak użyć: w Gate każde odrzucenie/fallback dostaje identyfikator i drogę „zgłoś do człowieka”.
  Ostrożnie: to wytyczne organu, nie tekst prawa; „human in the loop” bez władzy i dostępu do danych jest fasadowy.

## 5. Rekordy decyzji, routing i komunikacja niepewności

- **Audit Trails for Accountability in Large Language Models** (2026) — https://arxiv.org/html/2601.20727
  Co daje: wzór chronologicznego, odpornego na manipulację rekordu cyklu życia: techniczne pochodzenie (wersje artefaktów, konfiguracje) połączone z decyzjami ludzi (zgody, wyjątki, uzasadnienia); rozróżnia „rekord odtwarzalny” od „decyzja odtwarzalna”. Jak użyć: dla Gate zapisuj wersję modelu i polityki, progi, fingerprint danych, hash wejścia, scores, trasę, powód i czas.
  Ostrożnie: ślad audytowy nie jest wyjaśnieniem dla użytkownika; to osobny, maszynowy artefakt.
- **Explainable Model Routing for Agentic Workflows (Topaz)** (2026) — https://arxiv.org/abs/2604.03527
  Co daje: router z jawnymi profilami umiejętności i logiem wyjaśnienia: konfiguracja, pośrednie wyniki dopasowania i kosztu, finalne przypisanie, a potem proza generowana z tego logu; wyjaśnienia lokalne i globalne. Jak użyć: to szablon struktury `decision_trace` dla Gate: kandydaci, wyniki, progi, zwycięzca, odrzuceni z pierwszym powodem.
  Ostrożnie: to preprint z 2026; nie ma weryfikacji produkcyjnej, a proza z LLM nad logiem może halucynować, jeśli nie jest ograniczona szablonem.
- **Uncertainty as a Form of Transparency** (Bhatt i in., 2021) — https://arxiv.org/abs/2011.07586
  Co daje: argument, że sama wyjaśnialność nie wystarcza; trzeba mierzyć i komunikować niepewność, żeby ludzie kalibrowali zaufanie. Jak użyć: pokazuj score, margin, próg i `score_kind` razem, a nie jedną liczbę „pewności”.
  Ostrożnie: źle podana niepewność dezorientuje; formę trzeba przetestować z użytkownikami.

## 6. Odwracalność decyzji i audyt liniowego TF-IDF

- **Actionable Recourse in Linear Classification** (Ustun, Spangher, Liu, 2019) — https://dl.acm.org/doi/10.1145/3287560.3287566
  Co daje: ocenę modelu przez „recourse”: zdolność osoby do zmiany decyzji przez akcjowalne cechy (nie wiek czy płeć) i generowanie listy zmian dla pojedynczej osoby. Jak użyć: ponieważ Gate jest liniowy, dla odrzuconego żądania można policzyć, która akcjowalna zmiana (np. dopisanie tekstu docelowego) zmieni trasę.
  Ostrożnie: w tekście „recourse” oznacza dodanie słów, co da się grać; feasibility nie jest causalnością.
- **SHAP: Sentiment Analysis with Logistic Regression (dokumentacja)** (dokumentacja projektu SHAP, bez daty) — https://shap.readthedocs.io/en/latest/example_notebooks/tabular_examples/linear_models/Sentiment%20Analysis%20with%20Logistic%20Regression.html
  Co daje: praktyczny przepis na wyjaśnianie liniowego klasyfikatora TF-IDF: φ_i = β_i·(x_i − E[x_i]) w przestrzeni logitów, z uwagą, że brak tokenu też ma wkład. Jak użyć: zrób globalną tabelę najsilniejszych współczynników per klasa i lokalny „bilans” tokenów dla decyzji.
  Ostrożnie: to dokumentacja narzędzia, nie niezależna walidacja; przy wielomianowym softmax suma wkładów zależy od klasy odniesienia.

## Co Gate ma logować i pokazywać użytkownikowi

Logować (maszynowy rekord decyzji): wersję modelu i polityki, `min_score`, `min_margin`, `max_chars`, pełny `scores`, `margin`, `score_kind`, kod powodu fallbacku, obecność i wersję specjalisty językowego, hash wejścia (zamiast tekstu w trwałym logu), timestamp i id decyzji. Do tego topowe tokeny z wkładem `w_i · x_i`, posortowane, z jawnym „obcięto do N”.

Pokazywać użytkownikowi: etykietę, score i próg w jednym zdaniu („translate 0,42 < próg 0,60”), margin, 3–5 tokenów podnoszących i obniżających wynik oraz zdanie, co by zmieniło decyzję. Przy fallbacku zawsze: powód po ludzku, informacja „tekst nie został ucięty” (przy `input_too_long`), ostrzeżenie przy `other`, że to nie jedna intencja, i przy `uncalibrated_probability`, że score nie jest skalibrowanym prawdopodobieństwem.

Nie robić: nie pokazywać LIME jako „prawdy” bez testu wierności, nie dawać jednej liczby 0,83 jako „pewności”, nie generować wyjaśnienia osobnym LLM-em (halucynacja wyjaśnienia jest gorsza niż brak), nie obiecywać „prawa do wyjaśnienia” w sensie prawnym. Ścieżka odwołania: każda decyzja ma id, JSON do skopiowania i instrukcję „co zgłosić” (etykieta, próg, tekst docelowy), a zgłoszenie trafia do człowieka z władzą zmiany decyzji.

## Podsumowanie

- Wyjaśnienie w Gate ma być wierne (z własnych współczynników modelu), zrozumiałe (test z ludźmi) i podważalne (id, rekord, ścieżka odwołania).
- LIME/SHAP pomagają w eksploracji, ale nie są dowodem wierności; sanity checks i perturbacja są.
- Niepewność komunikuj jawnie (score, margin, próg, typ score), nie jako jedną „pewność”.
- Rekord decyzji to osobny artefakt od wyjaśnienia: wersje, progi, hashe, wkłady, powód.
- Wyjaśnienie bez możliwości zmiany decyzji jest ozdobą; contestability wymaga człowieka, dialogu i terminu.

Plik: `docs/research/deep/21-explainability-contestability.md`
