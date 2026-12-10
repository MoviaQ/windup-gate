# 15. Transfer polski ↔ angielski: intencje i embeddingi

Data: 2026-12-08. Uzupełnienie `05-tools-multilingual-polish.md` i `deep/03-polish-nlp.md`.
websearch działał w tej sesji; linki pochodzą wyłącznie z jego wyników. Liczby oznaczam
„według abstraktu” lub „według tabeli z wyników”, bo nie czytałem pełnych prac.

## 1. Fundamenty transferu

**1. Revisiting the Primacy of English in Zero-shot Cross-lingual Transfer** (arXiv 2106.16171, 2021; autorzy nie widoczni w wyniku). Link: https://arxiv.org/html/2106.16171v1
- Co daje: porównanie 15 języków źródłowych na XNLI i 7 na PAWS-X; angielski często nie jest najlepszym źródłem, a np. niemiecki i rosyjski wypadają lepiej (według fragmentu tabeli).
- Jak użyć: w eksperymencie EN→PL nie zakładaj z góry, że EN jest optimum; dodaj wariant transferu z języka pokrewnego (czeski, rosyjski) jako kontrolę.
- Zastrzeżenie: to NLI, nie intencje; XNLI nie zawiera polskiego (z pamięci, do sprawdzenia).

**2. Revisiting Machine Translation for Cross-lingual Classification** (EMNLP 2023, arXiv 2305.14240; autorzy nie widoczni w wyniku). Link: https://arxiv.org/html/2305.14240v1
- Co daje: na 6 benchmarkach translate-test z mocnym modelem angielskim wygrywał w 4 z 6; z DeBERTą średnio o 5,3 pkt nad najlepszym XLM-R (według abstraktu).
- Jak użyć: jeśli mamy dobry model angielski i tłumacz, translate-test to realna alternatywa dla treningu wielojęzycznego, ale optimum zależy od zadania.
- Zastrzeżenie: wymaga tłumacza; błędy tłumaczenia stają się błędami klasyfikacji, więc raportuj je osobno.

**3. From Zero to Hero: On the Limitations of Zero-Shot Cross-Lingual Transfer** (Lauscher, Ravishankar, Vulić, Glavaš, EMNLP 2020). Link: https://arxiv.org/abs/2005.00633
- Co daje: spadki względem angielskiego różnią się ogromnie: NER mBERT −2,6 pp dla włoskiego i −32 pp dla arabskiego; XNLI XLM-R −6,1 pp dla francuskiego i −20 pp dla suahili (według tabeli z wyników).
- Jak użyć: argument, by raportować każdy język osobno i zawsze mieć monolingwalny baseline; średnia ukrywa najgorsze przypadki.
- Zastrzeżenie: to nie polskie zadania; skala zjawiska jest ostrzeżeniem, nie pomiarem dla PL.

**4. MASSIVE: A 1M-Example Multilingual NLU Dataset with 51 Typologically-Diverse Languages** (FitzGerald i in., ACL 2023). Link: https://arxiv.org/abs/2204.08582
- Co daje: 1 mln równoległych wypowiedzi, 51 języków, 18 domen, 60 intencji, 55 slotów; pl-PL ma podziały 11 514/2 033/2 974 (według karty HF z pliku 05, nie sprawdzane ponownie).
- Jak użyć: jedyny publiczny równoległy zbiór intencji PL-EN; trenuj EN→PL i PL→EN na tych samych intencjach i raportuj per język.
- Zastrzeżenie: to tłumaczenia SLURP (asystent głosowy), nie naturalne polskie polecenia; 60 intencji trzeba mapować na nasze klasy i zapisać mapowanie.

**5. Zero-Shot Cross-Lingual Sequence Tagging as Seq2Seq Generation for Joint Intent Classification and Slot Filling** (Wang i in., MMNLU-22, ACL 2022). Link: https://aclanthology.org/2022.mmnlu-1.6.pdf
- Co daje: trening tylko na en-US i test na 50 językach MASSIVE; XLM-R zero-shot ma średnią intent accuracy 70,6% (najlepszy język 85,2, najgorszy 44,8) (według tabeli).
- Jak użyć: gotowy protokół „EN-only → wszystkie”, z którym można porównać własny baseline; pamiętaj, że walidacja w MASSIVE zero-shot była wielojęzyczna.
- Zastrzeżenie: średnia po 50 językach ukrywa polski; wynik pl-PL trzeba wyciągnąć osobno.

