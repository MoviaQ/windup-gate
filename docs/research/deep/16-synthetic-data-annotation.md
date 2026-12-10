# 16. Dane syntetyczne, adnotacja LLM i audyt etykiet

Data: 2026-12-08. Kontekst: `00-synthesis.md`, `08-annotation-taxonomy-deep.md`, `docs/dataset-card.md`.
Metoda: websearch działało (Firecrawl nie był używany). Linki pochodzą wyłącznie z wyników tej sesji. Liczby oznaczone „według abstraktu" pochodzą z abstraktu w wyniku wyszukiwania, nie z pełnej pracy.

## A. Generowanie danych przez LLM
### 1. Self-Instruct: Aligning Language Models with Self-Generated Instructions
Y. Wang i in., 2022 (ACL 2023). https://arxiv.org/abs/2212.10560
Co daje / jak użyć: pętla „wygeneruj instrukcje → odfiltruj niepoprawne i podobne → dostrój na nich model", prawie bez ręcznej anotacji. Przy puli kandydatów do curated-v2 zachowaj ten porządek: generuj per klasa z seedów z v1, potem filtruj według taksonomii i duplikatów, nie tylko „na oko".
Zastrzeżenie: to instrukcje do dostrajania, nie etykiety klasyfikacji; model powtarza własne uprzedzenia, a filtr podobieństwa nie sprawdza poprawności etykiety.
### 2. Synthetic Data Generation with Large Language Models for Text Classification: Potential and Limitations
Z. Li i in., EMNLP 2023. https://aclanthology.org/2023.emnlp-main.647/
Co daje / jak użyć: skuteczność danych syntetycznych spada wraz z subiektywnością zadania i przykładu. Najbardziej ryzykowne są klasy niejednoznaczne (`other` i przyszłe rozdzielenie) - tam każdy wygenerowany przykład wymaga ręcznej weryfikacji.
Zastrzeżenie: GPT-3.5 i język angielski; liczby (+16,9 / +6,7 Macro-F1) są według abstraktu i przepisane z 08.
### 3. Data Generation Using Large Language Models for Text Classification: An Empirical Case Study
arXiv 2407.12813, 2024. https://arxiv.org/html/2407.12813v2
Co daje / jak użyć: syntetyka pomaga głównie przy małej liczbie prawdziwych danych: przy 100 przykładach surowego zbioru poprawa 3-26%, przy 1000 tylko w czterech zadaniach i poniżej 5% (według opublikowanego fragmentu, nie abstraktu). Przy 250 przykładach licz się z małym zyskiem: traktuj syntetykę jako uzupełnienie, nie zamiennik.
Zastrzeżenie: sześć zadań autorów po angielsku; liczby pochodzą z podglądu HTML pracy, nie z pełnego odczytu.
### 4. From Label Agreement to Downstream Performance: Evaluating LLM-Generated Training Data
arXiv/DOI 10.70314/is.2026.sikdd.43, 2026. https://doi.org/10.70314/is.2026.sikdd.43
Co daje / jak użyć: wysoka zgodność LLM z ludźmi na próbce do strojenia promptu nie gwarantuje równoważnego klasyfikatora; trening na tańszych etykietach LLM wypadł gorzej we wszystkich językach i metrykach, najgorzej w rzadkich klasach (według abstraktu). Audytuj etykiety LLM przez wynik modelu na zamrożonym zbiorze ludzkim, nie tylko przez zgodność.
Zastrzeżenie: jeden tani model (Claude Haiku 4.5), klasyfikacja mowy nienawiści; nie zakładaj, że wynik przenosi się na intencje.
### 5. AI models collapse when trained on recursively generated data
I. Shumailov i in., Nature 631, 2024. https://www.nature.com/articles/s41586-024-07566-y
Co daje / jak użyć: rekurencyjne trenowanie na danych wygenerowanych przez model gubi ogony rozkładu i prowadzi do nieodwracalnych wad. Zasada dla projektu: nigdy nie trenuj wyłącznie na wygenerowanym v2; trzymaj prawdziwe/seedowe przykłady i zapisuj „głębokość generacji" przy każdym rekordzie.
Zastrzeżenie: teoria plus małe eksperymenty; jeden przebieg augmentacji nie musi zaszkodzić.

