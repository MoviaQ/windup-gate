# WindUp Gate — karty zadań

Wymagania dla wykonawcy, który nie zna wcześniejszej rozmowy. Statusy i właściciele
są wyłącznie w [KANBAN.md](../KANBAN.md). Ten plik opisuje zakres, nie rezerwuje pracy.
Kontekst systemu: [project-scope.md](project-scope.md). Kontrakt istniejącego kodu:
[opencode-handoff.md](opencode-handoff.md#kontrakt-istniejącego-kodu).

## Wspólny sposób odbioru

1. Przejmij jedno wolne zadanie i zarezerwuj wymienione pliki w tablicy.
2. Zaimplementuj jego wymagania bez dodawania funkcji z późniejszych kart.
3. Dla zmian kodu dodaj testy zachowania, w tym błędów. Uruchom sprawdzenia z
   [AGENTS.md](../AGENTS.md). Testy aplikacji to co innego niż końcowa ocena modelu.
4. Zapisz wyniki i ograniczenia. Zaktualizuj instrukcje, jeżeli zmieniło się użycie.
5. Dopisz dowód w tablicy; przy niepełnym odbiorze użyj „Przegląd”, nie „Gotowe”.

Nie nadpisuj `models/intent.joblib`, wag detektora ani cudzych zmian.
Eksperymenty zapisuj pod nowymi nazwami. Nie uruchamiaj `evaluate --split test`
przy rutynowej pracy. Dla samych zmian dokumentacji sprawdź treść i linki;
pełny trening ani ponowna ocena modelu nie są potrzebne.

## WG-007 — baseline regułowy

**Po co:** sprawdzić, czy mały model daje przewagę nad prostym rozpoznawaniem słów
kluczowych. Wynik może pokazać, że dla części zadań reguły wystarczą.

**Wejście:** obecne pięć etykiet, taksonomia, `data/demo/train.jsonl`, walidacja oraz
istniejący `evaluate()`. Nie czytaj treści końcowego testu do projektowania reguł.

**Pliki:** nowy `src/windup_gate/baselines.py`, `src/windup_gate/evaluation.py`,
nowe `tests/test_baselines.py`, odpowiednie testy raportu w `tests/test_pipeline.py`,
nowy raport `reports/rule-baseline-validation.md` i odpowiadający JSON.
Nie zmieniaj `Gate`, `Policy`, taksonomii, danych demo ani trenowania modelu.

**Wymagania:**

1. Dodaj deterministyczną klasyfikację regułową tekstu do jednej z obecnych etykiet.
   Opisz reguły: normalizację, granice słów, kolejność/konflikty i negację.
   Opieraj pierwszą wersję na taksonomii i `train`, nie na ID konkretnych rekordów.
2. Pusty lub nierozpoznany tekst daje `other`. Konflikt wskazujący kilka zadań
   również daje `other`. Uwzględnij jawne przypadki typu „nie tłumacz” i
   „przetłumacz i streść”; nie obiecuj pełnego rozumienia polskiej negacji.
3. Zwracaj etykietę i identyfikatory dopasowanych reguł, przydatne do analizy błędów.
   Nie wymyślaj prawdopodobieństwa `1.0` dla dopasowania słowa. To reguły, nie
   skalibrowany model. Wystarczy mały własny typ wyniku; nie zmieniaj `Prediction`.
4. Rozszerz raport `evaluate()` o pole `baselines` z częścią `keyword`.
   Zachowaj obecne pola i ich znaczenie oraz dotychczasowe argumenty CLI.
5. W części regułowej zapisz wersję reguł, accuracy, macro-F1, metryki klas,
   macierz pomyłek i błędy z dopasowaniami. Użyj tych samych rekordów i kolejności
   etykiet co dla modelu. Istniejący baseline najczęstszej klasy nadal pochodzi z `train`.
6. Dla reguł pokaż także udział wyników innych niż `other` oraz ich poprawność;
   nazwij je np. `non_other_coverage` i `non_other_accuracy`. Przy zerowej liczbie
   takich wyników poprawność to `null`. Wyjaśnij, że to nie to samo co przyjęcie
   wyniku modelu przez progi ani wykonanie zadania.
7. Uruchom porównanie na `validation` bez zmiany istniejących wag. Raport ma
   wymieniać źródła danych, fingerprint, wersje i ograniczenia. Nie wymagamy,
   żeby model lub reguły „wygrały”.

**Odbiór:** testy obejmują pojedyncze intencje, nieznany tekst, konflikt, negację,
wielkość liter/granice słów, deterministyczność oraz poprawne pola raportu, w tym
brak zaakceptowanych wyników. Dotychczasowy routing i raport nadal działają.
Raport porównuje trzy metody: model, najczęstsza klasa, reguły; nie przedstawia
walidacji syntetycznej jako skuteczności na rzeczywistych wiadomościach.

**Zakończenie:** link do nowego raportu i wynik sprawdzeń w tablicy.
Jeżeli po obejrzeniu walidacji zmienisz reguły, opisz to jako dobór na walidacji;
nie przedstawiaj kolejnego wyniku jako niezależnej oceny końcowej.

## WG-008 — rozbudowa danych i przegląd etykiet

**Po co:** obecny model uczy się na 60 syntetycznych przykładach. Kolejne
architektury nie zastąpią reprezentatywnych danych i poprawnych etykiet.

**Wejście:** taksonomia v1 i karta danych. Rzeczywiste wiadomości użytkownika
nie zostały jeszcze dostarczone. Nie korzystaj z prywatnych danych repo detektora.

**Pliki:** nowe `data/curated/`, aktualizacja `docs/dataset-card.md`,
nowy `docs/data-review.md`. Publiczne dane mają być neutralne i pozbawione
danych prywatnych. Prywatny zbiór, jeżeli powstanie, zostaje w `data/private/`.
Nie zmieniaj demo, `LABELS`, walidatora, modelu ani polityki przy okazji.

**Wymagania:**

1. Przygotuj dodatkowy zbiór w obecnym formacie. Każdy wiersz JSONL ma niepuste
   `id`, `text`, `label`, `group_id`, `source`. Pliki to `train.jsonl`,
   `validation.jsonl`, `test.jsonl`. Każdy podział zawiera wszystkie pięć klas.
2. Cel pierwszego zestawu: minimum 50 przykładów na klasę, czyli 250 łącznie.
   To rozmiar ćwiczenia, nie dowód wystarczającej reprezentatywności. Jeśli brak
   rzeczywistych danych, przygotuj jawnie syntetyczny zestaw i checklistę przeglądu
   dla Macieja. Nazwa katalogu `curated` nie oznacza automatycznie danych realnych
   ani sprawdzonych przez człowieka.
3. Rozszerz różnorodność sformułowań i długości. Uwzględnij pytania, literówki,
   negacje, zadania złożone, nieobsługiwane i zależne od historii. Etykietuj zgodnie
   z taksonomią, nie zgodnie z tym, co obecny model potrafi odgadnąć.
4. Grupuj parafrazy, warianty i rodziny szablonów przed podziałem. Warianty
   istniejących przykładów nie mogą trafić do innego podziału niż ich pierwowzory.
   Nie kopiuj demo do nowego zbioru; opisz ewentualne powiązania między zbiorami.
5. Ustal odtwarzalny podział grupami, orientacyjnie 60/20/20, z zapisanym seedem
   i rzeczywistymi liczebnościami. Zamroź podziały przed eksperymentami.
   Późniejsze dopisywanie danych wymaga nowej wersji zbioru.
6. Karta danych podaje autorstwo, sposób powstania, źródła i warunki użycia,
   liczebności, język poleceń, grupowanie, seed oraz fingerprinty. Przegląd człowieka
   oznacz jako oczekujący, dopóki rzeczywiście nie nastąpi.
7. W `docs/data-review.md` zapisz pytania o niejednoznaczne etykiety i instrukcję
   przeglądu. Nie zmieniaj definicji klas, żeby usunąć błędy modelu. Jeżeli potrzebna
   jest zmiana taksonomii, opisz propozycję i zależności jako osobne zadanie.
8. Uruchom istniejący `load_splits()` do kontroli struktury, duplikatów i grup.
   Nie trenuj automatycznie następnego modelu ani nie oceniaj końcowego testu.

**Odbiór:** poprawny format, komplet klas w podziałach, brak przeciekających grup,
udokumentowane pochodzenie i ograniczenia oraz lista przeglądu. Zbiór syntetyczny
może zakończyć zadanie przygotowania danych, ale nie usuwa blokady „brak danych realnych”.
Przy brakującym przeglądzie zaznacz to w dowodzie; nie deklaruj gotowości do
wiarygodnej oceny rzeczywistych zastosowań.

## WG-009 — jak działa nasz klasyfikator

**Po co:** dać Maciejowi materiał do nauki oparty na działającym kodzie projektu.

**Pliki:** nowy `docs/learning-notes.md`, link z README. Forma: Markdown
z krótkimi uruchamialnymi przykładami; Jupyter i nowe zależności nie są potrzebne.
Nie zmieniaj modelu, danych, progów ani CLI.

**Treść i odbiór:**

- Wyjaśnij na jednym polskim poleceniu: tekst -> tokeny -> unigramy/bigramy ->
  wektor TF-IDF -> wagi regresji -> score klas -> margin -> decyzja polityki.
- Wyjaśnij, co jest wyuczone, co jest ręczną regułą, co jest zapisane w joblib
  oraz czym różnią się `fit`, `predict` i `predict_proba`.
- Pokaż odczyt słownika przez krok `tfidf` oraz wag przez krok `classifier`
  istniejącego pipeline. Nie zgaduj indeksu klasy: korzystaj z `classes_`.
  Zaznacz, że waga cechy nie jest pełnym wyjaśnieniem znaczenia zdania.
- Pokaż obcy dla słownika tekst i błędną pewną predykcję z istniejącego raportu
  walidacyjnego. Wyjaśnij brak kalibracji oraz różnicę między accuracy,
  macro-F1, coverage i poprawnością przyjętych predykcji.
- Wyjaśnij podział train/validation/test, przeuczenie i przeciek parafraz.
  Nie otwieraj końcowego testu w celu przygotowania przykładów.
- Porównaj klasyfikator intencji z osobnym detektorem języka i z LLM:
  różne zadania, różne wyjścia, brak generowania tekstu w obecnym Gate.
- Każdy przykład ma wskazywać wymagane lokalne pliki. Sprawdź fragmenty
  na obecnym środowisku; zapisuj rzeczywiście otrzymane wyniki lub oznacz
  liczby jako ilustrację, nigdy jako wykonany pomiar.

**Zakończenie:** link do materiału, informacja o sprawdzeniu fragmentów i ograniczeniach.

## WG-010 — kalibracja i dobór progów

**Zależność:** WG-008; oceń też jakość/przegląd danych. Sama większa liczba syntetycznych
przykładów nie dowodzi wiarygodnej kalibracji w rzeczywistym użyciu.

**Planowany zakres:** `training.py`, `specialists/intent.py`, `evaluation.py`,
testy pipeline/polityki, osobny raport i nowe artefakty. Konkretny protokół i zajęte
pliki zapisz przed przejęciem. Nie kalibruj przy okazji detektora języka.

**Wymagania przyszłego zadania:** porównaj wariant niekalibrowany z kalibracją,
np. na wewnętrznych foldach części treningowej. Zachowaj grupy także w foldach;
słownik i wszystkie uczone kroki dopasuj wyłącznie na treningowej części foldu.
Progi wybieraj na walidacji według jawnego celu poprawności i coverage.
Nie dopasowuj kalibratora i nie oceniaj go jako niezależnego na tych samych rekordach.

**Odbiór:** odtwarzalny protokół, krzywa poprawność/coverage, liczebności próbek,
ocena kalibracji i jawne przypadki błędów. Zapisz nowe metadane/wersję artefaktu
i znaczenie `score_kind`, utrzymując odczyt dotychczasowych artefaktów albo
dokumentując migrację. Jeśli cel jakości nie jest osiągalny, raport ma to pokazać.
Końcowy test dopiero po zamrożeniu wariantu i protokołu; nie jest rutynowym krokiem tej karty.

## WG-011 — czas i zasoby

**Zależność:** WG-005 ukończone. Zadanie pozostaje w backlogu do przejęcia z tablicy.

**Planowany zakres:** nowy `benchmarks/benchmark_gate.py`, opis użycia oraz
`reports/performance.md` i surowy JSON. Bez zmiany aplikacji i jej polityki.

**Wymagania:** oddziel czas uruchomienia procesu, ładowania modelu intencji,
zimnego pierwszego wywołania detektora języka oraz rozgrzanej predykcji.
Zmierz p50/p95 na stałym zestawie jawnych lokalnych wejść, podaj rozgrzewkę,
liczbę powtórzeń, długości tekstów, sprzęt, system, wersje, CPU/wątki i metodę pomiaru.
Osobno raportuj pamięć procesu oraz rozmiar wag na dysku — to różne wielkości.

**Odbiór:** pomiary odtwarzalne, bez sieci podczas benchmarku. Ścieżka rzeczywistych
wag językowych opcjonalna i jawna; brak konfiguracji oznacza „nie zmierzono”,
nie wynik `0 ms`. Nie używaj końcowego testu modelu jako zestawu benchmarkowego.
Nie wyciągaj wniosków o oszczędnościach względem LLM bez porównywalnego pomiaru LLM.

## WG-012 — wybór instrukcji/narzędzi

**Zależność:** WG-008 oraz opis konkretnego małego katalogu. To nowe zadanie
klasyfikacyjne; pięć obecnych intencji nie wystarcza do wyboru dowolnego narzędzia.

**Planowany zakres:** osobny katalog danych, moduł selekcji i evaluator,
testy, opis katalogu oraz raport. Na początek 5–10 jednoznacznie opisanych pozycji.
Przed kodowaniem wpisz nazwy plików i proponowany kontrakt w tablicę/handoff.

**Wymagania:** wejście to oryginalne żądanie i katalog; wyjście to uporządkowane ID
kandydatów z powodem/oceną albo jawne odstąpienie od selekcji.
To wskazanie kandydatów, bez wykonywania narzędzi i bez `completed=True`.
Zbiór musi zawierać przypadki z kilkoma potrzebnymi pozycjami oraz bez pasującej pozycji.

**Odbiór:** porównanie z przekazaniem całego katalogu, recall@k, kompletność zestawu
potrzebnych pozycji, liczba kandydatów i koszt kontekstu przy opisanym sposobie liczenia.
Odstąpienie nie gubi oryginału ani nie udaje pustego poprawnego wyboru.
Nie dodawaj wykonywania poleceń, integracji API, przepisywania promptów ani selekcji
instrukcji bezpieczeństwa jako zwykłych opcjonalnych pozycji.

## WG-013 — embeddingi / SetFit jako porównanie

**Zależności:** WG-008 i WG-011. Najpierw mamy z czym porównywać wynik i koszt.

**Planowany zakres:** osobny eksperyment, nowy specjalista i jego testy,
zależności opcjonalne z aktualizacją lockfile, nowe artefakty i raport.
Nie zastępuj automatycznie obecnego modelu ani domyślnego trybu lokalnego.

**Wymagania i odbiór:** wybierz jeden konkretny mały encoder, zapisz wersję,
licencję, rozmiar i wymagania. Pobranie modelu to jawny krok przygotowania,
bez pobierania przy predykcji. Porównaj na identycznych podziałach i według
tych samych metryk co TF-IDF oraz reguły; dodatkowo czas, RAM i rozmiar.
Uczenie/fit tylko na `train`, decyzje na walidacji, końcowy test odłożony.
Nie oceniaj przewagi wyłącznie na accuracy ani nie zakładaj z góry, że większy
model jest lepszy. Wynik negatywny również kończy poprawny eksperyment.

## WG-014 — wiele języków i wiele intencji

**Zależność:** WG-008 i ustalenie nowej taksonomii. To rozszerzenie zakresu,
a nie drobna poprawka obecnej regresji.

**Pierwszy rezultat:** osobna propozycja danych, etykiet, kontraktu i migracji.
Zacznij od jednego podproblemu: dodatkowy język poleceń albo wiele etykiet.
Nie wdrażaj obu naraz bez rozpisania odrębnych etapów.

**Planowane zmiany po doprecyzowaniu:** taksonomia, format danych, `types.py`,
trening/predykcja, polityka, ewaluacja i testy kompatybilności. Dopiero wtedy
rezerwujemy konkretny zakres plików.

**Odbiór propozycji:** przykłady graniczne i zależności. **Odbiór implementacji:**
metryki osobno dla języków lub metryki wieloetykietowe (m.in. per-label recall
i exact match), jawne zachowanie dla zadań częściowo obsługiwanych i historia migracji.
Parafrazy i tłumaczenia tego samego przykładu nie mogą przeciekać między podziałami.
Rozpoznanie kilku intencji nie oznacza wykonania kilku zadań; dotychczasowy
`completed` zachowuje swoje znaczenie.

---

# Faza v2 — przebudowa na Pre-Router przed LLM

Kontekst architektoniczny i docelowy kontrakt:
[plans/v2-prerouter-architecture.md](../plans/v2-prerouter-architecture.md).
Zadania WG-016–WG-021 można realizować od razu, zanim `anna-grep` będzie gotowy.
WG-022 i WG-023 wchodzą w momencie udostępnienia interfejsu `anna-grep`.

## WG-016 — porządki techniczne i jakość bazy kodu

**Po co:** usunąć długi techniczne wyłapane przed dużą przebudową architektury, żeby
kolejne zmiany w `Gate`, `Policy` i `evaluation.py` opierały się na czystym fundamencie.

**Pliki:** `src/windup_gate/evaluation.py`, `tests/conftest.py` (nowy),
`tests/test_pipeline.py`, `tests/test_data.py`, `tests/test_calibration.py`,
`pyproject.toml`, `benchmarks/benchmark_gate.py`, `benchmarks/embedding_intent.py`,
`data/curated/build.py`, `docs/project-scope.md`, `docs/opencode-handoff.md`.

**Wymagania:**

1. W `evaluation.py` usuń duplikację `_is_accepted()` i użyj jednego źródła prawdy:
   `Policy(min_score=..., min_margin=...).rejection_reason(prediction) is None`.
2. Wydziel wspólne helpery testowe (m.in. `write_splits`) do `tests/conftest.py`,
   aby `tests/test_pipeline.py` i `tests/test_calibration.py` nie duplikowały ani
   nie importowały prywatnie helperów z `test_data.py`.
3. Rozszerz `[tool.pyright]` w `pyproject.toml` o `"tests"` (oraz rozważ linta
   `ruff` na `benchmarks/`) i usuń ewentualne błędy typów w testach.
4. Ujednolić funkcję `percentile()` (jeden spójny wzór) oraz `memory_mb()` między
   `benchmarks/benchmark_gate.py` i `benchmarks/embedding_intent.py` (np. mały
   moduł pomocniczy `benchmarks/_common.py`).
5. Zabezpiecz `data/curated/build.py` przed przypadkowym nadpisaniem zamrożonych
   plików (domyślnie odmawiaj zapisu gdy pliki istnieją, dodaj jawną flagę
   `--force` i odetnij go od produkcyjnej stałej `LABELS`).
6. Zaktualizuj `docs/project-scope.md` i sekcję startową/prompt w
   `docs/opencode-handoff.md` pod kierunek v2 (usuń przestarzałe polecenie
   „wykonaj WG-007”), żeby nowe sesje agentów nie powtarzały ukończonej pracy.
7. Nie zmieniaj zewnętrznego zachowania CLI, wag modeli ani danych.

**Odbiór:** wszystkie istniejące testy przechodzą bez regresji, pokrycie ≥80%,
`ruff check`, `ruff format --check` i `pyright` (wraz z `tests/`) są zielone.

## WG-017 — nowy kontrakt v2 i rejestr specjalistów (solve + enrich)

**Po co:** odkleić `Gate` od jednego zahardkodowanego specjalisty języka i wprowadzić
tryb `enrich` (przygotowanie kontekstu dla dużego LLM, np. pod przyszły `anna-grep`),
zachowując tryb `local` (`completed=True`) oraz `fallback`.

**Zależność:** WG-016.

**Pliki:** `src/windup_gate/types.py`, `src/windup_gate/specialists/base.py` (nowy),
`src/windup_gate/specialists/language.py`, `src/windup_gate/gate.py`,
`src/windup_gate/policy.py`, `src/windup_gate/__init__.py`, `tests/test_gate.py`,
`tests/test_language.py`, aktualizacja `docs/opencode-handoff.md`.

**Wymagania:**

1. W `types.py` dodaj `ContextItem`, `SpecialistOutcome` oraz rozszerz `Request`
   o opcjonalne `workspace: Path | None = None` i `extra: dict[str, Any]` (z
   zachowaniem `target_text` dla kompatybilności).
2. Rozszerz `Decision`:
   - `route: Literal["local", "enrich", "assist", "fallback"]` (albo jednoznaczne
     zastąpienie `assist` przez `enrich` — decyzja opisana w kontrakcie),
   - generyczne `result: dict[str, Any] | None = None` zamiast sztywnego
     `LanguagePrediction | None`,
   - `context: tuple[ContextItem, ...] = ()` dla wyników trybu `enrich`.
   - Żelazna reguła: `completed=True` wyłącznie dla `route == "local"`.
3. Zdefiniuj protokół `LocalSpecialist` w `specialists/base.py` (`name`, `mode`:
   `"solve" | "enrich"`, `can_handle(request) -> str | None`, `run(request) -> SpecialistOutcome`)
   oraz wspólne wyjątki `SpecialistInputError` i `SpecialistRuntimeError`.
4. Zmigruj `WindupLanguageSpecialist` na `LocalSpecialist` (`mode="solve"`),
   zachowując leniwe ładowanie, walidację długości i respektowanie `und`/niepewności.
5. Przepisz `Gate` tak, aby przyjmował wymienny `Router` (pozwalający używać
   klasyfikatora ML, reguł lub hybrydy bez twardego wymogu `IntentClassifier`)
   oraz rejestr `specialists: Mapping[str, LocalSpecialist]` zamiast twardego
   parametru `language=` i bloku `if prediction.label == "detect_language"`.
6. W `Policy` dodaj **osobne progi dla trybu `solve` (surowsze) i trybu `enrich`
   (łagodniejsze)** oraz budżet kontekstu (`max_context_chars`, `max_context_items`);
   używaj argumentów nazwanych przy tworzeniu `Policy` w `cli.py` i dodaj jawny
   serializer JSON dla `Decision` (obsługa `Path` w `Request.workspace`).
7. Dodaj testy z zaślepką specjalisty `mode="enrich"` (sukces, brak `workspace`,
   abstynencja specjalisty, błąd runtime, przekroczenie budżetu kontekstu,
   różne progi `solve` vs `enrich`).

**Odbiór:** `Gate` nie zawiera żadnego hardcodu pod detektor języka; testy obu trybów
(`solve` i `enrich`) oraz istniejący opcjonalny test rzeczywistych wag języka są zielone.

## WG-018 — dynamiczna taksonomia (odpięcie od stałej LABELS)

**Po co:** dodanie nowego narzędzia (jak `anna-grep` lub kolejnych) nie może wymagać
edycji stałej `LABELS` w pięciu plikach core'u.

**Zależność:** WG-017.

**Pliki:** `src/windup_gate/types.py`, `src/windup_gate/data.py`,
`src/windup_gate/training.py`, `src/windup_gate/specialists/intent.py`,
`src/windup_gate/specialists/embeddings.py`, `src/windup_gate/policy.py`,
`src/windup_gate/evaluation.py`, powiązane testy.

**Wymagania:**

1. Usuń twardą zależność `data.py`, `training.py`, `intent.py`, `policy.py` i
   `evaluation.py` od globalnej 5-elementowej krotki `LABELS`.
2. `load_splits()` ma wyliczać zbiór klas z danych `train` (lub opcjonalnego
   parametru `allowed_labels`) i pilnować spójności między `train`/`validation`/`test`,
   zamiast odrzucać wszystko inne niż 5 dawnych klas.
3. Artefakt modelu zapisuje `labels` oraz `artifact_kind` (np. `"tfidf_intent"`,
   `"embedding_intent"`, usuwając kolizję `schema_version=1`) w metadanych;
   `IntentClassifier.load()` waliduje spójność `pipeline.classes_` z metadanymi
   artefaktu (z zachowaniem odczytu starych artefaktów schema 1 i 2).
4. `Policy` przyjmuje opcjonalną konfigurację etykiety abstynencji (domyślnie
   `fallback_label="other"`) i opcjonalny zbiór dozwolonych etykiet zamiast
   importować globalne `LABELS`.
5. W `evaluation.py` uczyń baseline regułowy `baselines.classify()` opcjonalnym
   (uruchamianym tylko, gdy etykiety zbioru pasują do reguł lub gdy przekazano
   własny baseline) oraz zoptymalizuj `select_policy_thresholds()` tak, by nie
   robiło pełnego $O(n^2)$ przy tysiącach przykładów z WG-021.
6. `baselines.py` i `tools.py` pozostają spójne z nową konwencją; popraw zbyt
   agresywny prefix-matching (`\w*`) tam, gdzie powoduje oczywiste false positives,
   oraz uniezależnij testy logiki od twardych liczb `data/demo` (`5` klas / `60` rekordów).

**Odbiór:** testy udowadniają trening, zapis, odczyt, politykę i ewaluację na
niestandardowej taksonomii (np. 3 klasy: `detect_language`, `code_search`, `other`)
bez dotykania kodu źródłowego `windup_gate`, przy zachowaniu pełnej kompatybilności
ze starymi artefaktami.

## WG-019 — konfiguracja `gate.toml` i modernizacja CLI (`preflight`)

**Po co:** zastąpić przekazywanie wielu ścieżek i progów w flagach CLI jednym
czytelnym plikiem konfiguracyjnym oraz wystawić w CLI brakujące funkcje z v1 i v2.

**Zależność:** WG-017, WG-018.

**Pliki:** `src/windup_gate/config.py` (nowy), `src/windup_gate/cli.py`,
`tests/test_config.py` (nowy), `tests/test_pipeline.py`, `README.md`.

**Wymagania:**

1. Dodaj `config.py` czytający `gate.toml` przez wbudowane w Python 3.11+ `tomllib`
   (zero nowych zależności): ścieżka modelu routera, progi `Policy`, budżet
   kontekstu, lista włączonych specjalistów i ich parametry (np. ścieżka wag).
2. Rozszerz `cli.py`:
   - `train --calibrated --folds 5` (wystawienie `train_calibrated()` z WG-010),
   - `preflight <prompt> [--workspace PATH] [--config gate.toml]` — tryb pod
     integrację przed LLM (zwraca czysty JSON decyzji + opcjonalnie sformatowany
     blok kontekstu do wstrzyknięcia),
   - usuń zahardkodowany prefiks `"Language model unavailable:"` przy `decision.error`
     i zastąp go nazwą faktycznego handlera/specjalisty.
3. Zaktualizuj domyślne przykłady w `README.md`, aby nie opierały się wyłącznie
   na demonstracyjnym modelu `demo`.

**Odbiór:** testy ładowania poprawnego i błędnego `gate.toml`, brak niejawnych
zależności sieciowych, testy CLI dla `train --calibrated` i `preflight`.

## WG-020 — lokalny daemon (`windup-gate serve`) i hook przed LLM

**Po co:** wyeliminować ~2-sekundowy zimny start modeli PyTorch przy każdym wywołaniu
CLI oraz dać realny punkt wpięcia Gate'a w codzienny workflow przed dużym LLM.

**Zależność:** WG-019.

**Pliki:** `src/windup_gate/server.py` (nowy), `src/windup_gate/cli.py`,
`docs/integration-hooks.md` (nowy), `tests/test_server.py` (nowy).

**Wymagania:**

1. Dodaj lekki, lokalny serwer (`windup-gate serve --config gate.toml`), działający
   wyłącznie na `127.0.0.1` lub Unix domain socket (bez wystawiania na sieć),
   utrzymujący załadowany router i leniwie rozgrzanych specjalistów w pamięci.
2. Endpointy minimalne: `GET /health` oraz `POST /preflight` (przyjmuje `Request`
   w JSON, zwraca `Decision` w JSON).
3. Komenda `windup-gate preflight --socket ...` (lub `--url http://127.0.0.1:...`)
   potrafi wysłać zapytanie do działającego daemona i w razie jego braku bezpiecznie
   zwrócić jawny `fallback` (nigdy nie blokować pracy użytkownika).
4. Opisz w `docs/integration-hooks.md` gotowy przykład wpięcia jako hook
   (np. `UserPromptSubmit` w narzędziach agentowych) bez modyfikowania globalnej
   konfiguracji systemu użytkownika.

**Odbiór:** testy integracyjne startu serwera lokalnego, `/health`, `/preflight`,
obsługi timeoutu i bezpiecznego fallbacku gdy daemon nie działa; pomiar latencji
ciepłego wywołania przez daemon vs zimne CLI.

## WG-021 — lokalna telemetria i pętla prawdziwych danych

**Po co:** przerwać uzależnienie od w 100% syntetycznych danych i zacząć zbierać
rzeczywiste prompty z codziennej pracy do uczciwej oceny i trenowania routera.

**Zależność:** WG-019.

**Pliki:** `src/windup_gate/telemetry.py` (nowy), `src/windup_gate/gate.py`,
`src/windup_gate/cli.py`, `tests/test_telemetry.py` (nowy), `.gitignore` (weryfikacja).

**Wymagania:**

1. Dodaj opcjonalny, jawnie włączany (domyślnie wyłączony) logger decyzji do
   `data/private/logs.jsonl` (katalog ignorowany przez Git): timestamp, długość
   promptu, tekst (z opcją redakcji sekretów/ścieżek), decyzja routera, powód,
   latencja specjalisty.
2. Dodaj prostą komendę CLI do eksportu / przygotowania próbek z logów do
   ręcznego etykietowania (z nadaniem `source="user-real-v1"` i `group_id`).
3. Nigdy nie wysyłaj logów poza maszynę lokalną i nie kopiuj ich do publicznych
   katalogów `data/` ani `reports/`.

**Odbiór:** testy zapisu JSONL, weryfikacja że domyślnie nic nie jest zapisywane
na dysk, testy redakcji wrażliwych wzorców i poprawnego eksportu pod `load_splits()`.

## WG-022 — integracja adaptera `anna-grep` (`mode="enrich"`)

**Po co:** podłączyć drugi główny projekt użytkownika — lokalny mały LLM
`anna-grep` wyszukujący trafne pliki/fragmenty przed wysłaniem promptu do dużego LLM.

**Zależność:** WG-017, WG-019 oraz gotowe stabilne API/CLI projektu `anna-grep`
(obecnie w rozwoju — zadanie czeka w Backlog).

**Pliki:** `src/windup_gate/specialists/anna_grep.py` (nowy),
`tests/test_anna_grep.py` (nowy), `reports/anna-grep-integration.md` (nowy).

**Wymagania:**

1. Zaimplementuj `AnnaGrepSpecialist` zgodny z `LocalSpecialist` (`mode="enrich"`):
   - `can_handle()` sprawdza obecność i poprawność `request.workspace`,
   - `run()` wywołuje lokalnego `anna-grep` z jawnym timeoutem i mapuje wyniki na
     listę `ContextItem(kind="file_slice" | "file_path", ...)`.
2. Brak trafień, przekroczenie timeoutu lub niska pewność `anna-grep` zwracają
   jawną abstynencję (`accepted=False`), co kieruje Gate na `fallback` (oryginalny
   prompt leci bez zmian).
3. Egzekwuj budżet znaków/plików z `Policy`, aby nie zaśmiecać kontekstu dużego LLM.
4. Testy jednostkowe na stubach (sukces, brak wyników, timeout, brak `workspace`,
   błąd procesu/API) + opcjonalny test offline na prawdziwej instancji `anna-grep`.

**Odbiór:** pełna integracja w `gate.toml` i `windup-gate preflight`, raport
integracji z dokładną wersją `anna-grep`, ograniczeniami i zmierzoną latencją.

## WG-023 — benchmark end-to-end: duży LLM z Gate (`anna-grep`) vs bez Gate

**Po co:** empirycznie zweryfikować główną hipotezę projektu — czy pre-routing
z `anna-grep` realnie zmniejsza liczbę rund, zużycie tokenów i czas pracy dużego LLM.

**Zależność:** WG-021, WG-022.

**Pliki:** `benchmarks/benchmark_preflight_e2e.py` (nowy),
`reports/preflight-e2e.md` i `.json` (nowe).

**Wymagania:**

1. Zestaw co najmniej 20–30 realnych zadań koderskich na konkretnym repozytorium
   (nie syntetycznych zdań z demo).
2. Porównanie A/B na tym samym dużym modelu:
   - wariant A: surowy prompt bez Gate,
   - wariant B: prompt wzbogacony przez Gate + `anna-grep`.
3. Mierzone metryki: liczba rund tool-calli, tokeny wejściowe/wyjściowe (w tym
   narzut wstrzykniętego kontekstu), całkowity czas ściana-do-ściany (latencja Gate
   + LLM), oraz jakość/poprawność końcowej odpowiedzi (czy wstrzyknięty kontekst
   nie pogorszył wyniku).

**Odbiór:** powtarzalny skrypt i uczciwy raport pokazujący zarówno zyski, jak i
przypadki, w których Gate spowolnił lub pogorszył wynik.

---

# Faza v2.1 — zadania niezależne od `anna-grep` (1 zadanie = 1 PR)

Każda karta poniżej jest skrojona jako jeden spójny PR (bez mikrozadań) i nie wymaga
gotowego `anna-grep`. Kolejność i poziom trudności są zebrane w [KANBAN.md](../KANBAN.md).
Przed startem sprawdź stan otwartych gałęzi (`main` vs niezlączone gałęzie refaktoru i CI).

## WG-024 — aktualizacja dokumentacji v2, `gate.toml.example` i szablon hooka

**Poziom:** 🟢 Łatwe. **Rozmiar:** 1 PR (wyłącznie dokumentacja i szablony, bez zmian w `src/`).

**Po co:** nowe sesje i użytkownik trafiają dziś w [README.md](../README.md) na nieistniejącą
ścieżkę modelu (`models/intent-curated-cal.joblib` zamiast faktycznych plików w `models/`),
część opisów z v1 i brak gotowego szablonu `gate.toml`.

**Zależność:** brak (do zrobienia od razu).

**Pliki:** `README.md`, `gate.toml.example` (nowy), `examples/windup-gate-preflight.sh`
(nowy, albo wskazana lokalizacja uzgodniona z `docs/integration-hooks.md`),
`docs/integration-hooks.md`, `docs/opencode-handoff.md`.

**Wymagania:**

1. Popraw `README.md`:
   - uzgodnij przykładowe ścieżki modeli z realnymi plikami (`models/intent-calibrated.joblib`,
     `models/intent-curated.joblib`, `models/intent.joblib`) i opisem flag `train --calibrated`,
   - uaktualnij opis `score` (surowe vs skalibrowane prawdopodobieństwo zależnie od artefaktu),
   - zaktualizuj sekcję „Układ” o moduły v2 (`config.py`, `server.py`, `telemetry.py`, `text.py`,
     `baselines.py`, `tools.py`, `specialists/base.py`, `specialists/embeddings.py`) oraz listę
     komend CLI (`train`, `preflight`, `serve`, `export-logs`, `analyze`, `evaluate`).
2. Dodaj komentowany `gate.toml.example` gotowy do skopiowania jako lokalny `gate.toml`
   (router na `models/intent-calibrated.joblib`, przykładowe progi `solve`/`enrich`, budżet
   kontekstu, wyłączony przykład `detect_language` oraz zakomentowana sekcja pod przyszły `anna-grep`).
3. Wydziel szablon skryptu hooka `UserPromptSubmit` z `docs/integration-hooks.md` do pliku
   wykonywalnego z bezpiecznym domyślnym działaniem fail-open (`-- "$PROMPT"`) i dopisz w
   dokumentacji jawne wyjaśnienie, że przy trybie daemona telemetria działa po stronie
   `serve --telemetry-log`, a nie klienta `preflight --socket`.
4. Sprawdź wszystkie lokalne linki i kotwice w zmienionych plikach Markdown.

**Odbiór:** brak nieistniejących ścieżek modeli i martwych linków w zmienionych plikach,
`gate.toml.example` przechodzi `load_config()` (test ręczny lub jednorazowe sprawdzenie CLI
bez nadpisywania plików), `git diff --check` czyste, `src/` bez zmian.

## WG-025 — domknięcie CLI: `compare-calibration` i diagnostyka `windup-gate doctor`

**Poziom:** 🟢 Łatwe. **Rozmiar:** 1 PR.

**Po co:** funkcja `compare_calibration()` istnieje w `evaluation.py`, ale nie ma podkomendy
CLI (wskazane w planie v2). Brakuje też jednej read-only komendy, która sprawdzi lokalną
konfigurację, zależności i uprawnienia, zanim użytkownik zacznie podpinać daemona lub hook.

**Zależność:** brak (najlepiej po domknięciu otwartej gałęzi refaktoru `evaluation.py` / CI).

**Pliki:** `src/windup_gate/doctor.py` (nowy), `src/windup_gate/cli.py`,
`tests/test_doctor.py` (nowy), `tests/test_pipeline.py`, `docs/opencode-handoff.md`.

**Wymagania:**

1. Wystaw podkomendę `windup-gate compare-calibration` owijającą istniejące
   `evaluation.compare_calibration()` (argumenty `--data`, `--uncalibrated-model`,
   `--calibrated-model`, `--split` domyślnie `validation`, `--output` opcjonalnie do zapisu JSON).
   Nie uruchamiaj automatycznie `test` i nie zmieniaj logiki metryk.
2. Dodaj moduł `doctor.py` i podkomendę `windup-gate doctor [--config gate.toml] [--socket PATH]`:
   - tryb wyłącznie read-only i offline (bez ładowania wag PyTorch ani pobierania z sieci),
   - sprawdza: wersję Pythona, obecność opcjonalnych pakietów (`torch`, `ftfy`,
     `sentence_transformers` przez `importlib.util.find_spec`), poprawność `gate.toml`,
     istnienie pliku modelu routera i skonfigurowanych wag, katalog `data/private/` i jego
     uprawnienia (jeśli istnieje) oraz ścieżkę gniazda Unix (w tym limit 104 bajtów dla `AF_UNIX`
     na macOS i uprawnienia katalogu nadrzędnego).
   - Zwraca czysty JSON z listą sprawdzeń (`name`, `status`: `"ok" | "warn" | "error"`, `detail`)
     oraz spójnym kodem wyjścia (`0` gdy brak `"error"`, niezerowy przy błędzie konfiguracji).
3. Zaktualizuj sekcję kontraktu w `docs/opencode-handoff.md`.

**Odbiór:** testy obu podkomend (sukces, brak pliku modelu, zły `gate.toml`, zbyt długa ścieżka
gniazda Unix, ostrzeżenie o otwartych uprawnieniach katalogu), brak importu `torch`/`sklearn`
w samym `doctor`, zielone sprawdzenia z `AGENTS.md`.

## WG-026 — specjalista `tool_hints` (`mode="enrich"`) w rejestrze `Gate`, `gate.toml` i daemonie

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** `src/windup_gate/tools.py` jest nadal osobną „wyspą” z WG-012, niepodpiętą do
`Gate` ani `SPECIALIST_FACTORIES` w `config.py`. Jej wpięcie pozwala przetestować cały
przepływ `enrich` → budżet `Policy` → `context_block` → daemon (`POST /preflight`) jeszcze
zanim `anna-grep` będzie gotowy.

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/tool_hints.py` (nowy), `src/windup_gate/config.py`,
`src/windup_gate/policy.py`, `tests/test_tool_hints.py` (nowy), `tests/test_config.py`,
`tests/test_server.py`, `docs/opencode-handoff.md`.

**Wymagania:**

1. Zaimplementuj `ToolHintsSpecialist` zgodny z `LocalSpecialist` (`mode="enrich"`):
   - leniwie ładuje katalog JSON (`load_catalog()`) i buduje `ToolSelector`,
   - zwraca `ContextItem(kind="tool_hint", source="tool_hints", content=..., score=...)`
     dla dopasowanych narzędzi,
   - brak trafień zwraca jawną abstynencję (`accepted=False`, `reason="no_matching_tool"`),
   - błędy pliku katalogu mapuje na `SpecialistRuntimeError` (z kontrolowanym komunikatem).
2. Rozszerz `config.py` (`_SPECIALIST_KEYS`, `SpecialistConfig`, `SPECIALIST_FACTORIES`)
   o rodzaj `"tool_hints"` i parametry `catalog` (ścieżka rozwiązywana względnie względem
   `gate.toml`), `threshold` oraz `max_candidates` z walidacją typów i zakresów.
   Zachowaj pełną kompatybilność istniejących konfiguracji `windup_language`.
3. Zweryfikuj liczenie budżetu w `Policy.context_rejection_reason()` — obecnie sumuje tylko
   `len(item.content)`; zdecyduj jawnie i przetestuj, jak uwzględniać metadane pozycji
   (`path`, `source`), żeby długie ścieżki nie obchodziły budżetu znaków.
4. Dodaj test integracyjny pełnej ścieżki `enrich` przez `Gate`, `format_context_block()`
   oraz lokalny daemon (`POST /preflight` → `route="enrich"`, `completed=False`, `context_block`).

**Odbiór:** `preflight --config ... --include-context-block` zwraca poprawny `context_block`
dla zapytania pasującego do katalogu i `fallback` przy braku trafienia lub przekroczeniu budżetu;
zero niejawnych wywołań sieciowych; wszystkie sprawdzenia z `AGENTS.md` zielone.

## WG-027 — warstwa routingu: `KeywordRuleRouter` i `HybridRouter` (`router.py`)

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** `baselines.py` nie jest podpięty do `Gate`, a `[router]` w `config.py` wspiera
wyłącznie artefakt ML (`IntentClassifier`). Plan v2 przewiduje wymienną warstwę `router.py`
(reguły / TF-IDF / hybryda), żeby można było uczciwie sprawdzić, kiedy szybkie reguły wystarczają,
a kiedy potrzebny jest model.

**Zależność:** WG-017, WG-018, WG-019 (ukończone).

**Pliki:** `src/windup_gate/router.py` (nowy), `src/windup_gate/config.py`,
`src/windup_gate/policy.py` (tylko jeśli potrzebna jawna obsługa `score_kind="rule_match"`),
`tests/test_router.py` (nowy), `tests/test_config.py`,
`reports/hybrid-router-validation.md` i `.json` (nowe), `docs/opencode-handoff.md`.

**Wymagania:**

1. Zaimplementuj w `router.py`:
   - `KeywordRuleRouter` zgodny z protokołem `Router`, owijający `baselines.classify()` z jawnym
     `score_kind="rule_match"` i `labels` równymi `LEGACY_V1_LABELS` (bez udawania
     skalibrowanego prawdopodobieństwa — jawnie opisz i przetestuj, jak `Policy` traktuje
     dopasowanie reguły vs brak dopasowania/konflikt/negację).
   - `HybridRouter` łączący reguły i router ML (np. jednoznaczne dopasowanie reguły albo
     delegacja do ML przy braku dopasowania/konflikcie), przy zachowaniu jednego `model_version`
     opisującego obie składowe i spójnego zbioru etykiet.
2. Rozszerz sekcję `[router]` w `config.py` o opcjonalny klucz `kind = "tfidf" | "rules" | "hybrid"`
   (domyślnie `"tfidf"`, wstecznie kompatybilny z istniejącym `[router].model`).
   Dla `kind = "rules"` plik modelu ML nie jest wymagany i `import windup_gate.config` pozostaje
   wolny od importu `sklearn`.
3. Porównaj na `data/curated/` (`validation` wyłącznie, **nie** ruszaj `test`): TF-IDF,
   same reguły i hybrydę (accuracy, macro-F1, coverage, poprawność przyjętych predykcji,
   latencja oraz lista konkretnych błędów, gdzie hybryda pomaga lub psuje wynik).

**Odbiór:** testy obu routerów, konfliktów etykiet, walidacji `gate.toml`, zachowania progów
`Policy` oraz uczciwy raport z ograniczeniami (dane syntetyczne); zielone sprawdzenia z `AGENTS.md`.

## WG-028 — wzmocnienie daemona: token TCP, `--warmup` i test równoległości

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** domyka jawne ograniczenia z WG-020: brak uwierzytelniania dla trybu loopback TCP
oraz zimny start pierwszego wywołania PyTorch (~1,07 s w daemonie), który może zbliżać się
do timeoutu hooka `UserPromptSubmit`.

**Zależność:** WG-020 (ukończone).

**Pliki:** `src/windup_gate/server.py`, `src/windup_gate/cli.py`,
`tests/test_server.py`, `docs/integration-hooks.md`, `docs/opencode-handoff.md`.

**Wymagania:**

1. Dodaj opcjonalną obsługę tokena Bearer dla trybu TCP (`127.0.0.1`):
   - przekazywanie wyłącznie przez nazwę zmiennej środowiskowej (np. `--auth-token-env`),
     nigdy w treści flagi CLI ani w logach,
   - porównywanie tokena w stałym czasie (`hmac.compare_digest`),
   - fail-closed: jeśli ustawiono `--auth-token-env`, a zmienna jest pusta lub nie istnieje,
     daemon odmawia startu; klient `preflight --url` czyta token z tej samej jawnej flagi,
   - Unix socket nadal opiera się na uprawnieniach `0600` i kontroli UID klienta.
2. Dodaj opcjonalną flagę `--warmup` dla `windup-gate serve` (oraz opcjonalnie metodę w
   `GateService`), która po załadowaniu routera próbuje jednorazowo rozgrzać skonfigurowanych
   specjalistów bez zawieszania startu serwera i bez wypisywania sekretów na stderr.
3. Dodaj testy: brak/zły/poprawny token, brak wycieku tokena w komunikatach błędów,
   zachowanie `/health` i `/preflight`, zachowanie `--warmup` (sukces oraz kontrolowany błąd
   specjalisty) i prosty test równoległych żądań (weryfikacja locka / `503` pod obciążeniem).

**Odbiór:** wszystkie nowe i istniejące testy daemona zielone, dokumentacja w
`docs/integration-hooks.md` zaktualizowana, `ruff` / `pyright` / `uv build` OK.

## WG-029 — przegląd `data/curated/` przez człowieka, ewentualny `curated-v2` i zamrożona ocena `test`

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR (wymaga decyzji Macieja w `docs/data-review.md`).

**Po co:** zdejmuje główną blokadę w `KANBAN.md` dla zbioru `curated` — 12 niejednoznacznych
przypadków z WG-008 nadal czeka na decyzję człowieka, a końcowy `test` nie był jeszcze oceniany
na zamrożonym kandydacie.

**Zależność:** WG-008, WG-010 (ukończone); **współpraca Macieja** przy decyzjach etykiet.

**Pliki:** `docs/data-review.md`, opcjonalnie nowy `data/curated-v2/` (nie nadpisuj
`data/curated/`!), nowe wagi w `models/` (pod nową nazwą, np. `models/intent-curated-v2-cal.joblib`),
`reports/curated-test-evaluation.md` i `.json` (nowe), `docs/dataset-card.md`.

**Wymagania:**

1. Maciej uzupełnia tabelę „Rejestr decyzji” dla 12 pytań w `docs/data-review.md` i zatwierdza
   status przeglądu.
2. Jeśli jakiekolwiek etykiety lub grupy ulegają zmianie — przygotuj nową, zamrożoną wersję
   `data/curated-v2/` (seed, manifest, fingerprinty, `load_splits()` OK) bez modyfikowania
   `data/curated/`. Jeśli brak zmian — wyraźnie zapisz to w rejestrze decyzji.
3. Wybierz na `validation` dokładnie **jeden** zamrożony model i progi (np. z `compare-calibration`),
   a następnie wykonaj **jednorazową** ocenę na odłożonym `test` (`evaluate --split test`).
4. Zapisz raport `reports/curated-test-evaluation.md` + JSON z fingerprintami, dokładnymi
   liczbami, macierzą pomyłek, jawnymi błędami i ostrzeżeniem, że zbiór nadal jest syntetyczny.

**Odbiór:** kompletny rejestr decyzji człowieka, brak nadpisanych starych danych i wag,
powtarzalny raport jednorazowej oceny `test` z pełnymi ograniczeniami.

## WG-030 — specjalista `repo_context` (`repo_map` + `git_context`) i redakcja sekretów w `context_block`

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** daje od razu użytecznego, w pełni lokalnego i deterministycznego specjalistę
kodowego `mode="enrich"` (wskazane jako P0/P1 w [katalogu specjalistów](research/07-specialist-catalog.md)),
który działa na dowolnym repozytorium bez czekania na `anna-grep`, oraz zabezpiecza wyjście
`context_block` przed przypadkowym wstrzyknięciem sekretów do promptu LLM.

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/repo_context.py` (nowy), `src/windup_gate/config.py`,
`src/windup_gate/cli.py` (opcjonalna redakcja w `format_context_block()` z reużyciem
`telemetry.redact_text()`), `tests/test_repo_context.py` (nowy), `tests/test_config.py`,
`docs/opencode-handoff.md`.

**Wymagania:**

1. Zaimplementuj read-only specjalistę `RepoContextSpecialist` (`mode="enrich"`):
   - `can_handle()` wymaga istniejącego katalogu `request.workspace`,
   - zwraca skompresowaną mapę plików repo (`ContextItem(kind="file_path" | "note", ...)`,
     respektuje `.gitignore` / ignoruje `.git`, `.venv`, `node_modules`, `__pycache__`,
     `data/private/` oraz wrażliwe nazwy typu `.env*`, `*.pem`, `*.key`),
   - dla repozytorium Git opcjonalnie dołącza krótki kontekst (`git status --short`, ostatnie
     commity, lista zmienionych plików) przez `subprocess.run(..., shell=False, timeout=...)`
     bez modyfikowania repozytorium,
   - bezpiecznie obsługuje symlinki i ścieżki (`resolve()` i sprawdzenie, że pozostają wewnątrz
     `workspace`; fail-closed), brak `git` lub przekroczenie timeoutu zwraca kontrolowaną
     abstynencję/błąd.
2. Zarejestruj rodzaj `"repo_context"` w `SPECIALIST_FACTORIES` w `config.py` z jawnie
   walidowanymi limitami (np. `max_depth`, `max_files`, `include_git`, `timeout_sec`).
3. Reużyj `telemetry.redact_text()` w `format_context_block()` (domyślnie włączona redakcja
   sekretów, żeby `enrich` nie przesłał przypadkowego klucza API do dużego LLM).
4. Zbadaj i opisz w dowodzie rozmiar zwracanego kontekstu vs prosta lista wszystkich plików
   na tymczasowym repozytorium (bez udawania, że to oszczędność tokenów LLM).

**Odbiór:** testy na tymczasowym repo Git (sukces, katalog bez Gita, brak `workspace`,
symlink uciekający poza `workspace`, odfiltrowanie `.env`/`.git`/`data/private/`, timeout,
redakcja sekretu w `context_block`, przekroczenie budżetu `Policy`); zielone sprawdzenia z `AGENTS.md`.

## WG-031 — pętla realnych danych `user-real-v1`: audyt redakcji, grupowanie i raport driftu

**Poziom:** 🔴 Trudne. **Rozmiar:** 1 PR (kod + raport po zebraniu prywatnych logów przez Macieja).

**Po co:** kończy zależność od w 100% syntetycznych danych. Telemetria z WG-021 istnieje,
ale nie ma jeszcze procedury audytu przed etykietowaniem, wykrywania powtórzeń/parafraz do
`group_id` ani raportu pokazującego, jak obecny model zachowuje się na prawdziwych promptach.

**Zależność:** WG-021 (ukończone) oraz zebranie prawdziwych logów lokalnie w
`data/private/logs.jsonl` przez Macieja.

**Pliki:** `src/windup_gate/telemetry.py`, `src/windup_gate/cli.py`,
`tests/test_telemetry.py`, `reports/real-data-drift.md` (wyłącznie liczby zagregowane,
**zero** prywatnych tekstów!), `docs/dataset-card.md`.

**Wymagania:**

1. Dodaj w `telemetry.py` i CLI funkcję/podkomendę podsumowania prywatnych logów
   (np. `windup-gate summarize-logs --input data/private/logs.jsonl`), zwracającą wyłącznie
   zagregowane statystyki bez treści promptów: liczba wpisów, rozkład `route` i `reason`,
   rozkład przewidywanych etykiet, p50/p95 `specialist_latency_ms`, udział wpisów
   z `[REDACTED_SECRET]`/`[REDACTED_PATH]`, oraz ostrzeżenia o potencjalnie nieprzechwyconych
   wzorcach wrażliwych.
2. Usprawnij `export_samples()` o opcjonalne grupowanie niemal identycznych promptów do
   wspólnego `group_id` (deterministyczny normalizator/n-gram Jaccard bez nowych zależności),
   aby późniejszy podział `train`/`validation`/`test` nie miał przecieku podobnych zapytań.
3. Po ręcznym zaetykietowaniu prywatnej próbki przez Macieja (wyłącznie w `data/private/`)
   wygeneruj zagregowany raport driftu: jak model z `data/curated/` radzi sobie na realnych
   promptach (accuracy, macro-F1, coverage, Brier/ECE, udział błędnych wysokich score).
4. **Bezpieczeństwo danych:** potwierdź testem i `git status`, że żadne surowe logi ani
   eksporty z `data/private/` nie trafiają do repozytorium ani do raportu w `reports/`.

**Odbiór:** testy audytu logów (brak wycieku tekstu w podsumowaniu), testy grupowania
parafraz i braku przecieku grup, zagregowany raport (lub jawnie oznaczone „czeka na zebranie
próbki przez Macieja” w etapie samego kodu, jeśli rozdzielisz etap narzędziowy od raportu).

## WG-032 — tryb serwera MCP (`windup-gate mcp`, stdio, read-only)

**Poziom:** 🔴 Trudne. **Rozmiar:** 1 PR (opcjonalnie po WG-026 i WG-030).

**Po co:** zgodnie z [katalogiem specjalistów](research/07-specialist-catalog.md) pozwala
wystawić zarejestrowanych lokalnych specjalistów read-only (np. `detect_language`,
`tool_hints`, `repo_context`, a później `anna_grep`) bezpośrednio narzędziom agentowym
obsługującym MCP przez `stdio`, bez uruchamiania portu HTTP i bez kopiowania skryptów hooków.

**Zależność:** WG-026, WG-030 (ukończone); uzgodnienie zależności MCP (`pyproject.toml`/`uv.lock`
lub minimalny protokół JSON-RPC stdio).

**Pliki:** `src/windup_gate/mcp_server.py` (nowy), `src/windup_gate/cli.py`,
`pyproject.toml` / `uv.lock` (jeśli opcjonalne extra `mcp`), `tests/test_mcp_server.py` (nowy),
`docs/integration-hooks.md`, `docs/opencode-handoff.md`.

**Wymagania:**

1. Wystaw `windup-gate mcp --config gate.toml` komunikujący się wyłącznie przez `stdio`
   (JSON-RPC na stdin/stdout, logi diagnostyczne wyłącznie na `stderr`, zero sieci).
2. Eksponuj mały, jawny zestaw narzędzi read-only odpowiadających skonfigurowanym
   specjalistom + `gate_preflight`, z wymuszeniem budżetu `Policy`, redakcją sekretów w
   wyniku oraz ścisłą walidacją argumentów wejściowych (brak `shell=True`, brak mutacji).
3. Zachowaj niezmienniki projektu: `enrich`/`assist`/`fallback` nigdy nie oznaczają
   `completed=True`; oryginalne żądanie nie jest po cichu obcinane.
4. Jeśli dodajesz bibliotekę MCP, umieść ją jako opcjonalne extra `[project.optional-dependencies]`,
   zaktualizuj `uv.lock` i nie psuj lekkiej instalacji bez extra.

**Odbiór:** testy integracyjne rundy `initialize` / `tools/list` / `tools/call` (sukces,
złe argumenty, nieznane narzędzie, błąd specjalisty, budżet znaków, brak wycieku na stdout),
udokumentowany przykładowy wpis konfiguracji MCP klienta oraz zielone sprawdzenia z `AGENTS.md`.

---

# Faza v2.2 — prawdziwe dane i specjaliści `enrich`

Kierunek z 2026-12-22: zamiast dalszego szlifowania obudowy (daemon, walidacje brzegowe),
budujemy dwie rzeczy decydujące o sensie projektu: **realne dane** oraz **deterministycznych,
read-only specjalistów `mode="enrich"`** z [katalogu specjalistów](research/07-specialist-catalog.md).

## WG-045 — zebranie pierwszej próbki realnych promptów

**Poziom:** 🟢 Łatwe. **Właściciel:** Maciej (bez zmian w kodzie).

**Po co:** wszystkie obecne modele i raporty opierają się wyłącznie na syntetycznych zdaniach.
Nawet 30–50 prawdziwych promptów z codziennej pracy wystarczy, żeby zobaczyć, co realnie
wpisujesz i jakie intencje/specjaliści mają sens.

**Zależność:** WG-020, WG-021 (ukończone).

**Kroki:**

1. Uruchom lokalnego daemona lub `preflight` z `--telemetry-log data/private/logs.jsonl`.
2. Używaj normalnie przez kilka dni, aż uzbiera się co najmniej 30–50 wpisów.
3. Sprawdź, że `data/private/` pozostaje ignorowane przez Git (`git status`).
4. Nie kopiuj surowych logów do raportów ani do `data/curated/`.

**Odbiór:** co najmniej 30 realnych wpisów w `data/private/logs.jsonl` (lokalnie, poza Gitem),
gotowych do podsumowania i etykietowania w WG-031.

## WG-046 — zbiór 20–30 realnych zadań koderskich do oceny `enrich`

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** pozwala uczciwie mierzyć, czy specjaliści `enrich` (`repo_context`, `search_code`,
`select_tests`, `localize_error`, a później `anna-grep`) naprawdę znajdują właściwe pliki
i testy oraz zwracają mniejszy kontekst niż czytanie całego repozytorium.

**Zależność:** brak (można zacząć od razu na repo `windup-gate`).

**Pliki:** `data/eval_enrich/` (nowy: `tasks.jsonl`, `README.md`), ewentualny prosty skrypt
walidujący `benchmarks/eval_enrich.py`.

**Wymagania:**

1. 20–30 prawdziwych pytań/zadań dotyczących konkretnego repozytorium (np. „gdzie liczony jest
   budżet kontekstu?”, „które testy uruchomić po zmianie `policy.py`?”, przykładowy traceback).
2. Dla każdego zadania jawne pole `expected_files` (lub `expected_tests` / `expected_lines`)
   i typ zadania (`search`, `tests`, `error`, `overview`).
3. Prosta miara porównawcza: recall@k, rozmiar zwróconego kontekstu w znakach vs całe pliki
   oraz czas wykonania.

**Odbiór:** walidowalny zbiór 20–30 zadań z `expected_files` na prawdziwym kodzie oraz
powtarzalny skrypt pomiarowy (bez udawania, że wynik na jednym repo jest uniwersalny).

## WG-047 — specjalista `search_code` (`mode="enrich"`)

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** najbardziej podstawowe narzędzie P0 z katalogu specjalistów — znajduje trafne pliki
i krótkie snippety w `request.workspace` lokalnie i deterministycznie, bez czekania na
`anna-grep` (WG-022).

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/search_code.py` (nowy), `src/windup_gate/config.py`,
`tests/test_search_code.py` (nowy), `docs/opencode-handoff.md`.

**Wymagania:**

1. Read-only specjalista `SearchCodeSpecialist` (`mode="enrich"`):
   - wymaga istniejącego `request.workspace`,
   - używa lokalnego wyszukiwania po nazwach plików i treści (z respektem dla ignorowanych
     katalogów `.git`, `.venv`, `node_modules`, `__pycache__`, `data/private/` oraz plików
     `.env*`, `*.pem`, `*.key`),
   - zwraca krótkie `ContextItem(kind="file_slice", path=..., content=..., score=...)`
     w limicie znaków i liczby wyników.
2. Brak trafień zwraca jawną abstynencję (`accepted=False`, `reason="no_code_match"`).
3. Ochrona przed symlinkami uciekającymi poza `workspace` (fail-closed) oraz redakcja sekretów
   w snippetach.
4. Rejestracja w `SPECIALIST_FACTORIES` w `config.py` pod rodzajem `"search_code"`.

**Odbiór:** testy na tymczasowym repo (trafienie po nazwie i treści, brak trafień, pominięcie
`.env`/`.git`/`data/private/`, symlink poza `workspace`, budżet `Policy`), zielone sprawdzenia
z `AGENTS.md`.

## WG-048 — specjalista `select_tests` (`mode="enrich"`)

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** pozwala wskazać dużemu LLM (albo użytkownikowi) dokładnie te pliki testowe, które
dotyczą zmienionego kodu, zamiast odpalać całą paczkę testów.

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/select_tests.py` (nowy), `src/windup_gate/config.py`,
`tests/test_select_tests.py` (nowy), `docs/opencode-handoff.md`.

**Wymagania:**

1. Read-only specjalista `SelectTestsSpecialist` (`mode="enrich"`):
   - na podstawie zmienionych plików (`git diff --name-only` albo jawnej listy w `request.extra`)
     mapuje moduły źródłowe na odpowiadające im pliki testowe (konwencja nazw + proste
     wyszukiwanie importów bez uruchamiania testów),
   - zwraca `ContextItem(kind="file_path", ...)` z krótkim uzasadnieniem dopasowania.
2. Brak zmian lub brak powiązanych testów zwraca jawną abstynencję (`accepted=False`).
3. Brak wykonywania kodu testowego i brak mutacji repozytorium; `subprocess.run(..., shell=False, timeout=...)`.
4. Rejestracja w `SPECIALIST_FACTORIES` w `config.py` pod rodzajem `"select_tests"`.

**Odbiór:** testy na tymczasowym repo (dopasowanie po nazwie i po imporcie, brak zmian, brak
testów, timeout Gita), zielone sprawdzenia z `AGENTS.md`.

## WG-049 — specjalista `localize_error` (`mode="enrich"`)

**Poziom:** 🟢 Łatwe. **Rozmiar:** 1 PR.

**Po co:** przy pytaniach z wklejonym błędem/stack trace'em Pythona oszczędza LLM czytanie
plików po omacku — od razu wyciąga lokalne ramki z `request.workspace` i krótkie snippety
wokół wskazanych linii.

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/localize_error.py` (nowy), `src/windup_gate/config.py`,
`tests/test_localize_error.py` (nowy), `docs/opencode-handoff.md`.

**Wymagania:**

1. Read-only specjalista `LocalizeErrorSpecialist` (`mode="enrich"`):
   - wykrywa ramki stack trace'a Pythona (`File "...", line N, in ...`) w `request.text` lub
     `request.target_text`,
   - odfiltrowuje ścieżki spoza `request.workspace` (np. stdlib / `site-packages`, fail-closed
     dla symlinków),
   - zwraca krótkie `ContextItem(kind="file_slice", ...)` (np. ±5 linii wokół błędu) z numerami
     linii i nazwą wyjątku.
2. Brak stack trace'a albo brak lokalnych ramek zwraca jawną abstynencję (`accepted=False`).
3. Pomija wrażliwe pliki (`.env*`, `*.pem`, `*.key`, `data/private/`) i nie modyfikuje repo.
4. Rejestracja w `SPECIALIST_FACTORIES` w `config.py` pod rodzajem `"localize_error"`.

**Odbiór:** testy na tymczasowym repo (poprawny traceback z ramką w repo i w stdlib, brak
tracebacka, uciekający symlink, nieistniejący plik/linia poza zakresem), zielone sprawdzenia
z `AGENTS.md`.

## WG-050 — specjalista `ollama_helper` (`mode="enrich"`)

**Poziom:** 🟡 Średnie. **Rozmiar:** 1 PR.

**Po co:** pozwala dużemu modelowi (lub użytkownikowi) oddelegować bardzo proste, lokalne
zadania za **0 zł** do małego modelu uruchomionego w Ollamie (np. `bonsai-2:4b`, ~4–8 s na
wywołanie z krótkim promptem: streszczenie pliku/diffu, wstępny szkic, prosta klasyfikacja),
zawsze z jawnym timeoutem i bez obciążania głównego kontekstu.

**Kontekst z pomiaru (2026-12-23, M2 Pro 16 GB, `bonsai-2:4b` Q2_0):**

- Przez ciężki harness OpenCode (~44–49 tys. tokenów promptu): ok. 2–2,5 min na turę, gubi się
  w ścieżkach/środowisku — nie nadaje się jako agent w pętli.
- Bezpośrednio przez `/api/chat` (`think: false`, krótki prompt): 4,3–8,6 s na zadanie; **2/4**
  zadań koderskich przeszło rygorystyczne testy od razu (`cart.py`, `stats.py`), streszczenie
  `specialists/base.py` zajęło **4,51 s** (104 tokeny), lecz potrafi skracać dokładne nazwy
  symboli i mylić przypadki brzegowe w parserach.

**Zależność:** WG-017, WG-019 (ukończone).

**Pliki:** `src/windup_gate/specialists/ollama_helper.py` (nowy), `src/windup_gate/config.py`,
`gate.toml.example`, `tests/test_ollama_helper.py` (nowy), `docs/opencode-handoff.md`.

**Wymagania:**

1. Nowy specjalista `OllamaHelperSpecialist` (`mode="enrich"`) i `OllamaHelperSettings`
   korzystający wyłącznie z `stdlib` (`urllib.request`, `json`):
   - domyślnie **wyłączony** w `gate.toml.example` (`enabled = false`),
   - przyjmuje konfigurację: `model` (np. `"bonsai-2:4b"`), `url` (wyłącznie loopback
     `http://127.0.0.1:11434` lub `http://localhost:11434` — fail-closed przez walidację
     `urllib.parse.urlparse`, bez wysyłania promptów w sieć), `timeout_seconds`,
     `max_input_chars`, `max_output_tokens`, `think = false`.
