# 03. Polskie zasoby NLP — pogłębienie

Data: 2026-12-08. Uzupełnienie `05-tools-multilingual-polish.md`: tam są pozycje ogólnie, tu zawartość, licencje i sposób użycia.
Linki pochodzą wyłącznie z wyników wyszukiwania tej sesji; websearch był dostępny. Liczby oznaczam „według abstraktu/strony/karty”, gdy nie sprawdziłem źródła pierwotnego.
## 1. Benchmarki polskie: co jest w środku
### KLEJ (Rybak i in., ACL 2020)
Link: https://klejbenchmark.com/tasks
- Co daje: dziewięć zadań NLU (NKJP-NER, CDSC-E/R, CBD, PolEmo 2.0 IN/OUT, DYK, PSC, AR) i osobny zbiór recenzji e-commerce.
- Jak użyć: gotowa lista polskich zadań do porównania encodera; licz się z mieszanymi licencjami.
- Zastrzeżenie: NKJP-NER GPL-3.0; CDSC-E/R i CBD CC BY-NC-SA 4.0; DYK/PSC CC BY-SA 3.0; AR CC BY-SA 4.0 (według strony zadań). Część jest niekomercyjna.
- Leaderboard (https://klejbenchmark.com/leaderboard): według strony Polish RoBERTa-v2 large 88,9, HerBERT large 88,4, HerBERT base 86,3. Patrz na modele podobnej wielkości, nie na czołówkę z setkami milionów parametrów; to nie wynik na krótkich poleceniach Gate.
### LEPISZCZE (Augustyniak i in., NeurIPS 2022)
Link: https://github.com/CLARIN-PL/LEPISZCZE
- Co daje: kod benchmarku i pipeline'y do klasyfikacji, par klasyfikacji i sequence labelingu; kod jest MIT.
- Jak użyć: szerszy polski benchmark niż KLEJ, z wersjonowaniem danych; leaderboard: https://clarin-pl.github.io/LEPISZCZE (17 widoków zbiorów i 12 rodzin zadań według strony).
- Zastrzeżenie: licencje danych są osobne, w kartach Hugging Face; MIT dotyczy kodu, nie zbiorów.
### PL-MTEB (Poświata i in., Findings ACL 2026)
Link: https://aclanthology.org/2026.findings-acl.1773.pdf
- Co daje: 30 zadań w pięciu kategoriach (klasyfikacja, klasteryzacja, pary, retrieval, STS) i ocena 30 modeli embeddingowych (według abstraktu).
- Jak użyć: do (d) wybierz kandydatów z tabel per typ zadania, a nie tylko ze średniej; polski leaderboard MTEB: https://leaderboard.mteb.org/benchmark/MTEB-pol-v1 (17 zadań według strony).
- Zastrzeżenie: najlepszy ogólnie był Qwen3-Embedding-8B, ale część modeli miała w treningu dane podobne do benchmarku (zero-shot poniżej 100), więc średnia nie jest czystym pomiarem.
### PIRB (Dadas i in., LREC-COLING 2024)
Link: https://aclanthology.org/2024.lrec-main.1117
- Co daje: 41 zadań retrievalu po polsku i ocena ponad 20 modeli gęstych i rzadkich (według abstraktu).
- Jak użyć: jeśli WG-012 pójdzie w stronę retrieval narzędzi, to właściwszy benchmark niż klasyfikacja intencji.
- Zastrzeżenie: metryka NDCG@10; według tabeli ze streszczenia BM25 ma 41,85 średnio, a multilingual-e5-large 57,29. To ranking retrieval, nie klasyfikacji.
### PolEval (IPI PAN, edycje 2017–2026)
Link: https://poleval.pl/editions/
- Co daje: coroczne polskie shared tasks: POS, sentyment, NER, parsowanie, MT, ASR, QA, punctuacja, OCR, wykrywanie tekstu AI i inne (według strony edycji).
- Jak użyć: sprawdź, co już istnieje i gdzie są publiczne polskie dane ewaluacyjne; nie buduj od zera tego, co ma gold.
- Zastrzeżenie: zadania i licencje są per edycja; część danych to teksty użytkowników (cyberbullying, ASR rozmów), więc wymaga ostrożności.
## 2. Modele i embeddingi
### HerBERT (Allegro + IPI PAN, 2020–2021)
Link: https://github.com/allegro/HerBERT
- Co daje: polski BERT w wersjach base/large, trenowany na polskich korpusach; KLEJ 86,3/88,4 dla base/large (według README).
- Jak użyć: jako polski encoder do SetFit albo zamrożonych embeddingów zamiast MiniLM.
- Zastrzeżenie: licencja CC BY 4.0; wersja large to 4,47 GB repo (według HF), więc na laptopie wnioskowanie będzie wolniejsze.
### Polish RoBERTa v2 i MMLW (Dadas i in., 2020)
Link: https://huggingface.co/sdadas/mmlw-roberta-large
- Co daje: polskie encodery RoBERTa; karta HF podaje Apache 2.0, a repo treningowe LGPL-3.0. MMLW large ma 0,4B parametrów i 1024 wymiary.
- Jak użyć: do (d) i do fine-tuningu; mmlw-roberta-large osiąga 63,23 średnio na PL-MTEB (według karty).
- Zastrzeżenie: sprawdź, która licencja dotyczy pobieranego artefaktu; modele są zdystylowane z angielskiego BGE na 60 mln par PL-EN.
### Stella-PL (sdadas, 2025)
Link: https://huggingface.co/sdadas/stella-pl
- Co daje: 1024-wymiarowy polsko-angielski encoder z dystylacji na 20 mln par PL-EN.
- Jak użyć: do (d) jako kandydat do podobieństwa zdań; wariant retrieval-8k ma 2B parametrów (według HF).
- Zastrzeżenie: licencja różni się między wariantami: stella-pl to MIT, a stella-pl-retrieval ma licencję Gemma (według kart). Wymaga `trust_remote_code`.
### Bielik v3 Small (SpeakLeash, 2025)
Link: https://huggingface.co/speakleash/Bielik-4.5B-v3.0-Instruct
- Co daje: 4,5B (i 1,5B) instruct po polsku, Apache 2.0, format ChatML.
- Jak użyć: do (c) jako lokalny baseline; 4,5B w 4-bit mieści się na laptopie, 1,5B gdy brak pamięci.
- Zastrzeżenie: karta mówi, że model nie ma mechanizmów moderacji i może halucynować; Apache 2.0 nie zwalnia z regulaminu Bielik Terms of Use.
### Bielik 7B v0.1 vs Instruct v0.1
Link: https://huggingface.co/speakleash/Bielik-7B-Instruct-v0.1
- Co daje: starsza generacja 7B; base jest Apache 2.0, instruct CC BY-NC 4.0 (według kart).
- Jak użyć: tylko do eksperymentu niekomercyjnego; do projektu edukacyjnego wystarczy, do wdrożenia nie.
- Zastrzeżenie: wersja instruct nie jest komercyjna; to model legacy.
### PLLuM (Ministerstwo Cyfryzacji / konsorcjum HIVE, 2024–2026)
Link: https://pllum.org.pl/en
- Co daje: polska rodzina 4B–70B; część Apache 2.0, część llama3.1, część CC BY-NC 4.0 (według strony).
- Jak użyć: alternatywa dla Bielika w (c); wybierz wariant Apache 2.0 4B lub 12B.
- Zastrzeżenie: licencje różnią się per model; większe warianty wymagają GPU NVIDIA.
## 3. Dane do intencji, dialogów i instrukcji
### MASSIVE pl-PL (FitzGerald i in., 2022)
Link: https://huggingface.co/datasets/AmazonScience/massive
- Co daje: równoległe wypowiedzi w 52 językach, 60 intencji i 55 slotów; wersja 1.1 dodaje kataloński.
- Jak użyć: do (b) trenuj po polsku i testuj po angielsku (albo odwrotnie) na tych samych intencjach; raportuj osobno per język.
- Zastrzeżenie: CC BY 4.0; to intencje asystenta głosowego, dalekie od naszych pięciu klas. Mapowanie na nasze etykiety zapisz i uzasadnij.
### Leyzer (Sowański i Janicki, TSD 2020)
Link: https://github.com/cartesinus/leyzer
- Co daje: 21 domen i ok. 190 intencji w EN/ES/PL; zdania generowane z gramatyk, 1–672 na intencję (według README i przeglądu).
- Jak użyć: trudny, niezbalansowany test klasyfikacji intencji po polsku; sprawdzi zachowanie na rzadkich klasach.
- Zastrzeżenie: szablony, nie naturalne wypowiedzi; licencja jest niejasna (wariant HF ma CC BY 4.0, a paper benchmarku podaje dla polskiego subsetu CC BY-NC-ND 4.0).
### DiaBiz.Kom (Oleksy i in., COLING 2022)
Link: https://aclanthology.org/2022.coling-1.320
- Co daje: 1100 transkrypcji rozmów call center z adnotacją aktów dialogowych wg ISO 24617-2; 1,28 mln tokenów (według paperu).
- Jak użyć: realistyczny zbiór OOD dla intencji obsługi klienta; nie mieszaj go z treningiem.
- Zastrzeżenie: sample DiaBiz.Kom jest CC BY-NC-ND 4.0; pełny DiaBiz wymaga licencji komercyjnej. Rozmowy z klientami to dane wrażliwe.
### Polskie zbiory instrukcji: OWCA i pl_alpaca
Link: https://github.com/Emplocity/owca
- Co daje: OWCA to polskie tłumaczenie instrukcji Alpaki na Apache 2.0; pl_alpaca_data_cleaned to tłumaczenie GPT-3.5, ok. 28 MB (według karty): https://huggingface.co/datasets/mmosiolek/pl_alpaca_data_cleaned
- Jak użyć: jako surowiec do stylu poleceń i augmentacji testów, nie do etykiet intencji; wytnij własne przykłady.
- Zastrzeżenie: tłumaczenia mają artefakty, a pl_alpaca nie ma w karcie wyraźnej licencji; treść pochodzi z modelu, więc jakość i prawa są niepewne.
### WildChat Asking-mode PL (SYNTROPIC, 2026)
Link: https://huggingface.co/datasets/syntropicsignal-ai/wildchat-asking-pl-text-embedding-3-small
- Co daje: 1997 prawdziwych pierwszych poleceń użytkowników po polsku z WildChat-1M, w trybie „asking”, z embeddingami OpenAI (według karty).
- Jak użyć: realne, krótkie polecenia do analizy błędów i OOD; kolumna intencji jest pusta, więc etykiety musisz dodać sam.
- Zastrzeżenie: to prawdziwe prompty użytkowników, mogą zawierać dane osobowe; ODC-BY. Nie wysyłaj ich do zewnętrznego modelu bez decyzji Macieja.
## 4. Morfologia, tokenizacja, lematyzacja
### Morfeusz 2 (Woliński i Lenart, IPI PAN, 2016)
Link: https://morfeusz.sgjp.pl/en
- Co daje: słownikowy analizator i generator fleksyjny dla polskiego, słowniki SGJP i Polimorf; Python przez `morfeusz2`.
- Jak użyć: do (a) wariant TF-IDF na lematach; analizator zwraca wszystkie interpretacje, więc do klasyfikacji potrzebna jest jeszcze decyzja, którą wybrać.
- Zastrzeżenie: BSD-2-Clause (program i dane fleksyjne); wyniki analizy zawierają fragmenty słownika, dlatego autorzy na stronie licencji tłumaczą wybór BSD.
### spaCy: pl_core_news_sm/md/lg (Explosion)
Link: https://spacy.io/models/pl
- Co daje: tokenizacja, POS, lematyzacja, parser i NER; sm 19 MB, lg 547 MB z 500k wektorów 300d (według strony).
- Jak użyć: najszybszy sposób, by sprawdzić, czy lematyzacja pomaga naszemu TF-IDF, bez pisania własnego pipeline'u.
- Zastrzeżenie: GPL-3.0; modele trenowane na NKJP i UD Polish PDB, głównie newsy, więc krótkie rozkaźniki mogą być OOD.
### Stempel i Snowball (stemmery polskie)
Link: https://github.com/dzieciou/pystempel
- Co daje: Stempel to algorytmiczny stemmer z tablicami z Polimorfu (259 080 zestawów treningowych); Snowball to prosty, otwarty algorytm usuwania końcówek: https://snowballstem.org/algorithms/polish/stemmer.html
- Jak użyć: do (a) jako tańsze alternatywy dla pełnej lematyzacji; porównaj je z `char_wb` na tym samym podziale.
- Zastrzeżenie: zwracają rdzenie, nie lematy; brak kontekstu, więc część form będzie błędna.
### NKJP1M / NLPre-PL (IPI PAN)
Link: https://huggingface.co/datasets/ipipan/nkjp1m
- Co daje: milion tokenów ręcznie anotowanych: lematy, POS, tagi; wersja NLPre-PL dzieli uczciwie na train/dev/test.
- Jak użyć: do treningu lub oceny lematyzatora/taggera, zanim włożysz go do Gate.
- Zastrzeżenie: różne wydania mają różne licencje (HF: CC BY 4.0; `clarin-pl/nkjp-pos`: GPL-3.0) — sprawdź, które pobierasz.
## 5. Lematyzacja vs n-gramy znakowe: nowe dowody
### Wawer i Sobiczewska, „Predicting Sentiment of Polish Language Short Texts” (RANLP 2019)
Link: https://aclanthology.org/R19-1151.pdf
- Co daje: porównanie BoW, BiRNN, ELMo i BERT na krótkich polskich tekstach; BERT wygrywa szczególnie cross-domain, ale multinomial NB dorównywał mu na części zbiorów (według abstraktu).
- Jak użyć: argument, żeby zawsze mierzyć prosty baseline na krótkich tekstach, zamiast zakładać wygraną transformera.
- Zastrzeżenie: sentyment, nie intencje; wyniki zależą od zbioru.
### „TF-IDF Character N-grams versus Word Embedding-based Models…” (AESPen 2020)
Link: https://aclanthology.org/2020.aespen-1.6.pdf
- Co daje: na ok. 610 tys. krótkich opisów zdarzeń TF-IDF z n-gramami znaków + SVM osiągnął 83,5 macro i 92,4 micro F1, najlepiej w porównaniu (według abstraktu).
- Jak użyć: uzasadnia wariant `char_wb` 3–5 gramów jako mocną bazę dla krótkich tekstów; w `TfidfVectorizer` to jedna zmiana parametru.
- Zastrzeżenie: to angielski i klasyfikacja zdarzeń, nie polskie polecenia; wynik jest wskazówką, nie dowodem.
## 6. SpeakLeash / Spichlerz
### SpeakLeash na Hugging Face
Link: https://huggingface.co/speakleash
- Co daje: 143 modele i publiczny zbiór danych (według strony organizacji), w tym rodzina Bielik i Bielik Guard.
- Jak użyć: jedno miejsce na wagi, karty i licencje. Narzędzie do generowania instrukcji `speakleash-instruct-creator` było publiczne w 2024, ale link obecnie zwraca 404; nie zakładaj jego dostępności.
- Zastrzeżenie: licencje są per model/zbiór; korpusy internetowe mogą zawierać dane osobowe, więc nie kopiuj ich do repo.
## 7. Rekomendacje: co użyć do (a)–(d)

- (a) TF-IDF na krótkich polskich poleceniach: najpierw `char_wb` 3–5 bez usuwania stop words; potem ten sam eksperyment z lematami Morfeusza i ze Stemplem. Różnicę oceniaj na powtórzonych podziałach, nie na jednym wyniku.
- (b) Drugi język: MASSIVE en-US/pl-PL, bo jest równoległy. Trenuj i testuj w obu kierunkach, raportuj per język i osobno dla rzadkich intencji.
- (c) Lokalny LLM do baseline'u: Bielik 4.5B v3 Instruct (Apache 2.0) albo PLLuM 4B/12B Apache. 1,5B wybierz tylko, gdy brak pamięci; zapisz wersję i kwantyzację.
- (d) Ocena polskich embeddingów: PL-MTEB + PIRB jako filtr kandydatów, potem własny pomiar na naszym validation z cross-fittingiem. Shortlista: multilingual-e5-small/base, mmlw-roberta-base/large, stella-pl; nie ufaj średniej z leaderboardu.
## 8. Luki

- Nie ma publicznego polskiego zbioru krótkich poleceń z naszymi pięcioma etykietami; MASSIVE i Leyzer to najbliższe, ale inne domeny.
- Nie ma dowodu, że lematyzacja poprawia KRÓTKIE polskie polecenia; dotychczasowe badania dotyczą głównie długich dokumentów albo sentymentu.
- Przed użyciem danych NC (KLEJ CDSC/PolEmo, Bielik 7B instruct, DiaBiz.Kom) potrzebna jest decyzja Macieja, czy projekt może być niekomercyjny.
- Zasada prywatności: prawdziwe polecenia użytkowników (WildChat PL) mogą zawierać PII; nie wysyłaj ich do zewnętrznych API embeddingów.
