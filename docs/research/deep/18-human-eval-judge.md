# 18. Ocena jakości odpowiedzi: ludzie i sędziowie LLM (deep)

Data: 2026-12-08. Uzupełnia `00-synthesis.md` (H1) i `04-routing-small-models.md` (LLM-as-judge).
Wyszukiwanie: `websearch` działał; Firecrawl nie był używany (wymaga klucza API). Wszystkie linki pochodzą z wyników wyszukiwania.
Liczby z prac, których nie czytałem w całości, są oznaczone „według abstraktu” (lub „według tekstu”, gdy pochodzą z treści).

## A. Rubryka i skala oceny

**1. G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment** Y. Liu i in. (EMNLP 2023). https://arxiv.org/abs/2303.16634
Co daje: rubrykę z kryterium, krokami oceny (chain-of-thought) i wynikiem jako ważoną sumą prawdopodobieństw tokenów, a nie jedną liczbą całkowitą.
Jak użyć: w H1 napisz kryterium i kroki ręcznie; wynik probabilistyczny uśrednij po powtórzeniach.
Uwaga: według abstraktu Spearman 0,514 z ludźmi na streszczeniu; autorzy ostrzegają przed preferencją dla tekstów wygenerowanych przez LLM.

**2. Prometheus: Inducing Fine-grained Evaluation Capability in Language Models** S. Kim i in. (ICLR 2024). https://arxiv.org/abs/2310.08491
Co daje: otwartego sędziego trenowanego na rubrykach z odpowiedzią referencyjną; dobry wzorzec formatu rubryki 1–5.
Jak użyć: dawaj rubrykę i wzorzec dobrej odpowiedzi; bez referencji jakość spada.
Uwaga: według abstraktu Pearson 0,897 z ludźmi przy 45 rubrykach, obok GPT-4 (0,882); to ich dane i angielski.

**3. CheckEval: A reliable LLM-as-a-Judge framework for evaluating text generation using checklists** Y. Lee i in. (EMNLP 2025). https://arxiv.org/abs/2403.18771
Co daje: rubrykę jako listę pytań tak/nie, po jednym na konkretny, sprawdzalny warunek.
Jak użyć: dla każdej intencji H1 napisz 4–6 pytań binarnych; wynik to udział „tak”, nie średnia z 1–5.
Uwaga: według abstraktu zgodność między sędziami rośnie średnio o 0,45; nie każde kryterium da się uczciwie sprowadzić do tak/nie.

**4. Best-Worst Scaling More Reliable than Rating Scales: A Case Study on Sentiment Intensity Annotation** S. Kiritchenko, S. Mohammad (ACL 2017). https://aclanthology.org/P17-2074/
Co daje: dowód, że wybór najlepszej i najgorszej odpowiedzi w bloku jest bardziej powtarzalny niż ocena 1–5.
Jak użyć: gdy skala 1–5 daje tłok w środku, daj blok 4 odpowiedzi i wymuś wybór skrajnych.
Uwaga: według abstraktu przy tej samej liczbie adnotacji BWS wypada istotnie rzetelniej; koszt to więcej decyzji na przykład.

## B. Sędzia LLM: zgoda z ludźmi i znane błędy

**5. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena** L. Zheng i in. (NeurIPS 2023). https://arxiv.org/abs/2306.05685
Co daje: kanoniczny opis uprzedzeń sędziego (pozycji, długości, własnego stylu) i poziomu zgodności z ludźmi.
Jak użyć: traktuj 80%+ zgodności jako sufit dla łatwych par, nie dla H1; zawsze zamieniaj kolejność odpowiedzi.
Uwaga: według abstraktu GPT-4 osiąga ponad 80% zgodności, tyle co ludzie między sobą; przy podobnych odpowiedziach sędzia i tak się myli.

**6. Justice or Prejudice? Quantifying Biases in LLM-as-a-Judge** J. Ye i in. (2024). https://arxiv.org/html/2410.02736v2
Co daje: pomiar 12 uprzedzeń (m.in. pozycji, długości, self-enhancement) w wielu sędziach.
Jak użyć: sędzia nie może być tym samym modelem, który generował odpowiedź; jeśli musi, zapisz to jako ograniczenie.
Uwaga: według tekstu przy 3–4 odpowiedziach większość sędziów ma robustness poniżej 0,5; losowanie kolejności nie usuwa wszystkich uprzedzeń.

