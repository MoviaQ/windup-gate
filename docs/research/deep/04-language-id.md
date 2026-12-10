# 04. Identyfikacja języka (LID) — pogłębienie

Data: 2026-12-08. Uzupełnia sekcję B2 w `05-tools-multilingual-polish.md`.
Lokalny kontekst: `detect_language` uruchamia adapter `MoviaQ/windup-language-recog`, zachowuje jego decyzję `und` i limit 2000 znaków; confidence adaptera to osobny wynik niż score intencji (README).
Poniżej źródła do oceny adaptera i projekt raportu na 50–200 przykładach.

## Ramy
### 1. Automatic Language Identification in Texts: A Survey
Jauhiainen, Lui, Zampieri, Baldwin, Lindén (2018/2019), *JAIR* 65.
Link: https://doi.org/10.1613/jair.1.11675
- Co daje / jak użyć: przegląd 400+ prac, wspólna notacja cech i metod, omówienie metryk i gotowych narzędzi; dobre tło, gdy trzeba uzasadnić wybór metryk i zdefiniować „rozwiązany” problem.
- Zastrzeżenie: stan wiedzy do 2019 r. (przed GlotLID/OpenLID); otwarte problemy (krótkie teksty, tekst mieszany, szum, domena) nadal aktualne, ale brak nowszych benchmarków.

## Narzędzia i modele
### 2. fastText LID (lid.176)
fastText (Joulin, Grave, Bojanowski, Mikolov, 2016; model lid.176 opisany w dokumentacji fastText).
Link: https://fasttext.cc/docs/en/language-identification.html
Paper klasyfikatora: https://arxiv.org/abs/1607.01759
- Co daje / jak użyć: 176 języków, klasyfikator liniowy na n-gramach znakowych 2–4 z hierarchical softmax; mały model (poniżej 1 MB po skwantyzowaniu według bloga fastText) nadaje się na szybki baseline do porównania z adapterem.
- Zastrzeżenie: zamknięta lista języków — zawsze zwróci jakąś etykietę, bez `und`; trenowany m.in. na Tatoeba, więc nie oceniaj na Tatoeba; na TCL 94,7 vs langid.py 93,1 (według tabeli w pracy).
### 3. GlotLID: Language Identification for Low-Resource Languages
Kargaran, Imani, Yvon, Schütze (2023), Findings EMNLP.
Link: https://arxiv.org/abs/2310.16248
- Co daje / jak użyć: model na 1665 języków (trenowany na 1832) i wzór oceny F1 + FPR zamiast accuracy; próg θ na confidence daje jawny `undetermined`, co pasuje do zachowania `und` w naszym adapterze.
- Zastrzeżenie: UDHR F1 0,770 przy θ=0,5 (subset), FLORES-200 0,924, FPR 0,0010 (według tabeli); 167 języków ma F1<0,01 lub FPR>0,0005 (według tekstu) — pokrycie nie znaczy jakość; θ trzeba dobrać na naszych danych.
### 4. An Open Dataset and Model for Language Identification (OpenLID)
Burchell, Birch, Bogoychev, Heafield (2023), ACL short.
Link: https://arxiv.org/abs/2305.13820
- Co daje / jak użyć: fastText na ręcznie audytowanym zbiorze 201 języków; macro-F1 0,93 i FPR 0,033 na FLORES-200* (według abstraktu) to dobry punkt odniesienia dla metryk per język.
- Zastrzeżenie: test na artykułach wiki (formalny styl), nie na krótkich poleceniach; nowsza wersja v2 ma inne liczby (0,977 macro-F1 według strony projektu) i inny zbiór języków, więc nie mieszaj wyników.
### 5. CLD3
Bakalov i in. (2016); opis sieci: Botha, Pitler, Ma, Bakalov, Salcianu, Weiss, McDonald, Petrov (2017).
Link: http://arxiv.org/pdf/1708.00214v1
- Co daje / jak użyć: mała sieć feed-forward na hashowanych n-gramach znakowych i cechach skryptu, używana w Chrome; dobra ilustracja taniej detekcji i tego, że wykrycie skryptu to nie to samo co język.
- Zastrzeżenie: 107 języków według tabeli OpenLID; konwencje etykiet nie są ściśle ISO (GlotLID podaje przykład kurdyjskiego i hebrajskiego); słaba na bardzo krótkim tekście.
### 6. langid.py: An Off-the-shelf Language Identification Tool
Lui, Baldwin (2012), ACL demo.
Link: https://aclanthology.org/P12-3005/
- Co daje / jak użyć: 97 języków, multinomial naive Bayes na bajtowych n-gramach 1–4 z selekcją cech LD; pojedynczy plik, łatwy do uruchomienia jako drugi baseline.
- Zastrzeżenie: z 2012 r., bez `und`; accuracy od 0,886 (T-SC) do 0,992 (EuroParl) na siedmiu zbiorach (według tabeli) pokazuje, że średnia zależy od domeny.
### 7. lingua
Pemistahl (biblioteka Rust + bindingi Python), wersja bieżąca.
Link: https://github.com/pemistahl/lingua-py
- Co daje / jak użyć: 75 języków, reguły alfabetu + model n-gramowy 1–5, offline; dobra do testu „czy proste narzędzie wystarcza na krótkich polskich poleceniach”.
- Zastrzeżenie: benchmarki są autorskie; tryb „low accuracy” wyraźnie psuje tekst poniżej 120 znaków (według dokumentacji); brak niezależnego pomiaru w tej sesji.