## B. LLM jako adnotator i sędzia
### 6. ChatGPT outperforms crowd workers for text-annotation tasks
F. Gilardi, M. Alizadeh, M. Kubli, PNAS 2023. https://www.pnas.org/doi/10.1073/pnas.2305016120
Co daje / jak użyć: według abstraktu ChatGPT zero-shot przewyższa crowd workerów średnio o ok. 25 pp, a jego zgodność między przebiegami (91% przy temperaturze 1, 97% przy 0,2) bije zgodność wyszkolonych anotatorów (79%) i MTurk (56%). Użyj LLM jako drugiego adnotatora w próbce do IAA: niska temperatura, te same guidelines, raport zgodności z człowiekiem.
Zastrzeżenie: wysoka zgodność modelu z samym sobą to nie poprawność; złotym standardem byli wyszkoleni adnotatorzy, dane angielskie (tweety, newsy).
### 7. Large language models as a substitute for human experts in annotating political text
M. Heseltine, B. Clemm von Hohenberg, Research & Politics 2024. https://journals.sagepub.com/doi/full/10.1177/20531680241236239
Co daje / jak użyć: według abstraktu GPT-4 osiąga do 95% zgodności z ekspertem na tweetach, traci na dłuższych artykułach, a tryb hybrydowy (człowiek rozstrzyga spory między dwoma przebiegami GPT-4) podnosi dokładność. Skopiuj ten wzorzec: dwa przebiegi LLM, rozbieżności do kolejki adjudykacji.
Zastrzeżenie: zadania politologiczne i inne pojęcia; „dokładność" liczona względem kodowania eksperckiego z rozstrzygniętymi sporami.
### 8. Large Language Models for Data Annotation and Synthesis: A Survey
EMNLP 2024. https://doi.org/10.18653/v1/2024.emnlp-main.54
Co daje / jak użyć: porządkuje pole w trzy etapy: generowanie anotacji, ocena wygenerowanych anotacji, wykorzystanie. Nasz audyt powinien mieć dokładnie te trzy etapy opisane osobno, z kryteriami przejścia między nimi.
Zastrzeżenie: przegląd, nie przepis; nie daje progów jakości.
### 9. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena
L. Zheng i in., NeurIPS 2023. https://arxiv.org/abs/2306.05685
Co daje / jak użyć: według abstraktu mocny sędzia LLM osiąga ponad 80% zgodności z ludźmi, tyle co ludzie między sobą; autorzy opisują obciążenia pozycją, gadatliwością i faworyzowaniem siebie. Używaj sędziego tylko do wstępnego sortowania kandydatów: losuj kolejność, ukrywaj autora, sprawdź sędziego na 20-30 ręcznie ocenionych przykładach.
Zastrzeżenie: oceniano preferencje w rozmowach, nie poprawność etykiety; zgodność może wynikać ze wspólnych uprzedzeń.

## C. Selekcja, deduplikacja, zanieczyszczenie, różnorodność
### 10. Deduplicating Training Data Makes Language Models Better
K. Lee i in., ACL 2022. https://aclanthology.org/2022.acl-long.577/
Co daje / jak użyć: dwie metody - dokładne powtarzalne podciągi (suffix array) i MinHash na near-duplikaty; deduplikacja zmniejsza zapamiętywanie ok. 10x i ujawnia przeciek train/valid. Dla curated-v2: dokładna normalizacja tekstu plus MinHash/Jaccard między wszystkimi podziałami i względem demo, przed zamrożeniem.
Zastrzeżenie: progi (50 tokenów, edyt-similarity 0,8) są z ich konfiguracji; przy 250 krótkich przykładach skalibruj próg na ręcznie sprawdzonych parach.
### 11. Benchmark Data Contamination of Large Language Models: A Survey
C. Xu, S. Guan, D. Greene, M.-T. Kechadi, 2024. https://arxiv.org/abs/2406.04244
Co daje / jak użyć: przegląd detekcji kontaminacji: nakładanie n-gramów (GPT-3: 13-gram, GPT-4: 50 znaków), podobieństwo embeddingów, audyt zbioru. W projekcie: policz nakładkę curated-v2 z zamkniętym `test` i demo różnymi metodami i zapisz raport (metoda, próg, wynik).
Zastrzeżenie: dopasowanie napisów ma fałszywe alarmy (wspólne szablony) i fałszywe negatywy (parafrazy) - potwierdzone w wynikach przeglądu LLMSanitize.
### 12. The Vendi Score: A Diversity Evaluation Metric for Machine Learning
D. Friedman, A. B. Dieng, TMLR 2023. https://arxiv.org/abs/2210.02410
Co daje / jak użyć: bezwzorcowa miara różnorodności = efektywna liczba unikalnych elementów z macierzy podobieństwa; policz per klasa na embeddingach zdaniowych i porównaj v1 vs v2 vs pula wygenerowana.
Zastrzeżenie: wynik zależy od funkcji podobieństwa; wysoka różnorodność nie oznacza poprawności ani realizmu.
### 13. DataComp-LM: In search of the next generation of training sets for language models
J. Li i in., NeurIPS 2024. https://arxiv.org/abs/2406.11794
Co daje / jak użyć: kontrolowany testbed do porównywania strategii kuratorskich; według abstraktu i tekstu filtrowanie modelem (fastText) wygrało z PageRank, SemDedup, perplexity i AskLLM, a deduplikacja ma osobny, duży efekt. Zasada: każdy filtr uzasadniaj wynikiem na walidacji, nie intuicją.
Zastrzeżenie: pretrening na wielką skalę, nie klasyfikacja 250 przykładów; rankingi metod mogą się nie przenosić.

