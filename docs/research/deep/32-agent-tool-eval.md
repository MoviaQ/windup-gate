# 32. Ewaluacja agentów z narzędziami i protokół Gate-as-tool

Data: 2026-12-09. Uzupełnia `00-synthesis.md` (H1), `deep/18` (sędziowie) i `deep/26` (pomiar przyczynowy).
Wyszukiwanie: `websearch` działał; Firecrawl nie był używany (wymaga klucza API). Linki pochodzą wyłącznie z wyników wyszukiwania.
Liczby z prac, których nie czytałem w całości, są oznaczone „według abstraktu” lub „według tekstu”.

## A. Benchmarki agent + narzędzia

**1. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains** S. Yao, N. Shinn, P. Razavi, K. Narasimhan (2024). https://arxiv.org/abs/2406.12045
Co daje: wieloturowe zadania obsługi klienta z symulowanym użytkownikiem, narzędziami domenowymi i polityką; ocena przez porównanie końcowego stanu bazy z celem, nie przez tekst odpowiedzi, oraz metrykę pass^k.
Jak użyć: jako wzorzec „stan końcowy + reguły + trace”; w Gate raportuj pass^k obok średniej, bo jedna udana próba nic nie mówi o powtarzalności.
Uwaga: według abstraktu gpt-4o rozwiązywał poniżej 50% zadań, a pass^8 w sprzedaży spadał poniżej 25%; symulowany użytkownik dodaje wariancję, a według tekstu jedna próba retail kosztowała ~200 USD.

**2. AgentBench: Evaluating LLMs as Agents** X. Liu i in. (2023). https://arxiv.org/abs/2308.03688
Co daje: wiele środowisk (m.in. OS, baza danych, gry, web) i wieloturowe zadania, żeby mierzyć agenta, a nie pojedynczą odpowiedź.
Jak użyć: jako mapę kategorii zadań i wzór na osobne środowisko z własnym werdyktem; nie kopiuj wyników, bo szybko się starzeją.
Uwaga: zadania i modele zmieniły się od publikacji; benchmark nie mierzy kosztu ani odzyskiwania po błędzie, więc sam nie odpowie na H1.

**3. GAIA: a Benchmark for General AI Assistants** G. Mialon i in. (2023). https://arxiv.org/abs/2311.12983
Co daje: pytania wymagające rozumowania, przeglądania, plików i multimodalności, z krótką, sprawdzalną odpowiedzią.
Jak użyć: jako wzór zadań „wieloetapowych, ale jednoznacznych” do warunku C (Gate dobiera kontekst i narzędzia).
Uwaga: zależy od żywego internetu i może być skażony; wynik zmienia się z dniem i wersją narzędzi.

**4. SWE-bench: Can Language Models Resolve Real-World GitHub Issues?** C. Jimenez i in. (2024). https://arxiv.org/abs/2310.06770
Co daje: 2294 prawdziwe issues z 12 repozytoriów Python (według streszczenia wyników), oceniane przez uruchomienie testów na łatce.
Jak użyć: jako wzór oceny wykonaniem (test oracle) zamiast podobieństwa tekstu; do Gate tylko jeśli zadanie naprawdę kończy się kodem.
Uwaga: testy można „zaliczyć” bez naprawy przyczyny, dane mogą przeciekać do treningu, a zadania są długie i kosztowne.

**5. WebArena: A Realistic Web Environment for Building Autonomous Agents** S. Zhou i in. (2024). https://arxiv.org/abs/2307.13854
Co daje: realistyczne, reprodukowalne środowisko webowe do wieloetapowych zadań w przeglądarce.
Jak użyć: gdy Gate ma wybierać narzędzia przeglądarkowe, oceń na stanie witryny i asercjach, nie na opisie modelu.
Uwaga: środowisko trzeba resetować, a niestabilność sieci i dynamiczne strony dają fałszywe porażki; koszt przebiegu jest wysoki.

**6. MCPAgentBench: A Real-world Task Benchmark for Evaluating LLM Agent MCP Tool Use** (2025/2026). https://arxiv.org/abs/2512.24565
Co daje: benchmark zadań na prawdziwych definicjach MCP, z regulacją trudności i bez zależności od zewnętrznych usług MCP (według streszczenia wyników).
Jak użyć: jako najbliższy wzór oceny Gate jako serwera MCP: narzędzia, schematy, wieloturowe wywołania.
Uwaga: bardzo nowa pozycja, mało niezależnych powtórzeń; wyniki jednej pracy nie są jeszcze potwierdzeniem.

