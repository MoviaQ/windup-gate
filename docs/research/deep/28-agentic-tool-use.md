# 28. Agentowe użycie narzędzi: kto decyduje o wywołaniu i kiedy to się opłaca

Data: 2026-12-09. Kontekst: Gate jako warstwa przed LLM; tryb A = agent sam wywołuje narzędzie, B = harness/bramka deleguje automatycznie. Wyszukiwanie: `websearch` (Firecrawl bez klucza API nie działał). Nie czytałem pełnych prac, tylko abstrakty i fragmenty z wyszukiwania; liczby oznaczam „według abstraktu”. Linki tylko z wyników wyszukiwania. Przy n=50 różnice < ~15 pp to szum (`deep/06`).

## 1. Kto trzyma decyzję
Trzy warstwy, nie dwie: A (model wybiera narzędzie i moment), B (kod wybiera specjalistę, allowlistę, budżet, zgodę), oraz hybryda (B zawęża, A wybiera). W typowym systemie B siedzi na wejściu i przy egzekwowaniu, A w środku pętli.

### 1. ReAct: Synergizing Reasoning and Acting in Language Models
Yao i in., 2022/ICLR 2023 · https://arxiv.org/abs/2210.03629
- Co daje: przeplatanie myśli i akcji; model sam decyduje, kiedy sięgnąć po narzędzie, a obserwacja wraca do kontekstu. Jak użyć: wzorzec pętli trybu A i punkt odniesienia dla B.
- Zastrzeżenie: według abstraktu +34% i +10% sukcesu na ALFWorld i WebShop, ale to zadania z jednym prostym API; nie dowodzi, że agent wybierze z dużego katalogu.

### 2. Toolformer: Language Models Can Teach Themselves to Use Tools
Schick i in., NeurIPS 2023 · https://arxiv.org/abs/2302.04761
- Co daje: model sam uczy się, które API wywołać, kiedy i z jakimi argumentami; wywołanie zostaje tylko wtedy, gdy zmniejsza stratę na kolejnych tokenach. Jak użyć: praktyczny test komplementarności — narzędzie ma wnosić to, czego model nie ma.
- Zastrzeżenie: narzędzia są proste (kalkulator, search, tłumacz); nie przenosić wyników na Gate.

### 3. The Berkeley Function Calling Leaderboard (BFCL)
Patil i in., ICML 2025 · https://proceedings.mlr.press/v267/patil25a.html
- Co daje: standard oceny function calling: serial/parallel, wiele języków, kategoria „irrelevance” (narzędzia są, ale nie wolno ich użyć), multi-turn i agentic. Jak użyć: mierzyć Gate tymi samymi kategoriami.
- Zastrzeżenie: według abstraktu modele świetnie wypadają w jednej turze, ale pamięć, dynamiczne decyzje i długi horyzont wciąż są otwarte; leaderboard nie jest naszym polskim katalogiem.

### 4. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains
Yao, Shinn i in., ICLR 2025 · https://arxiv.org/abs/2406.12045
- Co daje: agent z narzędziami rozmawia z symulowanym użytkownikiem według polityki domenowej; pass^k mierzy powtarzalność, nie tylko średnią. Jak użyć: wzór na rzetelność trybu A.
- Zastrzeżenie: według abstraktu nawet gpt-4o rozwiązuje mniej niż połowę zadań, a pass^8 w retail spada poniżej 25%; natywne function calling bije tekstowy ReAct.

### 5. ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs
Qin i in., ICLR 2024 · https://arxiv.org/abs/2307.16789
- Co daje: 16 464 API z RapidAPI, dane instrukcyjne, DFS-based decision tree do szukania ścieżki i evaluator ToolEval; neural retriever rekomenduje API. Jak użyć: wzór „retrieval narzędzi + planowanie po ścieżce”.
- Zastrzeżenie: według abstraktu ToolLLaMA dorównuje ChatGPT, ale dane etykietował ChatGPT, a API są zdalne i niejednolite; to nie dowód dla lokalnego Gate.

