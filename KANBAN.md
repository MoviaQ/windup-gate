# WindUp Gate — tablica zadań

Aktualizacja: 2026-10-10 (Asia/Tokyo). Źródło prawdy o statusie i właścicielu pracy.

Cel i granice systemu: [zakres projektu](docs/project-scope.md).
Wymagania i odbiór: [karty zadań](docs/tasks.md).
Start nowej sesji: [instrukcja dla OpenCode](docs/opencode-handoff.md).

## Zasady przejmowania

1. Przed edycją sprawdź `git status` i tę tablicę.
2. Weź zadanie z „Gotowe do wzięcia”: ustaw właściciela (`Codex`, `OpenCode`, `Maciej`) i przenieś do „W toku”. Zapisz to przed zmianami w kodzie.
3. Jedno zadanie ma jednego właściciela. Nie cofaj zmian innych osób/agentów.
4. Szanuj zakres plików. Zmiana wspólnego interfejsu wymaga uzgodnienia z właścicielem zależnego zadania.
5. Przy ukończeniu wpisz dowód: komendę testową, wynik i opcjonalny commit. „Przegląd” oznacza, że autor skończył, ale odbiór jeszcze trwa.
6. Jeśli pracujemy w różnych checkoutach, sam Markdown nie jest blokadą: synchronizujemy tablicę przez Git przed przejęciem. Dwie sesje w jednym katalogu widzą zmiany od razu, lecz równoczesny zapis nadal może się zderzyć.

## W toku

| ID | Zadanie | Właściciel | Rezerwacja |
|---|---|---|---|
| WG-007 | Baseline regułowy | OpenCode | `src/windup_gate/baselines.py`, `evaluation.py`, `tests/test_baselines.py`, `tests/test_pipeline.py`, `reports/rule-baseline-validation.*` |
| WG-008 | Rozbudowa danych i przegląd etykiet | OpenCode | `data/curated/`, `docs/dataset-card.md`, `docs/data-review.md` |
| WG-011 | Czas i zasoby | OpenCode | `benchmarks/benchmark_gate.py`, `tests/test_benchmark.py`, `docs/benchmark.md`, `reports/performance.md` i JSON; bez zmiany aplikacji |
| WG-016 | Kontrola zamrożonego zbioru curated | OpenCode | `tests/test_curated_data.py`; manifest, liczebności, fingerprinty, odtwarzalność podziału; semantyczny przegląd AI tylko train/validation |
| WG-010 | Kalibracja i dobór progów | OpenCode | Izolowany eksperyment: `experiments/calibration*.py`, `tests/test_calibration.py`, `docs/calibration-protocol.md`, nowe `reports/calibration*`, lokalne nowe artefakty w `models/`. Gate/Policy/CLI i stare wagi bez zmian; tylko train i validation curated; jawnie wstępne wyniki syntetyczne. |

Praca lokalna w worktree `../windup-gate-wg009`, gałąź
`docs/wg009-learning-notes`. Tablicę i karty aktualizuje wyłącznie orkiestrator.
Repo nie ma zdalnego `origin`; inne sesje muszą sprawdzać także tę tablicę.

## Gotowe do wzięcia

Brak. WG-007 i WG-008 przejęte; dalsze zadania uruchamiamy po sprawdzeniu zależności.

## Backlog

