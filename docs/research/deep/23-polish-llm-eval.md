# 23. Ocena polskich LLM i instruction following - baseline do H1

Data: 2026-12-09. Uzupełnienie `00-synthesis.md`, `04-routing-small-models.md`, `deep/03-polish-nlp.md` i `deep/15-crosslingual-polish.md`. websearch działał w tej sesji (jedno zapytanie dostało 429 i zostało powtórzone); linki pochodzą wyłącznie z wyników. Liczby oznaczam „według strony/abstraktu/tabeli", gdy nie sprawdziłem źródła pierwotnego.

## 0. Co już jest w projekcie

- KLEJ, LEPISZCZE i PL-MTEB są w `deep/03` i `deep/15`; KLEJ/LEPISZCZE to głównie benchmarki encoderów, nie ocena instruction following generatywnego LLM. Czułość promptu: `deep/17`; statystyka małych próbek: `deep/06`; sędzia LLM: `deep/18`. Ten plik dokłada polskie benchmarki LLM-owe, modele instruct z licencjami, kwantyzację/RAM i protokół na 50 poleceniach.

## 1. Benchmarki polskich LLM
### Polski MT-Bench (Lightblue/SpeakLeash; karta bez daty)
Linki: https://huggingface.co/datasets/lightblue/mt_bench_polish i https://huggingface.co/spaces/speakleash/mt-bench-pl
- Co daje: 80 pytań MT-Bench przetłumaczonych na polski (najpierw GPT-4o, potem korekta native speakerki), 8 kategorii po 10, 2 tury; ocenia sędzia LLM.
- Jak użyć: jako gruby ranking zdolności konwersacyjnych, nie pomiar instrukcji z naszej taksonomii. Według tabeli w space: Bielik-11B-v2.3 8,56, Bielik-7B-v0.1 5,40, PLLuM-12B-chat 5,81, gemma-3-4b-it 8,22, Qwen2.5-1.5B-Instruct 3,30.
- Zastrzeżenie: `pl_score` jest mnożony przez odsetek odpowiedzi po polsku; Mistral-7B-v0.2 ma 2,05 przy 0,31 odpowiedzi PL, a v0.3 5,75 przy 0,98 - część różnicy to język, nie umiejętność. Sędzia i tłumaczenie to dwa źródła obciążenia.
### Open PL LLM Leaderboard (SpeakLeash, 2024-2026)
Link: https://huggingface.co/spaces/speakleash/open_pl_llm_leaderboard
- Co daje: polskie zadania rozumienia, QA, RAG i egzaminów zawodowych, 0-shot i 5-shot, 26 kolumn; agregat znormalizowany względem baseline'ów, nie accuracy.
- Jak użyć: do zawężenia kandydatów. Według tabeli: Bielik-11B-v3.0-Instruct 65,9, Bielik-4.5B-v3.0-Instruct 56,1, Qwen2.5-7B-Instruct 54,9, Llama-3.1-8B-Instruct 51,4; dla Bielika 11B v3.0 Q4_K_M i Q8 dają 65,9 vs 65,8, a dla v2.3 64,8 vs 65,8.
- Zastrzeżenie: PLLuM jest wykluczony, bo trenowano go na treningowych częściach zadań (według raportu Bielik v3); ujemne wyniki (np. -44,50) to najpewniej brak ukończonej ewaluacji, nie „-44% jakości". Ranking jest nasycony i miesza zadania generatywne z wielokrotnym wyborem.
### EuroEval - Polish (EuroEval, 2026)
Linki: https://euroeval.com/leaderboards/polish i https://inference360.ai/benchmarks/euroeval-euroeval-polish
- Co daje: 7 polskich zadań NLU/NLG (m.in. PolEmo2, NER, PoQuAD, PSC, LLMzSzŁ, Winogrande PL), few-shot dla modeli generatywnych, score z przedziałami ufności.
- Jak użyć: do porównania rodzin na jednym publicznym zestawie. Według strony agregującej: Bielik-11B-v3.2 57,5, Bielik-11B-v3.0 52,1, Bielik-Minitron-7B 48,0, PLLuM-12B-Instruct 45,3, PLLuM-12B-Chat 44,4, Llama-PLLuM-8B-Chat 41,6, Llama-3.1-8B-Instruct 40,8, Bielik-1.5B-v3 34,1.
- Zastrzeżenie: średnia z 7 zadań, nie instruction following; strona agregująca to wtórny odczyt oficjalnego leaderboardu. Zapisz dokładny checkpoint i datę.
### PLCC - Polish Linguistic and Cultural Competency Benchmark (autorzy niewidoczni w wyniku, 2025)
Link: https://arxiv.org/html/2503.00995
- Co daje: 600 ręcznie przygotowanych pytań o historię, geografię, kulturę, gramatykę i słownictwo; ocena deterministyczna oparta na regułach w stylu IFEval, bez sędziego LLM.
- Jak użyć: jako polski test wiedzy i formatu odpowiedzi zarazem; uzupełnienie MT-Bench. Według wtórnego zestawienia instytut.ai: PLLuM-12B-chat-2512 ma 41,2, a Bielik-11B-v3.0 70,7 (OPI jest w konsorcjum HIVE, więc ranking nie jest w pełni niezależny).
- Zastrzeżenie: reguły sprawdzają obecność słów/fraz i kolejność, więc dłuższa odpowiedź łatwiej „trafia"; ranking współtworzy środowisko PLLuM.
### PolEval 2025 (IPI PAN, 2025)
Linki: https://poleval.pl/2025/tasks/gender-inclusive-llms/ i https://aclanthology.org/2025.poleval-main.1/
- Co daje: trzy ukończone zadania (detekcja tekstu AI, język inkluzywny płciowo, emocje w mowie); w zadaniu 2 bazowymi modelami są m.in. PLLuM-12B, Bielik-11B, Mistral-Nemo i Llama-8B.
- Jak użyć: wzorzec „baseline = najlepszy gotowy LLM, SOTA = dostrojony". Według strony zadania 2a: baseline PLLuM-12B-default-pl ma F1 3,64, a dostrojony Bielik-11B 59,85.
- Zastrzeżenie: zadania niszowe (inkluzja, emocje, detekcja), nie ogólny instruction following; F1 zależy od normalizacji i formatu wyjścia.