## D. Szum etykiet i narzędzia
### 14. Learning From Noisy Labels With Deep Neural Networks: A Survey
H. Song i in., IEEE TNNLS 2023 (arXiv 2022). https://doi.org/10.1109/tnnls.2022.3152527
Co daje / jak użyć: taksonomia szumu (symetryczny, zależny od klasy, od instancji), 62 metody w pięciu grupach, estymacja odsetka szumu. Dla nas najbardziej praktyczna jest selekcja próbek (cleanlab) i świadome decyzje, czy czyścić etykiety, czy użyć odpornej straty.
Zastrzeżenie: przegląd dla sieci głębokich, głównie wizja; przy 250 przykładach estymacja szumu jest niestabilna.
### 15. cleanlab: filter - find_label_issues
Cleanlab, dokumentacja (bieżąca). https://docs.cleanlab.ai/stable/cleanlab/filter.html
Co daje / jak użyć: `find_label_issues(labels, pred_probs)` liczy pewną macierz pomyłek i zwraca podejrzane etykiety, posortowane według wagi; `CleanLearning` robi to w jednej linii dla modelu sklearn. W projekcie: 5-fold CV obecnym modelem TF-IDF, top podejrzenia do kolejki adjudykacji, nigdy automatyczne usuwanie.
Zastrzeżenie: wymaga wiarygodnych prawdopodobieństw out-of-sample; przy 5 klasach i 250 przykładach macierz jest zaszumiona, a wynik to podejrzenie, nie dowód błędu.
### 16. Snorkel: Rapid Training Data Creation with Weak Supervision
A. Ratner i in., VLDB 2017. https://arxiv.org/abs/1711.10160
Co daje / jak użyć: labeling functions (reguły, słowniki, słabe klasyfikatory) o nieznanej dokładności, które model generatywny łączy w probabilistyczne etykiety; według abstraktu eksperci budują modele 2,8x szybciej i o 45,5% lepiej niż po 7 godzinach ręcznego etykietowania. Dla audytu: napisz niezależne funkcje kontrolne (taksonomia, język, długość, słownik) i oglądaj miejsca, gdzie się nie zgadzają - to sygnał do ręcznego przeglądu.
Zastrzeżenie: wynik to prawdopodobieństwa, nie prawda; skorelowane funkcje trzeba modelować, inaczej liczą się podwójnie; potrzebny ręcznie sprawdzony zbiór kontrolny.
### 17. ActiveLLM: Large Language Model-Based Active Learning for Textual Few-Shot Scenarios
M. Bayer, J. Lutz, C. Reuter, TACL 2026. https://aclanthology.org/2026.tacl-1.1/
Co daje / jak użyć: LLM wybiera, które przykłady warto oznaczyć, i przełamuje „cold start" klasycznego active learningu; poprawia BERT/SetFit w trybie few-shot. Użyj do wyboru 60-100 przykładów do podwójnej adnotacji oraz do generowania trudnych kandydatów, nie do szacowania IAA całego zbioru.
Zastrzeżenie: autorzy piszą, że przewaga maleje po ok. 100 przykładach; symulowany cykl zakłada „idealnego" adnotatora, więc wyniki nie dowodzą jakości wygenerowanych etykiet.

