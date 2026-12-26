# Przejęcie pracy w OpenCode / sesji agentowej

## Cel w jednym akapicie

Budujemy lokalny pre-router (pre-flight) przed dużym LLM: małe lokalne modele przejmują proste
zadania w całości (`local`, `completed=True`, np. `windup-language-recog`) albo przygotowują
ustandaryzowany kontekst dla dużego modelu (`enrich`, `completed=False`, np. przyszły `anna-grep`),
a w razie braku pewności lub błędu bezpiecznie odstępują (`fallback`, `completed=False`).
Gate nie wywołuje zewnętrznych API LLM ani nie wykonuje ukrytych zapytań sieciowych.

## Kolejność czytania

1. [AGENTS.md](../AGENTS.md) — zasady pracy i komendy weryfikacji.
2. [README.md](../README.md) — uruchomienie i bieżące zachowanie CLI.
3. [Zakres projektu](project-scope.md) — cel, niezmienniki i stan po v1.
4. [Plan przebudowy v2](../plans/v2-prerouter-architecture.md) — docelowa architektura pre-routera.
5. [KANBAN.md](../KANBAN.md) — aktualny status i właściciele zadań.
6. [Karta wybranego zadania](tasks.md) oraz kontrakt poniżej.

Sprawdź `git status` i tablicę przed edycją. Zadanie przejmujesz dopiero po wpisaniu właściciela
i przeniesieniu go do „W toku” w `KANBAN.md`. Nie nadpisuj cudzych zmian ani istniejących wag.

## Aktualna kolejka zadań v2