**7. The Berkeley Function Calling Leaderboard (BFCL): From Tool Use to Agentic Evaluation of LLMs** S. G. Patil i in. (2025). https://proceedings.mlr.press/v267/patil25a.html
Co daje: ocena wywołań funkcji przez porównanie AST (nazwa i argumenty), także równoległych i wieloturnych, oraz publiczny leaderboard.
Jak użyć: licz osobno trafność nazwy narzędzia i argumentów; AST jest surowszy niż „czy zadanie się udało”.
Uwaga: dokładne dopasowanie karze równoważne zapisy argumentów; benchmark mierzy wywołanie, nie skutek w świecie.

## B. Metryki, niezawodność i analiza błędów

**8. Evaluating Large Language Models Trained on Code** M. Chen i in. (2021). https://arxiv.org/abs/2107.03374
Co daje: bezstronny estymator pass@k: `1 - C(n-c,k)/C(n,k)` przy n≥k próbkach i c poprawnych, zamiast obciążonego `1-(1-p)^k`.
Jak użyć: jeśli Gate pozwala na ponowienie, raportuj pass@k jako sufit możliwości; przy jednej próbie użyj pass@1 z przedziałem.
Uwaga: pass@k rośnie z k nawet bez poprawy modelu, więc nie jest miarą niezawodności; autorzy używali n=200, k≤100.

**9. On Randomness in Agentic Evals** (2026). https://arxiv.org/html/2602.07150v3
Co daje: 60 000 trajektorii na SWE-bench Verified (3 modele, 2 scaffoldy); pojedynczy przebieg pass@1 zmienia się o 2,2–6,0 pp, a odchylenie standardowe przekracza 1,5 pp nawet przy temperaturze 0 (według abstraktu).
Jak użyć: zakładaj wielokrotne przebiegi na zadanie, zrób analizę mocy przed zbiórką i raportuj pass@k oraz pass^k jako obwiednię.
Uwaga: to dane z jednego benchmarku i jednego typu agenta; zasada „2–3 pp to może być szum” przenosi się szerzej, konkretne liczby nie.

**10. Why Do Multi-Agent LLM Systems Fail?** M. Cemri i in. (2025). https://arxiv.org/html/2503.13657
Co daje: taksonomię MAST z 14 trybami porażki w trzech grupach (specyfikacja, misalignment między agentami, weryfikacja) opartą na ponad 1600 przykładach (według tekstu).
Jak użyć: jako bazę taksonomii błędów Gate, ale zawęź ją do jednego agenta i narzędzi: routing, narzędzie, argumenty, weryfikacja wyniku.
Uwaga: dotyczy systemów wieloagentowych; etykiety wymagają sędziego, którego zgodność z człowiekiem trzeba zmierzyć.

**11. TRAIL: Trace Reasoning and Agentic Issue Localization** D. Deshpande i in. (2025). https://arxiv.org/abs/2505.08638
Co daje: taksonomię błędów w długich trace'ach agentów i 148 ręcznie oznaczonych trajektorii w formacie OpenTelemetry.
Jak użyć: każdy błąd Gate lokalizuj w trace: krok, narzędzie, argument, obserwacja; to umożliwia przypisanie winy warstwie.
Uwaga: mały zbiór i długie konteksty; lokalizacja przez sędziego jest trudna, a etykiety są eksperckie.

**12. AgentFaultBench: State-Verified Evaluation of Tool-Fault Recovery** (2026). https://arxiv.org/abs/2611.20711
Co daje: wstrzykiwanie błędów narzędzi w agentach LangGraph i CrewAI w izolowanym GitLabie i weryfikacja stanu po zadaniu.
Jak użyć: zaprojektuj deterministyczne awarie (timeout, 500, puste pole, zły format) i licz, czy agent odzyskał, czy skończył mimo błędu.
Uwaga: wstrzyknięte błędy to nie rozkład naturalnych awarii; wynik zależy od frameworku i od tego, czy agent widzi komunikat błędu.

