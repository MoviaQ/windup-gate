# 17. Prompting vs fine-tuning w klasyfikacji tekstu i projekt promptu baseline'u LLM

Data: 2026-12-08. Uzupełnia `03-intent-data-evaluation.md`, `04-routing-small-models.md` i `06-evaluation-stats-deep.md`.
Wyszukiwanie: `websearch` działał; Firecrawl nie był używany (wymaga klucza API). Wszystkie linki pochodzą z wyników wyszukiwania.
Liczby z prac, których nie czytałem w całości, są oznaczone „według abstraktu” albo „z treści znalezionej w wyszukiwaniu”.

## A. Zero-shot, few-shot i in-context learning

**1. A Survey on In-context Learning** X. Dong i in. (EMNLP 2024; arXiv 2022). https://arxiv.org/abs/2301.00234
Co daje: formalizuje ICL jako uczenie z demonstracji w kontekście i porządkuje techniki: strategie treningu, dobór i kolejność przykładów, funkcje scoringu.
Jak użyć: traktuj ICL jako zestaw decyzji projektowych (szablon, dobór przykładów, kolejność, scoring), a nie jedną metodę; każdą decyzję zapisz w wersji promptu.
Uwaga: według abstraktu sam mechanizm ICL pozostaje niejasny, a wydajność jest wrażliwa na szablon i kolejność; przegląd nie daje przepisu gwarantującego dobry prompt.

**2. Rethinking the Role of Demonstrations: What Makes In-Context Learning Work?** S. Min i in. (EMNLP 2022). https://arxiv.org/abs/2202.12837
Co daje: podmiana poprawnych etykiet w demonstracjach na losowe pogarsza wynik tylko o 0–5 pp (według abstraktu); kluczowe są przestrzeń etykiet, rozkład wejść i format.
Jak użyć: nie zakładaj, że przykłady „nauczą” mapowania wejście→etykieta; testuj osobno wpływ formatu, doboru i liczby przykładów.
Uwaga: badanie obejmuje tylko klasyfikację i wielokrotny wybór (26 zbiorów, 12 modeli do GPT-3); nie mówi, ile z tego zostaje przy 5 klasach po polsku.

**3. Fantastically Ordered Prompts and Where to Find Them** Y. Lu i in. (ACL 2022). https://arxiv.org/abs/2104.08786
Co daje: przy 4 przykładach few-shot kolejność może zdecydować o wyniku od losowego zgadywania do poziomu bliskiego SOTA (według abstraktu); dobra permutacja nie przenosi się na inny model.
Jak użyć: przy k=4 zrób wszystkie 24 permutacje na małej próbce walidacyjnej albo wybierz kolejność metodą entropijną; wybraną kolejność zamroź i zapisz.
Uwaga: eksperymenty na GPT-2/GPT-3 i 11 zadaniach angielskich; przy większym k liczba permutacji wybucha, więc to nie skaluje się bezpośrednio.

**4. Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design** M. Sclar i in. (ICLR 2024). https://arxiv.org/abs/2310.11324
Co daje: samo formatowanie promptu daje różnice do 76 pp (LLaMA-2-13B) i medianę 7,5 pp rozrzutu (według abstraktu); czułość nie znika przy większym modelu, dostrajaniu instrukcji ani większej liczbie przykładów.
Jak użyć: raportuj przedział po 10–20 wariantach formatu (ich metoda FormatSpread), nie jedną liczbę; przy porównaniu modeli nie używaj jednej arbitralnej formatki.
Uwaga: autorzy zaznaczają, że pojedyncza formatka może wystarczyć do wdrożenia systemu, ale nie do porównania modeli; to pomiar czułości, nie ranking.

## B. Etykiety, verbalizery i kolejność

**5. Primacy Effect of ChatGPT** Y. Wang i in. (EMNLP 2023). https://arxiv.org/abs/2310.13206
Co daje: po losowym przetasowaniu etykiet ChatGPT zmienia predykcję na 85–89% instancji trzech zbiorów relacji i 35,7% Banking77 (z treści znalezionej w wyszukiwaniu); preferuje etykiety z wcześniejszych pozycji.
Jak użyć: losowo permutuj kolejność etykiet per przykład albo raportuj spread między porządkami; nie ufaj jednemu porządkowi.
Uwaga: GPT-3.5, głównie angielski; według autorów CoT nie usunął tego efektu.