## 2. Embeddingi i modele dla polskiego

**6. PL-MTEB: Polish Massive Text Embedding Benchmark** (Poświata, Dadas, Perełkiewicz, Findings ACL 2026). Link: https://aclanthology.org/2026.findings-acl.1773.pdf
- Co daje: 30 polskich zadań w 5 kategoriach, 30 modeli; przykładowo mmlw-roberta-base 62,52 średnio, multilingual-e5-small 55,21, paraphrase-multilingual-MiniLM-L12-v2 48,91 (według tabeli).
- Jak użyć: shortlisty kandydatów do zamrożonych embeddingów zamiast MiniLM; patrz na wynik klasyfikacji osobno, bo średnia miesza zadania.
- Zastrzeżenie: autorzy przyznają, że część modeli widziała dane podobne do benchmarku (zero-shot poniżej 100), więc ranking nie jest czysty.

**7. Evaluation of Sentence Representations in Polish** (Dadas i in., 2020). Link: https://arxiv.org/html/1910.11834v2
- Co daje: wielojęzyczny mBERT wypadł po polsku gorzej niż polskie statyczne embeddingi na części zadań (według fragmentu pracy).
- Jak użyć: „wielojęzyczny” nie znaczy „dobry dla polskiego”; wybieraj encoder pomiarem na swoim zadaniu.
- Zastrzeżenie: stare modele i dłuższe teksty, nie krótkie polecenia intencji.

**8. KLEJ: Comprehensive Benchmark for Polish Language Understanding** (Rybak i in., ACL 2020). Link: https://aclanthology.org/2020.acl-main.111/
- Co daje: 9 polskich zadań; średnia Multi-BERT 79,5, HerBERT 80,5, XLM-17 80,2 (według tabeli 3).
- Jak użyć: punkt wyjścia przy wyborze polskiego encodera; na średniej różnice są małe, ale na pojedynczych zadaniach duże.
- Zastrzeżenie: KLEJ to głównie dłuższe teksty i pary zdań, nie krótkie polecenia.

**9. This is the way: designing and compiling LEPISZCZE, a comprehensive NLP benchmark for Polish** (Augustyniak i in., NeurIPS 2022 D&B). Link: https://arxiv.org/pdf/2211.13112
- Co daje: szerszy polski benchmark; XLM-R był porównywalny z HerBERT large tylko na jednym zbiorze, a na sequence taggings różnice dochodziły do 70 pp (według tabeli 3).
- Jak użyć: dowód, że model wielojęzyczny płaci najwięcej na zadaniach sekwencyjnych; nie przenoś tego na intencje bez własnego pomiaru.
- Zastrzeżenie: macro-F1, głównie dłuższe teksty; wyniki to średnie z 5 retrainów.

## 3. Skrypt, tokenizacja, morfologia

**10. The Tokenizer Tax Across 25 European Languages** (arXiv 2605.24718, 2026). Link: https://arxiv.org/abs/2605.24718
- Co daje: 10 tokenizerów i 25 języków; angielski ok. 1,2 tokena/słowo, polski średnio 2,25 (1,88–2,60), języki słowiańskie 2,2–2,5 (według abstraktu i tabeli).
- Jak użyć: budżet eksperymentu licz w tokenach, nie słowach; polski tekst kosztuje ok. 2× więcej kontekstu niż angielski o tej samej treści.
- Zastrzeżenie: pomiar na tekście równoległym, nie na poleceniach; rozrzut między tokenizerami jest duży.

**11. Exploring the Effects of Data Volume and Transfer-Language Choice on Transfer Learning with Application to Polish** (Electronics 2026). Link: https://www.mdpi.com/2079-9292/15/11/2254
- Co daje: w ustawieniu mBART PL-EN zero-shot najlepiej wypadł czeski jako język transferu (bliższy polskiemu), a rosyjski i niemiecki dogoniły go przy few-shot (według fragmentu).
- Jak użyć: jeśli źródłem nie jest EN, pokrewieństwo typologiczne ma znaczenie; ale jego wartość zależy od ilości danych docelowych.
- Zastrzeżenie: tłumaczenie, nie klasyfikacja intencji; jeden setup i jedna rodzina modeli.

