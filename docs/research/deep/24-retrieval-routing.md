# 24. Routing przez retrieval i podobieństwo zamiast klasyfikatora

Data: 2026-12-09. Kontekst: 5 intencji, krótkie polskie polecenia, baseline TF-IDF + logreg;
WG-012 to selekcja narzędzi z małego katalogu.
Wyszukiwanie: `websearch`. Firecrawl był niedostępny bez klucza API.
Nie czytałem pełnych prac, tylko abstrakty i fragmenty zwrócone przez wyszukiwanie; liczby
oznaczam „według abstraktu”. Linki pochodzą wyłącznie z wyników wyszukiwania.
To przegląd, nie benchmark: ranking metod trzeba zmierzyć na naszym podziale. Przy n=50
różnice poniżej ~15 pp mogą być szumem (`deep/06`).

## 1. Cztery rodziny metod na naszym zbiorze

| Metoda | Koszt predykcji | Kiedy może wygrać | Główne ryzyko |
|---|---|---|---|
| TF-IDF + logreg (obecnie) | jeden iloczyn skalarny, ms | stabilne 5 klas, dużo danych | nowa klasa = retraining |
| kNN kosinusowe na TF-IDF | N porównań | lokalne wzorce, łatwa aktualizacja | klątwa wymiaru, szum etykiet |
| centroidy/prototypy | K porównań | mało danych na klasę | klasa o wielu „modach” |
| semantic router | embedding + K porównań | zero-shot, nowe trasy bez treningu | „semantic hit”, próg nie przenosi się |

## 2. Prace

### A. kNN, prototypy i wymiar

1. **Discriminative Nearest Neighbor Few-Shot Intent Detection by Transferring Natural Language Inference** (Zhang i in., EMNLP 2020) · https://arxiv.org/abs/2010.13009
   - Co daje: kNN po intencjach z parami (zapytanie, przykład) i transferem NLI; według abstraktu stabilniej niż klasyfikator RoBERTa i kNN na embeddingach, a 10-shot dorównuje 50-shot.
   - Jak użyć: jako wzór „retrieval + mały werifier” (kNN zwraca kandydatów, tani model rozstrzyga tylko wśród nich). Zastrzeżenie: CLINC150, angielski; trening par jest droższy niż samo kNN.

2. **Prototypical Networks for Few-shot Learning** (Snell, Swersky, Zemel, NeurIPS 2017) · https://proceedings.neurips.cc/paper/2017/file/cb8da6767461f2812ae4290eac7cbc42-Paper.pdf
   - Co daje: prototyp klasy = średnia embeddingów wsparcia; predykcja = najbliższy prototyp; wersja zero-shot używa opisu etykiety jako prototypu.
   - Jak użyć: najtańszy test, czy przestrzeń embeddingów ma sygnał klasy, zanim włączymy trening głowicy. Zastrzeżenie: prototyp zakłada jedną „wyspę” na klasę; przy intencji wieloznacznej średnia może wypaść między skupiskami.

3. **On the Surprising Behavior of Distance Metrics in High Dimensional Space** (Aggarwal, Hinneburg, Keim, ICDT 2001) · https://link.springer.com/chapter/10.1007/3-540-44503-X_27
   - Co daje: w wysokim wymiarze stosunek odległości najbliższego i najdalszego sąsiada zbliża się do 1, więc „najbliższy” przestaje być informatywny; mniejsze normy (L1, ułamkowe) zachowują kontrast dłużej.
   - Jak użyć: nie zakładać, że kNN na surowym TF-IDF zadziała; sprawdzić L1/kosinus i normalizację, a przy embeddingach zmierzyć rozkład odległości in-distribution vs OOD. Zastrzeżenie: analiza teoretyczna plus dane UCI/syntetyczne z 2001; to ostrzeżenie, nie wyrok dla konkretnego zbioru.

### B. Semantic router i routing embeddingowy

4. **Semantic Router (biblioteka)** (Aurelio Labs, 2024) · https://github.com/aurelio-labs/semantic-router/
   - Co daje: praktyczny router po podobieństwie do wypowiedzi tras, z progami pewności, agregacją max/mean, indeksami i trybem hybrydowym dense + sparse (BM25).
   - Jak użyć: prototyp w WG-012 i wariant „opis trasy + 2–5 przykładów” dla 5 intencji; próg kalibruj na odłożonych zapytaniach, nie na domyślnym 0.5. Zastrzeżenie: biblioteka inżynierska, nie recenzowany dowód; próg 0.5 to prawdopodobieństwo po kalibracji, a nie uniwersalna stała.