**6. Large Language Models Are Not Robust Multiple Choice Selectors** C. Zheng i in. (ICLR 2024). https://arxiv.org/abs/2309.03882
Co daje: na 20 modelach i 3 benchmarkach bias wyboru pochodzi głównie z token bias (A/B/C/D), nie z pozycji; przeniesienie poprawnej odpowiedzi na D obniżyło GPT-3.5 o 6,3 pp, a na A podniosło LLaMA-30B o 15,2 pp (z treści znalezionej w wyszukiwaniu).
Jak użyć: unikaj identyfikatorów A/B/C/D na rzecz nazw klas albo użyj ich metody PriDe (permutacja i odjęcie prioru).
Uwaga: to MCQ po angielsku; przy klasyfikacji z nazwami klas problem może wyglądać inaczej, więc zmierz go u siebie.

**7. Are LLMs Positionally Consistent Ordinal Classifiers? A Systematic Evaluation** Y. Wang, Z. Zhou, M. Liu, G. Shi (2026). https://arxiv.org/abs/2608.08869
Co daje: 10 modeli frontier i trzy źródła biasu: kolejność etykiet, kolejność demonstracji i ich umiejscowienie; każdy model był wrażliwy na wszystkie trzy (według abstraktu).
Jak użyć: przy etykietach uporządkowanych testuj odwrócenie i permutacje, a obok accuracy raportuj flip rate (PFR) między równoważnymi wariantami.
Uwaga: bardzo świeży preprint (2026); liczby według abstraktu; zadanie porządkowe, nie nasze 5 klas.

**8. Label Words are Anchors: An Information Flow Perspective for Understanding In-Context Learning** L. Wang i in. (EMNLP 2023). https://arxiv.org/abs/2305.14160
Co daje: słowa etykiet w demonstracjach działają jak kotwice: zbierają informację w płytkich warstwach i są źródłem decyzji w głębokich; ich izolacja w pierwszych warstwach psuje wynik.
Jak użyć: traktuj brzmienie verbalizera („kod”, „napisz kod”, „pomoc z kodem”) jako realny parametr i zapisuj je w wersji promptu.
Uwaga: analiza mechanistyczna na GPT2-XL i GPT-J; nie dowodzi, jak duży efekt będzie na dużym modelu instruct.

**9. Inference and Verbalization Functions During In-Context Learning** J. Tao, X. Chen, N. F. Liu (Findings EMNLP 2024). https://arxiv.org/abs/2410.09349
Co daje: rozdziela funkcję wnioskowania (rozwiązanie zadania) od funkcji werbalizacji (mapowanie na przestrzeń etykiet); wnioskowanie jest niezmiennicze na przemapowanie etykiet.
Jak użyć: dobieraj verbalizer osobno od treści zadania; jeśli wynik psuje się po zmianie nazw etykiet, to problem werbalizacji, nie rozumienia.
Uwaga: eksperymenty na modelach open-source 7B–70B; to analiza mechanizmów, nie gotowy przepis na prompt.

## C. Chain-of-thought w klasyfikacji

**10. Chain-of-Thought Prompting Elicits Reasoning in Large Language Models** J. Wei i in. (NeurIPS 2022). https://arxiv.org/abs/2201.11903
Co daje: CoT pomaga w arytmetyce, rozumowaniu zdroworozsądkowym i symbolicznym, ale zysk zależy od skali; według abstraktu i treści dopiero przy ~100B parametrów, a małe modele produkują „płynne, ale nielogiczne” łańcuchy.
Jak użyć: w klasyfikacji intencji nie dodawaj CoT domyślnie; jeśli testujesz, porównaj z odpowiedzią bezpośrednią na tym samym modelu i raportuj także tokeny oraz czas.
Uwaga: to nie praca o klasyfikacji; wniosek „CoT szkodzi klasyfikacji” byłby ekstrapolacją.

