# 05. Narzędzia, wielojęzyczność i zasoby polskie

## Po co ten plik

WG-012 (selekcja narzędzi) i WG-014 (wiele etykiet / drugi język) to dwa miejsca,
w których projekt dotyka szerszych problemów. Ten plik daje im tło i lokalne
(zwłaszcza polskie) zasoby.

## Pojęcia

- **Tool selection**: wybór narzędzi z katalogu dla danego żądania. Warianty:
  czy w ogóle użyć narzędzia, których użyć, w jakiej kolejności.
- **Retrieval**: najpierw zawęź katalog (BM25, embeddingi), potem ewentualnie
  re-rankuj. To inny problem niż klasyfikacja na zamkniętym zbiorze.
- **Abstencja**: brak pasującego narzędzia ma być jawnym wynikiem, nie pustym
  „poprawnym” wyborem.
- **Cross-lingual transfer**: trening w jednym języku, ocena w innym.
- **Per-language metrics**: osobno dla każdego języka. Uśrednienie po językach
  ukrywa, że jeden język działa, a drugi nie.

## A. Selekcja narzędzi

### 1. MetaTool Benchmark for Large Language Models: Deciding Whether to Use Tools and Which to Use
Y. Huang i in., arXiv 2310.03128.
Link: https://arxiv.org/abs/2310.03128
- Co daje: benchmark rozdziela „czy użyć narzędzia” od „którego użyć”.
- Dla nas: dokładnie nasza abstencja z WG-012. Dobrze, że ją mamy; brakuje
  formalnej metryki dla decyzji „nie używać”.

### 2. ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs
Y. Qin i in., ICLR 2024.
- Co daje: duża skala API i uczenie użycia narzędzi.
- Dla nas: pokazuje skalę problemu i dlaczego katalog 8 narzędzi to ćwiczenie.
- Uwaga: brak sprawdzonego linku w tej sesji; szukaj po tytule.

### 3. LLM-Based Agents for Tool Learning: A Survey
W. Xu i in., *Data Science and Engineering* (2025).
Link: https://link.springer.com/article/10.1007/s41019-025-00296-9
- Co daje: taksonomia: planowanie, wybór, wykonanie, obserwacja.
- Dla nas: mapa, gdzie Gate może realnie pomóc (wybór i plan), a gdzie nie
  (wykonanie).

### 4. MCPAgentBench: A Real-world Task Benchmark for Evaluating LLM Agent MCP Tool Use
E. Dai i in., arXiv 2512.24565.
Link: https://arxiv.org/abs/2512.24565
- Co daje: benchmark użycia narzędzi MCP w realnych zadaniach.
- Dla nas: jeśli Gate ma kiedyś wybierać narzędzia dla agenta, to jest
  właściwsza skala oceny niż nasz syntetyczny katalog.

### 5. How Many Tools Should an LLM Agent See? A Chance-Corrected Answer
arXiv 2605.24660 (2026).
Link: https://arxiv.org/abs/2605.24660
- Co daje: metryka skorygowana o przypadek dla wyboru narzędzi.
- Dla nas: exact match na małym katalogu może wyglądać świetnie przez szczęście;
  chance-corrected metryka jest uczciwsza. Nasz walidacyjny 12/12 warto
  zestawić z baseline'em losowym.

### 6. Semantic Router (biblioteka inżynierska)
Link: https://github.com/aurelio-labs/semantic-router
- Co daje: praktyczny wzorzec routingu po podobieństwie embeddingów do opisów
  tras, zamiast generatywnego LLM.
- Dla nas: alternatywa dla reguł w WG-012. Uwaga: wynik WG-013 dotyczył
  klasyfikacji intencji, a nie retrieval narzędzi; to różne zadania. Semantic
  Router wymaga własnego pomiaru na naszym katalogu, nie przenoszenia wyniku.

## B. Wielojęzyczność

