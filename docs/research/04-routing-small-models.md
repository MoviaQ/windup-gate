# 04. Routing LLM, kaskady i małe modele

## Po co ten plik

WindUp Gate zakłada, że mały klasyfikator może przejąć część decyzji przed LLM.
To dokładnie problem *routing* i *cascades* w literaturze o LLM. Ten plik zbiera,
co tam zmierzono i czego nasz projekt jeszcze nie mierzy.

## Pojęcia

- **Router**: model/reguła, która wybiera, który wykonawca obsłuży zapytanie.
- **Kaskada**: najpierw tani model, potem droższy, jeśli tani nie wystarczy.
- **Cost-quality tradeoff**: nie ma sensu mówić „taniej” bez „przy jakiej
  jakości”. Routing ocenia się krzywą, nie jedną liczbą.
- **Router overhead**: własny koszt routera (czas, tokeny, błędy). Musi być
  wliczony w bilans.
- **Escalation**: decyzja „oddać dalej” po nieudanej próbie lokalnej.

## Papiery

### 1. FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance
L. Chen, M. Zaharia, J. Zou, arXiv 2305.05176 (2023).
Link: https://arxiv.org/abs/2305.05176
- Co daje: kaskada LLM: tani model najpierw, droższy gdy trzeba; według
  abstraktu do 98% obniżki kosztu przy zachowaniu jakości najlepszego modelu
  w ich eksperymentach.
- Dla nas: wzorzec pytania, które Gate powinien kiedyś zadać: „czy tani wykonawca
  wystarczy?”. Liczby z paperu nie przenoszą się automatycznie na nasze zadania.
- Ostrożnie: to inne modele, inne dane i komercyjne API.

### 2. RouteLLM: Learning to Route LLMs with Preference Data
I. Ong i in., arXiv 2406.18665 (ICLR 2025).
Link: https://arxiv.org/abs/2406.18665
- Co daje: router uczący się z danych preferencji między silnym i słabym modelem;
  według abstraktu deklaruje ponad 2x oszczędności przy zachowaniu jakości na
  ich testach.
- Dla nas: najbliższy formalnie wzorzec. Pokazuje też, że router to osobny model
  z własną oceną, a nie „darmowa” warstwa.
- Ostrożnie: wymaga par (zapytanie, który model lepszy), których my nie mamy.

### 3. Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing
D. Ding i in., ICLR 2024, arXiv 2404.14618.
Link: https://arxiv.org/abs/2404.14618
- Co daje: kierowanie łatwych zapytań do małego modelu, trudnych do dużego;
  dynamiczne kręcenie kompromisem jakość/koszt.
- Dla nas: pokazuje, że „łatwe” musi być zdefiniowane przez jakość odpowiedzi,
  a nie przez pewność routera. Wysoka pewność może być błędna.

### 4. Doing More with Less: A Survey on Routing Strategies for Resource Optimisation in LLM-Based Systems
C. Varangot-Reille i in., arXiv 2502.00409 (JAIR 2026).
Link: https://arxiv.org/abs/2502.00409
- Co daje: porządkuje routing jako problem wydajność–koszt, z rodzinami metod.
- Dla nas: mapa pojęć i punkt wyjścia do własnego eksperymentu.

### 5. Small Language Models: Survey, Measurements, and Insights
Z. Lu i in., arXiv 2409.15790.
Link: https://arxiv.org/abs/2409.15790
- Co daje: przegląd 70 otwartych modeli 100M–5B, ich możliwości i kosztów.
- Dla nas: przypomina, że „duży LLM” nie jest jedynym wykonawcą. Czasem lokalny
  mały model plus Gate to lepszy kompromis niż samo Gate.

### 6. A Survey of Small Language Models
arXiv 2410.20011.
Link: https://arxiv.org/abs/2410.20011
- Co daje: uzupełniający przegląd metod treningu i zastosowań SLM.
- Dla nas: kontekst przy wyborze modelu do przyszłego baseline'u.

### 7. Knowledge Distillation: A Survey
J. Gou i in., arXiv 2006.05525 (IJCV 2021).
Link: https://arxiv.org/abs/2006.05525
- Co daje: taksonomia dystylacji: logity, cechy, relacje, online/offline.
- Dla nas: jeśli kiedyś użyjemy LLM jako „nauczyciela” etykiet dla małego
  klasyfikatora, to jest to teoria, ale też lista pułapek (teacher errors,
  distribution mismatch).
- Ostrożnie: nie zakładaj, że mały uczeń dogoni nauczyciela w OOD.