## 2. Instruction following po polsku
### RAG-IFEval i ifeval-pl (OPI-PIB, b.d.; pawel04, b.d.)
Linki: https://github.com/OPI-PIB/rag-ifeval i https://huggingface.co/datasets/pawel04/ifeval-pl
- Co daje: RAG-IFEval to 100 polskich pytań urzędowych z kontekstem dokumentów i programowalnymi regułami (Include/Exclude/Cite/Refuse/Safe) - polski odpowiednik IFEval dla RAG bez sędziego LLM; ifeval-pl to 209 przetłumaczonych przykładów IFEval z listą warunków (długość, format itd.).
- Jak użyć: RAG-IFEval jako deterministyczny test formatu i bezpieczeństwa (według papieru PLLuM: Llama-PLLuM-8B 85,8, Bielik-2.2 82,7, Bielik-2.3 79,9, Gemma-3-12b 83,5); ifeval-pl jako smoke-test parsera przed własnym zbiorem 50 poleceń.
- Zastrzeżenie: RAG-IFEval ma wąską domenę i reguły faworyzują konkretne frazy; tłumaczenie ifeval-pl nie ma udokumentowanej weryfikacji, 209 przykładów to za mało na ranking, a warunki bywają sprzeczne z polską fleksją.
### Polish Coreference Corpus as an LLM Testbed (Saputa, Peljak-Łapińska, Ogrodniczuk, 2024)
Link: https://aclanthology.org/2024.crac-1.3.pdf
- Co daje: polskie instrukcje do koreferencji i miara IF rate (czy model w ogóle zastosował schemat). Według tabeli: Llama-3.1-8B zero-shot 1,78%, Llama-3.1-70B 26,32%, GPT-4o 89,8%, Claude 3 Sonnet 100%, dostrojona Llama 3.1 8B 100%.
- Jak użyć: jako ostrzeżenie, że „model umie odpowiedzieć" i „model trzyma format" to dwie zdolności; mierz IF rate osobno od F1.
- Zastrzeżenie: jedno zadanie i ciężki schemat wyjścia; nie przenoś liczb na krótkie polecenia.