5. **LatentGate: Low-Latency Semantic Routing via Frozen-Backbone Probing of Small Language Models** (ACL 2026 Industry) · https://doi.org/10.18653/v1/2026.acl-industry.153
   - Co daje: routing po kosinusie „zlepia” funkcjonalnie różne trasy („reset password” vs „reset branch”) przez anizotropię reprezentacji; liniowy probe na wybielonych stanach ukrytych jest o 13–22 pp lepszy od embeddingów (według abstraktu).
   - Jak użyć: traktować to jako listę porażek routera podobieństwa i wymagać testu na parach near-miss; „semantic hit” to zmierzony tryb błędu, nie hipoteza. Zastrzeżenie: 100 agentów korporacyjnych, angielski, dane generowane przez LLM i weryfikowane przez ludzi; nie polski.

6. **Interpretable Conversation Routing via the Latent Embeddings Approach** (Computation, 2024) · https://doi.org/10.3390/computation12120237
   - Co daje: router semantyczny (top-5/15 przykładów, agregacja, próg odrzucenia 0.6) porównany z nadzorowanym transformerem; router przegrywał o 0,13–0,16 accuracy, ale był 3–6× szybszy i tańszy od routingu przez LLM (według abstraktu i tekstu).
   - Jak użyć: raportować osobno jakość, opóźnienie i koszt; próg odrzucenia traktować jako parametr kalibrowany, nie stałą 0.6. Zastrzeżenie: jeden chatbot domenowy (wina), angielski; autorzy pokazują też, że jailbreak zamaskowany słowami z domeny przechodzi przez router.

### C. Ryzyko „semantic hit”

7. **Similarity Gates Approve Reversals: A Validity Audit of Embedding-Cosine Thresholds in Agent Systems** (2026) · https://arxiv.org/abs/2608.10216
   - Co daje: audyt bramek kosinusowych: próg mierzy zmianę brzmienia, nie znaczenia; odwrócenie instrukcji jednym słowem może przejść („withhold” → „administer”, kosinus 0,9608 według abstraktu).
   - Jak użyć: każdą bramkę „czy to to samo” testować na dopasowanych parach odwróceń i parafraz, nie tylko na losowych negatywach; raportować AUROC na takim zbiorze. Zastrzeżenie: preprint 2026, nie recenzowany; dotyczy bramek jakości w agentach, nie klasyfikacji intencji.

8. **When the Wrong Question Scores Higher: Lexical Overlap and the Limits of a Single Similarity Threshold in LLM Semantic Caching** (2026) · https://doi.org/10.5281/zenodo.23667255
   - Co daje: na 243 parach pytań wsparcia klienta rozkłady są odwrócone: near-miss (inna odpowiedź) ma medianę 0,801, a prawdziwa parafraza 0,691; próg 0,85 przepuszcza 29/102 near-miss i 0/101 parafraz (według abstraktu).
   - Jak użyć: nie przenosić progu z innego modelu ani domeny; zbudować własny zestaw near-miss i raportować krzywą błędów przy różnych progach. Zastrzeżenie: preprint, 243 pary, angielski; ale wniosek „próg jest własnością modelu i ruchu” jest dokładnie naszym problemem.

### D. Retrieval zamiast parametrów

9. **Generalization through Memorization: Nearest Neighbor Language Models** (Khandelwal i in., ICLR 2020) · https://arxiv.org/abs/1911.00172
   - Co daje: kNN po kluczach-wartościach z bazy tekstu interpolowane z modelem; bez dodatkowego treningu poprawia perplexity, a powiększanie bazy działa jak więcej danych treningowych.
   - Jak użyć: jako wzór „pamięć zamiast parametrów”: nowe przykłady intencji dodajemy do indeksu, nie do treningu; trzymać osobny indeks na domenę. Zastrzeżenie: język, nie klasyfikacja; wymaga dobrej reprezentacji kluczy, a koszt wyszukiwania rośnie z bazą.

10. **REIC: RAG-Enhanced Intent Classification at Scale** (Zhang i in., EMNLP 2025 Industry) · https://arxiv.org/abs/2506.00210
    - Co daje: indeks par (zapytanie, intencja), ANN top-k kandydatów i LLM z ograniczonym dekodowaniem po intencjach z listy; według abstraktu bije fine-tuning, zero-shot i few-shot, a aktualizacja = dodanie par bez treningu.
    - Jak użyć: to „retrieval + re-ranking” dla intencji; przenieść do nas: top-k z kNN/BM25, potem tani verifier tylko po kandydatach. Zastrzeżenie: jakość ograniczona retrieverem (autorzy przyznają: jeśli właściwej intencji nie ma w top-k, nie da się jej odzyskać); dane wewnętrzne Amazona, angielski.

### E. BM25, dense, hybryda i re-ranking