**13. MCP-GRANITE: GRANularity Interface TEsting for MCP-Based LLM Agents** (2026). https://arxiv.org/html/2609.24161
Co daje: metryki na poziomie wywołań: trafność narzędzia (ToolAcc/F1) i argumentów (ArgAcc), czyli to, czego brakuje zwykłemu „zaliczone/nie”.
Jak użyć: rozbij ocenę Gate na nazwę narzędzia, wymagane pary argumentów i nadmiarowe wywołania; raportuj osobno.
Uwaga: dokładne dopasowanie do złotych argumentów karze poprawną alternatywę (np. inny identyfikator); interfejs MCP zmienia szczegóły.

**14. AgentProcessBench: Diagnosing Step-Level Process Quality in Tool-Using Agents** (2026). https://arxiv.org/abs/2603.14465
Co daje: 1000 trajektorii i 8509 kroków oznaczonych przez ludzi (89,1% zgodności między adnotatorami, według abstraktu) z etykietą trójstanową.
Jak użyć: najpierw oceń proces (dobry / wątpliwy / zły krok), potem wynik; to rozdziela szczęśliwy sukces od dobrego procesu.
Uwaga: etykiety ludzkie są drogie i subiektywne na granicy „wątpliwy”; sędzia może nie odtworzyć tej granicy.

## C. Sędziowie, ludzie i trajektorie

**15. Agent-as-a-Judge: Evaluate Agents with Agents** M. Zhuge i in. (2024). https://arxiv.org/abs/2410.10934
Co daje: sędziego-agent, który przechodzi trajektorię i sprawdza pośrednie kroki; testbed DevAI ma 55 zadań i 365 hierarchicznych wymagań (według streszczenia wyników).
Jak użyć: daj sędziemu rubrykę, wymagania i dostęp do trace'u; wymagaj cytatu z kroku, na którym oparł ocenę.
Uwaga: koszt rośnie z długością trajektorii; sędzia tej samej rodziny faworyzuje własne wyjścia, więc potrzebny jest audyt człowieka.

**16. AgentRewardBench: Evaluating Automatic Evaluations of Web Agent Trajectories** X. H. Lù i in. (2025). https://arxiv.org/pdf/2504.08942
Co daje: sprawdzenie, czy automatyczne oceny trajektorii agentów web zgadzają się z ludzkimi etykietami.
Jak użyć: przed zaufaniem sędziemu Gate policz zgodność z ludźmi na Twoich zadaniach, osobno dla sukcesu i dla procesu.
Uwaga: to agenty webowe; wynik nie przenosi się wprost na lokalną bramkę narzędzi.

**17. Same Executions, Different Gaps: Judgment Rules in Web-Agent Evaluation** (2026). https://arxiv.org/abs/2611.30190
Co daje: pokazuje, że zmiana reguły sędziego (przewidywać prawdopodobne ukończenie vs wymagać dowodu w trace) zmienia wyniki i rankingi przy tych samych egzekucjach.
Jak użyć: zamroź regułę oceny i prompt sędziego przed porównaniem A/B; raportuj regułę razem z wynikiem.
Uwaga: badanie na agentach webowych; wniosek o konieczności zamrożenia reguł jest ogólny, liczby nie.

## D. Koszt, latencja i liczebność

**18. Beyond Accuracy: A Multi-Dimensional Framework for Evaluating Enterprise Agentic AI Systems (CLEAR)** S. Mehta (2025). https://arxiv.org/html/2511.14136
Co daje: ramę Cost, Latency, Efficacy, Assurance, Reliability; metryki kosztu na sukces i zgodności z SLA oraz argument, że sama trafność myli.
Jak użyć: w H1 raportuj koszt na rozwiązane zadanie w USD, tokenach i czasie, a jakość jako guardrail; to bezpośrednio pasuje do `deep/26`.
Uwaga: według abstraktu na 300 zadaniach koszt podobnej trafności różnił się 50×, a zgodność po 8 przebiegach spadała z 60% do 25%; to pojedyncza praca, nie powtórzone dane.

**19. ProMCP: Profiling Token Flows and Latency Costs in Model Context Protocol–Based LLM Agents** (2026). https://aclanthology.org/2026.findings-acl.1967.pdf
Co daje: rozkłada koszt MCP na etapy; na 20 serwerach i 169 narzędziach (MCP-Bench, MCP-Universe) planowanie i wstrzykiwanie schematów to 56–72% tokenów i 60–67% latencji przy własnym kliencie, a według tekstu samo wykonanie narzędzia jest znikome.
Jak użyć: mierz Gate etapami (wstrzyknięcie schematów, planowanie, wykonanie, synteza), a nie jednym czasem; optymalizuj dominujący etap.
Uwaga: wyniki zależą od topologii (lokalny vs chmurowy model, własny vs gotowy klient); nie przenoś procentów wprost.