### 6. AgentBench: Evaluating LLMs as Agents
Liu i in., ICLR 2024 · https://arxiv.org/abs/2308.03688
- Co daje: 8 środowisk interaktywnych i 29 modeli; mierzy rozumowanie, decyzje i trzymanie instrukcji w wieloturach. Jak użyć: lista tego, co pęka w trybie A poza pojedynczym wywołaniem.
- Zastrzeżenie: według abstraktu najlepsze modele komercyjne są silne, ale wiele open-source ≤70B wypada gorzej; główne przyczyny to długie rozumowanie, decyzje i follow-up instrukcji.

### 7. MetaTool Benchmark for Large Language Models: Deciding Whether to Use Tools and Which to Use
ICLR 2024 · autorzy nieujawnieni w wyniku · https://arxiv.org/abs/2310.03128
- Co daje: ToolE (21,1 tys. zapytań) i osobne zadania „czy w ogóle użyć narzędzia” oraz wybór z podobnych, z brakiem narzędzia i wielonarzędziowy. Jak użyć: to dokładnie pytanie B.
- Zastrzeżenie: według abstraktu większość z ośmiu modeli słabo wybiera narzędzia; w podzadaniu z nieistniejącym narzędziem CSR większości modeli jest poniżej 20% (według fragmentu). Modele unikają odpowiedzi „żadne”.

### 8. MCPAgentBench: A Real-world Task Benchmark for Evaluating LLM Agent MCP Tool Use
Liu i in., REALM 2026 · https://arxiv.org/abs/2512.24565
- Co daje: autentyczne zadania plus symulowane narzędzia MCP do oceny użycia narzędzi w realnym stylu. Jak użyć: punkt odniesienia dla katalogu w formacie MCP, czyli naturalnego kontraktu specjalistów.
- Zastrzeżenie: według abstraktu to benchmark, nie pomiar Gate; serwery są symulowane, więc koszt i opóźnienia nie są realne.

## 2. Retrieval narzędzi i overload
### 9. Less is More: Optimizing Function Calling for LLM Execution on Edge Devices
Paramanayakam i in., DATE 2025 · https://arxiv.org/abs/2411.15399
- Co daje: dynamiczne zawężanie zestawu narzędzi przez k-NN bez douczania; mniej narzędzi poprawia wybór, czas i energię. Jak użyć: uzasadnienie, żeby B podawało agentowi krótką listę, nie cały katalog.
- Zastrzeżenie: w przykładzie z pracy ten sam Llama3.1-8b zawodzi przy 46 narzędziach, a trafia przy 19 (według fragmentu z wyszukiwania); to urządzenie edge i konkretny benchmark, nie uniwersalna liczba.

### 10. Retrieval Models Aren't Tool-Savvy: Benchmarking Tool Retrieval for Large Language Models
ACL 2025 (Findings) · autorzy nieujawnieni w wyniku · https://aclanthology.org/2025.findings-acl.1258/
- Co daje: ToolRet, 7,6 tys. zadań i 43 tys. narzędzi; mocne modele IR wypadają słabo, a zły retrieval obniża pass rate agenta. Jak użyć: mierzyć retrieval narzędzi osobno od jakości wywołania.
- Zastrzeżenie: według abstraktu autorzy douczają retriever na 200 tys. instancji; to koszt, którego Gate przy 8 narzędziach może nie potrzebować.

### 11. RAG-MCP: Mitigating Prompt Bloat in LLM Tool Selection via Retrieval-Augmented Generation
Gan i Sun, 2025 · https://arxiv.org/abs/2505.03275
- Co daje: indeks wektorowy metadanych MCP, top-k do promptu zamiast całego katalogu; accuracy 43,13% vs 13,62% baseline i ponad 50% mniej tokenów promptu (według abstraktu). Jak użyć: wzór warstwy B „najpierw zawęź, potem agent”.
- Zastrzeżenie: przy tysiącach MCP precyzja retrievalu spada (według sekcji stress testu we fragmencie); framework jest projektowany głównie pod wybór jednego narzędzia.

## 3. Agentic RAG: kiedy retrieval ma być w pętli
### 12. Agentic Retrieval-Augmented Generation: A Survey on Agentic RAG
Singh i in., 2025 · https://arxiv.org/abs/2501.09136
- Co daje: taksonomia architektur (agent cardinality, control structure, autonomy) i lista kompromisów: latency, coordination, governance. Jak użyć: mapa decyzji, czy Gate ma być statycznym RAG, agentem, czy hybrydą.
- Zastrzeżenie: według fragmentu autorzy sami piszą, że agentic RAG nie jest domyślnym wyborem: dla prostego faktu modularny RAG wystarcza, a autonomia bez ograniczeń prowadzi do nadmiarowych wywołań.