### 7. MASSIVE
J. FitzGerald i in., arXiv 2204.08582.
Link: https://arxiv.org/abs/2204.08582
- Co daje: równoległe dane intencji w 51 językach (wersja 1.1 dodaje kataloński).
  Licencja CC BY 4.0. Dla `pl-PL`: 11 514 train / 2 033 dev / 2 974 test
  wypowiedzi (MASSIVE 1.0, karta danych Hugging Face).
- Dla nas: najlepszy publiczny test „czy umiemy przenieść intencje na drugi
  język” bez pisania własnych tłumaczeń.
- Ostrożnie: trzeba wybrać mapowanie intencji na nasze pięć klas albo mierzyć
  oryginalne 60 intencji.

### 8. MInDS-14
M. Gerz i in. (2021).
- Co daje: wielojęzyczny zbiór intencji z mówionych danych.
- Dla nas: uzupełnienie, jeśli MASSIVE okaże się za daleko od naszych poleceń.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 9. Cross-lingual intent classification
Warto przeczytać każdy porządny paper o tym, czy trening w języku A przenosi
się na B. Wniosek zwykle zależy od pokrewieństwa języków i od tego, czy encoder
jest wielojęzyczny. Nie zakładaj transferu, zmierz go na MASSIVE.

## B2. Language identification (LID)

To jedyny lokalny specjalista, który naprawdę wykonuje zadanie. Powinien mieć
własny raport, nie tylko odziedziczoną pewność upstream.

### 9a. Automatic Language Identification in Texts: A Survey
T. Jauhiainen i in., *JAIR* (2018).
Link: https://doi.org/10.1613/jair.1.11675
- Co daje: historia, cechy, metody, metryki i systemy LID; zwraca uwagę, że
  krótkie teksty, szum i mieszanie języków są trudniejsze niż długie dokumenty.
- Dla nas: ramy pojęciowe do oceny adaptera.

### 9b. Identifying Open Challenges in Language Identification
ACL 2025.
Link: https://doi.org/10.18653/v1/2025.acl-long.891
- Co daje: systematyczny benchmark wpływu długości wejścia, liczby języków,
  domeny i rodziny językowej. Cross-domain jest najtrudniejszy; według
  abstraktu ok. 1000 przykładów na język i 100 znaków wejścia wystarcza do
  robustnego LID w ich eksperymentach.
- Dla nas: przy krótkich poleceniach i 2000-znakowym limicie upstream trzeba
  mierzyć osobno jakość dla krótkich tekstów, nie ufać średniej.

### 9c. GlotLID: Language Identification for Low-Resource Languages
arXiv 2310.16248.
Link: https://arxiv.org/abs/2310.16248
- Co daje: LID dla tysięcy języków; autorzy używają F1 i false positive rate,
  bo accuracy przy niezrównoważonych klasach myli.
- Dla nas: wzór metryk: per-language precision/recall/F1, FPR, confusion
  matrix; nie tylko top-1 accuracy.

### 9d. Code-Switched Language Identification is Harder Than You Think
arXiv 2402.01505.
Link: https://arxiv.org/abs/2402.01505
- Co daje: LID tekstu mieszanego jako zadanie wieloetykietowe; obecne metody
  są niewystarczające.
- Dla nas: gdy `target_text` miesza języki, pojedyncza etykieta może być
  błędna z definicji. `und`/niepewność upstream musi pozostać fallbackiem.

### 9e. A Reproduction of Apple's Bi-directional LSTM Models for Language Identification in Short Strings
arXiv 2102.06282.
Link: https://arxiv.org/abs/2102.06282
- Co daje: krótkie stringi (10 znaków), 20 języków łacińskich, w tym polski;
  silne mylenie języków pokrewnych i bliskich rodzin.
- Dla nas: konkretny dowód, że krótkie wejście to trudny przypadek, a polski
  może być mylony z innymi językami słowiańskimi. To wymaga analizy pomyłek.