**11. The Prompt Report: A Systematic Survey of Prompting Techniques** S. Schulhoff i in. (2024). https://arxiv.org/abs/2406.06608
Co daje: taksonomia 58 technik tekstowych i słownik pojęć; w ich małym eksperymencie na MMLU zero-shot-CoT wypadł gorzej niż zero-shot, a few-shot-CoT najlepiej (z treści znalezionej w wyszukiwaniu).
Jak użyć: używaj jako słownika i checklisty wariantów promptu (system, instrukcja, exemplars, format odpowiedzi), zanim zaczniesz zgadywać.
Uwaga: benchmark to MMLU i GPT-3.5; autorzy wprost piszą, że nie twierdzą, iż techniki są zweryfikowane, i że wyniki mogą się nie przenosić.

## D. Promptowanie vs dostrajanie

**12. How Many Data Points is a Prompt Worth?** T. Le Scao, A. Rush (NAACL 2021). https://arxiv.org/abs/2103.08493
Co daje: prompt + dostrajanie bije klasyczną głowicę przy tym samym budżecie danych, średnio o „setki punktów danych” (według abstraktu), np. ~3500 na MNLI.
Jak użyć: porównuj promptowaną głowicę z klasyczną w funkcji n, nie jedną liczbą; to wzorzec rzetelnego porównania, a nie obietnica, że prompt zawsze wygrywa.
Uwaga: to dostrajanie z promptem, nie zero-shot LLM; zadania angielskie, model RoBERTa.

**13. Cutting Down on Prompts and Parameters: Simple Few-Shot Learning with Language Models** R. Logan i in. (Findings ACL 2022). https://doi.org/10.18653/v1/2022.findings-acl.222
Co daje: dostrojenie w few-shot zmniejsza potrzebę prompt engineeringu; „null prompt” bez szablonu i przykładów wypada konkurencyjnie wobec ręcznie strojonych promptów; dostrojenie samych biasów wystarcza (0,1% parametrów, według abstraktu).
Jak użyć: jeśli baseline LLM ma być uczciwy, porównaj promptowany model z dostrojonym na tych samych danych; inaczej przypiszesz promptowi to, co zrobił trening.
Uwaga: RoBERTa-large, zadania angielskie; nie mówi, co będzie z polskim Bielikiem.

**14. When Do Prompting and Prefix-Tuning Work? A Theory of Capabilities and Limitations** (2024). https://arxiv.org/html/2310.19698
Co daje: teoria: prompting i prefix-tuning wywołują umiejętności już obecne w modelu, ale nie potrafią nauczyć zupełnie nowego zadania wymagającego nowych wzorców uwagi; są mniej wyraziste niż pełny fine-tuning.
Jak użyć: jako uzasadnienie, czemu przy nowej domenie i nowych klasach dostrojenie może mieć przewagę, a przy prostym przemapowaniu etykiet prompt może wystarczyć.
Uwaga: analiza teoretyczna, nie eksperyment na naszym zadaniu; granica „co jest nowe” zależy od modelu.

**15. Revisiting Automated Prompting: Are We Actually Doing Better?** Y. Zhou i in. (ACL 2023 Short). https://aclanthology.org/2023.acl-short.155/
Co daje: ręczny prompt wygrał w 13 z 24 ustawień; automatyczne promptowanie bywa katastrofalnie gorsze i ma wysoką wariancję; fine-tuning jest silnym baseline'em przy K≥100 (z treści znalezionej w wyszukiwaniu).
Jak użyć: nie przepłacaj za automatyczne optymalizatory przy małym n; raportuj wariancję między promptami i zawsze porównuj z ręcznym promptem.
Uwaga: RoBERTa-large i 6 zadań, nie tryb zero-shot LLM.

