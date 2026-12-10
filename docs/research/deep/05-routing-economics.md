# 05. Routing LLM, kaskady i ekonomika kosztu — pogłębienie

Data: 2026-12-08. Uzupełnienie pliku 04: nie opisuję ponownie FrugalGPT, RouteLLM
ani Hybrid LLM. Czytałem abstrakty i fragmenty zwrócone przez wyszukiwanie, nie pełne
prace; liczby z prac oznaczam „według abstraktu”. Firecrawl był niedostępny bez
klucza API, więc korzystałem z websearch. Linki pochodzą z wyników wyszukiwania.

## Routing i benchmarki

### 1. RouterBench: A Benchmark for Multi-LLM Routing System
Q. J. Hu i in., 2024. https://arxiv.org/abs/2403.12031
- Co daje: wspólny benchmark routingu (ponad 405 tys. wyników wnioskowania według abstraktu) i metrykę AIQ, czyli pole pod krzywą jakość–koszt.
- Jak użyć: potraktuj AIQ jako wzór metryki dla Gate i raportuj całą krzywą, nie jedną parę (jakość, koszt). Ostrożnie: duże modele i angielskie zadania; benchmark sam przyznaje, że nie mierzy opóźnienia.

### 2. Dynamic LLM Routers are Often Misguided
2026 (autorzy nieujawnieni w wyniku). https://doi.org/10.48550/arxiv.2610.02762
- Co daje: analiza sześciu komercyjnych routerów w 14 konfiguracjach; żaden nie pobił losowego wyboru między dwoma dobrze dobranymi modelami przy tym samym koszcie (według abstraktu).
- Jak użyć: dodaj baseline „losowo między dwoma modelami” oraz „najlepszy pojedynczy model”; jeśli Gate ich nie bije, nie ma czego raportować. Ostrożnie: to routery komercyjne, nie Gate; wynik nie mówi, że routing zawsze się nie opłaca.

### 3. AutoMix: Automatically Mixing Language Models
P. Aggarwal, A. Madaan i in., 2023 (NeurIPS 2024). https://arxiv.org/abs/2310.12963
- Co daje: kaskada z self-verification małego modelu i routerem POMDP; optymalizuje jawny kompromis koszt–jakość.
- Jak użyć: jeśli Gate ma „pewność”, to ona jest verifierem; mierz jej błędy i wliczaj koszt weryfikacji. Ostrożnie: inne modele i zadania; self-verification zakłada, że mały model potrafi ocenić własną odpowiedź.

### 4. Is Escalation Worth It? A Decision-Theoretic Characterization of LLM Cascades
2026. https://arxiv.org/html/2605.06350v1
- Co daje: formalna analiza kaskad dwumodelowych; optimum wyrównuje krańcową jakość na koszt; pełne łańcuchy wypadają gorzej niż koperta par, a lekki router przed generacją bije najlepszą kaskadę w 4 z 5 zbiorów (według abstraktu).
- Jak użyć: traktuj próg eskalacji jako budżet do wyliczenia, nie hiperparametr do zgadywania. Ostrożnie: angielskie benchmarki i 8 dużych modeli; to teoria dla naszej matematyki, nie wynik dla polskiego Gate.

## Kaskady i ekonomika

### 5. The Coordination Tax and the Heterogeneity Dividend: Break-Even Conditions for Multi-Agent LLM Pipelines
2026. https://arxiv.org/abs/2610.37700
- Co daje: zamknięty wzór na break-even: koszt koordynacji (α) kontra dywidenda z tańszego modelu (f, r), warunek wykonalności α < 1/r i poprawka na błędny routing oraz ponowienia (q, κ).
- Jak użyć: zmierz α (nadmiarowe tokeny), f (udział tokenów taniego modelu), r (stosunek cen) i q (odsetek ponowień); podstaw do wzoru przed eksperymentem. Ostrożnie: liczby z abstraktu (pipeline 3,22× droższy i 3,24× dłuższy, bez zysku w zadaniach) dotyczą kodowania i konkretnych modeli.

### 6. Smart Model Routing for Order-of-Magnitude LLM Cost Reduction
2026. https://doi.org/10.48550/arxiv.2611.15911
- Co daje: praktyczny zapis kosztów „modele brutto + koszt routera + weryfikacja = netto”; warunek lokalnego break-even dla dodania etapu; ostrzeżenie, że sędzia LLM może zjeść oszczędność, a eskalacja podwaja opóźnienie.
- Jak użyć: skopiuj tabelę kosztów (na zapytanie i na rozwiązane zadanie) do raportu i sprawdź, czy Gate w ogóle spełnia warunek lokalny. Ostrożnie: przykład rachunkowy z założonymi cenami, nie pomiar.