Wszystkie zadania v1 (WG-001–WG-013, WG-015) są ukończone; WG-014 jest wstrzymane w Backlog.
Kolejne etapy przebudowy v2 opisują karty w [docs/tasks.md](tasks.md#faza-v2--przebudowa-na-pre-router-przed-llm):

| Zadanie | Rezultat | Zależności |
|---|---|---|
| WG-016 | Porządki techniczne (`evaluation.py`, `conftest.py`, `pyright` dla testów, helpery `benchmarks/`, ochrona `data/curated/build.py`) | Brak |
| WG-017 | Kontrakt v2 (`ContextItem`, `SpecialistOutcome`, `LocalSpecialist` w trybach `solve`/`enrich`), wymienny `Router`, rejestr specjalistów w `Gate`, osobne progi i budżet kontekstu w `Policy` | WG-016 |
| WG-018 | Dynamiczna taksonomia bez sztywnej 5-tki `LABELS` w core | WG-017 |
| WG-019 | Konfiguracja `gate.toml` oraz CLI `preflight` i `train --calibrated` | WG-017, WG-018 |
| WG-020 | Lokalny daemon `windup-gate serve` (127.0.0.1 / Unix socket) i opis hooka przed LLM | WG-019 |
| WG-021 | Opcjonalna lokalna telemetria (`data/private/logs.jsonl`) i eksport próbek | WG-019 |

Kolejna faza v2.1 (WG-024–WG-032, zadania niezależne od `anna-grep`) jest opisana w
[KANBAN.md](../KANBAN.md) i w sekcji
[Faza v2.1 w docs/tasks.md](tasks.md#faza-v21--zadania-niezależne-od-anna-grep-1-zadanie--1-pr).

Realizuj **jedno** zadanie na sesję/PR, zgodnie z jego zakresem plików i kryteriami odbioru.

## Przygotowanie i sprawdzenia

Uruchamiaj polecenia z katalogu repozytorium:

```bash
uv sync --locked
.venv/bin/python -m pytest -q --cov=windup_gate --cov-report=term-missing --cov-fail-under=80
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pyright
uv build
```

Przy zmianach w `benchmarks/` lub skryptach narzędziowych sprawdzaj je dodatkowo przez `ruff check/format`.

Wzorcowa lokalna konfiguracja: [`gate.toml.example`](../gate.toml.example) (skopiuj jako
`gate.toml`), a szablon hooka `UserPromptSubmit`:
[`examples/windup-gate-preflight.sh`](../examples/windup-gate-preflight.sh).

Nie nadpisuj `models/intent.joblib` ani zamrożonych plików w `data/curated/`.
Nie uruchamiaj końcowego `evaluate --split test` przy rutynowych zmianach aplikacji.
Opcjonalny test rzeczywistych wag detektora języka uruchamiamy jawnie po przygotowaniu lokalnej
kopii repo `windup-language-recog` (szczegóły w [README](../README.md#istniejący-detektor-języka)).

## Kontrakt istniejącego kodu

Stan bieżący po wdrożeniu kontraktu v2 w WG-017 (każde kolejne zadanie modyfikujące
interfejs powinno zaktualizować tę sekcję):

- `Request(text, target_text=None, requires_history=False, workspace=None, extra={})`.
- Wymienny `Router` udostępnia `labels: tuple[str, ...]`, `model_version: str` i `predict(text) -> Prediction`.
  `Gate` automatycznie zasila `Policy.allowed_labels` z `router.labels`, jeśli polityka nie
  podała własnej listy.
- `router.py`: `KeywordRuleRouter` (`score_kind="rule_match"`; 1.0 to jedno dopasowane zadanie,
  nie prawdopodobieństwo, progi go nie filtrują; abstynencję `Policy` zawsze odrzuca) oraz
  `HybridRouter(model)` (jednoznaczna reguła, przy braku dopasowania lub
  konflikcie model, przy negacji abstynencja). `gate.toml`: `[router] kind = "tfidf" | "rules" |
  "hybrid"` (domyślnie `"tfidf"`; `"rules"` nie przyjmuje `model` ani `--model`).
  [Raport](../reports/hybrid-router-validation.md).
- `Prediction`: `label`, `score`, `margin`, `model_version`, `scores`, `has_features`, `score_kind`.
- `ContextItem`: `kind` (`"file_slice" | "file_path" | "tool_hint" | "note"`), `source`,
  `path`, `start_line`, `end_line`, `content`, `score`.
- `SpecialistOutcome`: `specialist`, `mode` (`"solve" | "enrich"`), `accepted`, `reason`,
  `model_version`, `payload`, `context`, `latency_ms`.
- `LocalSpecialist` (`specialists/base.py`): `name`, `mode`, `can_handle(request) -> str | None`,
  `run(request) -> SpecialistOutcome`; wspólne wyjątki `SpecialistError`,
  `SpecialistInputError`, `SpecialistRuntimeError`.
- `Gate(router, policy=None, *, specialists=None).analyze(request) -> Decision`.
  Rejestr `specialists: Mapping[str, LocalSpecialist]` zastępuje sztywny parametr `language=`.
- `Decision`: `request`, `route` (`"local" | "enrich" | "assist" | "fallback"`), `reason`,
  `handler`, `prediction`, `completed`, `result: dict[str, Any] | None`,
  `context: tuple[ContextItem, ...]`, `error`.
  - `"local"`: specjalista `mode="solve"` zakończył zadanie (`completed=True`, `result={...}`).
  - `"enrich"`: specjalista `mode="enrich"` zwrócił kontekst mieszczący się w budżecie
    (`completed=False`, `context=(...)`).
  - `"assist"`: intencja przyjęta przez `Policy`, brak zarejestrowanego specjalisty
    (`completed=False`, `result=None`, `context=()`).
  - `"fallback"`: odrzucenie wejścia, brak routera, odrzucenie przez politykę, abstynencja
    lub błąd specjalisty, albo przekroczenie budżetu kontekstu (`completed=False`).
- `serialize_decision(decision)` konwertuje `Decision` (w tym `Path`) do słownika JSON.
- `WindupLanguageSpecialist(model_path)` implementuje `LocalSpecialist` (`mode="solve"`)
  oraz zachowuje `predict(text) -> LanguagePrediction` (leniwe ładowanie).
- `ToolHintsSpecialist(catalog_path, settings=SelectorSettings())`
  (`specialists/tool_hints.py`, `name="tool_hints"`, `mode="enrich"`): przy pierwszym `run()`
  wczytuje katalog (`tools.read_catalog` → `Catalog(tools, sha256)`) i buduje `ToolSelector`.
  `tools.SelectorSettings(threshold=0.5, max_candidates=3)` to jedyne miejsce reguł tych
  parametrów (próg skończony > 0, liczba kandydatów całkowita >= 1), używane przez konfigurację,
  specjalistę i `ToolSelector`. Każde trafienie to
  `ContextItem(kind="tool_hint", source="tool_hints", content="<id> (<name>): <description>",
  score=<liczba dopasowanych słów kluczowych, nie prawdopodobieństwo>)`, `reason="matched_keywords"`.
  Brak trafień → abstynencja `reason="no_matching_tool"`; błąd pliku/JSON/walidacji katalogu →
  `SpecialistRuntimeError("Cannot load tool catalog ...")` (w `Gate`: `fallback`
  `specialist_unavailable`). `model_version` to `tool-catalog-sha256-<hash pliku>`. Nigdy nie
  uruchamia narzędzia.
- `RepoContextSpecialist(settings=RepoContextSettings())`
  (`specialists/repo_context.py`, `name="repo_context"`, `mode="enrich"`): read-only mapa
  plików repo (`ContextItem(kind="file_path", source="repo_context")`) oraz opcjonalny krótki
  kontekst Git (`status --short --branch`, ostatnie 5 commitów, `diff --name-only` jako
  `ContextItem(kind="note", source="repo_context")`). `can_handle()` wymaga istniejącego
  katalogu `request.workspace` (`workspace_required` / `workspace_not_found`); ignoruje `.git`,
  `.venv`, `node_modules`, `__pycache__`, `data/private/` oraz wrażliwe nazwy (`.env*`, `*.pem`,
  `*.key` itp.) i symlinki uciekające poza `workspace`. Brak `git` zwraca mapę z notatką;
  timeout `git` zgłasza `SpecialistRuntimeError`. `format_context_block(decision,
  redact_secrets=True)` w `cli.py` domyślnie maskuje wzorce sekretów przez
  `telemetry.redact_text(..., redact_secrets=True, redact_paths=False)`.
- `SearchCodeSpecialist(settings=SearchCodeSettings())`
  (`specialists/search_code.py`, `name="search_code"`, `mode="enrich"`): read-only wyszukiwanie
  po nazwach plików i treści w `request.workspace` (`ContextItem(kind="file_slice" | "file_path",
  source="search_code")`). `can_handle()` wymaga istniejącego katalogu `request.workspace`
  (`workspace_required` / `workspace_not_found`); ignoruje `.git`, `.venv`, `node_modules`,
  `__pycache__`, `data/private/` oraz wrażliwe nazwy (`.env*`, `*.pem`, `*.key`, `credentials*.json`,
  `secrets*.json` itp.) i symlinki uciekające poza `workspace` — filtry współdzielone z
  `repo_context` przez `specialists/workspace.py`. Zapytanie jest wyodrębniane z `request.text`
  przez tokenizację (identyfikatory ≥3 znaki, bez stop-wordów PL/EN) albo z
  `request.extra["query"]` (string lub lista). Zwraca krótkie snippety z kontekstem wokół
  dopasowania (domyślnie ±3 linie, limit znaków na wynik ≥4), score jako liczba: 2.0 za dopasowanie
  treści + 0.5 za nazwę na term, 1.0 za samą nazwę — nie prawdopodobieństwo. Brak trafień →
  abstynencja `reason="no_code_match"`; brak termów do wyszukiwania → `reason="empty_query"`.
  Snippety są redagowane przez `telemetry.redact_text(..., redact_secrets=True, redact_paths=False)`.
  Ustawienia: `max_results`, `max_chars_per_result` (min. 4), `context_radius_lines`,
  `max_file_size_bytes` (wszystkie pozytywne liczby całkowite).
- `OllamaHelperSpecialist(settings=OllamaHelperSettings())`
  (`specialists/ollama_helper.py`, `name="ollama_helper"`, `mode="enrich"`): lokalny pomocnik
  wywołujący wyłącznie loopbackowe API Ollamy (`http://127.0.0.1:...` lub `http://localhost:...`,
  `/api/chat`, tylko `stdlib` bez zewnętrznych zależności, bez proxy i bez przekierowań 3xx).
  Przed wysłaniem redaguje sekrety i ścieżki użytkownika przez `telemetry.redact_text()`;
  za duże wejście odrzuca przez `SpecialistInputError` bez cichego obcinania. Puste wejście daje
  abstynencję `empty_input`. Zwraca `ContextItem(kind="note", source="ollama_helper", ...)`
  oznaczony nazwą modelu jako niezweryfikowana podpowiedź; błędy połączenia, timeout, HTTP != 200
  lub nieprawidłowy JSON rzucają `SpecialistRuntimeError`. Domyślnie wyłączony w
  `gate.toml.example`. Ustawienia: `model`, `url`, `timeout_seconds`, `max_input_chars`,
  `max_output_tokens`, `think`.
- `SelectTestsSpecialist(settings=SelectTestsSettings())`
  (`specialists/select_tests.py`, `name="select_tests"`, `mode="enrich"`): read-only dobór testów
  powiązanych ze zmienionymi plikami (`ContextItem(kind="file_path", source="select_tests",
  path=..., content=<krótkie uzasadnienie>, score=...)`). `can_handle()` wymaga istniejącego
  katalogu `request.workspace` (`workspace_required` / `workspace_not_found`). Zmienione pliki
  pochodzą z `request.extra["changed_files"]` (lista ścieżek względnych względem `workspace`;
  wpisy absolutne, z `..` lub NUL → `SpecialistInputError`; ignorowane/wrażliwe pomijane) albo
  z `git diff --name-only -z --relative` i `git diff --cached --name-only -z --relative` (tylko
  odczyt; timeout, brak `git` lub błąd diff → `SpecialistRuntimeError`; katalog poza repo →
  abstynencja `not_a_git_repository`). Dopasowanie: konwencja nazw (`test_<stem>.py`,
  `<stem>_test.py`, score 2.0) i prosty skan importów bez uruchamiania testów (`from mod import`,
  `import mod`, `from pkg import mod`, score 1.0; prefiks `src/`/`lib/` pomijany w nazwie modułu);
  zmieniony plik testowy trafia na listę sam. Filtry `specialists/workspace.py` wykluczają
  ignorowane katalogi, wrażliwe nazwy i symlinki uciekające poza `workspace`. Brak zmian po
  filtracji → abstynencja `no_changed_files`; brak powiązanych testów → `no_related_tests`.
  Ustawienia: `max_results`, `timeout_sec` (skończony dodatni), `max_file_size_bytes`.
- `LocalizeErrorSpecialist(settings=LocalizeErrorSettings())`
  (`specialists/localize_error.py`, `name="localize_error"`, `mode="enrich"`): read-only
  parsowanie ramek stack trace'a Pythona (`File "...", line N, in ...`) z `request.text` lub
  `request.target_text` i wskazanie lokalnych ramek w `request.workspace`
  (`ContextItem(kind="file_slice", source="localize_error", path=..., start_line, end_line,
  content=<nagłówek z nazwą wyjątku i numerowane linie wokół błędu>)`). `can_handle()` wymaga
  istniejącego katalogu `request.workspace` (`workspace_required` / `workspace_not_found`).
  Ramki spoza `workspace` (stdlib, `site-packages`), nieistniejące pliki, linie poza zakresem
  i symlinki uciekające poza `workspace` są odrzucane fail-closed; filtry
  `specialists/workspace.py` pomijają wrażliwe pliki (`.env*`, `*.pem`, `*.key`,
  `data/private/`). Brak tracebacka → abstynencja `no_traceback`; brak lokalnych ramek →
  `no_local_frames`. Snippety są redagowane przez
  `telemetry.redact_text(..., redact_secrets=True, redact_paths=False)`. Ustawienia:
  `max_results`, `context_radius_lines`, `max_file_size_bytes`.
- `Policy(min_score=0.6, min_margin=0.15, enrich_min_score=None, enrich_min_margin=None,
  max_chars=20000, max_context_chars=12000, max_context_items=10, fallback_label="other",
  allowed_labels=None)` — surowsze progi dla `solve`/`assist`, łagodniejsze dla `enrich`
  (domyślnie `min(0.4, min_score)` oraz `min(0.08, min_margin)`, zawsze `<=` odpowiedniego
  progu `solve`), budżet kontekstu (`context_rejection_reason`; każda pozycja liczy się jako
  `context_item_chars(item) = len(content) + len(source) + len(path or "")`, bo `source` i `path`
  trafiają do nagłówka `context_block` — długie ścieżki nie obchodzą `max_context_chars`. To dolne
  ograniczenie, nie dokładny rozmiar promptu: stały tekst nagłówka, `kind`, linie, `score`, nowe
  linie i ogrodzenie nie są liczone), konfigurowalna etykieta
  abstynencji i opcjonalna lista dozwolonych klas.
- `load_splits(directory, *, allowed_labels=None)` wylicza dynamicznie zbiór klas z `train`
  (min. 2 klasy) i wymusza spójność z `validation`/`test` bez stałej 5-tki `LABELS`.
- `train(directory, output, seed=42)` oraz `train_calibrated(directory, output, seed=42, folds=5)` —
  wyłącznie na `train`, bez nadpisywania istniejących plików; zapisują `artifact_kind="tfidf_intent"`
  oraz `labels` w metadanych (`EmbeddingIntentClassifier` zapisuje `artifact_kind="embedding_intent"`).
- `evaluate(directory, model_path, split="validation", *, fallback_label="other",
  keyword_classifier=None, ...)` — dynamiczna taksonomia ze zbioru; wbudowany baseline regułowy
  uruchamia się tylko przy zgodności etykiet z regułami v1 (lub z własnym `keyword_classifier`),
  w przeciwnym razie `baselines["keyword"]` ma wartość `None`.
- `compare_calibration(directory, uncalibrated_model, calibrated_model, split="validation", ...)` —
  porównanie kalibracji i dobór progów (2D suffix-sum z ograniczoną siatką `max_grid`) wyłącznie
  na `validation`; dostępne w CLI jako `compare-calibration` (opcjonalny `--output` zapisuje ten
  sam JSON).
- Artefakty modeli mają `schema_version` 1 (niekalibrowany) lub 2 (skalibrowany) i `artifact_kind`;
  stare artefakty schema 1 i 2 bez pól `labels`/`artifact_kind` nadal się wczytują.
- `config.py`: `load_config(path) -> GateConfig` (wbudowane `tomllib`, ścieżki względne rozwiązywane
  względem katalogu `gate.toml`, ścisła walidacja sekcji/kluczy, jeden rejestr
  `SPECIALIST_KINDS: dict[str, SpecialistKind(keys, parse, build)]`; `SpecialistConfig(label, kind,
  enabled, settings)` niesie typowane ustawienia rodzaju: `LanguageSettings(model)` dla
  `windup_language` (`model` wymagany, gdy specjalista jest włączony),
  `ToolHintsSettings(catalog, selector: SelectorSettings)` dla `tool_hints` (`catalog` zawsze
  wymagany, opcjonalnie `threshold` i `max_candidates`) oraz
  `RepoContextSettings(max_depth, max_files, include_git, timeout_sec)` dla `repo_context`,
  `SearchCodeSettings(max_results, max_chars_per_result, context_radius_lines,
  max_file_size_bytes)` dla `search_code` (`max_chars_per_result` ≥ 4),
  `SelectTestsSettings(max_results, timeout_sec, max_file_size_bytes)` dla `select_tests`,
  `LocalizeErrorSettings(max_results, context_radius_lines, max_file_size_bytes)` dla
  `localize_error` oraz
  `OllamaHelperSettings(model, url, timeout_seconds, max_input_chars, max_output_tokens,
  think)` dla `ollama_helper` (`url` wyłącznie loopback `http://127.0.0.1`/`http://localhost`). Wspólne filtry
  bezpieczeństwa workspace (`IGNORED_DIRS`, `SENSITIVE_NAME_PATTERNS`, `is_ignored_relpath`,
  `is_within_workspace`) znajdują się w `specialists/workspace.py` i są importowane przez
  `repo_context`, `search_code`, `select_tests`, `localize_error` oraz `ollama_helper`. Każde ustawienia podają
  `check_files()`, które wywołuje `doctor`. Klucz spoza rodzaju jest odrzucany jako `Unknown keys`;
  sekcja `[specialists.<etykieta>]` musi używać etykiety routera, np. `translate`;
  leniwy import ciężkich zależności), `build_gate(config, *, policy_overrides=None) -> BuiltGate`
  (z walidacją etykiet specjalistów i polityki względem `router.labels`).
- CLI: `train [--calibrated --folds N]`, `preflight <prompt> [--workspace PATH] [--config gate.toml] [--socket PATH | --url http://127.0.0.1:PORT [--auth-token-env VAR]] [--timeout SEC] [--include-context-block] [--telemetry-log PATH] [--telemetry-no-text] [--telemetry-keep-paths]`, `serve [--config gate.toml] [--host 127.0.0.1 --port 8765 | --socket PATH] [--auth-token-env VAR (tylko TCP)] [--warmup] [--telemetry-log PATH] [--telemetry-no-text] [--telemetry-keep-paths]`, `mcp [--config gate.toml] [--workspace PATH] [--coding-tools] [--telemetry-log PATH] [--telemetry-no-text] [--telemetry-keep-paths]`, `export-logs [--input PATH] [--output PATH] [--source STR] [--default-label STR] [--limit N] [--force]`, `analyze`, `evaluate`, `compare-calibration --data PATH --uncalibrated-model PATH --calibrated-model PATH [--split validation] [--output PATH]` (owija `compare_calibration()`, wyłącznie `validation` — `--split test` jest odrzucany), `doctor [--config gate.toml] [--socket PATH]`; błędy specjalistów wypisywane ogólnie z nazwą `decision.handler`; `format_context_block()` używa dynamicznego ogrodzenia backtickowego odpornego na iniekcję.
- `formatting.py`: wspólne `format_context_block(decision, redact_secrets=True)` (dynamiczne ogrodzenie backtickowe odporne na iniekcję i redakcja sekretów), re-eksportowane także w `cli.py` dla kompatybilności.
- `mcp_server.py`: offline, read-only serwer MCP po `stdio` (`MCPServer`, `build_mcp_server`; czysta biblioteka standardowa, JSON-RPC 2.0 rozdzielany znakami nowej linii z obsługą żądań batchowych wg MCP `2025-03-26`, `initialize` / `notifications/initialized` / `ping` / `tools/list` / `tools/call`, odczyt bajtowy `sys.stdin.buffer` z odpornością na błędne bajty UTF-8 → `-32700`, logi wyłącznie na `stderr`, zero sieci). Bez `--config` eksponuje `gate_preflight` + 4 deterministyczne narzędzia koderskie (`repo_context`, `search_code`, `select_tests`, `localize_error`); z `--config` eksponuje `gate_preflight` i włączonych offline specjalistów z `gate.toml` (pomijając `ollama_helper`), a z `--coding-tools` dokłada brakujących specjalistów koderskich. Egzekwuje budżet `Policy`, redakcję sekretów (`redact_text`), ograniczenie `workspace` do `--workspace` (fail-closed) oraz ścisłe granice JSON (głębokość `MAX_WIRE_JSON_DEPTH`, brak `NaN`/`Infinity`, brak samotnych surogatów, limit `MAX_MESSAGE_BYTES`). Niezmiennik: `enrich`/`assist`/`fallback` zawsze mają `completed=False`. Przykładowa konfiguracja klienta: [docs/integration-hooks.md](integration-hooks.md).
- `doctor.py`: read-only i offline `run_doctor(config_path=None, socket_path=None, *, private_dir=Path("data/private")) -> {"ok": bool, "checks": [{"name", "status": "ok"|"warn"|"error", "detail"}]}` bez importu `torch`/`sklearn`/`sentence_transformers`, bez ładowania wag i bez sieci. Sprawdza wersję Pythona (>= 3.11), obecność opcjonalnych pakietów (`importlib.util.find_spec`), poprawność `gate.toml`, istnienie pliku modelu routera i plików włączonych specjalistów (`settings.check_files()`: istnienie wag `windup_language`; istnienie i poprawność katalogu `tool_hints` przez `read_catalog`, bez wczytywania wag), katalog `data/private/` i jego uprawnienia (ostrzeżenie przy otwartych bitach group/other) oraz ścieżkę gniazda Unix (limit `AF_UNIX` 104 B na macOS / 108 B na Linuksie łącznie z NUL, kolizja z nie-socketem, uprawnienia katalogu nadrzędnego). CLI `doctor` wypisuje ten JSON na stdout i zwraca `0`, gdy brak `"error"`, albo `1` przy błędzie konfiguracji/modelu.
- `telemetry.py`: opcjonalny, domyślnie wyłączony `TelemetryLogger(log_path=Path("data/private/logs.jsonl"), store_text=True, redact_secrets=True, redact_paths=True)` (katalog `0700`, plik `0600`, thread-safe append JSONL, redakcja wzorców sekretów i ścieżek użytkownika w kopii logu bez zmiany `Decision.request.text`), `Gate(..., telemetry=None)` zapisuje `timestamp`, `prompt_length`, `text`, `route`, `reason`, `handler`, `completed`, `prediction`, `specialist_latency_ms` i `error` (błąd zapisu `OSError` trafia na `stderr` i nie blokuje routingu). `export_samples()` deduplikuje po `normalized_text`, pomija puste/null `text`, nadaje `source="user-real-v1"`, deterministyczne `id`/`group_id` i `suggested_label`, odmawia nadpisania bez `force=True` oraz zapisu do publicznych katalogów (`data/demo`, `data/curated`, `reports`).
- `server.py`: lokalny daemon HTTP (wyłącznie `127.0.0.1` z kontrolą nagłówka `Host` i `Content-Type: application/json` lub Unix domain socket `0600` z `umask 0177`, kontrolą UID klienta, detekcją aktywnego daemona i sprzątaniem po i-węźle; zero zewnętrznych zależności), endpointy `GET /health` i `POST /preflight` (wymagają absolutnej ścieżki `workspace`, zwracają `503` przy zajętym locku i `500` przy błędzie wewnętrznym), klient fail-open `preflight_via_daemon()` (zwraca jawny `fallback` z `handler=None` i powodami `"daemon_timeout"`, `"daemon_unavailable"` albo `"daemon_protocol_error"`). Opcjonalny token Bearer dla TCP (`--auth-token-env`, `hmac.compare_digest`, `401`) i rozgrzewanie w tle (`--warmup`, protokół `WarmableSpecialist`). Kontrakt wire (`serialize_request`, `deserialize_request`, ścisłe `deserialize_decision`) znajduje się w `types.py`. Instrukcja hooków i pomiary latencji: [docs/integration-hooks.md](integration-hooks.md).

Niezmienniki do zachowania przy każdej zmianie:

- `assist` / `enrich` i `fallback` zawsze mają `completed=False`.
- Oryginalne żądanie pozostaje bez cichego skracania.
- Do detektora języka trafia `target_text`; `und` i brak kalibracji pozostają fallbackiem.
- Ciężkie zależności (PyTorch, embeddingi) są ładowane leniwie, bez ukrytej sieci.

## Przykładowe polecenie startowe (v2)

Poniższy szablon można wkleić do nowej sesji i podmienić numer karty (np. `WG-017`):

```text
Pracujesz w projekcie WindUp Gate (przebudowa v2 — lokalny pre-router przed LLM).
Przeczytaj AGENTS.md, README.md, docs/project-scope.md, plans/v2-prerouter-architecture.md,
KANBAN.md, docs/opencode-handoff.md oraz kartę <WG-XXX> w docs/tasks.md.
Sprawdź git status i aktywne rezerwacje w KANBAN.md.

Jeśli <WG-XXX> jest wolne i jego zależności są ukończone, przejmij je w KANBAN.md
przed edycją kodu. Wykonaj wyłącznie zakres opisany w karcie <WG-XXX> — nie wdrażaj
funkcji z kolejnych kart. Nie nadpisuj istniejących wag modeli ani zamrożonych danych.
Nie używaj końcowego podziału test do strojenia ani rutynowych sprawdzeń.

Dodaj testy nowych zachowań i ścieżek błędów, zaktualizuj sekcję kontraktu w
docs/opencode-handoff.md, jeśli zmieniło się API, i uruchom sprawdzenia z AGENTS.md
(pytest z pokryciem >= 80%, ruff check/format, pyright, uv build). Na końcu wpisz
dowód weryfikacji oraz ograniczenia w KANBAN.md.
```
