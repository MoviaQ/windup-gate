# 30. Ekonomika tokenów i kontekstu przy wywołaniach narzędzi

Data: 2026-12-09. Uzupełnia `05-routing-economics.md` i `11-cost-energy.md`.
Firecrawl nie był użyty (wymaga klucza API); źródła są z websearch. Liczby z prac to
„według abstraktu”, z dokumentacji „według źródła”, bo czytałem abstrakty i fragmenty.

## 1. Liczenie tokenów

### 1. How to count tokens with Tiktoken
OpenAI Cookbook (T. Sanders), 2022. https://developers.openai.com/cookbook/examples/how_to_count_tokens_with_tiktoken
- Co daje: liczenie tokenów BPE dla wybranego encoding; ten sam tekst dzieli się inaczej w różnych encodingach.
- Jak użyć: `len(encoding.encode(tekst))` osobno dla promptu i odpowiedzi; w czacie dolicz kilka tokenów na rolę i format. Zastrzeżenie: „1 token ≈ 4 znaki” dotyczy typowego angielskiego, więc polski licz tokenizerem docelowego modelu.

### 2. The Tokenizer Tax Across 25 European Languages
2026. https://arxiv.org/abs/2605.24718
- Co daje: tokeny na słowo (fertility) dla 10 modeli i 25 języków; polski ma średnio ok. 2,25, angielski ok. 1,23 (według abstraktu).
- Jak użyć: ten sam tekst po polsku kosztuje ok. 1,8× więcej tokenów niż po angielsku; mnóż tak szacunki kosztu i budżet kontekstu. Zastrzeżenie: to średnia z modeli, a jeden model może mieć dla polskiego 1,88–2,60 (według danych z wyników).

## 2. Koszt kontekstu i degradacja jakości

### 3. Lost in the Middle
N. F. Liu i in., TACL 2024. https://arxiv.org/abs/2307.03172
- Co daje: trafność zależy od pozycji informacji; najlepiej na początku lub końcu, najgorzej w środku długiego wejścia.
- Jak użyć: najważniejszy wynik narzędzia i instrukcję trzymaj na brzegach, nie w środku historii. Zastrzeżenie: modele i zadania z 2023; według abstraktu GPT-3.5 ze środkiem bywa gorszy niż bez dokumentów (56,1%), ale to nie uniwersalne prawo.

### 4. Context Rot
K. Hong, A. Troynikov, J. Huber (Chroma), 2025. https://research.trychroma.com/context-rot
- Co daje: 18 modeli; wydajność spada z długością wejścia nawet na prostych zadaniach, a skoncentrowany prompt ok. 300 tokenów bije pełną historię ok. 113 tys. na LongMemEval (według raportu).
- Jak użyć: traktuj długość kontekstu jako koszt pieniędzy i jakości naraz; testuj to samo zadanie na krótkim i długim wariancie. Zastrzeżenie: proste zadania i dwa tematy haystacka; autorzy piszą, że to nie wyczerpuje zjawiska.

## 3. Cache, batch i KV cache

### 5. Prompt caching with Claude
Anthropic, 2024/2025. https://www.anthropic.com/news/prompt-caching
- Co daje: zapis prefiksu kosztuje 1,25× ceny wejścia (5 min) lub 2× (1 h), odczyt 0,1×; do 90% niższy koszt i 85% niższe opóźnienie długich promptów (według źródła).
- Jak użyć: stały prefiks (system, narzędzia, dokumenty) na początku, zmienna treść na końcu; śledź `cache_read_input_tokens`. Zastrzeżenie: cache żyje 5 minut i wymaga prefiksu identycznego bajt po bajcie, więc zmiana definicji narzędzia psuje trafienie.

### 6. Batch API
OpenAI, 2026. https://developers.openai.com/api/docs/guides/batch
- Co daje: 50% rabatu na wejście i wyjście za pracę asynchroniczną w ciągu do 24 h, z osobnym limitem.
- Jak użyć: tylko do pracy bez interakcji (ewaluacje, backfill), nie do pętli agenta, która czeka na wynik narzędzia. Zastrzeżenie: rabat dotyczy tokenów, nie opóźnienia; sprawdź, czy wybrany model obsługuje batch.

### 7. Efficient Memory Management for LLM Serving with PagedAttention
W. Kwon i in., SOSP 2023. https://arxiv.org/abs/2309.06180
- Co daje: KV cache to wąskie gardło pamięci; stronicowanie usuwa fragmentację (60–80% marnotrawstwa) i daje 2–4× większy throughput przy tym samym opóźnieniu (według abstraktu).
- Jak użyć: przy lokalnym serwowaniu raportuj batch i concurrency razem z czasem; nie porównuj Gate przy batchu 1 z LLM przy batchu 50. Zastrzeżenie: zysk dotyczy wielu równoległych żądań, nie jednego wywołania na laptopie.

## 4. Formatowanie i skracanie wyników narzędzi

### 8. SWE-agent
J. Yang i in., NeurIPS 2024. https://proceedings.neurips.cc/paper_files/paper/2024/file/5a7c947568c1b1328ccc5230172e1e7c-Paper-Conference.pdf
- Co daje: interfejs agent–komputer (ACI): zwięzłe błędy, szablony wyjścia, a obserwacje starsze niż ostatnie 5 zbijane do jednej linii.
- Jak użyć: formatuj wynik pod następną decyzję (co się udało, co nie, gdzie szukać), nie surowy dump; pełną treść trzymaj tylko dla ostatnich obserwacji. Zastrzeżenie: to wzorzec z benchmarku SWE-bench, nie zmierzony zysk tokenowy.