2. Bezpieczeństwo danych:
   - przed wysłaniem do Ollamy przepuszcza tekst przez `telemetry.redact_text()` (albo jawnie
     odrzuca zbyt duże wejście przez `SpecialistInputError`, bez cichego ucinania),
   - nigdy nie uruchamia kodu wygenerowanego przez model; zwraca `ContextItem(kind="note",
     source="ollama_helper", ...)` z wyraźną etykietą modelu (np. `bonsai-2:4b`), żeby
     duży LLM traktował wynik jako niezweryfikowaną podpowiedź.
3. Obsługa błędów (bez cichych fallbacków):
   - brak działającej Ollamy, timeout, HTTP != 200 lub zły JSON → `SpecialistRuntimeError`
     z konkretną przyczyną,
   - puste wejście lub przekroczony `max_input_chars` → abstynencja / `SpecialistInputError`.
4. Rejestracja w `SPECIALIST_KINDS` w `config.py` pod rodzajem `"ollama_helper"`.
5. **Nie** dodawać zewnętrznych zależności (`requests`, `ollama` SDK).

**Odbiór:** testy jednostkowe na lokalnym mocku HTTP/urllib (poprawne `ContextItem`,
odrzucenie nie-loopback URL, timeout/niedostępna Ollama → `SpecialistRuntimeError`, puste
lub za duże wejście, redakcja sekretów, walidacja `gate.toml`), ręczny smoke test na
działającej Ollamie z `bonsai-2:4b` oraz zielone sprawdzenia z `AGENTS.md`.