**20. How Many Tasks Are Enough for Agent Benchmark Decisions? A Replay Analysis of Public LLM Agent Benchmarks** W.-J. Huang (2026). https://arxiv.org/html/2607.12338v1
Co daje: na zapisanych wynikach SWE-bench, AppWorld i τ-bench szacuje minimalny odsetek zadań potrzebny do tej samej decyzji parami; zależnie od progu to od ~15% (AppWorld) przez ~25% (τ-bench) do ~90% (SWE-bench Verified) według abstraktu.
Jak użyć: uzasadnij liczbę zadań i regułę częściowej oceny przed zbiórką; raportuj, ile porównań zostało nierozstrzygniętych.
Uwaga: to odtworzenie gotowych wyników, nie nowy pomiar; założenie, że zadania są reprezentatywne, pozostaje nieudowodnione.

## E. Protokół oceny Gate-as-tool

**E1. Pytanie i wyniki.** Pre-register: czy Gate obniża koszt na rozwiązane zadanie o ≥20% przy jakości nie gorszej niż sam LLM o więcej niż 2 pp? Trzy wyniki bez mieszania: potwierdzona / obalona / nierozstrzygnięta (`deep/26`).

**E2. Zbiór zadań.** 100–200 żądań z walidacji (nigdy `test`), stratowanych po intencji i trudności, każde z binarną rubryką i odpowiedzią wzorcową; 10–20% trudnych: niejednoznaczne, bez potrzebnego narzędzia, z błędem narzędzia, puste. Zamroź wersję i hash. Przy marginesie 2 pp potrzebne jest 250–500 ocen albo powtórzenia par (`00`, `deep/06`).

**E3. Warunki (paired design).** A = sam LLM z pełnym promptem; B = Gate → specjalista lokalny, a gdy nie potrafi → ten sam LLM; C = Gate → LLM z wybranym kontekstem i narzędziami; A/A jako kontrola. Ten sam model, prompt bazowy, temperatura, limity tokenów, polityka ponowień i zestaw narzędzi. Losuj kolejność w obrębie zadania; 3–5 przebiegów na zadanie.

**E4. Metryki główne.** Sukces zadania (0/1 z rubryki) i koszt na rozwiązane zadanie, osobno: tokeny, USD, czas ścienny. Raportuj też pass^k jako powtarzalność, nie tylko średnią.

**E5. Metryki pomocnicze.** Trafność nazwy narzędzia, trafność argumentów (wymagane pary klucz–wartość), liczba kroków i zbędnych wywołań, odzyskanie po wstrzykniętym błędzie narzędzia, poprawność fallbacku, p50/p95 czasu, koszt Gate i sędziego osobno.

**E6. Sędzia i audyt.** Binarna lista kontrolna (`deep/18`), sędzia z innej rodziny niż generator, zaślepienie i losowa kolejność, 3 powtórzenia. Audyt człowieka na min. 30 ocenach lub 20%; κ ≥ 0,6 → sędzia pomocniczy, inaczej raportuj tylko oceny człowieka.

**E7. Analiza błędów.** Jedna taksonomia: routing, złe narzędzie, złe argumenty, zignorowany wynik narzędzia, pętla, przedwczesny stop, złamanie polityki, format/język, fałszywe `completed`, błąd harnessu. Każdy przypadek przypisz warstwie (Gate / specjalista / LLM / środowisko) i konkretnemu trace'owi.

**E8. Statystyka.** McNemar na parach dla sukcesu, bootstrap po zadaniach dla kosztu (2000 powtórzeń), 95% CI i MDE policzone przed eksperymentem. Bez podglądania; przy n<50 nie raportuj p-value jako dowodu.

**E9. Before/after.** Raport per zadanie: zwycięzca, wynik, koszt, ścieżka; krzywa koszt–jakość; lista regresji i ograniczeń. Wniosek o H1 tylko z przedziału ufności, nigdy z punktowej wygranej.