### 7. Economic Evaluation of LLMs
M. J. Zellinger, M. Thomson, 2025. https://arxiv.org/html/2507.03834
- Co daje: zamiana Pareto na jedną liczbę w dolarach: cena błędu, cena opóźnienia, cena odrzucenia; pozwala porównać modele o różnych profilach.
- Jak użyć: jeśli Gate ma różnie karać błąd i zwłokę, podaj jawnie ceny i wynik wrażliwości; inaczej raportuj krzywą. Ostrożnie: ceny są subiektywne, a wynik zależy od ich doboru.

## Małe modele i dane od nauczyciela

### 8. Small Language Models (SLMs) Can Still Pack a Punch: A Survey
A. Gupta i in., 2025. https://arxiv.org/html/2501.05465v2
- Co daje: przegląd treningu, adaptacji, kompresji i wdrażania SLM-ów, w tym na urządzeniach.
- Jak użyć: wybierz mały model instruct i poziom kwantyzacji do baseline'u; sprawdź, co autorzy raportują dla tej klasy rozmiaru. Ostrożnie: benchmarki z publikacji, często angielskie; sama liczba parametrów nie mówi nic o opóźnieniu, energii i koszcie na konkretnym sprzęcie.

### 9. Small Language Models are the Future of Agentic AI
P. Belcak i in. (NVIDIA Research), 2025. https://arxiv.org/abs/2506.02153
- Co daje: teza, że większość wywołań w agentach to wąskie, powtarzalne zadania, więc SLM wystarcza, a LLM rezerwuje się na trudne przypadki; szkic konwersji systemu z LLM na SLM.
- Jak użyć: traktuj Gate jako warstwę „SLM najpierw”, a LLM jako eskalację; kroki konwersji (logi, czyszczenie, dystylacja, ocena na urządzeniu) to lista kontrolna. Ostrożnie: to stanowisko, nie eksperyment; deklarowane oszczędności zależą od sprzętu i modeli.

### 10. Pedagogically-Inspired Data Synthesis for Language Model Knowledge Distillation
ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/file/b693a240cf1009bff9fa4422141c9392-Paper-Conference.pdf
- Co daje: generowanie danych dystylacji pod słabe punkty ucznia, zamiast kopiowania stylu nauczyciela; raportuje zyski na τ-Bench i BFCL dla uczniów 7–14B.
- Jak użyć: jeśli nauczyciel LLM ma pisać dane treningowe dla Gate, celuj w zmierzone błędy i audytuj próbkę człowiekiem. Ostrożnie: zadania agentowe i funkcje, angielski; zysk zależy od nauczyciela i może nie przenieść się na klasyfikację intencji.

## Urządzenia, kwantyzacja i energia

### 11. Benchmarking Post-Training Quantization in LLMs: Comprehensive Taxonomy, Unified Evaluation, and Comparative Analysis
2025. https://arxiv.org/pdf/2502.13178v2
- Co daje: taksonomia i wspólna ocena metod kwantyzacji po treningu (PTQ) w różnych bit-widthach.
- Jak użyć: jeśli baseline LLM działa w 4 bitach, zapisz format i sprawdź utratę jakości na naszych promptach, nie tylko perplexity. Ostrożnie: ogólny benchmark LLM; małe modele mogą tracić więcej.

### 12. Scaling Laws for Energy Efficiency of Local LLMs
2025/2026. https://arxiv.org/html/2512.16531
- Co daje: pomiar CPU-only na laptopie M2 i Raspberry Pi 5; koszt obliczeń rośnie w przybliżeniu liniowo z długością tokenów; kompresja obniża zużycie energii o do 62% przy zachowaniu lub poprawie trafności (według abstraktu).
- Jak użyć: raportuj tokeny × czas × urządzenie osobno; jeśli mierzysz energię, użyj metodologii AUC ponad baseline albo przynajmniej zapisuj Wh. Ostrożnie: konkretna metoda kompresji i dwa urządzenia; liczby nie są prawem.

### 13. GreenBench: Benchmarking Energy Efficiency and Carbon Footprint of Open-Source LLM Inference on Apple Silicon
2026. https://arxiv.org/html/2608.28667v1
- Co daje: pomiar mocy przez macOS powermetrics dla 5 modeli 3–9B na M4 Pro; mniejsze modele mają 2,6–4,2× wyższy throughput i do 62% mniej energii na token; pakiet CPU+GPU 0,47 W, cały system 8–12 W (według abstraktu).
- Jak użyć: na Macu raportuj energię na token osobno dla pakietu i całego systemu; nie licz „oszczędności data center” z tych liczb. Ostrożnie: jeden laptop, pięć modeli, trzy zadania; to punkt odniesienia, nie uniwersalna reguła.

## Pomiar tokenów i opóźnienia

### 14. Taming the Titans: A Survey of Efficient LLM Inference Serving
2025. https://aclanthology.org/2025.inlg-main.32.pdf
- Co daje: definicje metryk: TTFT, TBT, TPOT, throughput, capacity, normalized latency, percentyle p50/p90/p99.
- Jak użyć: używaj dokładnie tych nazw i raportuj percentyle; oddziel prefill (TTFT) od dekodowania (TPOT). Ostrożnie: dotyczy serwowania wielu użytkowników na GPU, nie pojedynczego laptopa; same definicje są przenośne.

