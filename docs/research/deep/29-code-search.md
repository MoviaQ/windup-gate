# 29. Wyszukiwanie kodu i plików jako specjalista Gate

Data: 2026-12-09. Kontekst: Gate jako lokalna warstwa specjalistów; pierwszy konkretny
przykład to wyszukiwanie plików z kodem, żeby duży model/agent nie musiał sam
przeszukiwać repozytorium. Wyszukiwanie: `websearch` (Firecrawl nie był potrzebny).
Nie czytałem pełnych prac, tylko abstrakty i fragmenty zwrócone przez wyszukiwanie;
liczby oznaczam „według abstraktu”. Linki pochodzą wyłącznie z wyników wyszukiwania.

## 1. Wniosek w trzech zdaniach

- Baseline leksykalny jest mocny: `ripgrep` + BM25 po polach „ścieżka, symbol, treść”
  to pierwsza wersja `search_code`, a nie prowizorka.
- Embeddingi wchodzą dopiero po pomiarze; benchmarki code-retrieval mówią o rankingu
  dokumentów, a nie o wyborze plików w jednym repo.
- Ranking plików i pakowanie snippetów to osobne problemy: agregacja chunk→plik oraz
  budżet tokenów. Narzędzie zwraca materiał (`assist`), nigdy `completed`.

## 2. Benchmarki

### 1. CodeSearchNet (Husain i in., 2019) · https://github.com/github/CodeSearchNet
- Co daje: ok. 6 mln metod z GitHuba w kilku językach, docstringi i ludzka ocena trafności dla zapytań w języku naturalnym.
- Jak użyć: punkt odniesienia NL→code; sprawdź, czy ranking plików nie jest gorszy niż prosty baseline funkcja-po-funkcji. Zastrzeżenie: zapytania to głównie docstringi, jednostką jest funkcja, nie całe repo; nie mierzy kosztu kontekstu.
### 2. CoIR (Li i in., 2024) · https://arxiv.org/abs/2407.02883
- Co daje: 10 zbiorów i 8 zadań: text-to-code, code-to-text, code-to-code i hybrydowe (według abstraktu).
- Jak użyć: szersza ocena embeddera niż CodeSearchNet; raportuj per zadanie, nie tylko średnią. Zastrzeżenie: to retrieval dokumentów, nie wybór plików do naprawy; wyniki nie przenoszą się wprost na repo.
### 3. RepoBench (Liu, Xu, McAuley, 2023) · https://arxiv.org/abs/2306.03091
- Co daje: benchmark repo-level autouzupełniania w Pythonie i Javie z trzema powiązanymi zadaniami (retrieval, completion, end-to-end).
- Jak użyć: wzór, że samo „pobierz właściwy kontekst z repo” jest mierzalnym zadaniem; raportuj recall kontekstu osobno od jakości uzupełnienia. Zastrzeżenie: to completion, nie wyszukiwanie na żądanie; dane i język inne niż nasze.
### 4. Agent Retrieval Bench (2026) · https://arxiv.org/pdf/2607.24882
- Co daje: file-level benchmark: zapytanie z realnego workflow + repo na commicie bazowym; retriever ma uszeregować pliki potrzebne agentowi (według abstraktu).
- Jak użyć: najbliższy wzór metryki „recall@k potrzebnych plików”; skopiuj definicję złotego zbioru, nie liczby. Zastrzeżenie: preprint 2026, nie czytałem pełnej pracy; wyniki trzeba potwierdzić.

## 3. Retrieval repo-level i ranking plików