## Zbiory ewaluacyjne
### 8. FLORES-200
NLLB Team (2022), arXiv 2207.04672.
Link: https://doi.org/10.48550/arxiv.2207.04672
- Co daje / jak użyć: 842 artykuły i 3001 zdań przetłumaczonych na 204 warianty język-skrypt przez zawodowych tłumaczy; dev/devtest publiczne, test ukryty; standardowy zbiór testowy LID.
- Zastrzeżenie: tłumaczenia („translationese”), domena wiki/news, zdania ok. 21 słów (według pracy) — nie zastępuje krótkich poleceń użytkownika.
### 9. UDHR (Universal Declaration of Human Rights)
Projekt „UDHR in Unicode”, tłumaczenia społecznościowe.
Link: https://www.unicode.org/udhr/
- Co daje / jak użyć: ponad 500 tłumaczeń, w tym setki z kodem ISO 639-3; GlotLID użył 419, Vatanen 281 (według prac); tani zbiór równoległy do testu „czy model działa poza domeną wiki”.
- Zastrzeżenie: tekst prawniczy i deklaratywny, tłumaczony; jakość i wariantowość nierówna, zdarzają się duplikaty makrojęzyka i wariantu (według GlotLID).
### 10. Tatoeba
Tatoeba (społeczność), eksport `sentences.csv`.
Link: https://tatoeba.org/en/downloads
- Co daje / jak użyć: zdania z etykietą ISO 639-3, licencja CC BY 2.0 FR (część CC0); dobry do szybkiego testu pokrycia i mylenia języków, bo jest dużo krótkich zdań.
- Zastrzeżenie: etykiety od wolontariuszy bywają błędne, klasy są skrajnie niezrównoważone; fastText trenował na Tatoeba, więc nie jest to niezależny test dla niego.
### 11. The WiLI benchmark dataset for written language identification (WiLI-2018)
Thoma (2018), arXiv 1801.07779; dane na Zenodo.
Link: https://arxiv.org/abs/1801.07779
- Co daje / jak użyć: 235 tys. akapitów w 235 językach, zbalansowanych, z podziałem train/test; wygodny do porównania modeli w wielu językach.
- Zastrzeżenie: akapity z Wikipedii (długie), znane błędy etykiet (istnieje poprawiona wersja na HF: zmieniono ok. 1,2 tys. etykiet w teście według karty zbioru); nie testuje krótkich wejść.

## Trudne przypadki
### 12. Language Identification of Short Text Segments with N-gram Models
Vatanen, Väyrynen, Virpioja (2010), LREC.
Link: https://aclanthology.org/L10-1193.pdf
- Co daje / jak użyć: testy na próbkach 5–21 znaków, 281 języków UDHR; najlepszy wariant (absolute discounting, n=5) osiągnął 62,8% dla krótkich i 77,8% dla wszystkich długości (według tabeli) — konkretna skala spadku jakości.
- Zastrzeżenie: tylko UDHR i losowe fragmenty, nie całe słowa; dla polskiego na 10-znakowych stringach zobacz też reprodukcję Apple w `05`, §9e.
### 13. Code-Switched Language Identification is Harder Than You Think
Burchell i in. (2024), EACL.
Link: https://arxiv.org/abs/2402.01505
- Co daje / jak użyć: formalizuje LID tekstu mieszanego jako etykietowanie wieloetykietowe i rekomenduje metryki exact match, Hamming loss i FPR zamiast P/R (P/R mylą przy wielu klasach).
- Zastrzeżenie: żaden z trzech badanych modeli nie był wystarczający; MultiLID miał exact match 0,06 na turecko-angielskim, a OpenLID do 12% pustych predykcji na hiszpańsko-angielskim (według pracy) — pojedyncza etykieta bywa błędna z definicji.
### 14. Slavic language identification (mowa)
Mateju, Cerva, Zdansky, Safarik (2018), Interspeech.
Link: https://www.isca-archive.org/interspeech_2018/mateju18_interspeech.pdf
- Co daje / jak użyć: zbiór 11 języków słowiańskich (w tym polski, czeski, słowacki, ukraiński, białoruski) i macierz pomyłek; w baseline i-vector czeski mylił się ze słowackim (10) i polskim (4), polski z czeskim (9) i słowackim (5), ukraiński z białoruskim (9) (według macierzy).
- Zastrzeżenie: mowa, nie tekst; nagrania do 5 s; liczby zależą od systemu (i-vector vs bi-GRU RNN), ale kierunek mylenia języków zachodniosłowiańskich jest stały.
### 15. Language ID in the Wild: Unexpected Challenges on the Path to a Thousand-Language Web Text Corpus
Caswell, Breiner, van Esch, Bapna (2020), COLING.
Link: https://doi.org/10.18653/v1/2020.coling-main.579
- Co daje / jak użyć: pokazuje, że wysoki F1 na held-out nie przekłada się na web: modele na 1629 języków miały po ludzkiej ocenie ok. 5% poprawności dla wielu niskoresursowych języków; filtry słownikowe i semi-supervised LID podniosły medianę precyzji z 5,5% do 71,2% (według abstraktu).
- Zastrzeżenie: modele Google, wewnętrzne; lekcja ogólna: raportuj na danych z docelowej domeny, a nie tylko na czystym benchmarku.