### 15. Inference Perf: A Benchmarking Tool for GenAI Inference
Chandrasekar i in., JOSS 2026. https://joss.theoj.org/papers/10.21105/joss.10314.pdf
- Co daje: otwarte narzędzie mierzące TTFT, TPOT, ITL i throughput, niezależne od serwera; wspiera API zgodne z OpenAI i zapisuje JSON.
- Jak użyć: jeśli lokalny LLM wystawia endpoint OpenAI (llama.cpp, Ollama, vLLM), mierz nim zamiast ręcznym stoperem. Ostrożnie: mierzy wywołanie modelu, nie Gate; przy małej liczbie próbek nadal potrzebne są powtórzenia i CI.

## Minimalny, uczciwy eksperyment Gate vs sam LLM na jednym laptopie

1. **Warunki.** A: sam LLM (pełny prompt, bez Gate). B: Gate → lokalny specjalista, gdy potrafi; inaczej LLM. C (opcjonalnie): Gate → LLM ze skróconym promptem. Ten sam model, parametry generacji, sprzęt i tryb zasilania.
2. **Zbiór.** 20–50 poleceń walidacyjnych (nie testu), warstwowo po intencjach, każde z rubricą sukcesu. Test zostaje zamknięty do końca.
3. **Kolejność i powtórzenia.** Losowa kolejność warunków, rozgrzewka, 3 powtórzenia na polecenie; raportuj medianę i p95. Osobno zmierz zimny start (detektor języka w WG-011: 2158 ms) i stan rozgrzany (0,41 ms).
4. **Jakość.** Oceniaj bez wiedzy, który warunek wygenerował odpowiedź; kolejność odpowiedzi losowa. Człowiek albo sędzia LLM z zapisaną wersją i audytem ≥20%.
5. **Koszt.** Tokeny wejścia/wyjścia (z promptem systemowym i przykładami), czas do pierwszego tokena, czas całkowity, czas Gate, liczba ponowień, energia jeśli mierzysz. Przy lokalnym modelu nie ma „ceny API”; raportuj czas i energię, a pieniądze tylko przy realnie płatnym API.
6. **Krzywa, nie punkt.** Przesuń próg akceptacji Gate (np. 5 wartości), przy każdym raportuj coverage i jakość. Próg wybierz na walidacji, nie na wyniku końcowym.
7. **Analiza.** Różnice parowane per polecenie; bootstrap CI; McNemar dla sukcesu; Wilcoxon dla czasu. Podaj n, CI i MDE (przy n=50 MDE to 15–24 pp, więc nie obiecuj 2 pp).
8. **Zapis.** JSONL na przebieg: prompt_id, warunek, powtórzenie, tokeny, czasy, output, ocena, błąd. Plus sprzęt, wersje, hash modeli, seed, data.

## Metryki do raportu

| Grupa | Metryka | Po co |
|---|---|---|
| Jakość | sukces zadania, exact match dla języka | główny wynik |
| Routing | coverage, fallback rate, misroute rate | czy Gate zarabia |
| Koszt | tokeny in/out, czas p50/p95, TTFT, TPOT | co płacisz |
| Overhead | czas Gate, ponowienia, koszt sędziego | czego nie widać |
| Energia | Wh na zapytanie (opcjonalnie) | koszt lokalny |
| Ekonomia | czas/energia na rozwiązane zadanie, koszt API na rozwiązane zadanie | wspólna miara |
| Krzywa | jakość vs koszt/czas, pole pod krzywą (AIQ-like) | kompromis |
| Niepewność | CI, n, MDE, wariancja powtórzeń | czy wynik jest realny |

## Kiedy routing się nie opłaca

- Gate ma niskie coverage: mało przejmuje, a koszt stały (start, predykcja) zostaje.
- Błędny routing płaci podwójnie: stracony czas Gate plus ponowienie u LLM.
- LLM jest szybki i lokalny: oszczędność tokenów może być mniejsza niż koszt Gate.
- Zbiór jest nasycony: oba modele rozwiązują to samo, więc nie ma czego wybierać.
- Ograniczeniem jest opóźnienie: kaskada zawsze płaci pierwszy model, a eskalacja podwaja czas.
- Router trzeba trenować i utrzymywać: koszt inżynierski może przewyższyć oszczędność.

## Podsumowanie

- Routing ma sens tylko na krzywej jakość–koszt i tylko z uczciwym baseline'em.
- Największe ryzyka: błędny routing, koszt routera, nasycone zadania i za małe n.
- Praktyczna reguła: mierz na rozwiązane zadanie, nie na zapytanie.
- Na jednym laptopie raportuj czas, tokeny i energię; pieniądze tylko przy płatnym API.
- Przed eksperymentem zapisz próg, metryki i n; po eksperymencie raportuj CI, nie jedną liczbę.
