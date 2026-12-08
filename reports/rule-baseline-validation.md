# Baseline regułowy na walidacji

Data: 2026-12-08 (Asia/Tokyo). Pełny wynik: [rule-baseline-validation.json](rule-baseline-validation.json).

Porównanie trzech metod rozpoznania intencji: modelu TF-IDF, najczęstszej klasy z `train`
i deterministycznych reguł słów kluczowych. To nadal walidacja na danych syntetycznych,
nie ocena skuteczności na rzeczywistych wiadomościach i nie pomiar wykonania zadań.

## Uruchomienie

```bash
uv sync --locked
.venv/bin/windup-gate evaluate --data data/demo --model models/intent.joblib \
  --split validation --output reports/rule-baseline-validation.json
```

Użyto istniejącego `models/intent.joblib`; nie trenowano i nie nadpisano wag.
`evaluate()` zachowuje dotychczasowe pola i argumenty CLI, a wynik rozszerza o sekcję
`baselines` z częściami `majority` i `keyword`. Routing i `Policy` nie zostały zmienione.

## Dane i wersje

| Element | Wartość |
|---|---|
| Źródło danych | `synthetic-codex-demo-v1` (syntetyczne, autor: Codex) |
| Podział oceny | `validation`, 20 rekordów |
| Fingerprint walidacji | `5191ff8ccc1aed3626a86cd19587d0bb79c4c433f9bfd4089a5265fce4e8950e` |
| Trening | 60 rekordów, fingerprint `c1891f61595dbfab3de684b11ae2917bb3a385a28f9986a0d14aebe863a6262e` |
| Model | `tfidf-logreg-v1-c1891f61595d`, seed 42, utworzony 2026-10-09 |
| Reguły | `keyword-rules-v2` |
| Biblioteki | scikit-learn 1.9.1, Python 3.13.5 |

Trening i walidacja korzystają z tych samych rekordów i kolejności etykiet
`LABELS` co ocena modelu. Baseline najczęstszej klasy nadal pochodzi wyłącznie z `train`;
jego etykieta to `detect_language`.

## Reguły `keyword-rules-v2`

1. **Normalizacja:** NFKC, `casefold`, scalenie białych znaków (ta sama funkcja co przy
   sprawdzaniu danych).
2. **Dopasowanie:** każda reguła to lista polskich rdzeni; dopasowanie zaczyna się na
   granicy słowa i pozwala na końcówki („przetłumacz”, „przetłumaczy”). Nie ma dopasowania
   w środku wyrazu. Reguły mają identyfikatory, np. `translate.request` albo
   `code_help.error`.
3. **Konflikt i kolejność:** jeśli niezanegowane dopasowania wskazują więcej niż jedno
   zadanie, wynikiem jest `other` z powodem `conflict`. Przykład: „Przetłumacz raport
   i streść go”. Reguły są sprawdzane w stałej kolejności z listy `RULES`; etykieta zależy
   tylko od zbioru niezanegowanych etykiet, więc kolejność nie zmienia wyniku, a lista
   dopasowań jest deterministyczna.
4. **Negacja:** znacznik `nie`, `zamiast` lub `bez` bezpośrednio przed dopasowanym słowem
   wyłącza to dopasowanie. Przykłady: „Nie tłumacz tekstu, tylko wymyśl tytuł” daje
   `other`, a „Nie tłumacz raportu, tylko go streść” daje `summarize`. To tylko sąsiedztwo
   słów, nie pełne rozumienie polskiej negacji.
5. **Brak dopasowania:** pusty lub nierozpoznany tekst daje `other`.
6. **Wyjątek język docelowy:** „na język angielski” jest celem tłumaczenia, więc nie
   uruchamia reguły wykrywania języka.
7. **Wynik:** etykieta, powód, wersja reguł i lista dopasowań (identyfikator, fragment,
   informacja o negacji). To nie jest prawdopodobieństwo; reguły nie zwracają `1.0`
   i nie zmieniają typu `Prediction`.

## Wynik

| Metoda | Accuracy | Macro-F1 | Inne niż `other` | Poprawność innych niż `other` |
|---|---|---|---|---|
| Model TF-IDF | 70% (14/20) | 0,6976 | nie dotyczy | pokrycie polityki 10% (2/20), poprawne 1/2 |
| Najczęstsza klasa z `train` | 20% (4/20) | — | nie dotyczy | nie dotyczy |
| Reguły `v2` | 70% (14/20) | 0,7112 | 55% (11/20) | 90,9% (10/11) |

