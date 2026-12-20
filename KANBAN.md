# WindUp Gate — tablica zadań

Aktualizacja: 2026-12-20. Źródło prawdy o statusie i właścicielu pracy.

Cel i granice systemu: [zakres projektu](docs/project-scope.md).
Plan przebudowy v2 (Pre-Router przed LLM): [plan v2](plans/v2-prerouter-architecture.md).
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

Brak.

## Gotowe do wzięcia

Zadania Fazy v2.1 (**1 zadanie = 1 PR**, nie wymagają gotowego `anna-grep`). Przed
startem uwzględnij otwarte, niezlączone jeszcze gałęzie względem `main`:
`refactor/evaluation-cleanup` (`origin/pr-8`, oparte na `chore/server-strict-json-helper`)
oraz `origin/ci/strict-checks-and-workflow` (`origin/pr-9`).

### 🟢 Łatwe

| ID | Zadanie (1 PR) | Trudność | Warunek startu |
|---|---|---|---|
| WG-025 | [Domknięcie CLI: `compare-calibration` i diagnostyka `windup-gate doctor`](docs/tasks.md#wg-025--domknięcie-cli-compare-calibration-i-diagnostyka-windup-gate-doctor) | 🟢 Łatwe | Brak (najlepiej po złączeniu gałęzi refaktoru `evaluation.py` / CI) |

### 🟡 Średnie

| ID | Zadanie (1 PR) | Trudność | Warunek startu |
|---|---|---|---|
| WG-026 | [Specjalista `tool_hints` (`mode="enrich"`) w rejestrze `Gate`, `gate.toml` i daemonie](docs/tasks.md#wg-026--specjalista-tool_hints-modeenrich-w-rejestrze-gate-gatetoml-i-daemonie) | 🟡 Średnie | WG-017, WG-019 gotowe — można brać od razu |
| WG-027 | [Warstwa routingu: `KeywordRuleRouter` i `HybridRouter` (`router.py`)](docs/tasks.md#wg-027--warstwa-routingu-keywordrulerouter-i-hybridrouter-routerpy) | 🟡 Średnie | WG-017, WG-018, WG-019 gotowe — można brać od razu |
| WG-028 | [Wzmocnienie daemona: token TCP, `--warmup` i test równoległości](docs/tasks.md#wg-028--wzmocnienie-daemona-token-tcp---warmup-i-test-równoległości) | 🟡 Średnie | WG-020 gotowe — można brać od razu |
| WG-029 | [Przegląd `data/curated/` przez człowieka, ewentualny `curated-v2` i zamrożona ocena `test`](docs/tasks.md#wg-029--przegląd-datacurated-przez-człowieka-ewentualny-curated-v2-i-zamrożona-ocena-test) | 🟡 Średnie | Wymaga decyzji Macieja w [docs/data-review.md](docs/data-review.md) (12 pytań) |
| WG-030 | [Specjalista `repo_context` (`repo_map` + `git_context`) i redakcja sekretów w `context_block`](docs/tasks.md#wg-030--specjalista-repo_context-repo_map--git_context-i-redakcja-sekretów-w-context_block) | 🟡 Średnie | WG-017, WG-019 gotowe — można brać od razu |

### 🔴 Trudne

| ID | Zadanie (1 PR) | Trudność | Warunek startu |
|---|---|---|---|
| WG-031 | [Pętla realnych danych `user-real-v1`: audyt redakcji, grupowanie i raport driftu](docs/tasks.md#wg-031--pętla-realnych-danych-user-real-v1-audyt-redakcji-grupowanie-i-raport-driftu) | 🔴 Trudne | Kod gotowy do startu po WG-021; raport driftu wymaga zebrania prywatnych logów w `data/private/` przez Macieja |
| WG-032 | [Tryb serwera MCP (`windup-gate mcp`, stdio, read-only)](docs/tasks.md#wg-032--tryb-serwera-mcp-windup-gate-mcp-stdio-read-only) | 🔴 Trudne | Po WG-026 i WG-030 (stabilny zestaw lokalnych specjalistów `enrich`) |

## Backlog

| ID | Zadanie | Trudność | Warunek startu / status |
|---|---|---|---|
| WG-022 | [Integracja adaptera `anna-grep` (`mode="enrich"`)](docs/tasks.md#wg-022--integracja-adaptera-anna-grep-modeenrich) | 🟡 Średnie | Czeka na WG-017, WG-019 oraz stabilne API/CLI projektu `anna-grep` (w rozwoju) |
| WG-023 | [Benchmark end-to-end: duży LLM z Gate (`anna-grep`) vs bez Gate](docs/tasks.md#wg-023--benchmark-end-to-end-duży-llm-z-gate-anna-grep-vs-bez-gate) | 🔴 Trudne | Czeka na WG-021 i WG-022 |
| WG-014 | [Wielojęzyczne i wieloetykietowe intencje](docs/tasks.md#wg-014--wiele-języków-i-wiele-intencji) | 🟡 Średnie+ | **Wstrzymane** na rzecz przebudowy v2. [Propozycja](docs/wg-014-multilabel-proposal.md) zachowana; wrócimy, gdy realne logi z WG-021 pokażą potrzebę uruchamiania wielu specjalistów na jednym prompcie |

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
| WG-007 | Baseline regułowy | OpenCode | [raport](reports/rule-baseline-validation.md) + JSON; reguły `keyword-rules-v2` na walidacji: accuracy 70% (14/20), macro-F1 0,7112, `non_other_coverage` 55% (11/20), `non_other_accuracy` 90,9% (10/11). Model: 70%, macro-F1 0,6976; najczęstsza klasa z `train`: 20%. Testy: 100 OK, 1 pominięty, pokrycie 99,34%; Ruff i Pyright OK. Routing i wagi bez zmian. Końcowy `test` nie był czytany ani oceniany. Reguły `v2` dobierano po pierwszym przebiegu na walidacji (`v1` 10/20); wynik nie jest niezależną oceną końcową. |
| WG-008 | Rozbudowa danych i przegląd etykiet | OpenCode | `data/curated/` (`synthetic-opencode-curated-v1`): 250 rekordów, po 50 na klasę; podział 150/50/50 (30/10/10 na klasę), 75/25/25 grup; [manifest](data/curated/manifest.json) i [build.py](data/curated/build.py) odtwarzają pliki z seedem 20261208. Fingerprinty: train `8d5649c0d8ec…`, validation `df1cd2e40b3b…`, test `8f73ef8229ea…`. `load_splits()` OK: wszystkie klasy w podziałach, 0 przeciekających grup, 0 duplikatów, 0 wspólnych tekstów z demo. Dokumentacja: [karta danych](docs/dataset-card.md) i [przegląd](docs/data-review.md). **Przegląd człowieka: oczekuje**; zbiór jest syntetyczny, więc nie dowodzi jakości na rzeczywistych wiadomościach. Nie trenowano nowego modelu i nie oceniano końcowego testu. |
| WG-009 | Notatnik „jak działa nasz klasyfikator” | OpenCode | [docs/learning-notes.md](docs/learning-notes.md) + link z README; wyjaśnia tokeny, TF-IDF, wagi, `predict`/`predict_proba`, `Policy`, metryki, podział danych i różnicę intencja/język/LLM. Przykłady sprawdzone na `models/intent.joblib`; użyto `classes_`, nie zgadywanych indeksów. Nie zmieniano modelu, danych, progów ani CLI; test nie był otwierany. Sprawdzenia: 100 testów OK, 1 pominięty, pokrycie 99,34%; Ruff i Pyright OK. Materiał dotyczy 20 syntetycznych przykładów walidacyjnych, nie realnej skuteczności. |
| WG-010 | Kalibracja i dobór progów | OpenCode | [raport](reports/calibration-validation.md) + JSON; `train_calibrated` (sigmoid, 5-fold `GroupKFold`, `ensemble=False`) i `compare_calibration` (`validation` only). Artefakty lokalne: `models/intent-curated.joblib`, `models/intent-calibrated.joblib`; stare `models/intent.joblib` bez zmian. Na 50 walidacyjnych: accuracy 0,84 dla obu; Brier 0,3851→0,3171, log loss 0,8063→0,6468, ECE 0,3131→0,1817. Progi skalibrowane 0,6701/0,4017: 30/50 przyjętych, 29 poprawnych (60%, 96,7%); niekalibrowane 0,4593/0,2361: 31/50, 30 poprawnych (62%, 96,8%). Cel 95% @ coverage ≥30% osiągnięty na walidacji, ale progi wybrano i oceniono na tych samych rekordach — wynik optymistyczny, nie niezależny. `test` nieużyty do dopasowania, progów ani oceny (`load_splits` czyta go tylko strukturalnie). Schema 1 nadal się wczytuje. Testy: 120 OK, 1 pominięty, pokrycie 96,95%; Ruff i Pyright OK. |
| WG-011 | Czas i zasoby | OpenCode | [raport](reports/performance.md) + JSON; `benchmarks/benchmark_gate.py`. macOS arm64, 12 CPU, Python 3.13.5, sklearn 1.9.1: start procesu p50/p95 83,0/123,7 ms; ładowanie modelu 1,28/24,0 ms; rozgrzana predykcja intencji 0,36/0,84 ms; rozgrzany detektor języka 0,41/0,87 ms. Zimne pierwsze wywołanie detektora 2158 ms (import torch + wagi), RSS 109,6 MB; model 26 021 B, wagi języka 67 879 025 B. Detektor opcjonalny; bez ścieżek wynik to `measured: false`, nie zero. Brak porównania z LLM i pomiaru GPU/energii. |
| WG-012 | Wybór instrukcji/narzędzi | OpenCode | [raport](reports/tool-selection.md) + JSON, [katalog](docs/tool-catalog.md), `src/windup_gate/tools.py`, `data/tool_catalog/`. 8 narzędzi, 12 zapytań walidacyjnych / 13 testowych; próg 1,0 wybrany na walidacji. Exact match 12/12 na walidacji, 12/13 na teście; recall@3 1,000 / 0,923; średni kontekst 84,8 / 71,2 znaków vs 610 dla całego katalogu. Brak pasującej pozycji daje jawną abstynencję; testowy hard case „Zrób z tego krótszą wersję” nie trafia. Brak wykonania narzędzi, API i `completed=True`. Katalog i zapytania syntetyczne, napisane razem — wynik walidacyjny nie jest niezależny. Testy: 131 OK, 1 pominięty, pokrycie 94,73%; Ruff i Pyright OK. |
| WG-013 | Embeddingi / SetFit jako porównanie | OpenCode | [raport](reports/embedding-comparison.md) + JSON; opcjonalny `EmbeddingIntentClassifier`, `benchmarks/embedding_intent.py`, extra `embeddings` w `pyproject.toml`/`uv.lock`, testy. Encoder `paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0, 384 wymiary, 479,7 MB, lokalny cache). Na walidacji: TF-IDF 0,84 accuracy / 0,8349 macro-F1; reguły 0,86 / 0,8654; embeddingi 0,68 / 0,6858. Predykcja p50/p95: 0,37/1,10 ms, 0,012/0,016 ms i 17,18/22,51 ms. Wynik negatywny dla embeddingów w tym ustawieniu; test odłożony, brak zmiany domyślnego modelu. Testy: 138 OK, 1 pominięty, pokrycie 93,24%; Ruff i Pyright OK. |
| WG-016 | Porządki techniczne i jakość bazy kodu | Antigravity | PR #1 (thermo-nuclear review R1→R2 APPROVE). Usunięto `_is_accepted()` w `evaluation.py` (jedno źródło prawdy przez `Policy`), wydzielono typowane fixture'y `write_splits`/`write_split_records` do `tests/conftest.py`, rozszerzono `pyright` o `tests/`, ujednolicono nearest-rank `percentile()`/`memory_mb()` w `benchmarks/_common.py`, dodano ochronę `--force` i lokalne `CURATED_V1_LABELS` w `data/curated/build.py`, zaktualizowano `docs/project-scope.md` i `docs/opencode-handoff.md` pod v2. Sprawdzenia: 146 passed, 1 skipped (pokrycie 92,89%), `ruff check`/`format`, `pyright`, `uv build` OK. Bez zmian wag, danych ani zewnętrznego CLI; końcowy `test` nie był oceniany. |
| WG-017 | Nowy kontrakt v2 i rejestr specjalistów (solve + enrich) | Antigravity | PR #2 (thermo-nuclear review Sonnet 5.5 R1→R2 APPROVE). Kontrakt v2 w `types.py` (`ContextItem`, `SpecialistOutcome`, `Request.workspace/extra`, `Decision.result: dict \| None`, `Decision.context`, `serialize_decision`), `LocalSpecialist` + wyjątki w `specialists/base.py`, `Gate` z wymiennym `Router` i rejestrem `specialists` bez hardcodu języka, `Policy` z osobnymi progami `solve`/`enrich` (`enrich <= solve`) i budżetem kontekstu, migracja `WindupLanguageSpecialist`, keyword args w `cli.py`, aktualizacja `docs/opencode-handoff.md`. Testy: 162 passed, 1 skipped (93,93% pokrycia) + 38 passed z rzeczywistymi lokalnymi wagami `windup-language-recog`, `ruff`, `pyright`, `uv build` OK. Taksonomia nadal używa `LABELS` (do zdjęcia w WG-018). |
| WG-018 | Dynamiczna taksonomia (odpięcie od stałej LABELS) | Antigravity | PR #3 (thermo-nuclear review DeepSeek V4.1 Flash R1→R2 APPROVE). Usunięto globalny alias `LABELS` (zostało `LEGACY_V1_LABELS` dla kodu historycznego/benchmarków); `data.py`, `training.py`, `specialists/intent.py`, `specialists/embeddings.py`, `policy.py`, `evaluation.py`, `baselines.py` działają na dynamicznej taksonomii. `Router.labels` automatycznie zasila `Policy.allowed_labels` w `Gate`; artefakty zapisują `artifact_kind` (`tfidf_intent`/`embedding_intent`) i `labels` z zachowaniem odczytu starych artefaktów schema 1/2. `evaluate()` weryfikuje `train_fingerprint` i uruchamia baseline regułowy warunkowo; `select_policy_thresholds()` używa 2D suffix-sum z `max_grid` (równoważność brute-force + 2000 predykcji). Wydzielono `text.py`, ujednolicono reguły `baselines.py` (`keyword-rules-v3`) i jawne wzorce słów/`*` w `tools.py`/`catalog.json`. Testy: 184 passed, 1 skipped (93,04%), `ruff`, `pyright`, `uv build` OK. Końcowy `test` nie był oceniany. |
| WG-019 | Konfiguracja `gate.toml` i modernizacja CLI (`preflight`) | Antigravity | PR #4 (thermo-nuclear review Sonnet 5.5 R1→R2 APPROVE). Dodano `config.py` (wbudowane `tomllib`, zero nowych zależności, leniwy import ML bez `sklearn` przy `import windup_gate`, ścieżki względne względem `gate.toml`, rejestr `SPECIALIST_FACTORIES`, `BuiltGate`, surowe `policy_overrides` bez cichego przycinania, walidacja etykiet względem `router.labels`), rozszerzono `cli.py` o `train --calibrated --folds`, `preflight <prompt> [--workspace] [--config] [--include-context-block]` z dynamicznym ogrodzeniem odpornym na iniekcję oraz ogólny komunikat błędu z nazwą handlera. Zaktualizowano `README.md` i `docs/opencode-handoff.md`. Testy: 209 passed, 1 skipped (pokrycie 93,98%), `ruff`, `pyright`, `uv build` OK. |
| WG-020 | Lokalny daemon (`windup-gate serve`) i hook przed LLM | Antigravity | PR #5 (thermo-nuclear review Sonnet 5.5 R1→R2→R3 APPROVE). Dodano `server.py` (`GateService`, stdlib, wyłącznie `127.0.0.1` z kontrolą `Host` i `Content-Type: application/json` lub Unix socket `0700` dir / `umask 0177` + `0600` z fail-closed sondą aktywnego daemona, kontrolą i-węzła i UID klienta, lock z timeoutem `503`, ścisły parser JSON odrzucający `NaN`/`Infinity`/`1e999`/`RecursionError`, granica HTTP `500`, `serve_until_signal` instalujący SIGTERM/SIGINT przed `on_ready`), ścisły kontrakt wire (`serialize_request`/`deserialize_request`/`deserialize_decision`) w `types.py`, podkomendę `serve` oraz fail-open klienta `preflight --socket/--url --timeout` w `cli.py` (z leniwymi importami ML i rozwiązywaniem względnego `--workspace`). Dokumentacja hooka `UserPromptSubmit` (`-- "$PROMPT"`, katalog `0700`) i pomiary latencji w `docs/integration-hooks.md` (zimne CLI PyTorch mediana 2285 ms vs ciepły daemon CLI `--socket` 97,9 ms / klient Python 1,44 ms). Sprawdzenia: 232 passed, 1 skipped (pokrycie 91,98%), `ruff`, `pyright`, `uv build` OK. Ograniczenia: Unix socket tylko na systemach POSIX; brak uwierzytelniania bearer-tokenem dla trybu TCP (zalecany Unix socket); końcowy `test` nie był oceniany. |
| WG-021 | Lokalna telemetria i pętla prawdziwych danych | Antigravity | Gałąź `feat/wg-021-telemetry`. Dodano `src/windup_gate/telemetry.py` (domyślnie wyłączony, thread-safe `TelemetryLogger` piszący JSONL do `data/private/logs.jsonl` z uprawnieniami `0700`/`0600`, `redact_text()` dla sekretów i ścieżek użytkownika bez zmiany `Decision.request.text`, `export_samples()` z deduplikacją, `source="user-real-v1"`, deterministycznym `group_id`/`id`, ochroną `--force` i blokadą zapisu do `data/demo`, `data/curated`, `reports`). Podpięto `Gate(..., telemetry=None)` (zapis `specialist_latency_ms`, błąd `OSError` na `stderr` bez blokowania routingu) oraz flagi `--telemetry-log`, `--telemetry-no-text`, `--telemetry-keep-paths` (odrzucane przy `--socket`/`--url`) i komendę `export-logs` w `cli.py`. Zweryfikowano `.gitignore` (`data/private/` ignorowane). Zaktualizowano kontrakt w `docs/opencode-handoff.md`. Sprawdzenia: 246 passed, 1 skipped (pokrycie 92,24%), `ruff check`, `ruff format --check`, `pyright`, `uv build` OK. Ograniczenia: redakcja jest oparta na wzorcach regex (nie gwarantuje wykrycia nietypowych sekretów); nie oceniano końcowego zbioru `test` i nie zebrano jeszcze realnych logów użytkownika. |
| WG-024 | Aktualizacja dokumentacji v2, `gate.toml.example` i szablon hooka | OpenCode | `README.md` (realne ścieżki `models/intent-calibrated.joblib`/`intent-curated.joblib`/`intent.joblib`, `train --calibrated --folds`, `score`/`score_kind`, moduły v2 i komendy CLI), nowy `gate.toml.example`, wykonywalny `examples/windup-gate-preflight.sh` (fail-open, `-- "$PROMPT"`), `docs/integration-hooks.md` (telemetria po stronie `serve --telemetry-log`, nie klienta `preflight --socket`), `docs/opencode-handoff.md`. Sprawdzenia: `load_config(Path("gate.toml.example"))` i `build_gate()` OK; `windup-gate preflight ... --config gate.toml.example` → `route=assist`, `sigmoid_calibrated_probability`; `bash -n` i test szablonu hooka (prompt `--test prompt`, brak binarki → exit 0 bez outputu); własny check linków/kotwic w zmienionych Markdown 0 błędów; `git diff --check` czyste. Bez zmian w `src/`, danych i wagach; końcowy `test` nie był oceniany. |

## Blokady

- Brak rzeczywistych danych użytkownika. Przykłady demo i `data/curated/` są syntetyczne i służą uruchomieniu procesu; przegląd etykiet curated przez człowieka nadal oczekuje.
- Lokalna identyfikacja języka wymaga jawnego skonfigurowania źródeł i wag istniejącego detektora; setup w README.
- Model demo nie spełnia docelowej jakości: macro-F1 0,6976, zaakceptowane 2/20, poprawne 1/2. Wysokie score może być błędne.

## Historia przekazania

- 2026-10-09: Codex rozpoczął i ukończył WG-001–005 na gałęzi `main`.
- Commity lokalne: `902ab2e` i `ff1259a` — testy RED; `30fa005` — działający prototyp GREEN.
- Repozytorium jest lokalne; nie skonfigurowano zdalnego repo ani nie wykonano push.
- 2026-10-10: WG-006 ukończone przez Codex; użyto istniejącego repo i wag użytkownika, bez budowy nowego detektora. Commity `ae9fb58`, `e73e04f`, `33925ba` opisują integrację i testy; `5058035` dodaje wyjaśniony fallback niezgodnego checkpointu.
- 2026-10-10: WG-015 ukończone; rozdzielono opis projektu, wymagania zadań i instrukcję OpenCode. WG-007–009 nadal wolne; nie przypisano pracy automatycznie.
- 2026-12-08: WG-007 ukończone przez OpenCode. Dodano `baselines.py`, sekcję `baselines` w `evaluation.py`, testy i raport walidacyjny. Nie zmieniano routingu, progów, danych ani wag. Reguły `v2` dobierano po pierwszym przebiegu na walidacji; końcowy test pozostał odłożony.
- 2026-12-08: WG-008 ukończone przez OpenCode na poziomie przygotowania danych. Powstał syntetyczny `data/curated/` (250 rekordów, po 50 na klasę, podział 150/50/50), karta danych i lista przeglądu. Zmiana nie trenowała modelu i nie oceniała testu; przegląd człowieka jest oznaczony jako oczekujący.
- 2026-12-08: WG-009 ukończone przez OpenCode. Dodano `docs/learning-notes.md` z linkiem z README; przykłady liczbowe sprawdzono na istniejącym modelu. Nie zmieniano kodu, danych, progów ani CLI.
- 2026-12-08: WG-010 ukończone przez OpenCode. Dodano kalibrację sigmoid na grupowanych foldach `train`, porównanie Brier/log loss/ECE, dobór progów na walidacji i jawny raport. Stare wagi i domyślne progi `Policy` pozostały bez zmian; `test` nie był oceniany. Progi są rekomendacją z walidacji, nie niezależną gwarancją.
- 2026-12-08: WG-011 ukończone przez OpenCode. Dodano `benchmarks/benchmark_gate.py` i raport wydajności; pomiar lokalny, bez sieci i bez zmian aplikacji. Detektor języka zmierzono z lokalnymi wagami; bez nich skrypt jawnie zwraca „nie zmierzono”.
- 2026-12-08: WG-012 ukończone przez OpenCode. Dodano mały katalog narzędzi, deterministyczny selektor leksykalny, zbiór zapytań walidacyjnych/testowych, testy i raport. To wskazanie kandydatów, bez wykonania narzędzi; katalog i zapytania są syntetyczne, więc wyniki nie są niezależnym benchmarkiem.
- 2026-12-08: WG-013 ukończone przez OpenCode. Dodano opcjonalny klasyfikator embeddingowy i eksperyment porównawczy. Wynik jest negatywny dla mini-encodera na tym zbiorze; nie zmieniono domyślnego modelu ani routingu. Nowa zależność jest opcjonalna, a `uv.lock` zaktualizowany.
- 2026-12-08: WG-014 zatrzymane na etapie propozycji. Wybrano pierwszy podproblem: wiele etykiet; drugi język odłożony. Powstała propozycja danych, kontraktu, metryk i migracji. Implementacja wymaga decyzji Macieja i osobnej karty z zakresem plików.
- 2026-12-14: Przegląd kodu i pivot architektoniczny na **v2 (Pre-Router przed LLM)** z obsługą trybu `solve` (`windup-language-recog`) oraz `enrich` (przyszły `anna-grep` i kolejne narzędzia). Powstał [plan przebudowy v2](plans/v2-prerouter-architecture.md) oraz karty zadań WG-016–WG-023 w [docs/tasks.md](docs/tasks.md); WG-014 wstrzymane w Backlog. Tylko dokumentacja i plan; kod, dane i wagi bez zmian.
- 2026-12-20: Rozpisano fazę v2.1 (WG-024–WG-032) jako zadania 1 PR podzielone na poziomy trudności (🟢 Łatwe, 🟡 Średnie, 🔴 Trudne), niezależne od `anna-grep`. Tylko dokumentacja (`KANBAN.md`, `docs/tasks.md`); kod, dane i wagi bez zmian.
- 2026-12-20: WG-024 ukończone przez OpenCode. Zaktualizowano `README.md` (realne artefakty `models/`, opis `train --calibrated`, `score`/`score_kind`, moduły v2 i komendy CLI), dodano `gate.toml.example` i wykonywalny `examples/windup-gate-preflight.sh` (fail-open, `-- "$PROMPT"`), przeniesiono szablon hooka z `docs/integration-hooks.md` i dopisano jawnie, że telemetria w trybie daemona działa po stronie `serve --telemetry-log`; zaktualizowano `docs/opencode-handoff.md`. Sprawdzenia: `load_config(Path("gate.toml.example"))` i `build_gate()` OK, `preflight --config gate.toml.example` → `route=assist` z `sigmoid_calibrated_probability`, `bash -n` i test fail-open hooka, 0 błędów lokalnych linków/kotwic, `git diff --check` czyste. Bez zmian w `src/`, danych i wagach; końcowy `test` nie był oceniany.