**7. The Coin Flip Judge? Reliability and Bias in LLM-as-a-Judge Evaluation** A. Yagubyan (2026). https://arxiv.org/abs/2606.13685
Co daje: powtarzanie tej samej oceny 50 razy i pomiar zmienności: preferencje parami odwracają się średnio w 13,6% przypadków.
Jak użyć: dla H1 zrób 3–5 powtórzeń i raportuj medianę oraz rozrzut; pojedyncza ocena sędziego to za mało.
Uwaga: według abstraktu 11 powtórzeń trzeba, by większość zgodziła się z referencją z 50 prób w 95% przypadków; to wynik na ich 29 zadaniach.

**8. LLM Evaluators Recognize and Favor Their Own Generations** A. Panickssery, S. R. Bowman, S. Feng (NeurIPS 2024). https://arxiv.org/abs/2404.13076v1
Co daje: związek między rozpoznawaniem własnego tekstu a dawaniem mu wyższej oceny.
Jak użyć: wybierz sędziego z innej rodziny niż generator i sprawdź, czy to nie ten sam checkpoint.
Uwaga: według tekstu 900 porównań od 20 osób pokazało, że różnica jakości według ludzi była mniejsza niż samo-preferencja modeli.

**9. JudgeBench: A Benchmark for Evaluating LLM-Based Judges** S. Tan i in. (ICLR 2025). https://arxiv.org/abs/2410.12784
Co daje: trudne pary odpowiedzi z obiektywną poprawnością (wiedza, rozumowanie, matematyka, kod), gdzie sędziowie wypadają blisko losu.
Jak użyć: zanim zaufasz sędziemu, sprawdź go na parach, w których znasz poprawną odpowiedź; losowy sędzia nie nadaje się do H1.
Uwaga: według abstraktu GPT-4o wypada niewiele lepiej niż zgadywanie; benchmark powstał z trudnych zadań z weryfikowalną odpowiedzią.

## C. Kalibracja, niepewność i raportowanie

**10. How to Correctly Report LLM-as-a-Judge Evaluations** C. Lee i in. (ICML 2026). https://arxiv.org/html/2511.21140v2
Co daje: wzór na korektę obciążenia sędziego (czułość i swoistość z ludzkiej próbki) oraz przedział ufności łączący niepewność testu i kalibracji.
Jak użyć: przy 20–50 odpowiedziach z audytu policz q0/q1 i raportuj skorygowany odsetek, nie surową ocenę sędziego.
Uwaga: korekta wymaga losowej próby kalibracyjnej; przy małej próbce przedział będzie szeroki, co jest uczciwe.

**11. How to Run Statistics over LLM Judges and Trust the Results: Calibrated Inference for Small-Sample AI Evaluation with evalstats** I. Arawjo (2026). https://arxiv.org/html/2609.35815
Co daje: praktyczne zasady analizy: korekcja PPI, przedziały ufności, ostrzeżenie przed ufaniem wysokiej zgodności między sędziami.
Jak użyć: według tekstu minimum 30 ludzkich ocen na warunek; docelowo korelacja sędzia–człowiek ρ² ≥ 0,4 (κ ≈ 0,6), poniżej 0,2 sędzia jest bezużyteczny.
Uwaga: według tekstu wysokie κ/ICC nie gwarantuje poprawnych testów; ryzyko fałszywych trafień może być najgorsze przy zgodności 0,8–0,9.

**12. Bayesian Calibration of Win Rate Estimation with LLM Evaluators** Y. Gao i in. (EMNLP 2024). https://aclanthology.org/2024.emnlp-main.273.pdf
Co daje: korektę win rate sędziego przez bayesowskie modelowanie jego błędów zamiast surowej proporcji wygranych.
Jak użyć: przy porównaniach B vs A i C vs A estymuj win rate na skorygowanej skali; surowa proporcja zawyża lub zaniża różnicę.
Uwaga: według abstraktu potrzebne są ludzkie adnotacje na części danych (lub podobnym zbiorze); bez nich model opiera się na założeniach.

## D. Ludzie: zgodność i projekt oceny

**13. Inter-Coder Agreement for Computational Linguistics** R. Artstein, M. Poesio (2008). https://aclanthology.org/J08-4004.pdf
Co daje: przegląd κ, α i π oraz ich założeń; zalecenie raportowania tablicy zgodności, nie tylko jednej liczby.
Jak użyć: dla audytu człowieka policz Krippendorff α (skala porządkowa) lub κ (binarne), podaj przedział ufności i liczbę oceniających.
Uwaga: powyżej 0,8 to rozsądny próg dla danych, ale interpretacja zależy od zadania; 0,67–0,8 pozwala tylko na ostrożne wnioski.

**14. Best practices for the human evaluation of automatically generated text** C. van der Lee i in. (WMT 2019). https://aclanthology.org/W19-8643.pdf
Co daje: listę kontrolną projektu oceny człowieka: równoważenie kolejności, efekt zmęczenia i uczenia, próba, instrukcja.
Jak użyć: w H1 losuj kolejność warunków w obrębie polecenia i równoważ pozycje; zapisz instrukcję i czas oceny.
Uwaga: to zalecenia metodologiczne, nie gwarancja; przy 20–50 poleceniach wariancja oceniającego może dominować nad różnicą warunków.