**Metryki dla naszego adaptera**: per-language precision/recall/F1, macro-F1,
FPR, macierz pomyłek, kalibracja confidence, zachowanie przy `und`, przy tekście
mieszanym, przy bardzo krótkim tekście i przy tekście bez liter. Osobno:
kompletność (ile razy zwrócił język) i poprawność wśród zwróconych.

## C. Zasoby polskie

### 10. KLEJ: Comprehensive Benchmark for Polish Language Understanding
P. Rybak i in., arXiv 2005.00630.
Link: https://arxiv.org/abs/2005.00630
- Co daje: dziewięć polskich zadań NLU, m.in. klasyfikacja i wnioskowanie.
- Dla nas: punkt odniesienia dla polskiego encodera i dla tego, co znaczy
  „polski model działa”.
- Strona: https://klejbenchmark.com

### 11. This is the way: designing and compiling LEPISZCZE, a comprehensive NLP benchmark for Polish
Ł. Augustyniak i in., NeurIPS 2022 Datasets & Benchmarks.
Link: https://proceedings.neurips.cc/paper_files/paper/2022/file/890b206ebb79e550f3988cb8db936f42-Paper-Datasets_and_Benchmarks.pdf
- Co daje: nowszy, szerszy benchmark polski niż KLEJ, z krytyką pojedynczej metryki.
- Dla nas: jeśli wybierzemy drugi język, lepiej użyć nowszego zestawu i raportować
  zadania osobno.

### 12. Polish RoBERTa
Link: https://github.com/sdadas/polish-roberta
- Co daje: polski encoder RoBERTa (base/large), trenowany na polskim.
- Dla nas: kandydat, jeśli wrócimy do embeddingów z polskim zamiast MiniLM.
- Powiązane: „Evaluation of Sentence Representations in Polish”,
  https://github.com/sdadas/polish-sentence-evaluation

### 13. HerBERT
P. Mroczkowski i in. (2021), polski model Transformer.
- Co daje: polski BERT trenowany na polskich danych.
- Dla nas: alternatywa dla RoBERTa; wybór powinien zależeć od pomiaru na naszym
  zadaniu, nie od popularności.
- Uwaga: brak sprawdzonego linku; szukaj po tytule.

### 14. PL-MTEB: Polish Massive Text Embedding Benchmark
arXiv 2405.10138.
Link: https://arxiv.org/abs/2405.10138
- Co daje: ranking polskich embeddingów na wielu zadaniach.
- Dla nas: jeśli MiniLM wypada słabo na polskich krótkich tekstach, to mamy
  sprawdzone alternatywy zamiast zgadywania. Nasz wynik WG-013 z MiniLM nie
  dowodzi, że każdy polski encoder będzie gorszy.

### 15. Bielik
SpeakLeash / Bielik.ai; np. raport „Bielik 7B v0.1”, arXiv 2410.18565.
Link: https://arxiv.org/abs/2410.18565
- Co daje: otwarty polski LLM (rodzina modeli).
- Dla nas: naturalny lokalny „duży wykonawca” do minimalnego baseline'u z pliku 04.
- Ostrożnie: sprawdź licencję i rozmiar; nie wysyłaj danych prywatnych.

### 16. SpeakLeash / Spichlerz
Link: https://speakleash.org/
- Co daje: otwarte polskie korpusy tekstowe.
- Dla nas: źródło danych do przyszłego detektora języka lub modeli polskich.
  Nie kopiuj do projektu prywatnych danych ani cudzych tekstów bez licencji.

### 17. PolEval
Link: https://poleval.pl/
- Co daje: polskie shared tasks i wyniki narzędzi NLP.
- Dla nas: miejsce, gdzie sprawdzić, jakie zadania polskie są już dobrze opracowane
  i czego nie ma sensu budować od zera.

## D. Polska morfologia a cechy tekstu

Polski jest językiem silnie fleksyjnym: ta sama intencja ma wiele form
(„przetłumacz”, „przetłumaczyłem”, „tłumaczenie”). To wpływa na TF-IDF i reguły
słownikowe bardziej niż na model semantyczny. Literaturę trzeba jednak czytać
ostrożnie, bo większość badań dotyczy długich dokumentów, nie krótkich poleceń.