11. **The Probabilistic Relevance Framework: BM25 and Beyond** (Robertson, Zaragoza, 2009) · https://doi.org/10.1561/1500000019
    - Co daje: wyprowadzenie BM25: ważenie rzadkich terminów (IDF), nasycenie częstości (k1) i normalizacja długości (b).
    - Jak użyć: pierwszy stage dla WG-012 i tekstowy baseline dla intencji; zapisać k1/b i nie dostrajać ich na teście. Zastrzeżenie: model dokumentów i zapytań, nie krótkich poleceń; polska fleksja wymaga lematyzacji albo n-gramów znakowych.

12. **BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models** (Thakur i in., NeurIPS 2021 D&B) · https://arxiv.org/abs/2104.08663
    - Co daje: 18 zbiorów, 9 zadań zero-shot; BM25 jest mocnym baseline'em, dense często przegrywa poza domeną, a reranking i late interaction generalizują lepiej kosztem czasu (według abstraktu).
    - Jak użyć: uzasadnienie kolejności „tani pierwszy stage + drogi re-rank tylko na top-k”; mierzyć na naszym katalogu, nie przenosić średnich. Zastrzeżenie: angielskie zadania retrieval, długie dokumenty; autorzy sami ostrzegają o leksykalnym obciążeniu zbiorów.

13. **Dense Passage Retrieval for Open-Domain Question Answering** (Karpukhin i in., EMNLP 2020) · https://arxiv.org/abs/2004.04906
    - Co daje: dwukoder trenowany na parach pytanie–passage; według abstraktu 9–19 pp lepszy top-20 niż BM25, ale autorzy pokazują też, że BM25+DPR bywa lepszy od każdego osobno.
    - Jak użyć: jeśli wchodzimy w dense retrieval, trenować encoder na naszych parach (zapytanie, intencja/narzędzie), a nie brać ogólny model bez pomiaru; hybryda to domyślny wariant do testu. Zastrzeżenie: wymaga danych treningowych par i FAISS; polski nie był sprawdzany.

14. **Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods** (Cormack, Clarke, Buettcher, SIGIR 2009) · https://doi.org/10.1145/1571941.1572114
    - Co daje: prosta fuzja rankingów: suma 1/(60 + ranga); według abstraktu bije pojedynczy system i Condorcet na TREC.
    - Jak użyć: łączyć BM25 i dense bez normalizacji surowych wyników (są w różnych skalach) w WG-012; k=60 to rozsądny start. Zastrzeżenie: k dobrano na pilotach, nie jest święte; RRF zakłada sensowne rankingi i nie naprawi złego retrievalu.

15. **Passage Re-ranking with BERT** (Nogueira, Cho, 2019) · https://arxiv.org/abs/1901.04085
    - Co daje: cross-encoder (para zapytanie–passage w jednym BERT) rerankuje top-1000 z BM25; według abstraktu SOTA na TREC-CAR i +27% względnie MRR@10 na MS MARCO.
    - Jak użyć: rerank tylko top-k kandydatów w WG-012; dla 5 intencji zbędny, dla większego katalogu to drugi etap. Zastrzeżenie: koszt rośnie liniowo z k i długością wejścia; wymaga treningu par, więc przy 8 narzędziach może być overkillem.

### F. Indeksy i koszt

16. **Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs** (Malkov, Yashunin, TPAMI 2018/2020) · https://arxiv.org/abs/1603.09320
    - Co daje: wielowarstwowy graf bliskości; wyszukiwanie o złożoności logarytmicznej, z parametrami M i efSearch sterującymi kompromisem recall–czas.
    - Jak użyć: dopiero gdy baza przekracza dziesiątki tysięcy wektorów; dla 150–500 przykładów brute force jest dokładny, a jego koszt jest pomijalny. Zastrzeżenie: aktualizacje i usuwanie są kosztowne; pamięć rośnie z M; trzeba mierzyć recall@k na naszych danych, nie ufać domyślnym parametrom.

17. **The Faiss library** (Douze i in., 2024) · https://arxiv.org/abs/2401.08281
    - Co daje: opis przestrzeni kompromisów wyszukiwania wektorowego: Flat (dokładny), IVF (klastry), PQ (kompresja), HNSW; wersje CPU i GPU.
    - Jak użyć: zacząć od IndexFlatIP dla naszego rozmiaru; przejść na IVF/HNSW dopiero z pomiarem recall–latency w WG-012, jeśli katalog urośnie. Zastrzeżenie: biblioteka, nie benchmark naszego zadania; ANN zawsze zmienia wyniki względem dokładnego wyszukiwania.

### G. Zero-shot po opisach etykiet i OOD

18. **Benchmarking Zero-shot Text Classification: Datasets, Evaluation and Entailment Approach** (Yin, Hay, Roth, EMNLP 2019) · https://doi.org/10.18653/v1/d19-1404
    - Co daje: ramy oceny zero-shot i klasyfikację jako entailment: tekst = przesłanka, werbalizowana etykieta = hipoteza.
    - Jak użyć: dla nowej intencji bez przykładów napisać 2–3 opisy etykiety i sprawdzić entailment lub podobieństwo do opisu; taniej niż zbieranie danych, ale wymaga kalibracji. Zastrzeżenie: etykiety tematyczne/emocje, angielski; zero-shot po opisie jest wrażliwy na sformułowanie opisu.