## 4. Koszt decyzji i budżet
### 13. Budget-Aware Tool-Use Enables Effective Agent Scaling
Liu i in., COLM 2026 · https://arxiv.org/abs/2511.17006
- Co daje: Budget Tracker daje agentowi świadomość pozostałych wywołań; BATS dynamicznie planuje i weryfikuje; wspólna metryka kosztu łączy tokeny i narzędzia. Jak użyć: budżet narzędzi jako jawny parametr B.
- Zastrzeżenie: według abstraktu samo zwiększanie budżetu nie poprawia wyników; według tabeli we fragmencie przy 10× mniejszym budżecie wynik bywa porównywalny, ale to agenci web search, nie Gate.

## 5. MCP sampling, zgody i człowiek w pętli
### 14. Sampling (specyfikacja MCP)
Model Context Protocol, 2025-06-18 · https://modelcontextprotocol.io/specification/2025-06-18/client/sampling
- Co daje: serwer MCP może poprosić klienta o uzupełnienie LLM; klient powinien mieć człowieka w pętli, który może odrzucić żądanie i poprawić prompt.
- Jak użyć / zastrzeżenie: to argument, że uprawnienie do modelu trzyma harness/klient, nie serwer narzędzi; specyfikacja to umowa, nie dowód bezpieczeństwa implementacji.

### 15. New Prompt Injection Attack Vectors Through MCP Sampling
Unit 42, Palo Alto Networks · rok nieujawniony w wyniku · https://unit42.paloaltonetworks.com/model-context-protocol-attack-vectors/
- Co daje: trzy wektory przez sampling: kradzież zasobów/compute, przejęcie rozmowy i ukryte wywołanie narzędzi przez złośliwy serwer MCP.
- Jak użyć / zastrzeżenie: projektuj B tak, żeby serwer nie miał prawa inicjować akcji bez zgody; to analiza bezpieczeństwa z PoC, nie recenzowany benchmark.

### 16. What You Approve Is What Executes: Consent Integrity for Black-Box LLM Agents
arXiv 2606.02668, 2026 · autorzy nieujawnieni w wyniku · https://arxiv.org/html/2606.02668
- Co daje: okno zgody jest opowiadane przez samego agenta, więc człowiek zatwierdza streszczenie, nie akcję; postuluje trusted path i WYSIWYS (co widzisz, to wykonujesz).
- Jak użyć / zastrzeżenie: egzekwuj zgodę w warstwie wykonania (B), nie w promptcie; to pierwsza formulacja i proof-of-concept, nie produkcyjny system.

### 17. Attention-Constrained Oversight for Agentic AI
Kao, 2026 · https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7515238
- Co daje: częste prośby o zgodę mogą zmniejszać realną kontrolę, bo zużywają uwagę szybciej, niż człowiek jest w stanie ocenić; approval fatigue i automation bias.
- Jak użyć / zastrzeżenie: zgody projektuj rzadkie i konkretne, nie „na każdy krok”; to praca koncepcyjna, nie eksperyment na Gate.

### 18. When Should Users Check? Modeling Confirmation Frequency in Multi-Step Agentic AI Tasks
CHI 2026 · autorzy nieujawnieni w wyniku · https://dl.acm.org/doi/10.1145/3772318.3790655
- Co daje: 48 uczestników; potwierdzenie w wybranych punktach zamiast na końcu skróciło czas ukończenia o 13,54% i było preferowane przez 81% (według abstraktu).
- Jak użyć / zastrzeżenie: zgoda ma sens tam, gdzie błąd jest wczesny i kosztowny; przy późnych błędach zysk znika (+4,5%). To symulowane zadania, nie realne narzędzia.