`non_other_coverage` i `non_other_accuracy` dotyczą wyłącznie wyników reguł innych niż
`other`. Nie są tym samym co `coverage` polityki (udział predykcji modelu przyjętych przez
progi) ani tym samym co wykonanie zadania. Reguła może wskazać `translate`, choć Gate nadal
nie tłumaczy. Przy zerowej liczbie wyników innych niż `other` pole
`non_other_accuracy` ma wartość `null`; pokrywa to test.

Macierz pomyłek reguł, kolejność etykiet jak w raporcie:

```text
              code_help  detect_language  other  summarize  translate
code_help             2                0      2          0          0
detect_language       0                3      1          0          0
other                 0                0      4          0          0
summarize             0                0      1          3          0
translate             0                1      1          0          2
```

Błędy reguł z dopasowaniami (pełne fragmenty w JSON):

| ID | Oczekiwane | Wynik | Powód | Dopasowania |
|---|---|---|---|---|
| `demo-detect_language-07-0` | `detect_language` | `other` | brak dopasowania | — |
| `demo-translate-06-0` | `translate` | `other` | brak dopasowania | — |
| `demo-translate-07-0` | `translate` | `detect_language` | pojedyncza intencja | `detect_language.language_adverb` („polsku”) |
| `demo-summarize-07-1` | `summarize` | `other` | brak dopasowania | — |
| `demo-code_help-06-0` | `code_help` | `other` | brak dopasowania | — |
| `demo-code_help-06-1` | `code_help` | `other` | brak dopasowania | — |

Reguły mają wyższą macro-F1 i większy udział wyników innych niż `other` niż model
w tym przebiegu, ale przy podobnej accuracy. Nie oznacza to, że reguły są lepsze:
- częścią przewagi jest 4/4 poprawnych `other` uzyskanych przez brak dopasowania,
- model odrzuca prawie wszystko przez progi, więc jego `coverage` nie jest porównywalne
  z `non_other_coverage` reguł,
- zbiór ma 20 syntetycznych przykładów, a wynik 10/11 nie pozwala wiarygodnie oszacować
  przyszłej poprawności.

## Dobór na walidacji

Pierwszy, niezależny przebieg reguł `v1` dał na walidacji 10/20. Po zobaczeniu błędów
dodano rdzenie „skróć”/„skrót” oraz wyjątek „na język …” (cel tłumaczenia). Wersja `v2`
dała 14/20. To **dobór na walidacji**, nie niezależna ocena końcowa. Nie czytano ani nie
oceniano końcowego zbioru `test`.

## Ograniczenia

- Reguły to ręczne heurystyki; nie rozumieją parafraz ani pełnej polskiej negacji.
  Negacja działa tylko dla słowa bezpośrednio przed dopasowaniem.
- Złożone zadania są wykrywane jako konflikt tylko wtedy, gdy oba człony pasują do reguł.
  „Przetłumacz mail i napisz odpowiedź” nadal daje `translate`, nie `other`.
- Dopasowanie pozwala na końcówki, więc może złapać wyraz o podobnym rdzeniu.
- Brak reguły dla części sformułowań („angielska wersja”, „zapytanie SQL”, „zwięźlej”).
- Walidacja jest syntetyczna i mała. Nie jest dowodem skuteczności na rzeczywistych
  wiadomościach ani oszczędności kosztów LLM.
- Rozpoznanie intencji nie jest wykonaniem zadania. `assist` i `fallback` nadal mają
  `completed=False`.

## Weryfikacja aplikacji

```bash
.venv/bin/python -m pytest -q --cov=windup_gate --cov-report=term-missing --cov-fail-under=80
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pyright
```

Wynik: 100 testów przechodzi, 1 pominięty (opcjonalne rzeczywiste wagi detektora języka),
pokrycie 99,34%; Ruff i Pyright bez błędów. Testy obejmują pojedyncze intencje, nieznany
tekst, konflikt, negację, wielkość liter i granice słów, deterministyczność, pola raportu
oraz zerową liczbę wyników innych niż `other`. Pokrycie testami nie mierzy jakości AI.
