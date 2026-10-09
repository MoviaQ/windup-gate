# WindUp Gate — tablica zadań

Aktualizacja: 2026-10-09 (Asia/Tokyo). Źródło prawdy o statusie i właścicielu pracy.

## Zasady przejmowania

1. Przed edycją sprawdź `git status` i tę tablicę.
2. Weź zadanie z „Gotowe do wzięcia”: ustaw właściciela (`Codex`, `OpenCode`, `Maciej`) i przenieś do „W toku”. Zapisz to przed zmianami w kodzie.
3. Jedno zadanie ma jednego właściciela. Nie cofaj zmian innych osób/agentów.
4. Szanuj zakres plików. Zmiana wspólnego interfejsu wymaga uzgodnienia z właścicielem zależnego zadania.
5. Przy ukończeniu wpisz dowód: komendę testową, wynik i opcjonalny commit. „Przegląd” oznacza, że autor skończył, ale odbiór jeszcze trwa.
6. Jeśli pracujemy w różnych checkoutach, sam Markdown nie jest blokadą: synchronizujemy tablicę przez Git przed przejęciem. Dwie sesje w jednym katalogu widzą zmiany od razu, lecz równoczesny zapis nadal może się zderzyć.

## W toku

| ID | Zadanie | Właściciel | Zakres | Warunek ukończenia |
|---|---|---|---|---|
| WG-001 | Środowisko i szkielet | Codex | `pyproject.toml`, `.gitignore`, `README.md` | Instalacja i CLI działają |
| WG-002 | Dane demonstracyjne i walidator podziału | Codex | `data/demo/`, `src/windup_gate/data.py`, `docs/taxonomy.md` | Brak przecieków ID, grup i tekstów; dane oznaczone jako syntetyczne |
| WG-003 | Trening, zapis, odczyt klasyfikatora | Codex | `src/windup_gate/training.py`, `src/windup_gate/specialists/intent.py` | TF-IDF + regresja logistyczna, odtwarzalny artefakt |
| WG-004 | Routing i CLI z fallbackiem | Codex | `src/windup_gate/types.py`, `policy.py`, `gate.py`, `cli.py`, `tests/` | Testy pustych, niepewnych i nieznanych wejść; zachowany oryginał |
| WG-005 | Raport demonstracyjny | Codex | `src/windup_gate/evaluation.py`, `reports/` | Macro-F1, coverage, poprawność zaakceptowanych predykcji; bez deklaracji jakości produkcyjnej |

## Gotowe do wzięcia

Zadania poniżej staną się gotowe po zakończeniu WG-001–005. OpenCode nie ma jeszcze przypisanego zadania.

| ID | Zadanie | Właściciel | Zakres | Zależność / odbiór |
|---|---|---|---|---|
| WG-006 | Detektor języka i lokalny handler | — | `specialists/language.py`, `handlers/`, nowe testy | WG-004; jawne `target_text`, brak automatycznego pobierania przy predykcji, test braku wag |
| WG-007 | Baseline regułowy | — | `baselines.py`, nowe testy | WG-005; ten sam zbiór i metryki, bez strojenia na teście |
| WG-008 | Rozbudowa danych i przegląd etykiet | — | `data/curated/`, `docs/dataset-card.md` | WG-002; pochodzenie, grupowanie parafraz, osobny odłożony test |
| WG-009 | Notatnik „jak działa nasz klasyfikator” | — | `docs/learning-notes.md` | WG-003; cechy, wagi, trening i predykcja na przykładzie |

## Backlog

| ID | Zadanie | Właściciel | Zależność |
|---|---|---|---|
| WG-010 | Kalibracja i dobór progów na lepszych danych | — | WG-008; nie używać końcowego testu do strojenia |
| WG-011 | Pomiar czasu ładowania, p50/p95, RAM | — | WG-005 |
| WG-012 | Selekcja instrukcji/narzędzi z małego katalogu | — | WG-008; osobne etykiety i metryka recall |
| WG-013 | Porównanie z embeddingami / SetFit | — | WG-008, WG-011 |
| WG-014 | Wielojęzyczne i wieloetykietowe intencje | — | WG-008; obecny model ma ograniczony zakres |

## Przegląd

Brak.

## Gotowe

| ID | Zadanie | Właściciel | Dowód |
|---|---|---|---|
| WG-000 | Plan nauki i wdrożenia | Codex | `plans/windup-gate-plan.md` |

## Blokady

- Brak rzeczywistych danych użytkownika. Przykłady demo są syntetyczne i służą uruchomieniu procesu.
- Do czasu WG-006 żadna ścieżka nie wykonuje lokalnej identyfikacji języka.