## 3. Modele instruct i licencje
### Bielik v3 Small: karta 4.5B Instruct i raport techniczny (SpeakLeash, 2025)
Linki: https://huggingface.co/speakleash/Bielik-4.5B-v3.0-Instruct i https://arxiv.org/html/2505.02550
- Co daje: ~4,6-4,8B parametrów, instruct po polsku, format czatu, Apache 2.0; raport podaje wyniki v3 Small na Open PL, EQ-Bench PL, CPTUB, egzaminie medycznym, PLCC i MixEval.
- Jak użyć: jako domyślny baseline H1 - najlepszy polski stosunek jakości do RAM, mieści się na 16 GB laptopie w Q4. Według tabel: 4.5B Instruct 56,13 Open PL (base 45,47), 1.5B Instruct 41,36; MixEval 55,3 i 46,6.
- Zastrzeżenie: brak moderacji i możliwe halucynacje (karta); Apache 2.0 nie zwalnia z dodatkowych Bielik Terms of Use. Autorzy to twórcy modeli, a część benchmarków współtworzyli - liczby dotyczą konkretnych wersji.
### Bielik-11B-v3.0-Instruct i Bielik Terms of Use (SpeakLeash, 2025)
Linki: https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct i https://www.bielik.ai/en/terms
- Co daje: 11B, wielojęzyczny z naciskiem na polski, Apache 2.0; oficjalny GGUF Q4_K_M istnieje (według karty GGUF).
- Jak użyć: jako górny baseline lokalny, jeśli RAM pozwala. EuroEval PL: 52,1 (v3.0) i 57,5 (v3.2) według strony agregującej.
- Zastrzeżenie: Terms of Use (wersja 1.1, 2025) dokładają warunki do Apache 2.0, m.in. zakaz przetwarzania danych osobowych i wymóg 18 lat - przeczytaj oba dokumenty przed wdrożeniem.
### PLLuM - modele i licencje (Ministerstwo Cyfryzacji / konsorcjum HIVE, 2024-2026)
Linki: https://pllum.org.pl/en/ i https://huggingface.co/CYFRAGOVPL/PLLuM-12B-base-2512
- Co daje: polska rodzina 4B-70B; według kart 4B i 12B są Apache 2.0, a 8B i 70B na licencji Llama 3.1. PLLuM-4B bazuje na Gemma-3-4b-pt, 12B na Mistral-Nemo.
- Jak użyć: jako druga rodzina polska w baseline; PLLuM-12B-Instruct-2512 jest Apache 2.0 i ma 12B.
- Zastrzeżenie: licencja zależy od rozmiaru i wersji; Apache 2.0 na karcie potomka nie znosi warunków modelu bazowego (np. Gemma) - sprawdź oba.
### PLLuM: A Family of Polish Large Language Models i The PLLuM Instruction Corpus (PLLuM, 2025)
Linki: https://arxiv.org/html/2511.03823v1 i https://arxiv.org/html/2511.17161v1
- Co daje: opis treningu, alignmentu i ewaluacji oraz typologia instrukcji organic/converted/synthetic z ablacją na PLCC. Według papierów: sędzią była Llama-3.1-70B (nie API) przez ochronę danych, zgodność człowiek-sędzia średnio 84% (najniżej zwięzłość 63,2%); Mistral-Nemo-Instruct 23,00 vs PLLuM-12B-nc-chat 59,50, Llama-3.1-8B-Instruct 22,67 vs Llama-PLLuM-8B-chat 60,67.
- Jak użyć: jako źródło metodologii i ostrzeżeń o sędzim oraz dowód, że polska adaptacja + instrukcje biją sam instruct na obcym modelu.
- Zastrzeżenie: prace twórców modeli i benchmarku; autorzy sami piszą, że chat modele mogą wygrywać częściowo przez dłuższe odpowiedzi łatwiej spełniające warunki IFEval.

## 4. Rozmiar, kwantyzacja i RAM

