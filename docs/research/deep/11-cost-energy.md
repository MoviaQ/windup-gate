# 11. Koszt, opóźnienie i energia: pogłębienie

Data: 2026-12-08. Uzupełnia `04-routing-small-models.md` i `reports/performance.md`.
Zasada: czas, tokeny, energia i pieniądze to cztery różne miary. Każdą raportuj osobno.
Liczby z literatury są oznaczone „według źródła”, bo nie sprawdzono ich na naszym laptopie.

## Narzędzia i źródła

### 1. How to count tokens with tiktoken
OpenAI Cookbook; biblioteka `openai/tiktoken`.
Link: https://developers.openai.com/cookbook/examples/how_to_count_tokens_with_tiktoken
- Co daje: liczenie tokenów BPE (`encoding_for_model`, `encode`); pokazuje, że różne encodingi dzielą ten sam tekst inaczej.
- Jak użyć: gdy model ma encoding OpenAI; `len(encoding.encode(tekst))` dla wejścia i wyjścia osobno.
- Zastrzeżenie: reguła „1 token ≈ 4 znaki” dotyczy typowego angielskiego. Polski tekst wypada inaczej; nie licz kosztu z liczby słów.

### 2. Hugging Face Tokenizers
Hugging Face, dokumentacja Python.
Link: https://huggingface.co/docs/tokenizers/python/latest/index.html
- Co daje: szybki tokenizer (Rust) używany przez Transformers; `encode_batch` zwraca `ids`, `offsets` i `attention_mask`.
- Jak użyć: policz tokeny tym samym tokenizerem, którego używa LLM (`AutoTokenizer.from_pretrained`), osobno prompt i odpowiedź.
- Zastrzeżenie: każdy model ma własny słownik; token z jednego modelu nie przenosi się na inny.

### 3. time module i PEP 418
Python Software Foundation; PEP 418 (2012).
Link: https://docs.python.org/3/library/time.html
- Co daje: definicje `perf_counter` (wall clock, zegar ścienny) i `process_time` (CPU procesu, bez snu).
- Jak użyć: wall clock to opóźnienie widziane przez użytkownika; CPU time pokazuje, czy czas to praca, czy czekanie na I/O lub GPU.
- Zastrzeżenie: przy GPU zsynchronizuj pracę przed zatrzymaniem zegara, inaczej zmierzysz tylko czas wysłania zadania.

### 4. MLPerf Inference Rules
MLCommons, `inference_policies` (GitHub).
Link: https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc
- Co daje: formalne reguły: 600 s na przebieg, percentyle zamiast średniej (według źródła 90% single-stream, 99% server) i early stopping z karą za mało zapytań.
- Jak użyć: p95/p99 zawsze z liczbą próbek. Przy 20–50 powtórzeniach wiarygodne jest p50; p95 jest tylko orientacyjne.
- Zastrzeżenie: reguły dla serwerów i akceleratorów; na laptopie nie przenoszą się 1:1.

### 5. powermetrics(1)
Apple, man page.
Link: https://keith.github.io/xcode-man-pages/powermetrics.1.html
- Co daje: próbki mocy CPU/GPU/ANE i energii procesów na macOS (`--samplers cpu_power,gpu_power`, `-i` interwał, `-n` liczba próbek).
- Jak użyć: uruchom w tle na czas zadania i całkuj: energia [J] = moc [W] × czas [s] dla każdej próbki.
- Zastrzeżenie: według dokumentacji moc jest szacowana i nie wolno porównywać jej między Macami; tylko ten sam sprzęt. Wymaga `sudo`.

### 6. CodeCarbon: Methodology
mlco2, dokumentacja.
Link: https://docs.codecarbon.io/latest/explanation/methodology/
- Co daje: energię przelicza na CO2eq (E × C); na macOS czyta `powermetrics`, domyślnie próbkuje co 15 s.
- Jak użyć: `OfflineEmissionsTracker(country_iso_code="POL")`, tryb `process` na współdzielonym laptopie.
- Zastrzeżenie: fallback to model (TDP × obciążenie), a 15 s to za rzadko dla wywołań trwających sekundy. Wiersze CSV to narastające sumy przebiegu: bierz ostatni wiersz, nie sumuj.

### 7. Electricity Maps: Methodology
Electricity Maps, whitepaper (2025, zaktualizowany 2026).
Link: https://www.electricitymaps.com/data/methodology
- Co daje: definicja carbon intensity (gCO2eq/kWh) z mixu konsumpcji, z czynnikami bezpośrednimi i life-cycle.
- Jak użyć: CO2 = zużycie kWh × intensywność dla regionu i godziny; podaj źródło i rok danych.
- Zastrzeżenie: intensywność zmienia się godzinowo; nie używaj średniej światowej bez napisania tego wprost.

### 8. Self-hosted LLM vs API cost: a break-even method
Rillor, raport (2026).
Link: https://rillor.com/insights/pdf/self-hosted-llm-vs-api-cost.pdf
- Co daje: formuła break-even `U* = H × 1e6 / (3600 × Θ × cena_API)`; koszt własny zależy od throughputu przy limicie opóźnienia i realnego użycia.
- Jak użyć: do decyzji API vs lokalny model policz throughput przy wymaganym latency, nie maksymalny, i swoją godzinową stawkę.
- Zastrzeżenie: analiza dla serwerów GPU H100/B200; dla jednego eksperymentu na laptopie sprzęt się nie amortyzuje.