### 8. Dynamic Model Routing and Cascading for Efficient LLM Inference: A Survey
arXiv 2603.04445 (2026).
Link: https://arxiv.org/abs/2603.04445
- Co daje: najnowszy przegląd routingu i kaskad, z metrykami kosztu jakości.
- Dla nas: aktualniejsza mapa niż pojedyncze prace; czytaj krytycznie, bo to
  świeży preprint z 2026.

### 9. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena
L. Zheng i in., NeurIPS 2023 Datasets & Benchmarks, arXiv 2306.05685.
Link: https://arxiv.org/abs/2306.05685
- Co daje: silny LLM może oceniać odpowiedzi z dobrą zgodnością z ludźmi, ale ma
  znane uprzedzenia: pozycji, długości i faworyzowania własnego stylu.
- Dla nas: jeśli minimalny baseline ma oceniać tłumaczenie/streszczenie, sędzia
  LLM może być tylko wstępnym filtrem. Audytuj próbkę ludziem, randomizuj
  kolejność odpowiedzi, używaj rubryki i zapisuj wersję sędziego.
- Ostrożnie: sędzia to kolejny model z błędami; przy 20–50 przykładach jego
  szum jest duży.

### 10. Text Classification in the LLM Era -- Where Do We Stand?
arXiv 2502.11830 (2025).
Link: https://arxiv.org/abs/2502.11830
- Co daje: 32 zbiory w 8 językach; porównanie zero-shot LLM, few-shot fine-tuningu,
  klasyfikatorów z danych syntetycznych i z pełnych ludzkich etykiet. Zero-shot
  wygrywa głównie na sentymencie; poza tym etykietowane dane wciąż wygrywają,
  a syntetyczne dane od wielu LLM bywają lepsze niż zero-shot. Różnice między
  językami są duże.
- Dla nas: wspiera tezę „dane > model” i ostrzega, że wyników z angielskiego nie
  wolno przenosić na polski bez pomiaru.

### 11. Fine-Tuned 'Small' LLMs (Still) Significantly Outperform Zero-Shot Generative AI Models in Text Classification
arXiv 2406.08660 (2024).
Link: https://arxiv.org/abs/2406.08660
- Co daje: dostrojone mniejsze modele wygrywają z zero-shot dużymi w ich zadaniach.
- Dla nas: nie zakładaj z góry, że LLM jest lepszym klasyfikatorem intencji.
  Baseline LLM ma sens jako pomiar, nie jako założona wygrana.

### 12. Comparing Specialised Small and General Large Language Models on Text Classification: 100 Labelled Samples to Achieve Break-Even Performance
EMNLP 2025.
Link: https://doi.org/10.18653/v1/2025.emnlp-main.9
- Co daje: średnio ok. 100 etykiet wystarcza, by wyspecjalizowany mały model
  dogonił ogólny duży; po uwzględnieniu wariancji potrzeba 100–200% więcej;
  większy model nie zawsze jest lepszy.
- Dla nas: przy naszych 150 przykładach treningowych jesteśmy właśnie w tym
  regionie. To wzmacnia sens małego Gate, ale też pokazuje, że różnice mogą być
  w granicach wariancji.

### 13. Cost-Aware Model Selection for Text Classification
arXiv 2602.06370 (2026).
Link: https://arxiv.org/abs/2602.06370
- Co daje: porównanie promptowanych LLM i dostrojonych encoderów po jakości,
  opóźnieniu i koszcie; dostrojone encodery wypadają konkurencyjnie przy
  1–2 rzędy wielkości niższym koszcie w ich eksperymentach.
- Dla nas: koszt jest częścią metryki od początku. Gate ma sens tylko jako tania
  warstwa, nie jako drogi router.

## Co to znaczy dla WindUp Gate

1. **Gate jest routerem, ale nie ma drugiego końca.** Bez wykonawcy nie da się
   zmierzyć, czy routing pomaga. To najważniejsza luka koncepcyjna.
2. **Metryka projektu powinna być jakością końcową i kosztem, nie macro-F1.**
   Macro-F1 mówi, czy klasyfikator intencji działa; nie mówi, czy Gate zarabia
   swój koszt.
3. **Koszt Gate też się liczy.** WG-011 zmierzyło predykcję intencji: p50
   0,36 ms, p95 0,84 ms. Detektor języka to inna skala: zimne pierwsze wywołanie
   2158 ms, wagi 67,9 MB, RSS procesu 109,6 MB. Osobno encoder MiniLM z WG-013
   waży 479,7 MB i ładuje się 2137 ms. Jeśli Gate ma oszczędzać, nie może sam być
   droższy niż oszczędność.