Chat vs base: na Open PL Bielik-4.5B-v3 base ma 45,47, a Instruct 56,13 (według raportu v3), ale na EuroEval NLU Llama-3.1-8B base 41,4 vs Instruct 40,8, a Gemma 3 4B 34,8 vs 4B PT 37,0 - instruct nie zawsze wygrywa na każdej metryce. Do H1 bierz instruct/chat, bo base nie wykona polecenia; base trzymaj tylko jako kontrolę.
### A Comprehensive Evaluation of Quantization Strategies for LLMs (autorzy niewidoczni w wyniku, ACL Findings 2024)
Link: https://aclanthology.org/2024.findings-acl.726.pdf
- Co daje: według abstraktu 4-bit zachowuje wyniki porównywalne z pełną precyzją na większości z 10 benchmarków, 8-bit zwykle też; przy 3 bitach i mniej widać wyraźny spadek. Skwantyzowany większy model może bić mniejszy nieskwantyzowany.
- Jak użyć: uzasadnienie Q4_K_M jako domyślnego formatu porównania; porównuj modele w tej samej kwantyzacji.
- Zastrzeżenie: kwantyzacja może spowolnić wnioskowanie mimo oszczędności pamięci; nie zakładaj, że Q4 jest zawsze szybszy.
### The Impact of Quantization on RAG: An Analysis of Small LLMs (autorzy niewidoczni w wyniku, 2024)
Link: https://arxiv.org/html/2406.10251
- Co daje: według abstraktu mniejsze LLM-y są wrażliwsze na kwantyzację, ale jeśli 7B dobrze wykonuje zadanie, INT4 zwykle go nie psuje; OpenChat INT4 zajął 4,2 GB zamiast 28 GB FP16.
- Jak użyć: popiera „4-bit wystarczy do baseline'u, ale zmierz własny przypadek", zwłaszcza przy długim kontekście.
- Zastrzeżenie: zadania personalizacji/RAG, nie polskie instrukcje; efekt zależy od modelu i długości kontekstu.
### Revisiting Pruning vs Quantization for Small Language Models (autorzy niewidoczni w wyniku, EMNLP 2025 Findings)
Link: https://aclanthology.org/2025.findings-emnlp.645.pdf
- Co daje: według abstraktu 4-bit kwantyzacja ma maksymalnie 5,6 pp spadku na badanych zadaniach, a pruning 75% sięga 48 pp.
- Jak użyć: jeśli brakuje RAM, tnij bity (Q4/Q5), nie „odchudzaj" struktury.
- Zastrzeżenie: konkretny zestaw modeli i zadań; 5,6 pp to maksimum, nie gwarancja.
### llama.cpp - Memory requirements (issue #13, 2023) i GGUF Memory Calculator (2025)
Linki: https://github.com/ggml-org/llama.cpp/issues/13 i https://ggufloader.github.io/gguf-memory-calculator.html
- Co daje: 7B w 4-bit to ok. 4 GB samych wag (llama.cpp), a z kontekstem 2K-8K i buforami ok. 5-8 GB (kalkulator GGUF). Wzór na wagi: parametry × bity / 8.
- Jak użyć: do planowania RAM. Szacunek własny tą formułą przy ~4,9 bita: 1.5B ≈ 0,9 GB, 4.5B ≈ 2,8 GB, 11B ≈ 6,7 GB, 12B ≈ 7,3 GB samych wag; dodaj 1-2 GB na kontekst i system.
- Zastrzeżenie: przybliżenia; rzeczywisty rozmiar zależy od architektury, KV cache, kontekstu i offloadu. Na Apple Silicon pamięć jest wspólna z systemem.

## 5. Jak porównać 1.5B/4.5B/7B/11B na 50 poleceniach

Protokół (50 to za mało na subtelne różnice - patrz `deep/06`):

1. Cel: wybrać wykonawcę do H1, nie ogłosić zwycięzcę. Pre-register zapisz przed pierwszym uruchomieniem.
2. Modele: 4.5B (główny), 11B (górna granica), 1.5B (dolna), Qwen2.5-7B (kontrola wielojęzyczna), opcjonalnie PLLuM-12B. Wszystkie w tej samej kwantyzacji (Q4_K_M; przy RAM Q8 dla jednego modelu jako kontrola).
3. 50 poleceń z walidacji (nie testu), warstwowo po 10-15 na typ zadania (detect_language, translate, summarize, code_help, inne), po polsku; zapisz ID i kolejność.
4. Prompt: zamrożony szablon, własny chat template modelu, ta sama instrukcja i kolejność etykiet; zapisz SHA-256, wersję i datę.
5. Dekodowanie: temperature 0 (plus wariant 0,7 jako kontrola), stały max_tokens, seed; N=3 przebiegi i mediana oraz min/max, bo temperature 0 nie jest deterministyczne (`deep/17`).
6. Rubryka binarna per polecenie: zadanie wykonane, format zachowany, odpowiedź po polsku. Dwie niezależne oceny albo sędzia + audyt człowieka 20% i κ ≥ 0,6 (`deep/18`).
7. Statystyka: pary po tych samych poleceniach; sukces per model z przedziałem Wilsona; McNemar między modelami i bootstrap różnicy. Przy n=50 MDE to ~15-24 pp, więc różnice poniżej 10 pp traktuj jako nierozstrzygnięte.
8. Koszt: czas do pierwszej odpowiedzi, tokeny/s, szczyt RSS, energia jeśli łatwo; koszt API lokalnie = 0. Polski tokenizer to ok. 2,25 tokena/słowo (według `deep/15`), więc budżet licz w tokenach: 50 krótkich poleceń to kilka tysięcy tokenów wyjścia - dziesiątki minut na model, nie godziny (szacunek własny; zmierz).
9. Czułość promptu: po zamrożeniu 5-10 wariantów formatu tylko dla modelu głównego; raportuj min/medianę/max, nie najlepszy.
10. Stop: jeśli 1.5B nie różni się od 4.5B powyżej MDE, to 50 poleceń nie rozstrzyga - zwiększ n albo zawęź zadanie.