| ID | Zadanie | Właściciel | Zależność |
|---|---|---|---|
| WG-012 | [Selekcja instrukcji/narzędzi z małego katalogu](docs/tasks.md#wg-012--wybór-instrukcjinarzędzi) | — | WG-008; osobne etykiety i metryka recall |
| WG-013 | [Porównanie z embeddingami / SetFit](docs/tasks.md#wg-013--embeddingi--setfit-jako-porównanie) | — | WG-008, WG-011 |
| WG-014 | [Wielojęzyczne i wieloetykietowe intencje](docs/tasks.md#wg-014--wiele-języków-i-wiele-intencji) | — | WG-008; obecny model ma ograniczony zakres |

## Przegląd

Brak.

## Gotowe

| ID | Zadanie | Właściciel | Dowód |
|---|---|---|---|
| WG-000 | Plan nauki i wdrożenia | Codex | `plans/windup-gate-plan.md` |
| WG-001 | Środowisko i szkielet | Codex | `uv sync --locked`, CLI w nowym procesie, `uv build` — OK |
| WG-002 | Dane demo i walidator podziałów | Codex | 100 syntetycznych rekordów 60/20/20; `pytest tests/test_data.py` — 10 testów OK |
| WG-003 | Trening, zapis i odczyt klasyfikatora | Codex | `windup-gate train`; round-trip i brak dopasowania cech na walidacji/teście sprawdzone testami |
| WG-004 | Routing i CLI z fallbackiem | Codex | 46 testów OK, pokrycie 98,94%; Ruff i Pyright OK; `assist`/`fallback`, bez lokalnego wykonania |
| WG-005 | Raport demonstracyjny | Codex | `reports/demo-validation.md` i JSON; 20 przykładów walidacyjnych, jawne błędy; test modelu nadal odłożony |
| WG-006 | Integracja istniejącego `MoviaQ/windup-language-recog` | Codex | `reports/language-integration.md`; 83 testy z rzeczywistymi wagami OK, pokrycie 99,24%; CLI zwraca `local` i język; zachowane `und`, brak sieci i treningu |
| WG-015 | Rozpisanie zakresu i kart zadań dla OpenCode | Codex | `docs/project-scope.md`, karty WG-007–014 w `docs/tasks.md`, nowa instrukcja przejęcia i prompt; 43 lokalne linki/kotwice sprawdzone, `git diff --check` OK. Tylko dokumentacja; kod, dane i wagi bez zmian. Brak nowych pomiarów jakości AI. |
| WG-009 | [Jak działa nasz klasyfikator](docs/learning-notes.md) | OpenCode | Bloki Python wykonane kolejno z istniejącymi zaufanymi wagami: słownik 365 cech, przykładowe `translate` 0,7594, obcy tekst `fallback no_known_features`; `.venv/bin/python -m pytest -q` — 82 passed, 1 skipped (opcjonalne rzeczywiste wagi detektora języka); `git diff --check` OK. Jedno niezależne review i runda poprawek, ponowne wykonanie przykładów i testów przez orkiestratora. Dane syntetyczne; detektora nie uruchamiano, test modelu nie był oceniany ani używany do przykładów. Loader ewaluacji odczytuje wszystkie podziały tylko do kontroli danych. |

## Dalszy plan i ślad pracy

- 2026-10-10: Maciej zlecił prowadzenie kolejnych zadań z tablicy i dopisywanie
  osobnych kart dla prac odkrytych po drodze. Każde zadanie przejmujemy oddzielnie;
  nowe pomysły nie są automatycznie ukończone ani wdrożone.
- Kolejność zależności: WG-007 i WG-008, następnie WG-010/WG-011, dalej
  WG-012/WG-013 oraz propozycja WG-014. Przegląd danych przez człowieka pozostaje
  oczekujący, dopóki Maciej faktycznie go nie przeprowadzi.
- WG-012 wymaga uzgodnienia małego katalogu instrukcji/narzędzi; WG-014 wymaga
  wyboru jednego rozszerzenia (drugi język poleceń albo wiele intencji).
- Przeniesienie do głównego katalogu wymaga zachowania zastanych zmian WG-015.
  W worktree skopiowano ich bazową dokumentację bez modyfikacji; nie stanowi to
  nowej implementacji OpenCode. Nie wykonano commitów, push ani merge.

## Blokady

- Brak rzeczywistych danych użytkownika. Przykłady demo są syntetyczne i służą uruchomieniu procesu.
- Lokalna identyfikacja języka wymaga jawnego skonfigurowania źródeł i wag istniejącego detektora; setup w README.
- Model demo nie spełnia docelowej jakości: macro-F1 0,6976, zaakceptowane 2/20, poprawne 1/2. Wysokie score może być błędne.

## Historia przekazania

- 2026-10-09: Codex rozpoczął i ukończył WG-001–005 na gałęzi `main`.
- Commity lokalne: `902ab2e` i `ff1259a` — testy RED; `30fa005` — działający prototyp GREEN.
- Repozytorium jest lokalne; nie skonfigurowano zdalnego repo ani nie wykonano push.
- 2026-10-10: WG-006 ukończone przez Codex; użyto istniejącego repo i wag użytkownika, bez budowy nowego detektora. Commity `ae9fb58`, `e73e04f`, `33925ba` opisują integrację i testy; `5058035` dodaje wyjaśniony fallback niezgodnego checkpointu.
- 2026-10-10: WG-015 ukończone; rozdzielono opis projektu, wymagania zadań i instrukcję OpenCode. WG-007–009 nadal wolne; nie przypisano pracy automatycznie.