**16. Prompt Engineering or Fine-Tuning: An Empirical Assessment of LLMs for Code** (MSR 2025). https://doi.org/10.1109/msr66628.2025.00082
Co daje: GPT-4 z promptowaniem nie bije konsekwentnie 17 dostrojonych modeli; w generowaniu kodu dostrojone modele wygrywają o 28,3 pp na MBPP (według abstraktu).
Jak użyć: traktuj to jako ostrzeżenie, że „duży LLM + prompt” nie jest automatycznie górną granicą; baseline musi być uczciwy w obie strony.
Uwaga: zadania kodowe, nie klasyfikacja intencji; przenosimy zasadę, nie liczby.

## E. Wariancja między przebiegami i promptami

**17. Non-Determinism of "Deterministic" LLM Settings in Hosted Environments** (Eval4NLP 2025). https://aclanthology.org/2025.eval4nlp-1.12/
Co daje: 5 LLM, 8 zadań, 10 przebiegów przy temperature 0 i stałym seedzie: wahania accuracy do 15 pp, a różnica best–worst do 70 pp (według abstraktu).
Jak użyć: nie zakładaj, że temperature 0 daje jedną liczbę; zrób N≥5 przebiegów i podaj medianę, min/max albo współczynnik zgodności (TAR@N).
Uwaga: konfiguracje API z 2024; wartość zależy od dostawcy i sprzętu, ale zjawisko potwierdzają nowsze prace.

**18. Quantifying non-deterministic drift in large language models** C. Nicholson (2026). https://arxiv.org/abs/2601.19934
Co daje: przy T=0 powtórki różniły się w ~24% przypadków (gpt-4o-mini) i ~9% (LLaMA-3.1-8B); przy T=0,7 prawie każdy przebieg był inny (według abstraktu).
Jak użyć: raportuj temperaturę i liczbę powtórzeń, a przy klasyfikacji porównuj zgodność sparsowanych etykiet (TARa), nie surowych stringów.
Uwaga: preprint 2026, dwa modele, zadania generacyjne; dla krótkich etykiet rozrzut będzie mniejszy, ale nie zerowy.

## F. Konkret: zamrożony prompt baseline'u LLM dla H1

To lista kontrolna, nie literatura:

1. **Model**: zapisz nazwę, checkpoint/wersję, kwantyzację, licencję i źródło wag. Bez tego prompt nie jest powtarzalny.
2. **Prompt**: system + instrukcja + definicje klas + lista etykiet w ustalonej kolejności + format odpowiedzi (jedna etykieta, bez uzasadnienia) + k przykładów (jeśli few-shot) z ustalonego foldu treningowego, w ustalonej kolejności.
3. **Zamrożenie**: przed zobaczeniem testu zapisz SHA-256 tekstu promptu, datę, autora, źródło przykładów (ID), kolejność etykiet, k, temperaturę, max_tokens, seed i wersję parsera.
4. **Warianty na walidacji**: 10–20 semantycznie równoważnych formatów (separatory, kolejność etykiet, nazwy etykiet, k); raportuj min/medianę/max, nie najlepszy wariant.
5. **Wariancja**: N≥5 przebiegów na tym samym prompcie; podaj odsetek zmienionych predykcji i przedział bootstrapowy. Osobno licz wariancję między promptami, osobno między przebiegami.
6. **Koszt**: licz tokeny wejścia (few-shot to większy prompt) i wyjścia, czas oraz pieniądze; raportuj osobno, tak jak w `00-synthesis.md`.
7. **Porównanie z Gate**: to samo zadanie i te same przykłady w obu ramionach; Gate nie dostaje promptu LLM, a LLM nie dostaje predykcji Gate.
8. **Zmiana po teście**: każda zmiana promptu to nowa wersja i nowy test; nie „poprawiaj” go po zobaczeniu wyników.

## G. Czego to nie rozstrzyga

- Czy few-shot pomaga przy 150 przykładach i 5 klasach po polsku: nie wiadomo; to zależy od modelu i domeny, trzeba zmierzyć.
- Czy CoT pomoże przy niejednoznacznych intencjach (`other`, wiele intencji): możliwe, ale kosztuje tokeny; testuj warunkowo, nie domyślnie.
- Czy promptowany mały LLM dogoni dostrojony TF-IDF: przy ~100–200 etykiet to region break-even (patrz `04`), więc różnica może być w szumie.