## E. Pochodzenie danych
### 18. Croissant Format Specification
MLCommons, 2024. https://docs.mlcommons.org/croissant/docs/croissant-spec.html
Co daje / jak użyć: JSON-LD do opisu zbioru: wersja, sumy SHA-256 plików, struktura rekordów, a w warstwie RAI provenance i restrykcje (PROV-O, DUO). Rozszerz manifest curated-v2 o pola: generator + wersja, id promptu, data, autor etykiety (człowiek/LLM), recenzent, wersja guidelines, `parent_id`/`group_id`; pliki z sumami kontrolnymi.
Zastrzeżenie: format niczego nie wymusza - jeśli wpiszesz nieprawdę, dokument będzie wyglądał wiarygodnie; dla małego repo wystarczy minimalny podzbiór.
### 19. The Data Provenance Initiative: A Large Scale Audit of Dataset Licensing & Attribution in AI
S. Longpre i in., 2023 (Nature Machine Intelligence 2024). https://arxiv.org/abs/2310.16787
Co daje / jak użyć: audyt 1800+ zbiorów; według abstraktu ponad 70% braków licencji i ponad 50% błędów na agregatorach. W projekcie: zapisz źródło i warunki każdego zbioru, także syntetycznego („wygenerowane przez nas" to informacja o pochodzeniu), a przy MASSIVE czy danych publicznych - ich licencję.
Zastrzeżenie: skupia się na licencjach i atrybucji, nie na jakości etykiet.

## F. Procedura audytu dla curated-v2 (synteza, nie źródło)

1. Zamroź v1: seed, manifest, fingerprinty i lista raportów, które przestaną być ważne (WG-007, WG-010, WG-013). Nie edytuj `data/curated/`.
2. Każdy rekord ma kartę pochodzenia (pkt 18): źródło, generator i wersja, prompt, data, kto nadał etykietę, kto sprawdził, wersja guidelines. Rekord bez tego nie wchodzi do v2.
3. Bramka automatyczna: schemat, etykieta w taksonomii, język polski (lub świadomie inny), długość, brak PII/sekretów/URL, grupy nie przeciekają między podziałami.
4. Bramka duplikatów i kontaminacji: znormalizowany tekst dokładnie, potem MinHash/Jaccard (próg skalibrowany na parach) względem v1, demo i `test`; osobny raport n-gramów 8-13 względem `test`.
5. Podwójna adnotacja próbki warstwowej (60-100: wszystkie sporne z `data-review.md`, po 12-15 na klasę, wszystkie graniczne `other`) przez dwie niezależne osoby; alfa Krippendorffa z bootstrapowym CI i surowa zgodność per klasa.
6. Podejrzane etykiety: cleanlab na 5-fold CV (pkt 15) + dwa przebiegi sędziego LLM (pkt 9) + rozbieżność LLM-ręka. Wszystko trafia do jednej kolejki adjudykacji z powodem.
7. Adjudykacja z kodami przyczyn: luka w guidelines / prawdziwa niejednoznaczność / błąd adnotatora / błąd generatora. Luka w guidelines → popraw i przejrzyj już oznaczone.
8. Kontrola zewnętrzna: wytrenuj prosty model na `train` v2 i oceń na zamrożonej, ręcznie sprawdzonej próbce; porównaj z v1. Jeśli poprawa jest tylko na danych w stylu generatora, to czerwona flaga.
9. Różnorodność i pokrycie: liczności per klasa, długości, Vendi per klasa (pkt 12); opisz luki względem docelowego rozkładu.
10. Zamknij v2: nowy seed, manifest, fingerprinty, nowy podział grupowy, nowy zapieczętowany `test`; zaktualizuj kartę danych i dziennik decyzji (odrzucone przykłady z powodem).

## G. Kryteria odrzucenia wygenerowanego przykładu (synteza)

Odrzuć (lub do adjudykacji, nie do zbioru), gdy:
- etykiety nie da się wyprowadzić z samego tekstu - pasują dwie klasy albo potrzebna jest historia, a etykieta tego nie mówi;
- tekst jest parafrazą istniejącego przykładu (wysokie Jaccard/embedding, ten sam `group_id`) - duplikat zaniża różnorodność i zawyża metryki;
- przykład przecieka z `test`/demo albo powtarza zdanie z guidelines;
- polecenie zależy od historii, ale etykieta nie jest `needs_history` (lub odwrotnie);
- treść spoza zakresu dostała etykietę merytoryczną, a powinna `other` - nie rób z `other` kosza na błędy;
- język nie jest polski lub jest mieszany, chyba że to świadomy wariant;
- tekst jest pusty/za krótki („zrób to"), nie ma czasownika ani intencji;
- zawiera dane osobowe, nazwiska, URL-e, sekrety;
- dwie generacje dały różne etykiety - wtedy adjudykuj, nie uśredniaj;
- styl zdradza generator („Oto przykład:", markdown, angielskie wtrącenia) - model nauczy się artefaktu zamiast intencji;
- etykieta została nadana przez generator i nikt jej nie sprawdził - status „pending", nie „accepted";
- przykład zaburza proporcje klas - przerównoważ albo zaraportuj zmianę rozkładu.

## Podsumowanie (5 linii)

1. Syntetyka pomaga najlepiej przy małej liczbie prawdziwych danych lub do wypełniania luk; przy 250 przykładach oczekuj małych zysków.
2. Największe ryzyko to niejednoznaczne etykiety (`other`): LLM zgodzi się sam ze sobą, ale to nie dowód poprawności.
3. Zgodność LLM-człowiek raportuj z CI i per klasa; audytuj też wynikiem modelu na zamrożonej próbce ludzkiej.
4. Deduplikacja i kontrola kontaminacji muszą iść między podziałami, nie tylko w środku; wyniki zapisuj z progami.
5. Każdy rekord potrzebuje karty pochodzenia (kto, czym, kiedy, na jakich guidelines); brak karty = brak wstępu do v2.

Plik: `docs/research/deep/16-synthetic-data-annotation.md`