### 9. The Complexity Trap
T. Lindenbauer i in., 2025. https://arxiv.org/abs/2508.21433
- Co daje: zwykłe maskowanie starych obserwacji (placeholder) obcina koszt o ponad połowę i dorównuje lub lekko bije podsumowanie LLM-em na SWE-bench Verified (według abstraktu).
- Jak użyć: najpierw maskuj stare wyniki narzędzi, zostaw rozumowanie i akcje; dopiero potem płać za summarizer. Zastrzeżenie: jeden scaffold i jeden benchmark; test na OpenHands to tylko wstępna ogólność.

### 10. Context Has a Price
2026. https://arxiv.org/html/2611.22238
- Co daje: dokument kodu w kontekście daje 18–34% mniej odczytów i wyszukiwań, ale koszt rośnie 33–42% przy cache 0,1×; usuwanie starych obserwacji może zaoszczędzić 19–36% bez cache albo podnieść koszt 38–116% z cache (według abstraktu).
- Jak użyć: licz koszt całej trajektorii i cache; „mniej tokenów w prompcie” nie znaczy „taniej”, jeśli psujesz współdzielony prefiks. Zastrzeżenie: wyniki zależą od ceny cache i od tego, jak agent zmienia zachowanie po zmianie kontekstu.

## 5. Kompresja promptu

### 11. LLMLingua
H. Jiang i in., EMNLP 2023. https://arxiv.org/abs/2310.05736
- Co daje: mały model językowy usuwa nieistotne tokeny z budżetem kompresji; do 20× mniej tokenów przy małej utracie jakości na 4 zbiorach (według abstraktu).
- Jak użyć: kompresuj długi kontekst dokumentów, nie krótkie polecenie użytkownika; porównaj jakość przed i po. Zastrzeżenie: 20× to górna granica z abstraktu; skompresowany prompt może gubić liczby i nazwy.

### 12. Evidence Retention Is Not Sufficient for Answerability
2026. https://dl.acm.org/doi/10.1145/3816713.3819786
- Co daje: LLMLingua2 1024 na HotpotQA z Qwen2.5-1.5B trzyma evidence recall ok. 0,999, ale F1 spada z 0,429 do 0,358 (według abstraktu).
- Jak użyć: oceniaj kompresję odpowiedzią modelu, nie tym, czy dowód „przeżył”; dodaj metrykę answerability. Zastrzeżenie: małe modele i RAG; to nie znaczy, że każda kompresja szkodzi.

## 6. Koszt decyzji i routingu

### 13. RouteLLM
I. Ong i in., ICLR 2025. https://arxiv.org/html/2406.18665
- Co daje: router między mocnym i słabym modelem; najlepsze warianty dają do 3,66× oszczędności przy 95% jakości GPT-4 na MT Bench, a narzut routera to ≤0,4% kosztu generacji GPT-4 (według źródła).
- Jak użyć: koszt decyzji licz jako osobną pozycję (matrix factorization: 3,32 USD na 1M żądań); porównaj z losowym wyborem i najlepszym pojedynczym modelem. Zastrzeżenie: pary GPT-4/Mixtral i angielskie benchmarki; nie przenoś 3,66× na polski Gate.

## 7. Księga kosztów jednego żądania

Oznaczenia: `T` tokeny, `p` cena za 1M (`in`, `out`, `cr` odczyt cache, `cw` zapis),
`q` odsetek ponowień, `dQ` jakość B minus A, `lambda` cena punktu jakości.

Pozycje: (1) stały prefiks i definicje narzędzi, (2) historia i stare wyniki narzędzi,
(3) nowy wynik narzędzia (ścieżka/snippet/pełna treść), (4) wyjście modelu,
(5) ponowienia, (6) decyzja Gate (start procesu 83 ms, predykcja 0,36 ms),
(7) specjalista, (8) sędzia jakości (tylko pomiar).

```text
C_in(T)   = T_nowe*p_in + T_zapis*p_cw + T_odczyt*p_cr
C_tura    = C_in(prefiks + historia + wynik) + T_out*p_out
C_zadanie = suma po turach C_tura + C_ponowien
C_A(x)    = koszt samego LLM (pełny prompt, pełna historia)
C_B(x)    = C_Gate(x) + C_Spec(x) + C_zadanie po skróceniu
S_net(x)  = C_A(x) - C_B(x) - q*C_retry(x) - lambda*max(0, -dQ(x))
S_task    = S_net / 1[zadanie rozwiązane]
```

H1: `S_net` ≥ 20% `C_A` przy `dQ ≥ -2 pp`. Warunek wywołania narzędzia:
`T_zaoszczedzone*p_in + dT_out*p_out > T_narzedzia*p_in*k + C_decyzji + C_wyniku`,
gdzie `k` to liczba przyszłych tur, które znów zobaczą wynik. Przy dużym `k`
ścieżka albo snippet bije pełną treść; jeśli agent wraca po ten sam plik,
„oszczędny” wynik dokłada turę.

## Podsumowanie

- Koszt żądania to suma tur, nie jeden prompt: historia i stare wyniki narzędzi płacą się w każdej turze.
- Cache zmienia reguły: krótszy prompt może być droższy, jeśli psuje współdzielony prefiks.
- Ścieżka/snippet wygrywa przy dużym `k` (ile tur zobaczy wynik), pełna treść przy jednorazowym użyciu.
- Kompresję oceniaj końcową odpowiedzią, nie rozmiarem promptu; evidence recall nie gwarantuje answerability.
- Dla Gate licz `S_net` i `S_task`, zawsze z Best Single, losowym wyborem i kosztem decyzji jako baseline'ami.

Plik: `docs/research/deep/30-token-economics.md`