### 5. RepoCoder (Zhang i in., EMNLP 2023) · https://arxiv.org/abs/2303.12570
- Co daje: iteracyjny retrieval i generowanie: pobierz kontekst, wygeneruj szkic, użyj go jako lepszego zapytania, powtórz.
- Jak użyć: gdy recall@k plików jest słaby, druga iteracja może dołożyć plik, którego pierwsze zapytanie nie znalazło. Zastrzeżenie: wymaga modelu generującego i mnoży koszt oraz opóźnienie; bez pomiaru nie wchodzi do Gate.
### 6. SweRank (Reddy i in., 2025) · https://arxiv.org/html/2505.07849v1
- Co daje: dwustopniowy retrieve-and-rerank do lokalizacji problemu: bi-encoder + reranker LLM; autorzy raportują SOTA na SWE-bench-Lite i LocBench (według bloga/autorów), na poziomie pliku, modułu i funkcji.
- Jak użyć: wzór architektury „tani retriever top-N → drogi reranker tylko na kandydatach”. Zastrzeżenie: trenowany na dużym własnym zbiorze SweLoc; nie przenoś liczb na nasze repo.
### 7. RepoNav (2026) · https://doi.org/10.48550/arxiv.2609.08355
- Co daje: przejście od rankingu snippetów do rankingu plików: wyniki chunków agregowane do pliku regułą hybrydową (według abstraktu).
- Jak użyć: dokładnie problem „mam trafione chunki, które pliki pokazać”; porównaj agregację max z sumą ważoną. Zastrzeżenie: preprint, nie recenzowany; szczegóły reguły trzeba czytać w pełnym tekście.
### 8. Aria (2025) · https://arxiv.org/html/2510.04520v2
- Co daje: w wynikach „Aria” to przede wszystkim agent do iteracyjnej formalizacji Lean z retrievalem po grafie zależności (Mathlib), a nie narzędzie wyszukiwania plików; inne trafienia to produkty o tej samej nazwie.
- Jak użyć: jeśli chodziło o tę pracę, użyteczny wzór to retrieval po grafie zależności (importy, wywołania), gdy płaski ranking plików gubi powiązania. Zastrzeżenie: to nie code search; nie przypisuję jej wyników dla wyszukiwania kodu.

## 4. Leksykalne, dense czy hybryda

### 9. ripgrep (BurntSushi / Andrew Gallant, GitHub) · https://github.com/burntsushi/ripgrep
- Co daje: szybkie rekurencyjne wyszukiwanie regexów, domyślnie respektuje `.gitignore`, pomija ukryte i binarne pliki, obsługuje Unicode (według README).
- Jak użyć: pierwszy stage i baseline; dokładne identyfikatory (`fooBar`, `HTTP_500`) i literały, które BM25 może zgubić. Zastrzeżenie: zwraca dopasowania linii bez rankingu i zrozumienia kodu; w dużym repo trzeba agregować do plików i snippetów.
### 10. Keeping it boring (and relevant) with BM25F (Sourcegraph, blog) · https://sourcegraph.com/blog/keeping-it-boring-and-relevant-with-bm25f
- Co daje: BM25F z osobnymi polami (ścieżka, symbol, treść) i wagami; według bloga poprawa code search o 20%.
- Jak użyć: projektując indeks, traktuj nazwę pliku i symbol jako ważniejsze pola niż komentarz. Zastrzeżenie: blog firmowy, liczby nierecenzowane; ich korpus i zapytania nie są nasze.
### 11. Embeddings vs. Grep: Rethinking the Dense Advantage in Code Search (2026) · https://arxiv.org/html/2611.20455
- Co daje: dense encodery wygrywają na code-search benchmarkach, ale agenci radzą sobie z `grep`; istniejące benchmarki używają kuratorowanych zapytań i nie rozstrzygają, co mierzą (według abstraktu).
- Jak użyć: nie kupuj embeddera, dopóki nie pokażesz zysku na naszych zapytaniach; testuj grep, BM25 i dense na tym samym zbiorze. Zastrzeżenie: preprint 2026; wyniki zależą od harnessu i sposobu liczenia.
### 12. Agentic-Grep (2026) · https://arxiv.org/abs/2612.13150v1
- Co daje: grep-centryczne zarządzanie kontekstem z rerankerem trenowanym na informacji zwrotnej; według abstraktu 42,2% mniej wywołań grep/modelu, najwyższy NDCG i 10% mniej tokenów niż zwykły grep na SWE-bench Verified.
- Jak użyć: wzór, że grep + ranking + pętla informacji zwrotnej może wystarczyć; wektory nie są warunkiem. Zastrzeżenie: trenowany reranker, preprint, znowu SWE-bench; nie polski i nie nasze repo.