### 18. Polish Texts Topic Classification Evaluation
SCITEPRESS 2018.
Link: https://www.scitepress.org/papers/2018/66016/66016.pdf
- Co daje: ok. 216 konfiguracji na polskim korpusie prasowym. Baseline (formy
  gramatyczne) 89% accuracy; lematyzacja 93%; lematy + filtr POS 95%
  (liczby z tabeli w pracy). Lematyzacja zmniejszyła wymiar cech z ~109k do ~46k.
- Dla nas: hipoteza, że lematyzacja lub n-gramy znakowe mogą poprawić nasz
  TF-IDF. Nie jest automatycznie prawdziwa dla krótkich poleceń.
- Ostrożnie: to duży korpus (tysiące dokumentów na klasę). Przy 150 przykładach
  różnice mogą zniknąć w szumie.

### 19. Impact of Text Pre-processing on Classification Accuracy in Polish
ICCS 2023.
Link: https://www.iccs-meeting.org/archive/iccs2023/papers/140760182.pdf
- Co daje: na krótkich polskich tekstach (klasyfikacja emocji) surowe dane były
  lepsze (34%) niż usuwanie stop words (18–19%) i lekko lepsze od lematyzacji
  (31%). Autorzy tłumaczą to tym, że w krótkich tekstach stop words niosą dużo
  informacji.
- Dla nas: nie usuwaj stop words „bo tak się robi”. Nasze polecenia są krótkie.
  Lematyzacja to osobny wariant do sprawdzenia, nie domyślna poprawa.

### 20. Improving Topic Classification for Highly Inflective Languages
COLING 2012.
Link: https://aclanthology.org/C12-1085.pdf
- Co daje: dla litewskiego (podobnie fleksyjnego) n-gramy znakowe (4-gramy)
  pobiły zarówno surowe unigramy, jak i formy po stemmerze/lematyzatorze.
- Dla nas: sprawdzić `char_wb` 3–5 gramów jako osobny wariant cech. To tania
  zmiana w `TfidfVectorizer`, bez nowych zależności.
- Ostrożnie: litewski to nie polski; wynik jest wskazówką, nie dowodem.

### 21. Addressing Morphological Variation in Alphabetic Languages
SIGIR 2009.
Link: https://dl.acm.org/doi/10.1145/1571941.1571957
- Co daje: na 18 językach n-gramy znakowe były szczególnie skuteczne dla języków
  o bogatej fleksji (według abstraktu względna poprawa ponad 50% wobec
  niesormalizowanych słów w części języków).
- Dla nas: uzasadnienie dla wariantu znakowego, ale z zastrzeżeniem, że to
  retrieval/dokumenty, nie intencje.

## Co to znaczy dla WindUp Gate

1. **WG-012 to retrieval + abstencja, nie tylko klasyfikacja.** Porównaj reguły
   z BM25 i embeddingami; raportuj recall@k, kompletność i koszt kontekstu.
2. **Exact match na małym katalogu jest mylący.** Dodaj baseline losowy i
   chance-corrected metrykę.
3. **WG-014 najpierw po polsku, potem drugi język.** Nie mieszaj obu zmian.
   Jeśli drugi język, to na równoległych danych (MASSIVE) i z metrykami osobno.
4. **Do polskiego nie używaj domyślnie MiniLM tylko dlatego, że był w WG-013.**
   PL-MTEB daje listę lepszych kandydatów; wybór poprzyj pomiarem.
5. **Nie zakładaj, że polski LLM jest dobry we wszystkim.** Bielik to model
   ogólny; do routingu potrzebny jest pomiar, nie nazwa.

## Pytania otwarte

- Czy drugi język to polski→angielski, czy angielski→polski? To nie to samo.
- Czy selekcja narzędzi ma dotyczyć jednego katalogu, czy wielu domen?
- Czy polskie embeddingi mają sens przy 150 przykładach treningowych?