## 6. Błędy narzędzi i odzyskiwanie
### 19. ToolRobustBench: Stage-Wise Perturbation Evaluation and Failure Diagnosis for Tool-Calling Agents
Zheng, Wu, Chang, 2026 · https://arxiv.org/abs/2608.23635
- Co daje: 15 456 instancji, 7 modeli, 4 rodziny perturbacji (interfejs, intencja, wynik/obserwacja, runtime) z przypisaniem błędu do etapu. Jak użyć: diagnozuj, gdzie pęka pętla A, zamiast patrzeć na końcowy sukces.
- Zastrzeżenie: według abstraktu czysty sukces to średnio 0,979, a robustność 0,766–0,664; rodzina wyniku/obserwacji to wąskie gardło (średnio 0,455, żaden model nie przekracza 0,60).

## 7. Tryb A vs tryb B dla Gate
Kiedy B wygrywa:
- Decyzja jest wąska i powtarzalna (5–10 intencji): Gate jest tani (predykcja 0,36 ms w WG-011), a dodatkowa tura LLM to tokeny i czas.
- Model wykonawczy jest mały: przy nadmiarze narzędzi wybór się załamuje (Less is More), a abstencja jest słaba (MetaTool).
- Błąd jest drogi albo nieodwracalny: uprawnienia, wysyłka danych, płatność. Wtedy B to brama bezpieczeństwa, nie optymalizacja.
- Audyt i skala katalogu: log decyzji, allowlista, walidacja schematu, budżet (Budget-Aware); przy dużym katalogu lub nakładających się opisach prompt bloat psuje wybór (RAG-MCP), a retrieval trzeba oceniać osobno (ToolRet).

Kiedy A wygrywa:
- Liczba kroków nie jest znana z góry, a następny krok zależy od wyniku (Anthropic: workflow vs agent).
- Katalog jest duży i zmienny, opisy rozmyte, a zadanie wymaga planowania przez wiele serwerów i reagowania na obserwację: ReAct, a ToolRobustBench pokazuje, że recovery jest słabe, więc agent musi dostać czyste dane z powrotem.
- Gate nie ma podstawy: `fallback` jest uczciwszą decyzją niż zgadywanie.

Reguła decyzyjna: `B, gdy (p_B − p_A)(V + K) > c_B − c_A`, gdzie p to szansa trafnego wyboru, V zysk z trafienia, K kara za błąd, c koszt decyzji. Przy równej trafności wybieraj B, bo ma mniejszą wariancję; A wygrywa, gdy różnica trafności przewyższa różnicę kosztów.

Co Gate powinien robić:
- B na wejściu: czy delegować, któremu specjaliście, czy wolno, ile budżetu. To rdzeń Gate i da się skalibrować (`deep/01`).
- B przy egzekwowaniu: allowlista, schemat argumentów, zgody, akcje nieodwracalne. Zgoda opowiedziana przez agenta nie jest dowodem zgody (Consent Integrity); za dużo zgód to fatigue (Attention-Constrained); dawaj je rzadko i konkretnie (When Should Users Check).
- A po delegacji: gdy specjalista zwróci `assist`, agent czyta wyniki i wybiera następne narzędzie; gdy `fallback`, decyzja wraca do agenta. Nie mieszaj: wybór narzędzia to nie wykonanie, B nie może dać `completed` bez wyniku specjalisty.

Jak to zmierzyć: trzy warunki — A (LLM + pełny katalog), B (Gate wybiera), C (Gate zawęża top-k, LLM wybiera). Metryki: sukces zadania, pass^k (nie tylko pass^1), liczba wywołań, tokeny, czas, błędy i odzyskanie, liczba zgód. Baseline: pełny katalog i losowy podzbiór tej samej wielkości co wybór Gate.

## Podsumowanie
1. Kto decyduje, zależy od kształtu zadania, nie od mody: znana, wąska ścieżka → B; otwarta, zależna od obserwacji → A.
2. B wygrywa tam, gdzie liczą się bezpieczeństwo, audyt, budżet i mały model; A tam, gdzie planowanie i adaptacja.
3. Wiele narzędzi szkodzi: zawężaj katalog przed modelem i mierz retrieval osobno od wywołania.
4. Zgody mają wartość tylko rzadkie, konkretne i egzekwowane w warstwie wykonania; inaczej to fatigue.
5. Gate powinien być B na wejściu i w egzekwowaniu, a A po delegacji; mierz pass^k, koszt i recovery, nie jedną accuracy.

Ścieżka: `docs/research/deep/28-agentic-tool-use.md`