4. **Błąd routingu ma podwójny koszt**: stracony czas Gate + ponowienie u dużego
   modelu. Oceniaj razem.
5. **Pewność routera nie jest pewnością odpowiedzi.** RouteLLM/Hybrid pokazują,
   że trzeba porównywać z faktyczną jakością wyjścia, nie z samym score.

## Minimalny baseline, który dałby odpowiedź

Bez kupowania API, z lokalnym modelem:

1. Wybierz jeden lokalny model instruct (np. z rodziny Bielik 1.5B–11B albo
   inny mały model, który mieści się w RAM). Zapisz wersję i licencję.
2. Weź 20–50 poleceń walidacyjnych (nie testu) i zdefiniuj rubricę sukcesu:
   dla `detect_language` poprawna etykieta języka; dla `translate`/`summarize`
   czy wynik spełnia zadanie (człowiek albo LLM-jako-sędzia z audytem);
   dla `code_help` czy odpowiedź jest sensowna. Jeśli używasz sędziego LLM,
   zapisz jego wersję i sprawdź ręcznie co najmniej 20% ocen.
3. Porównaj trzy warunki:
   - A: LLM bez Gate, pełny prompt.
   - B: Gate → lokalny handler, gdy potrafi; inaczej LLM.
   - C: Gate → LLM z wybranymi instrukcjami/narzędziami.
4. Mierz: jakość, tokeny wejścia/wyjścia, czas do wyniku, koszt Gate, liczbę
   ponowień. Wynik podaj jako krzywą, nie jedną tabelkę.
5. Uczciwie zapisz, kiedy Gate przegrywa.

To nie musi być duży eksperyment. Wystarczy, żeby sprawdzić, czy hipoteza jest
w ogóle testowalna na tym sprzęcie.

## Granice zaufania (bezpieczeństwo i prywatność)

To nie jest pełny audyt, tylko lista rzeczy, które trzeba ustalić **zanim** Gate
zacznie cokolwiek wysyłać dalej albo wykonywać narzędzia.

- **Tekst użytkownika jest niezaufany.** `Request.text` i `target_text` mogą
  zawierać instrukcje dla modelu (indirect prompt injection). W LLM wstawiaj je
  jako dane w jasnych delimiterach, nie jako instrukcje systemowe.
- **Selekcja narzędzi też jest celem ataku.** Praca o ToolHijacker pokazuje
  manipulację wyborem narzędzia przez wstrzyknięty tekst:
  https://www.ndss-symposium.org/wp-content/uploads/2026-s675-paper.pdf
- **Zasada najmniejszych uprawnień.** Wybór narzędzia nie może być pozwoleniem na
  jego wykonanie. Argumenty waliduj schematem (Zod/Pydantic), trzymaj allowlistę,
  a akcje niszczące wymagają potwierdzenia człowieka.
- **PII i logi.** Nie loguj surowego tekstu żądania ani `target_text`, jeśli może
  zawierać dane osobowe. Loguj ID, trasę, score, wersję modelu, czas i wynik
  walidacji; treść tylko wtedy, gdy jest potrzebna do debugowania i z retencją.
- **Granica wysyłki.** Jeśli Gate ma kierować do zewnętrznego LLM, zapisz, które
  pola wolno wysłać i które trzeba zredagować. To decyzja Macieja, nie domyślna.
- **Dostawcy i wagi.** Wagi i pakiety tylko z zaufanych źródeł; weryfikuj hash
  (język już ma SHA-256). Nie wczytuj cudzych pickle.
- **Monitoring dryfu.** Śledź rozkład score, udział `fallback`, udział `other`
  i języków w czasie; nagła zmiana to sygnał nowych danych albo regresji.
  Nie trzeba od razu biblioteki: wystarczą okresowe statystyki i próg.
- **Kontekst prawny.** To projekt edukacyjny; przy realnych danych dochodzą
  RODO i zasady udostępniania danych. Poza zakresem tego researchu.

## Pytania otwarte

- Czy Gate ma być routerem do jednego LLM, czy do zestawu wykonawców?
- Czy mierzysz oszczędność tokenów, czasu, pieniędzy, czy energii? To różne cele.
- Czy lokalny handler języka ma sens, jeśli zimny start detektora to ~2,2 s
  i ~110 MB RSS (WG-011)? To zależy od tego, jak często trafia się `detect_language`.