19. **BTZSC: A Benchmark for Zero-Shot Text Classification Across Cross-Encoders, Embedding Models, Rerankers and LLMs** (ICLR 2026) · https://arxiv.org/html/2603.11991v1
    - Co daje: 22 zbiory (tematyka, sentyment, intencje, emocje), 38 modeli; rerankery najlepsze (macro F1 0,72), najlepsze embeddingi blisko (0,62), LLM 4–12B 0,67, NLI cross-encoders nasycają się (według abstraktu).
    - Jak użyć: przy zero-shot po opisach etykiet porównać trzy rodziny: embedding + kosinus, reranker par, mały LLM; wybór zależy od kosztu. Zastrzeżenie: głównie angielskie zbiory; „embeddingi blisko” nie znaczy, że nasz MiniLM na polskim będzie blisko.

20. **Out-of-Distribution Detection with Deep Nearest Neighbors** (Sun i in., ICML 2022) · https://arxiv.org/abs/2204.06507
    - Co daje: OOD przez odległość do k-tego sąsiada w znormalizowanej przestrzeni cech; bez założeń o rozkładzie i bez danych OOD, próg z in-distribution.
    - Jak użyć: abstencja Gate jako „odległość do k-tego sąsiada > próg” obok progu pewności; raportować AUROC/FPR95 osobno dla `other` i dla każdej intencji. Zastrzeżenie: obrazy i duże sieci; w tekście na krótkich poleceniach odległości mogą się zlewać (patrz Aggarwal), więc najpierw zmierzyć rozkłady.

## 3. Protokół na naszym zbiorze

1. Zamrozić podział grupowy i 3–5 seedów; walidacja do decyzji, `test` nietknięty.
2. Baseline TF-IDF + logreg, potem kNN kosinusowe (k=1, 5, 15, ważone odległością) i centroidy na tym samym TF-IDF.
3. Embeddingi: jeden polski encoder (mmlw-roberta-base lub stella-pl według PL-MTEB), centroidy i kNN, z normalizacją L2.
4. Semantic router: opis trasy (zero-shot), opis + 3 przykłady, agregacja max i mean, dense vs BM25 vs hybryda (alpha 0,7/0,5/0,3), próg kalibrowany na odłożonej części walidacji.
5. Retrieval + verifier: top-5 kandydatów, potem logreg ograniczony do kandydatów albo mały cross-encoder; raportować, ile razy właściwa etykieta nie była w top-k (to sufit).
6. Abstencja: próg na max podobieństwie, margin i odległości kNN; krzywa ryzyko–pokrycie, AUROC OOD, porównanie z entropią softmax.
7. Koszt: czas predykcji p50/p95, rozmiar indeksu, czas dodania 100 przykładów, trening vs brak treningu.
8. Wynik: macro-F1, accuracy, OOD AUROC, coverage przy 95% in-distribution; przedziały bootstrap; nie ogłaszać wygranej poniżej MDE.

## 4. WG-012: selekcja narzędzi jako retrieval

- Mały katalog (5–10) → najpierw baseline „cały katalog”, potem BM25, dense, hybryda RRF i rerank top-k.
- Metryki: recall@k potrzebnych pozycji, kompletność zestawu, liczba kandydatów, koszt tokenów, abstencja przy braku pasującej pozycji, MRR/NDCG.
- Retrieval opłaca się dopiero, gdy katalog rośnie albo trzeba ograniczyć kontekst; przy 8 opisach cały katalog może być tańszy niż błąd pominięcia.
- Testy: zapytania wymagające 0, 1 i 2+ narzędzi; near-miss („wyślij e-mail” vs „napisz e-mail”), polskie odmiany, narzędzia o podobnych opisach.
- Abstencja jawna, oryginał zachowany; bez wykonywania narzędzi i bez `completed=True`.

## 5. Kiedy retrieval bije klasyfikator

- Wygrywa: nowe klasy bez treningu, długi ogon, OOD/abstencja, klasy z niewieloma przykładami, potrzeba wyjaśnienia („bo najbliższy przykład to X”).
- Przegrywa: 5 stabilnych klas i wystarczająco danych, ścisłe granice między podobnymi funkcjami, wymóg stałego kosztu przy milionach dokumentów.
- Hybryda: BM25 dla rzadkich tokenów + dense dla parafraz + rerank dla precyzji; to domyślny kierunek w WG-012.
- Semantic hit: zawsze testować near-miss; próg kalibrować lokalnie; nigdy nie traktować podobieństwa jako dowodu tej samej funkcji.