## 5. Parsowanie i indeksowanie

### 13. Tree-sitter (projekt open source, GitHub) · https://tree-sitter.github.io/
- Co daje: generator parserów i biblioteka przyrostowego parsowania: buduje drzewo składniowe i aktualizuje tylko zmienione poddrzewo; zapytania S-expression (według dokumentacji).
- Jak użyć: wyznaczaj funkcje i klasy jako snippety oraz granice chunków; re-parsowanie po edycji jest tanie. Zastrzeżenie: gramatyka per język, brak rozwiązywania typów i importów; nie każdy plik da się sparsować.
### 14. Enhancing Code RAG with Structural Chunking via AST (2025) · https://arxiv.org/html/2506.15655v1
- Co daje: chunking po granicach AST (funkcja, klasa) zamiast stałego okna tokenów; autorzy raportują poprawę code RAG (według abstraktu).
- Jak użyć: chunk = funkcja/klasa + nadrzędny kontekst (importy, nazwa pliku), żeby połowa funkcji nie była „szumem”. Zastrzeżenie: trzeba zmierzyć na naszym repo; większe chunki kosztują tokeny.
### 15. Securely indexing large codebases (Cursor, blog) · https://cursor.com/blog/secure-codebase-indexing
- Co daje: drzewo Merkle po plikach — hash wykrywa zmienione pliki i poddrzewa, więc reindeksowane są tylko zmiany (według bloga; wg omówienia synchronizacja co ok. 10 minut).
- Jak użyć: indeks BM25 i embeddingi aktualizuj po hashach plików, nie pełnym rebuildem; trzymaj indeks lokalnie. Zastrzeżenie: blog dostawcy, nie specyfikacja; nie wiadomo dokładnie, co i gdzie indeksują.

## 6. Pakowanie kontekstu i długość

### 16. Lost in the Middle (Liu i in., 2023; TACL 2024) · https://www.emergentmind.com/papers/2307.03172
- Co daje: na wielodokumentowym QA trafność jest najwyższa, gdy informacja jest na początku lub końcu kontekstu, a spada w środku (krzywa U) w wielu modelach.
- Jak użyć: najlepszy snippet dawaj pierwszy, drugi na koniec; nie wrzucaj 50 plików „na wszelki wypadek”. Zastrzeżenie: QA na tekstach; kod i nowsze modele mogą się różnić, ale ryzyko „środka” zostaje.
### 17. The Recall Trap (2026) · https://arxiv.org/pdf/2608.14838
- Co daje: konfiguracja retrievera maksymalizująca recall zmniejszyła rozwiązywanie problemów przy stałym budżecie kontekstu code (z tytułu i abstraktu).
- Jak użyć: metryką główną czyń skuteczność zadania, a recall@k traktuj jako sufit; porównuj konfiguracje przy tym samym budżecie tokenów. Zastrzeżenie: preprint 2026, nie czytałem pełnej pracy.

## 7. Prywatność

### 18. NOIR: Privacy-Preserving Generation of Code with Open-Source LLMs (2026) · https://arxiv.org/abs/2601.16354
- Co daje: encoder i decoder po stronie klienta; do chmury wysyłane są embeddingi promptu, a nie surowy kod (według abstraktu).
- Jak użyć: wzór „surowy kod zostaje lokalnie”; dla Gate domyślnie wszystko lokalnie, a chmura tylko za jawną regułą. Zastrzeżenie: embeddingi nadal niosą informację o kodzie; to nie anonimizacja.
### 19. Are embeddings sensitive data? Embedding inversion explained (Safeguard.sh, blog) · https://safeguard.sh/resources/blog/are-embeddings-sensitive-data-embedding-inversion
- Co daje: OWASP LLM08 wymienia inwersję embeddingów jako ryzyko: z wektorów da się odtworzyć znaczną część oryginału (według bloga).
- Jak użyć: nie traktuj „wysyłamy tylko wektory” jako ochrony; nie loguj wektorów, ogranicz dostęp do indeksu, pytaj przed zewnętrznym API. Zastrzeżenie: blog dostawcy bezpieczeństwa; liczby nierecenzowane, ale samo ryzyko jest udokumentowane w OWASP.