## Kalibracja i metryki
### 16. On Calibration of Modern Neural Networks
Guo, Pleiss, Sun, Weinberger (2017), ICML.
Link: https://arxiv.org/abs/1706.04599
- Co daje / jak użyć: definicje ECE i MCE, reliability diagram i temperatura skalowania; użyj ECE z jawną liczbą binów (np. 5 przy naszym n) i przedziałem ufności.
- Zastrzeżenie: to ogólna klasyfikacja, nie LID; ECE zależy od binu i przy 50–200 przykładach jest bardzo szumne (typowe ECE 4–10% dotyczy dużych zbiorów według pracy).

## Raport adaptera na 50–200 przykładach

Krótki projekt, który da się wykonać jednym skryptem i uczciwie opisać:

1. **Zbiór i warstwy.** 50–200 prawdziwych `target_text` z etykietą referencyjną: min. 3 oczekiwane języki po ≥10 przykładów, plus `und`/nieznany, mieszany, bez liter oraz długości ≤20, 21–80, 81–200 znaków. Zapisz, kto i jak ustalił etykietę.
2. **Zgodność etykiet.** Dwie osoby etykietują próbkę 20%; raportuj Cohen κ albo odsetek zgody. Bez tego nie wiadomo, czy błąd to model, czy etykieta.
3. **Nie przestrajać na tym samym zbiorze.** Próg `und` dobieraj na osobnych 20–30 przykładach (dev), raport rób na resztę; inaczej wynik jest z góry zawyżony.
4. **Pokrycie i poprawność.** Podaj osobno: pokrycie = odsetek zwróconych języków (nie `und`), poprawność wśród pokrytych i accuracy całości. To trzy różne liczby.
5. **Per język.** Dla każdego języka: n, TP/FP/FN, precision, recall, F1 i top-2 mylony język. Przy n<10 podawaj surowe liczby i przedział Wilsona, nie sam procent.
6. **Metryki zbiorcze.** Macro-F1 licz tylko po językach z n≥5 (inaczej jeden język dominuje), obok micro-F1/accuracy z przedziałem ufności. Accuracy na zbalansowanym małym zbiorze nie jest „skutecznością w terenie”.
7. **FPR.** Dla języka L: FP/(FP+TN), gdzie negatywy to przykłady z innych języków. Przy 200 przykładach FPR ma krok rzędu 1/100; raportuj jako orientacyjny.
8. **`und`.** Osobno precyzja `und` (gdy detektor mówi `und`, czy naprawdę niejednoznaczne/nieznane) i recall `und` (ile trudnych trafiło w `und`). Błędny język i `und` to różne błędy.
9. **Kalibracja.** 5 przedziałów confidence: n, średnia confidence, accuracy; ECE z bootstrapowym przedziałem. Przy n<100 traktuj ECE jako eksplorację, nie werdykt.
10. **Macierz pomyłek i przykłady.** Macierz z liczbami plus max. 10 konkretnych błędów (tekst, oczekiwany, predykcja, confidence, długość). To najczęściej mówi więcej niż F1.
11. **Baseline i warunki.** Ten sam zbiór dla najczęstszego języka i (jeśli lokalnie dostępny) fastText lub lingua; bez baseline'u nie wiadomo, czy adapter wnosi coś poza regułą „to polski”. Zapisz SHA-256 wag, próg `und`, wersję modelu, datę i pochodzenie przykładów.

## Podsumowanie

1. LID na krótkich tekstach nie jest rozwiązany: przy 5–21 znakach stare modele mają dziesiątki procent błędów, a nowsze nadal mylą języki pokrewne.
2. Raportuj F1/FPR per język, macierz pomyłek, pokrycie vs poprawność i kalibrację; sama accuracy myli.
3. `und` to funkcja, nie porażka: mierz osobno precyzję i recall, i nie zamieniaj `und` na „najbardziej prawdopodobny język”.
4. Tekst mieszany wymaga etykiet wieloelementowych albo jawnego `und`; jedna etykieta bywa błędna z definicji.
5. Przy 50–200 przykładach wynik jest eksploracyjny: przedziały ufności i baseline są obowiązkowe.
Plik: `docs/research/deep/04-language-id.md`