## E. Koszt sędziego

**15. Table 3: LLM-as-a-Judge Costs** npj Digital Medicine (2025). https://nature.com/articles/s41746-025-02005-2/tables/3
Co daje: koszt jednej oceny: człowiek 600 s i 50 USD, GPT-4o zero-shot 12 s i 0,03 USD.
Jak użyć: raportuj osobno tokeny, czas i pieniądze; koszt sędziego wliczaj do warunku B/C, ale nie mieszaj z kosztem Gate.
Uwaga: ceny zależą od stawki człowieka i modelu; według tabeli przyjęto stawkę lekarza 300 USD/h, nie stawkę studenta.

**16. The Viability of Crowdsourcing for RAG Evaluation** Gienapp i in. (2025). https://downloads-cf.webis.de/publications/papers/gienapp_2025a.pdf
Co daje: porównanie kosztu i rzetelności ludzkich ocen parami, sędziego LLM i skal punktowych w tym samym zadaniu.
Jak użyć: jako argument, że tania ocena sędziego wymaga walidacji; nie zakładaj, że parami zawsze wygrywa.
Uwaga: według tekstu 47 320 ludzkich ocen kosztowało 3 672,54 USD, a 10 556 ocen GPT-4o 44,70 USD; autorzy znajdują, że ludzkie pary są rzetelne, a automatyczne punktowe mniej.

## F. Protokół H1: A/B/C na 20–50 poleceniach

**1. Warunki.** A = LLM bez Gate (pełny prompt). B = Gate → lokalny handler, gdy potrafi; inaczej LLM. C = Gate → LLM z wybranymi instrukcjami/narzędziami. Ta sama wersja LLM, te same limity tokenów i ten sam prompt bazowy we wszystkich warunkach.

**2. Zbiór.** 50 poleceń walidacyjnych (nie testu), stratowanych po intencjach, każde z krótką rubryką. Przy 20–50 parach przedział ufności jest szeroki: ok. ±14 pp przy n=50 i ±22 pp przy n=20 dla win rate 0,5. To pilot, nie potwierdzenie marginesu 2 pp.

**3. Zaślepienie.** Usuń nazwy warunków i modeli; losuj kolejność odpowiedzi w każdej parze; każdą parę oceń w obu kolejnościach i połącz (odwrócenie = brak zgody, licz jako remis). To ogranicza uprzedzenie pozycji.

**4. Rubryka.** Dla każdej intencji 4–6 binarnych pytań: czy wykonano zadanie; czy wynik poprawny; czy kompletny; czy język/format zgodny; czy nie ma szkody. Overall 1–5 tylko jako opis, nie jako główna metryka. Rubrykę zamroź przed zbiórką.

**5. Skala.** Główna decyzja H1 to para: B vs A i C vs A, z opcją remisu. Punktowa checklista wyjaśnia, dlaczego para wygrała, ale nie zastępuje decyzji.

**6. Sędzia.** Jeden lokalny model instruct, inny niż generator, z zapisaną wersją i licencją; temperatura 0; 3 powtórzenia na parę, mediana/większość; prompt sędziego w repo. Bez listy modeli i nazw warunków w prompcie.

**7. Audyt człowieka.** Co najmniej 20% ocen (min. 30), stratowane po warunkach i parach spornych; wszystkie remisy i wszystkie przypadki, gdzie sędzia zmienił zdanie po zamianie kolejności. Policz zgodność surową i κ/α z 95% CI. Próg: κ ≥ 0,6 → sędzia pomocniczy; κ < 0,6 → raportuj tylko ludzkie oceny i powiedz to wprost.

**8. Niepewność.** Bootstrap po poleceniach (klaster), nie po pojedynczych ocenach; 2000 powtórzeń; raportuj 95% CI różnicy win rate. Dodatkowo test znaków na wynikach per polecenie. Nie raportuj p-value przy n<50 jako dowodu.

**9. Koszt.** Dla każdego warunku: tokeny wejścia/wyjścia, czas do wyniku, koszt Gate, liczba ponowień i koszt sędziego osobno. Podaj medianę i p95, nie tylko średnią.

**10. Raport.** Tabela per polecenie (zwycięzca, wynik, koszt), CI, zgodność sędzia–człowiek, lista rozbieżności. Jedno zdanie wniosku: „H1 potwierdzona / obalona / nierozstrzygnięta” według przedziału, nigdy na podstawie punktowej wygranej.