**12. ECLeKTic: evaluating cross-lingual knowledge transfer in LLMs** (Google Research, 2026, blog). Link: https://research.google/blog/eclektic-a-novel-benchmark-for-evaluating-cross-lingual-knowledge-transfer-in-llms
- Co daje: benchmark transferu wiedzy w QA po 12 językach; autorzy przypuszczają, że wspólny system pisma jest głównym czynnikiem transferu (np. DE→IT lepszy niż między pismami) (według bloga).
- Jak użyć: polski i angielski dzielą łacinkę, więc ten kanał nam sprzyja; diakrytyki i fleksja to osobny koszt tokenizacji.
- Zastrzeżenie: to blog o QA wiedzy, nie o klasyfikacji intencji; teza o piśmie jest hipotezą autorów.

## 4. Code-switching i język polecenia

**13. Multilingual Code-Switching for Zero-Shot Cross-Lingual Intent Prediction and Slot Filling** (arXiv 2103.07792, 2021; autorzy nie widoczni w wyniku). Link: https://arxiv.org/pdf/2103.07792
- Co daje: mBERT trenowany tylko po angielsku ma 56,12% intent accuracy; chunk-level code-switching podnosi to do 63,15% na 12 językach docelowych (według tabeli).
- Jak użyć: realistyczne polecenia PL-EN („zrób deploy”) można symulować augmentacją, ale mierz je jako osobny warunek „mixed”, nie jako polski.
- Zastrzeżenie: prototyp na mBERT, nie MASSIVE; zysk może zależeć od języka i jakości podmiany chunków.

**14. English vs. Target-language Instructions for Multilingual Text Generation** (NAACL 2025 Short). Link: https://aclanthology.org/2025.naacl-short.55.pdf
- Co daje: modele częściej trzymają się instrukcji angielskich przy złożonych wymaganiach, ale dla części zadań instrukcja w języku docelowym wypada lepiej (według abstraktu).
- Jak użyć: w Gate rozdziel „język polecenia” od „język tekstu wejściowego” i loguj oba; nie zakładaj, że polska instrukcja = polski tekst.
- Zastrzeżenie: zadania generacyjne, nie klasyfikacja intencji.

**15. Understanding and Mitigating Language Confusion in LLMs** (arXiv 2406.20052, 2024; autorzy nie widoczni w wyniku). Link: https://arxiv.org/html/2406.20052v2
- Co daje: model może odpowiedzieć w innym języku, niż proszono; pozycja instrukcji ma znaczenie: dla Command R adherence spada z ok. 85% (instrukcja izolowana) do ok. 69% (wpleciona w prompt) (według fragmentu).
- Jak użyć: jeśli Gate kiedyś wywoła LLM, język docelowy trzymaj jako krótkie, izolowane pole, nie w środku długiego promptu.
- Zastrzeżenie: dotyczy generowania odpowiedzi, nie etykiety klasyfikatora.

## 5. Skala modelu i liczba języków

**16. Unsupervised Cross-lingual Representation Learning at Scale (XLM-R)** (Conneau i in., ACL 2020). Link: https://aclanthology.org/2020.acl-main.747
- Co daje: XLM-R na 100 językach bije mBERT o +14,6 pp średnio na XNLI, ale przy stałej pojemności więcej języków szkodzi: XLM-7 71,8 vs XLM-100 67,7 na XNLI (według abstraktu).
- Jak użyć: uzasadnia XLM-R jako domyślny model wielojęzyczny, ale też ostrzega, że „więcej języków” nie zawsze pomaga polskiemu.
- Zastrzeżenie: to pretraining, nie nasze zadanie; XNLI nie zawiera polskiego (z pamięci, do sprawdzenia).