## 8. Minimalne `search_code(query)`

Kontrakt (specjalista `assist`, nie wykonanie):

```text
search_code(query, root, k_files=10, max_tokens=1500, lang=None) -> SearchResult
SearchResult: hits[FileHit], returned_tokens, elapsed_ms, mode, truncated, reason
FileHit: path, score, signals[path|symbol|content], snippets[{start_line, end_line, text, symbol}]
```

Pipeline w 6 krokach:
1. Normalizacja: rozbij `camelCase`/`snake_case` na tokeny, wyodrębnij literały w cudzysłowie i regex; oryginał zapytania zachowaj.
2. Stage 1 leksykalny: `ripgrep` dla dokładnych identyfikatorów; BM25 na chunkach z polami path/symbol/content.
3. Stage 2 opcjonalny (za flagą): dense na tych samych chunkach; fuzja RRF (k=60) zamiast sumowania surowych wyników.
4. Agregacja chunk→plik: max score + bonus za wiele różnych trafień + waga ścieżki; top-k plików.
5. Snippety: granice funkcji z tree-sitter, okno ±3 linie, max 20 linii na plik, deduplikacja nakładających się.
6. Pakowanie: sortuj po score, najlepszy pierwszy, drugi ostatni, utnij do `max_tokens`; brak trafień → puste `hits` z `reason`, nie `completed`.

Zasady twarde: lokalnie bez sieci; respektuj `.gitignore`, pomiń binaria i pliki > 1 MB;
każdy snippet ma ścieżkę i zakres linii (LLM może sam otworzyć plik); pomiń `.env`
i klucze; indeks przyrostowy po hashach, zapisany lokalnie.

## 9. Metryki

- recall@k potrzebnych plików (k=1, 5, 10) względem złotego zbioru z commita, który naprawił problem; raportuj też recall@1 i MRR@10.
- nDCG@10 dla kolejności; mediana pozycji pierwszego trafionego pliku.
- Liczba zwróconych tokenów: łącznie, na trafiony plik i „potrzebne pliki / 1000 tokenów”.
- Czas: p50/p95 zapytania, zimny start, budowa indeksu, aktualizacja jednego pliku.
- Trafność ludzka 0/1/2 na plik i snippet; min. 30 zapytań, dwóch oceniających, raportuj zgodność.
- Abstencja: zapytania bez wyniku (nieistniejący symbol) i takie, gdzie poprawny wynik to pusty zbiór.
- Porównania par na tych samych zapytaniach (ripgrep-only vs BM25 vs hybryda), bootstrap CI różnicy recall@5 i tokenów; nie ogłaszaj wygranej poniżej MDE.

Pierwszy pomiar: 30 zapytań z własnego repo (10 identyfikatorów, 10 opisów po polsku,
10 problemów typu „gdzie jest walidacja URL”), złoty zbiór plików zapisany przed
uruchomieniem, trzy warianty retrievera, raport recall@5, tokenów i p50/p95.

## Podsumowanie

- Baseline leksykalny jest mocny: ripgrep + BM25 po path/symbol/content to pierwsza wersja.
- Embeddingi dopiero po pomiarze; CoIR/CodeSearchNet dotyczą dokumentów, nie plików w repo.
- Ranking plików i pakowanie snippetów to osobne problemy: agregacja chunk→plik i budżet tokenów.
- Metryki: recall@k plików, tokeny, czas p50/p95, trafność ludzka; przy stałym budżecie i z przedziałami.
- Część prac to preprinty 2026; liczby „według abstraktu” wymagają weryfikacji w pełnym tekście.
