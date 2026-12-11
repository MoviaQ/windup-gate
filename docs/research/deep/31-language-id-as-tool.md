# 31. Detekcja języka jako osobne narzędzie dla LLM

Data: 2026-12-09. Metoda: websearch; pełny tekst przeczytany tylko dla wpisu Ada, reszta to abstrakty, strony projektów albo tabele widoczne w wynikach. Uzupełnia `04-language-id.md`.
Kontekst lokalny: adapter `MoviaQ/windup-language-recog` zwraca `LanguagePrediction`, zachowuje `und`, ma limit 2000 znaków, a zimny start zmierzono na 2158 ms (`00-synthesis.md`, §5.8).
Pytanie: czy etykieta języka dodana przed LLM poprawia wynik końcowy bardziej, niż kosztuje (tokeny, czas, ryzyko błędu)?

## 1. Czy LLM sam rozpoznaje język?

### 1. Understanding and Mitigating Language Confusion in LLMs
Marchisio, Ko, Bérard, Dehaze, Ruder (2024), EMNLP.
Link: https://arxiv.org/abs/2406.20052
- Co daje: Language Confusion Benchmark (15 języków, prompty angielskie i wielojęzyczne) i dowód, że modele generują tekst w niechcianym języku.
- Jak użyć: jako lista przypadków regresji „LLM myli język”; według abstraktu few-shot, wielojęzyczny SFT i preference tuning częściowo łagodzą problem.
- Zastrzeżenie: mierzy generowanie, nie detekcję wejścia; nie mówi, czy etykieta języka w prompcie pomaga.

### 2. Controlling Language Confusion in Multilingual LLMs
Lee, Woo, Ko, Son (2025), ACL SRW; arXiv 2505.19116.
Link: https://arxiv.org/abs/2505.19116
- Co daje: według abstraktu modele nie rozróżniają tekstu jednojęzycznego od mieszanego, a ORPO z karą za „językowy miszmasz” tłumi takie odpowiedzi także przy wysokiej temperaturze.
- Jak użyć: uzasadnienie, że tekst mieszany to osobny przypadek, nie zwykły szum; kara treningowa to alternatywa dla promptu z etykietą.
- Zastrzeżenie: 4-stronicowa praca; nie testuje podawania etykiety języka na wejściu.

### 3. Large Language Models are Easily Confused: A Quantitative Metric, Security Implications and Typological Analysis
Chen, Li, Biswas, Bjerva (2025), Findings NAACL.
Link: https://aclanthology.org/2025.findings-naacl.210
- Co daje: Language Confusion Entropy, metryka niepewności modelu co do języka wyjścia; według abstraktu mylenie koreluje z podobieństwem typologicznym, a języki niskoresursowe mylą się rzadziej.
- Jak użyć: do oceny, czy LLM „wie, że nie wie”, zanim podasz mu etykietę; wysoka entropia to argument za `und`.
- Zastrzeżenie: dotyczy generowania i ataków inwersji, nie dokładności rozpoznawania języka wejścia.

### 4. Cross-Lingual-Thought Prompting (XLT)
Huang, Tang, Zhang, Zhao, Song, Xia, Wei (2023).
Link: https://openreview.net/forum?id=E4ebDehO3O
- Co daje: prompt każący powtórzyć zadanie po angielsku, „myśleć po angielsku” i odpowiedzieć w oryginalnym języku; według abstraktu zmniejsza lukę między językami.
- Jak użyć: jako baseline „sam LLM, ale z lepszym promptem” — etykieta języka musi pokonać nie tylko goły prompt, ale i takie triki.
- Zastrzeżenie: to nie detekcja języka, tylko strategia promptu; angielski jako język pośredni bywa niedostępny lub kosztowny.

## 2. Kiedy osobny detektor wygrywa

### 5. LLM-powered language detection
Algor, Levesque (Ada, 2025), wpis badawczy.
Link: https://www.ada.cx/labs/research/llm-powered-language-detection/
- Co daje: na ~367 tys. przykładów w 55 językach (etykiety z Google Translate) detektor LLM osiągnął 94,9% vs 91,8% fastText (+3,1 pp); największe zyski w rzadszych językach (haitański +37,6, chorwacki +25,6, słoweński +17,8), a Traditional Chinese wypadł gorzej niż fastText (−12,92). fastText to ok. 1 ms na wywołanie.
- Jak użyć: najlepszy znaleziony dowód head-to-head; pokazuje, że „detektor vs LLM” zależy od języka. Zmiany promptu podniosły sukces wywołania narzędzia z 78,6% do 97,9%.
- Zastrzeżenie: etykiety referencyjne z Google Translate, firma ma interes w wyniku LLM, test na pojedynczej wiadomości bez historii. Liczby z wpisu, nie recenzowane.