**17. ATLAS: Adaptive Transfer Scaling Law** (ICLR 2026). Link: https://proceedings.iclr.cc/paper_files/paper/2026/file/35c26a810471039b3427e524565cbef9-Paper-Conference.pdf
- Co daje: 774 eksperymenty, 400+ języków treningu, 48 ewaluacji, macierz transferu 38×38; angielski jako źródło pomaga najczęściej (19/30), ale nie zawsze; rozszerzenie z K do 4K języków wymaga ok. 2,74× danych i 1,4× modelu (według abstraktu).
- Jak użyć: przy małym budżecie nie dodawaj języków bez planu na pojemność i dane; transfer zależy od pary języków, nie od „wielojęzyczności” ogólnie.
- Zastrzeżenie: prawa skalowania pretreningu, nie klasyfikatora na 150 przykładach.

## 6. Metryki per język

**18. Average Is Not Enough: Caveats of Multilingual Evaluation** (Pikuliak i Šimko, 2022). Link: https://aclanthology.org/2022.mrl-1.13.pdf
- Co daje: pokazuje, że prosta średnia po językach faworyzuje dominujące rodziny językowe i potrafi odwrócić wniosek o metodzie (według abstraktu).
- Jak użyć: raportuj PL i EN osobno; jeśli średnia, to z wagami i listą języków, plus jakościowa analiza.
- Zastrzeżenie: position paper, nie nowy benchmark.

**19. Quality at a Glance: An Audit of Web-Crawled Multilingual Datasets** (TACL 2022). Link: https://aclanthology.org/2022.tacl-1.4.pdf
- Co daje: na audycie korpusów macro-średnia (każdy język równo) i micro-średnia (ważona liczebnością) dają skrajnie różne obrazy; polski jest w grupie >100 mln zdań w mC4 (według tabeli).
- Jak użyć: ten sam wybór czeka nas przy metrykach per język; zapisz z góry, którą średnią raportujesz.
- Zastrzeżenie: dotyczy jakości korpusu, nie accuracy klasyfikatora, ale mechanizm agregacji jest identyczny.

## 7. Minimalny eksperyment transferu na MASSIVE (projekt, nie wynik)

Cel: zmierzyć transfer PL↔EN z baseline'em monolingwalnym i metrykami per język.

- Dane: MASSIVE en-US i pl-PL, oficjalne train/dev/test (pl-PL: 11 514/2 033/2 974 według karty HF).
- Podpróbka treningu (np. 1 000 zdań na język), pełny dev/test; 3–5 seedów, mediana i bootstrap CI.

Warunki (każdy × seed):

| warunek | train | test | co odpowiada |
|---|---|---|---|
| EN→EN | en | en | baseline monolingwalny EN |
| PL→PL | pl | pl | baseline monolingwalny PL |
| EN→PL | en | pl | zero-shot transfer (główny) |
| PL→EN | pl | en | kierunek odwrotny |
| EN+PL→PL | en+pl | pl | górna granica z tymi danymi |

- Modele: TF-IDF `char_wb` 3–5 + regresja logistyczna (tani baseline), XLM-R base, HerBERT base. Hiperparametry wybieraj tylko na dev języka źródłowego; osobno raportuj „oracle dev” języka docelowego jako górną granicę (w oryginalnym MASSIVE zero-shot walidacja była wielojęzyczna, co zawyża wynik).
- Metryki per język: accuracy i macro-F1 osobno dla en i pl; recall per intencja; transfer gap = PL→PL − EN→PL (pp); reverse gap = EN→EN − PL→EN; McNemar na tych samych zdaniach; krzywa 100/500/1 000/5 000 zdań źródłowych.
- Interpretacja: jeśli EN→PL jest bliżej PL→PL niż EN→EN, polski dziedziczy reprezentację; duży gap tylko na rzadkich intencjach wskazuje na pokrycie klas, nie na język. Zastrzeżenia: MASSIVE to tłumaczenia z angielskiego, więc polski nie jest naturalny; intencje asystenta głosowego to nie nasze 5 klas.

## 8. Luki

- Brak publicznego polskiego zbioru krótkich poleceń z naszymi 5 etykietami; MASSIVE jest najbliższy, ale inny.
- Nie zweryfikowałem w tej sesji, czy XNLI zawiera polski; sprawdź listę języków przed użyciem.
- Nie ma dowodu, że lepszy tokenizer polski przekłada się na intencje przy 150 przykładach; wszystkie liczby PL↔EN pochodzą z tłumaczeń, nie z naturalnego polskiego.
- Ranking embeddingów zależy od modelu i zadania; jedna średnia z PL-MTEB nie wystarcza do wyboru.