## 6. Shortlista baseline'u

| Model | Parametry | Licencja | Open PL (5-shot) | EuroEval PL | Rola |
|---|---|---|---|---|---|
| Bielik-1.5B-v3.0-Instruct | 1,6B | Apache 2.0 | 41,36 | 34,1 | dolna granica |
| Bielik-4.5B-v3.0-Instruct | ~4,6-4,8B | Apache 2.0 | 56,13 | brak w wynikach | **główny** |
| Bielik-11B-v3.0-Instruct | 11,2B | Apache 2.0 | 65,9 | 52,1 | górna granica |
| PLLuM-12B-Instruct-2512 | 12B | Apache 2.0 | brak (wykluczony) | 45,3 (12B-Instruct 2412) | druga rodzina |
| Qwen2.5-7B-Instruct | 7,6B | sprawdź kartę | 54,93 | brak w wynikach | kontrola wielojęzyczna |

Uzasadnienie: 4.5B jest domyślnym wyborem, bo według raportu Bielik v3 bije Qwen2.5-7B-Instruct na Open PL przy mniejszej liczbie parametrów i jest jedynym modelem w zestawieniu, który ma jednocześnie Apache 2.0, oficjalne wyniki i rozmiar na 16 GB laptopa. 11B to sufit jakości lokalnej, 1.5B pokazuje koszt bycia małym, a PLLuM i Qwen sprawdzają, czy wniosek nie jest własnością jednej rodziny. Gemma-3-4b-it ma wysoki MT-Bench PL (8,22), ale niski EuroEval (34,8 dla wariantu 4B, 37,0 dla PT) - rankingi się nie zgadzają, więc nie wchodzi bez decyzji, która metryka ważniejsza.
## 7. Ryzyko przeceny modelu przez prompt

- Format promptu potrafi zmienić wynik o dziesiątki pp (mediana 7,5 pp, do 76 pp według `deep/17`); jeden prompt to jedna arbitralna próbka.
- Polski MT-Bench mnoży wynik przez odsetek odpowiedzi po polsku - model, który odpowie po angielsku, dostaje karę za język, nie za jakość.
- Modele chat bywają nagradzane za długość, bo dłuższa odpowiedź łatwiej spełnia warunki Include (według PLLuM Instruction Corpus).
- Leaderboardy nie są równym placem: PLLuM wykluczono z Open PL z powodu treningu na zadaniach, a według ogłoszenia z 2024 modele testowano bez ich szablonów czatu.
- Dlatego: zamroź prompt przed testem, raportuj rozrzut między wariantami i wersjami modelu, a każdą zmianę promptu traktuj jako nowy eksperyment.

## 8. Luki

- Brak publicznego polskiego benchmarku instruction following z naszymi 5 etykietami; RAG-IFEval i ifeval-pl są najbliższe.
- Polskie rankingi LLM mieszają zadania i wersje modeli; żaden nie odpowiada na pytanie „czy 4.5B wystarczy do H1".
- Nie zmierzyłem RAM ani czasu na tym laptopie; liczby są szacunkami z formuł i stron. Nie wiadomo też, czy polskie modele 4-12B trzymają format JSON lepiej niż modele wielojęzyczne - to do zmierzenia w protokole.

## Podsumowanie

1. Do baseline'u H1: Bielik-4.5B-v3.0-Instruct (Apache 2.0), z 11B jako sufitem i 1.5B jako dolną granicą.
2. PLLuM-12B-Instruct (Apache 2.0) i Qwen2.5-7B-Instruct dodaj jako kontrole rodzinne, nie jako główny wybór.
3. Z 50 poleceń nie rób rankingu: przy n=50 wykrywalne są różnice ~15-24 pp; raportuj pary, Wilsona i McNemara.
4. Mierz osobno jakość (zaślepiona rubryka binarna), format/język odpowiedzi, czas, RAM i tokeny; lokalny koszt API to 0.
5. Zamroź prompt z hashem i raportuj rozrzut 5-10 wariantów; polskie leaderboardy to filtr kandydatów, nie dowód.