### 6. DIVERS-Bench: Evaluating Language Identification Across Domain Shifts and Code-Switching
Ojo, Kamel, Adelani (2025).
Link: https://arxiv.org/html/2509.17768v1
- Co daje: osiem modeli LID na transkrypcjach mowy, webie, mediach społecznościowych, opowieściach i tekście mieszanym; według abstraktu wyniki ostro spadają poza czystymi zbiorami, a modele nie wykrywają kilku języków w jednym zdaniu (DIVERS-CS, 10 par).
- Jak użyć: lista warstw testowych dla adaptera i dowód, że jedna etykieta dla tekstu mieszanego jest z definicji niepełna.
- Zastrzeżenie: według tabeli na stronie pracy średnie accuracy fastText/OpenLID to ok. 68%, a na FLORES ok. 86% — to inne modele i dane niż nasz adapter.

### 7. CommonLID: Re-evaluating State-of-the-Art Language Identification Performance on Web Data
Ortiz Suarez i in. (2026), arXiv 2601.18026.
Link: https://arxiv.org/html/2601.18026v1
- Co daje: ręcznie etykietowany benchmark webowy (109 języków, osiem modeli); według abstraktu dotychczasowe ewaluacje zawyżają dokładność LID na webie. W tabeli z pracy: GlotLID 87,8 vs fastText 76,3 na 1351 językach.
- Jak użyć: wzór, że „wysoka dokładność” z FLORES nie jest dokładnością na krótkich poleceniach użytkownika.
- Zastrzeżenie: liczby z tabeli widocznej w wyniku wyszukiwania; nie sprawdzałem wersji modeli ani pełnej pracy.

### 8. fastText language identification
Joulin, Grave, Bojanowski, Mikolov (2016); model `lid.176` (2017).
Link: https://fasttext.cc/docs/en/language-identification.html
Speed: https://fasttext.cc/blog/2017/10/02/blog-post.html
- Co daje: 176 języków, poniżej 1 MB pamięci i tysiące dokumentów na sekundę według oficjalnego bloga; tani punkt odniesienia dla adaptera.
- Jak użyć: baseline szybkości i jakości w eksperymencie; porównuj na tych samych danych, nie na Tatoeba (fastText trenował m.in. na Tatoeba).
- Zastrzeżenie: zamknięta lista języków, więc zawsze zwróci etykietę i nie umie powiedzieć `und`; krótkie teksty to jego słaby punkt.

### 9. GlotLID: Language Identification for Low-Resource Languages
Kargaran, Imani, Yvon, Schütze (2023), Findings EMNLP.
Link: https://arxiv.org/html/2310.16248v3
FAQ progów: https://github.com/cisnlp/GlotLID
- Co daje: model na 1665 języków z progiem confidence, który daje jawny `undetermined`; próg jest kontrolą jakości korpusu.
- Jak użyć: wzór polityki `und` dla adaptera: próg z dev, raport pokrycia i precyzji przy kilku progach.
- Zastrzeżenie: „wysoki” próg zależy od języka (FAQ: dla dyu/bam 0,6 to dużo, dla innych 0,9 może być za mało); appendix o kalibracji przyznaje, że niskie confidence nie zawsze są skalibrowane.

### 10. Humans overrely on overconfident language models, across languages
Rathi, Jurafsky, Zhou (2025).
Link: https://arxiv.org/html/2507.06306v1
- Co daje: według abstraktu LLM są nadmiernie pewne także poza angielskim, a użytkownicy ufają takim odpowiedziom.
- Jak użyć: uzasadnienie, żeby etykieta niosła confidence, a `und` był widoczny, nie zamieniany na argmax.
- Zastrzeżenie: bada pewność odpowiedzi LLM, nie confidence detektora; to argument o interfejsie, nie pomiar adaptera.

## 3. Ryzyko, `und` i koszt