## WG-051 — pomiar A/B: czy `ollama_helper` realnie odciąża duży model

**Poziom:** 🟢 Łatwe. **Rozmiar:** 1 mały PR (skrypt pomiarowy + krótki raport).

**Po co:** sprawdzić liczbami, czy streszczenia z małego lokalnego modelu (np. `bonsai-2:4b`)
**naprawdę** oszczędzają tokeny i czas dużego LLM, czy tylko dodają opóźnienie i przekłamania
w szczegółach. **Bez tego wyniku nie włączamy `ollama_helper` domyślnie.**

**Zależność:** WG-050.

**Pliki:** `benchmarks/eval_ollama_helper.py` (nowy), `reports/ollama-helper-ab.md` (nowy).

**Wymagania:**

1. Zestaw ok. 10 realnych, **dużych** wejść (np. długi log błędów/testów, rozbudowany
   `git diff`, dłuższy plik kodu), a nie 60-linijkowe pliki, na których duży model radzi
   sobie sam lepiej.
2. Dla każdego przypadku porównać dwa warianty:
   - **A (baseline):** pełne wejście bez `ollama_helper`,
   - **B (z `ollama_helper`):** wynik streszczenia z `bonsai-2:4b` (czas, liczba tokenów
     przed/po, zachowanie dokładnych nazw plików/linii/wyjątków).
3. Kryterium utrzymania: wyraźna redukcja tokenów wejściowych **bez** utraty kluczowych
   faktów (nazwy błędów, plików, linii) i przy akceptowalnym narzucie czasu. Jeśli wynik
   będzie negatywny — jawnie zapisać, że zostaje wyłączony lub do usunięcia.

**Odbiór:** powtarzalny raport JSON/Markdown w `reports/ollama-helper-ab.md` z dokładnymi
liczbami (czas, tokeny, błędy/halucynacje) i jasnym werdyktem: zostawiamy / ograniczamy do
dużych wejść / usuwamy.