### 9. Evaluating Escalation Signals for LLM Routing
arXiv 2610.07354 (2026).
Link: https://doi.org/10.48550/arxiv.2610.07354
- Co daje: jawny model kosztu: k próbek małego modelu + r × koszt dużego; routing opłaca się tylko gdy γ > k / (1 − r), gdzie γ to stosunek ceny dużego do małego.
- Jak użyć: policz ten warunek, zanim Gate będzie robił wiele próbek lub ponowień; to tani test opłacalności.
- Zastrzeżenie: analiza konkretnego sygnału (entropii) przy liniowym koszcie, nie uniwersalne prawo.

### 10. Continuous batching
Hugging Face, blog i dokumentacja Transformers (2025).
Link: https://huggingface.co/blog/continuous_batching
- Co daje: dlaczego batch podnosi throughput: wagi są czytane raz na krok dla wielu sekwencji; KV cache ogranicza batch.
- Jak użyć: zapisz batch/concurrency (np. 1) dla każdego warunku. Nie porównuj Gate przy batchu 1 z LLM przy batchu 50.
- Zastrzeżenie: throughput rośnie, ale latencja pojedynczego żądania przy przeciążeniu też może rosnąć.

### 11. I/O for LLM inference: a survey of storage and memory bottlenecks
R. Chowdhury, Artificial Intelligence Review (2026).
Link: https://link.springer.com/article/10.1007/s10462-026-11651-1
- Co daje: przegląd wąskiego gardła pamięci: decode czyta całe wagi na token. Według źródła 32-bitowy odczyt DRAM kosztuje ~640 pJ (45 nm) vs ~3,7 pJ dla MAC (Horowitz 2014).
- Jak użyć: energię wiąż z rozmiarem modelu i ruchem pamięci, nie tylko z czasem CPU; mniejszy model to zwykle mniej dżuli na token.
- Zastrzeżenie: to przegląd i modele, nie pomiar na Macu; wartości pJ są orientacyjne.

## Protokół: minimalny baseline Gate vs LLM na jednym laptopie

Cel: odpowiedzieć, czy Gate obniża koszt, zamiast to zakładać.
Warunki: A = LLM bez Gate; B = Gate → lokalny handler, gdy potrafi; C = Gate → LLM.

1. Zamroź wejście i wersje: 20–50 poleceń z walidacji (nie testu), wersja i hash modelu LLM, wersja Gate, tokenizer, data, macOS, sprzęt. Zapisz pełną komendę.
2. Ustal stałe warunki: zasilanie sieciowe, zamknięte inne aplikacje, ten sam batch (np. 1), ten sam limit tokenów wyjścia, temperatura 0.
3. Przeplataj warunki losowo (A, B, C, A, ...), a nie wszystkie A, potem B: laptop grzeje się i zwalnia w trakcie.
4. Rozgrzewka: 3–5 wywołań każdego warunku, odrzucone. Potem co najmniej 20–30 powtórzeń na polecenie.
5. Mierz zegary: `perf_counter` na żądanie, `process_time` pomocniczo; przy GPU/Metal synchronizuj przed stopem. Raportuj p50, p95 (z liczbą próbek) i min–max, nie średnią.
6. Licz tokeny tokenizerem modelu, osobno wejście i wyjście. Zapisz, ile tokenów dodał Gate (prompt systemowy, instrukcje).
7. Policz pieniądze jawnie: API = cena × tokeny; lokalnie = prąd (kWh × taryfa) + amortyzacja (cena sprzętu / miesiące / wykorzystanie). Podaj założenia; dla laptopa amortyzacja to grosze, więc głównym wynikiem są czas i energia.
8. Zmierz energię: `sudo powermetrics --samplers cpu_power,gpu_power -i 500 -n <N> -o plik` równolegle z przebiegiem. Policz J = suma (moc × 0,5 s). Powtórz 5 razy, podaj medianę i zakres. Osobno zmierz idle w tych samych warunkach i odejmij tło.
9. Licz ponowienia: każde osobno z tokenami i czasem. Raportuj koszt nieudanych prób oraz czas do pierwszego poprawnego wyniku.
10. Raportuj zimny start osobno: pierwsze wywołanie każdego modelu (WG-011: pierwsze wywołanie detektora języka 2158 ms) nie należy do rozgrzanego p50.
11. Oceń jakość tą samą rubryką dla A, B i C; zapisz wersję sędziego i sprawdź ręcznie min. 20% ocen. Bez jakości nie ma wniosku o oszczędności.
12. Opublikuj wynik jako krzywą jakość–koszt (czas, tokeny, J, zł), z surowym JSON, ograniczeniami i tym, czego nie zmierzono.

## Czego nie robić

- Nie odejmuj czasów Gate od nieistniejącego pomiaru API (tak mówi `reports/performance.md`).
- Nie porównuj energii między Macami; `powermetrics` tego nie wspiera.
- Nie podawaj p95 z kilkunastu próbek jako stabilnej liczby.
- Nie licz tokenów przez „4 znaki = token” dla polskiego.
- Nie porównuj warunków zmierzonych przy innym batchu, obciążeniu albo temperaturze.

## Wniosek dla projektu

Dla WindUp Gate najtańszy uczciwy pomiar to: jeden laptop, 20–50 poleceń, warunki A/B/C, p50 i p95, tokeny, J, ponowienia i rubryka jakości.
Energia i pieniądze będą w tym eksperymencie małe; decyzję i tak podejmą czas i jakość.
Pomiar opóźnienia samego Gate już mamy (WG-011), brakuje strony LLM i wspólnego protokołu.