Trzy koszty etykiety: tokeny, czas i szkoda, gdy etykieta jest błędna. Etykieta „Język tekstu: polski (pewność 0,93).” to około 10–15 tokenów (wyliczenie własne, nie pomiar tokenizera); przy 500 żądaniach 5–7,5 tys. tokenów. To mało wobec typowego kontekstu LLM. Droższy bywa zimny start detektora: 2158 ms lokalnie wobec fastText deklarującego tysiące tekstów na sekundę. Jeśli Gate obsługuje jedno żądanie na proces, detektor może kosztować więcej czasu niż oszczędza.

Błąd etykiety to nie „brak poprawy”, tylko instrukcja, której model może posłuchać. Wzór z `deep/13`: `EU(etykieta) = p·G − (1−p)·H − c`, gdzie `p` to trafność detektora na tym slice'u, `G` zysk przy trafieniu, `H` szkoda przy błędzie, `c` koszt. Dlatego `p` liczymy per język i per długość, nie globalnie.

`und`: adapter zachowuje decyzję modelu (README). Nie zamieniaj `und` na „polski, bo najczęstsze”; podaj „język nieznany/niejednoznaczny” albo pomiń etykietę. Dla tekstu mieszanego pojedyncza etykieta jest niepełna: jeśli detektor nie zwraca listy, uczciwsze jest `und`.

## 4. Eksperyment: czy detektor języka wart jest swojego kosztu?

Cel: zmierzyć końcową jakość, tokeny i czas dla wariantu bez etykiety, z etykietą detektora i z etykietą prawdziwą; rozstrzygnąć, czy detektor zarabia, czy tylko wygląda tanio.

- Dane: walidacja Gate (nie `test`), 300–500 żądań z `target_text`, warstwami: długość (≤20, 21–80, 81–200, 201–2000 znaków), język referencyjny (pl, en, inny, mieszany, `und`), typ (czysty / szum / emoji / kod). Etykieta referencyjna od dwóch osób, raport κ.
- Warunki (ten sam LLM, ten sam prompt bazowy, temperatura 0, losowa kolejność): A sam LLM; B LLM + etykieta detektora zawsze, gdy ≠ `und`; C LLM + etykieta tylko przy confidence ≥ progu z dev; D LLM + etykieta prawdziwa (oracle, górna granica); E LLM + etykieta celowo błędna na 10% próbki (dolna granica szkody).
- Zadania: (1) odpowiedz w języku użytkownika, (2) przetłumacz `target_text` na polski, (3) streść tekst. Jakość: poprawność języka odpowiedzi (LID na wyjściu + człowiek), rubryka 0–2 na zaślepionej próbce, dla tłumaczenia chrF/COMET. Koszt: tokeny wejścia/wyjścia, czas do pierwszego tokenu i całkowity, $ na 1000 żądań; osobno zimny start (2158 ms) i ciepłe wywołanie.
- Analiza: pary na tym samym przykładzie, bootstrap 95% CI różnicy, McNemar dla binarnych; non-inferiority 2 pp plus test redukcji kosztu; pre-register głównej metryki. Przy 300 parach McNemar wykrywa ok. 8–10 pp, nie 2 pp; 2 pp wymaga ok. 1000 par (wg `deep/06`).
- Kryterium: B/C przyjmujemy, gdy dolna granica CI różnicy jakości > 0, a koszt na 1000 żądań jest mniejszy niż koszt błędów; jeśli D nie bije A, etykieta nie jest problemem i detektora nie budujemy; jeśli B bije, a C nie, to confidence/`und` jest kluczowe.
- Z góry zapisane ryzyka: błędna etykieta może być gorsza od braku etykiety (E); `und` nie może być argmaxem; tekst mieszany wymaga listy albo `und`; LLM widzi historię i intencję, detektor tylko `target_text`.

## 5. Wnioski

1. LLM myli języki (zwłaszcza mieszane i w generowaniu), ale sam też je rozpoznaje; nie ma dowodu, że detektor zawsze pomaga.
2. Head-to-head z Ady: LLM 94,9 vs fastText 91,8, zależnie od języka; fastText jest ~1 ms.
3. Detektor zawodzi poza czystą domeną i na tekście mieszanym; `und` i próg to część interfejsu.
4. Etykieta kosztuje mało tokenów, ale błąd etykiety może kosztować jakość; zimny start 2158 ms dominuje przy małym ruchu.
5. Rozstrzyga eksperyment A–E na walidacji z parowaniem i przedziałami; bez wariantu D nie wiadomo, czy problem jest w etykiecie.

Plik: `docs/research/deep/31-language-id-as-tool.md`
