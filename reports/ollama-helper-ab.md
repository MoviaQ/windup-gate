# WG-051 — pomiar A/B: `ollama_helper` (bonsai-2:4b) vs pełne wejście

Data pomiaru: 2026-12-25T23:44:15.138236+00:00  
Odtworzenie: `.venv/bin/python benchmarks/eval_ollama_helper.py` (URL `http://127.0.0.1:11434`, model `bonsai-2:4b`)

> Sekcje „Metoda”, „Wyniki” i „Szczegóły” generuje skrypt `benchmarks/eval_ollama_helper.py`. Sekcję „Ręczna ocena i werdykt” dopisuje się po przeglądzie streszczeń; ponowne uruchomienie skryptu nadpisuje plik, więc przegląd trzeba wtedy powtórzyć.

## Metoda

- Przypadki to duże, realne wejścia z artefaktów repo: diffy scalonych PR-ów (commity o stałych SHA), pełny log pytest z rzeczywistymi błędami, log git i duże pliki źródłowe.
- **A (baseline):** pełne wejście bez `ollama_helper`. Duży LLM jest zewnętrzny, więc liczba tokenów jest **szacunkiem**: `prompt_eval_count` tego samego (zredagowanego) wejścia tokenizerem lokalnego `bonsai-2:4b`.
- **B (z `ollama_helper`):** streszczenie z lokalnego Ollama z payloadem identycznym jak w `OllamaHelperSpecialist` (ten sam system prompt i redakcja `redact_text`); tokeny i czasy z metadanych odpowiedzi `/api/chat`.
- Fakty kluczowe (nazwy błędów/wyjątków, ścieżki plików z numerami linii) są wyciągane z wejścia i sprawdzane w streszczeniu: zachowane / zgubione przez model / już usunięte przez redakcję przed wysłaniem do modelu.
- Ustawienia pomiaru: `max_input_chars=100000` (domyślny produkcyjny: 8000), `timeout_seconds=600.0` (domyślny produkcyjny: 15), `max_output_tokens=256` (domyślny produkcyjny), `think=false`.
- Czas wariantu A nie jest mierzony lokalnie (zewnętrzny duży LLM); redukcja tokenów jest proxy dla czasu i kosztu po stronie dużego modelu, a czas B to lokalny narzut.

## Wyniki

Przypadki: 10/10 zmierzone.  
Średnia redukcja tokenów: 0.9582.  
Średnie zachowanie faktów: 0.0938.  
Średni czas B: 29382.5 ms.

| Przypadek | Znaki | Tokeny A (szac.) | Tokeny B | Redukcja | Czas B ms | Fakty |
|---|---|---|---|---|---|---|
| diff_pr64_daemon_wire | 29901 | 8513 | 256 | 0.9699 | 41876.5 | 1/8 (0.125) |
| diff_pr60_ollama_helper | 26013 | 7704 | 256 | 0.9668 | 37371.2 | 0/12 (0.0) |
| diff_pr61_select_tests | 50737 | 14948 | 256 | 0.9829 | 51700.8 | 0/11 (0.0) |
| diff_pr65_localize_error | 33852 | 10074 | 256 | 0.9746 | 33273.3 | 0/10 (0.0) |
| git_log_p_2 | 37099 | 11357 | 256 | 0.9775 | 34141.8 | 0/11 (0.0) |
| pytest_full_log | 17013 | 5443 | 256 | 0.953 | 21102.6 | 3/13 (0.2308) |
| src_server_py | 24875 | 6190 | 256 | 0.9586 | 23937.4 | 0/17 (0.0) |
| src_cli_py | 20434 | 5053 | 256 | 0.9493 | 19571.9 | 2/5 (0.4) |
| src_config_py | 20200 | 4964 | 171 | 0.9656 | 17324.8 | 0/6 (0.0) |
| src_ollama_helper_py | 8860 | 2210 | 256 | 0.8842 | 13525.2 | 2/11 (0.1818) |

## Szczegóły przypadków

### diff_pr64_daemon_wire

- Opis: git diff of merged PR #64 (WG-036 daemon/wire)
- SHA-256 wejścia: `5651a5cca765ea6e84184149bbb0274fb13c02a1c8af5738fe3b39a1f106dd25`
- Znaki: surowe 29901, po redakcji 29900
- `done_reason`: length
- Fakty: 1/8 zachowane, 7 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: OverflowError, UnicodeEncodeError, ValueError, ConfigError, DatasetError, OSError, FileNotFoundError

<details><summary>streszczenie (B)</summary>

```
The user provided a `diff` (unified patch) comparing two versions of a codebase, specifically focusing on changes to:
1.  **Kanban Board Context (`KANBAN.md`)**: Updated status and task details for `WG-036` (issues #21, #22, #23, #33), including PR status, peer-review rounds, and test coverage stats.
2.  **`src/windup_gate/cli.py`**: Added `has_lone_surrogate`, `_dumps_json_safe`, and updated validation/output logic to handle UTF-8 encoding errors for surrogates.
3.  **`src/windup_gate/server.py`**: Added POSIX-specific flock locking for socket creation and enhanced error handling in socket cleanup and JSON serialization.
4.  **`src/windup_gate/types.py`**: Refactored `_json_ready` to be iterative (avoiding RecursionError), added depth checking (`MAX_WIRE_JSON_DEPTH`), and integrated surrogate checks into request/decision serialization/deserialization.
5.  **`tests/test_server.py`**: Added extensive test cases for WG-036 issues, including deep nesting tests, surrogate validation in CLI/text
```
</details>

### diff_pr60_ollama_helper

- Opis: git diff of merged PR #60 (WG-050 ollama_helper)
- SHA-256 wejścia: `f078fd222ab4be01b34d763a7aece8055251e42d5683356c5d469d557cb385b7`
- Znaki: surowe 26013, po redakcji 25989
- `done_reason`: length
- Fakty: 0/12 zachowane, 12 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: SpecialistInputError, SpecialistRuntimeError, ValueError, ConfigError, OverflowError, HTTPError, URLError, HTTPException, TimeoutError, OSError, UnicodeDecodeError, JSONDecodeError

<details><summary>streszczenie (B)</summary>

````
```text
diff --git a/docs/opencode-handoff.md b/docs/opencode-handoff.md
index be3bf00..0dd1460 100644
--- a/docs/opencode-handoff.md
+++ b/docs/opencode-handoff.md
@@ -141,6 +141,17 @@ interfejs powinno zaktualizować tę sekcję):
   Snippety są redagowane przez `telemetry.redact_text(..., redact_secrets=True, redact_paths=False)`.
   Ustawienia: `max_results`, `max_chars_per_result` (min. 4), `context_radius_lines`,
   `max_file_size_bytes` (wszystkie pozytywne liczby całkowite).
+- `OllamaHelperSpecialist(settings=OllamaHelperSettings())`
+  (`specialists/ollama_helper.py`, `name="ollama_helper"`, `mode="enrich"`): lokalny pomocnik
+  wywołujący wyłącznie loopbackowe API Ollamy (`http://127.0.0.1:...` lub `http://localhost:...`,
+  `/api/chat`,
````
</details>

### diff_pr61_select_tests

- Opis: git diff of merged PR #61 (WG-048 select_tests)
- SHA-256 wejścia: `1558574dea6590b8eb9f0f3f3a14197ec55891b2e9f312adb4561e35791a7ddc`
- Znaki: surowe 50737, po redakcji 50731
- `done_reason`: length
- Fakty: 0/11 zachowane, 11 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: SpecialistInputError, SpecialistRuntimeError, IndexError, EOFError, OverflowError, UnpicklingError, ImportError, ConfigError, ValueError, OSError, UnicodeError

<details><summary>streszczenie (B)</summary>

```
diff --git a/KANBAN.md b/KANBAN.md
index f707279..f490522 100644
--- a/KANBAN.md
+++ b/KANBAN.md
@@ -48,7 +48,6 @@ Kolejność priorytetów (**1 zadanie = 1 PR**). Nie wymagają gotowego `anna-gr
 
 | ID | Zadanie (1 PR) | Trudność | Warunek startu |
 |---|---|---|---|
-| WG-048 | [Specjalista `select_tests` (`mode="enrich"`): dobór testów dla zmienionych plików](docs/tasks.md#wg-048--specjalista-select_tests-modeenrich) | 🟡 Średnie | Można brać od razu |
 | WG-049 | [Specjalista `localize_error` (`mode="enrich"`): parsowanie stack trace i wskazanie linii w repo](docs/tasks.md#wg-049--specjalista-localize_error-modeenrich) | 🟢 Łatwe | Można brać od razu |
 |
```
</details>

### diff_pr65_localize_error

- Opis: git diff of merged PR #65 (WG-049 localize_error)
- SHA-256 wejścia: `708acf0d7cb056ff80cf02177d6d45a9eae1b0ec3a061ecb4f50ea843880272d`
- Znaki: surowe 33852, po redakcji 33845
- `done_reason`: length
- Fakty: 0/10 zachowane, 10 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: SyntaxError, SpecialistRuntimeError, ValueError, ConfigError, SpecialistInputError, OSError, UnicodeError, KeyError, TypeError, JSONDecodeError

<details><summary>streszczenie (B)</summary>

```
Here is the summary of the provided diff context note:

**File Changes**
The input contains three git diffs involving updates to `KANBAN.md`, `docs/opencode-handoff.md`, `src/windup_gate/config.py`, `src/windup_gate/specialists/localize_error.py`, and `tests/test_localize_error.py`.

### 1. `diff --git a/KANBAN.md b/KANBAN.md`
*   **Header Change:** Updated the update date from `2026-12-24` to `2026-12-25`.
*   **Priority Table Update (Lines 59-62):** Modified the priority table content. The row for `WG-049` was expanded to include detailed status information, owner (`OpenCode`), branch (`feat/wg-049-localize-error`), and a comprehensive description of the implementation involving `LocalizeErrorSpecialist`, `LocalizeErrorSettings`, test coverage (84 passed, 673 total pytest), linting (`ruff`, `pyright`), and specific error handling constraints.
*   **Table Headers:** Reduced header row column count from 5 to
```
</details>

### git_log_p_2

- Opis: git log -p -n 2 of 4a15def (real history)
- SHA-256 wejścia: `76169cb718aaf04bc62604812872d77073b501794c1da5279d5cea66a791f4e2`
- Znaki: surowe 37099, po redakcji 37092
- `done_reason`: length
- Fakty: 0/11 zachowane, 11 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: SyntaxError, SpecialistRuntimeError, ValueError, ConfigError, SpecialistInputError, OSError, UnicodeError, KeyError, TypeError, JSONDecodeError, OverflowError

<details><summary>streszczenie (B)</summary>

```
commit 4a15defdcb487b40c5b78ea7a56eda3788bbe00a
Author: MoviaQ <166333242+MoviaQ@users.noreply.github.com>
Date:   Sat Dec 26 08:30:17 2026 +0900

    feat: add localize_error enrich specialist (WG-049) (#65)
    
    * feat: add localize_error enrich specialist (WG-049)
    
    * fix: handle qualified exception names and per-source tracebacks (WG-049)

diff --git a/KANBAN.md b/KANBAN.md
index 1041390..98a4126 100644
--- a/KANBAN.md
+++ b/KANBAN.md
@@ -1,6 +1,6 @@
 # WindUp Gate — tablica zadań
 
-Aktualizacja: 2026-12-24. Źródło prawdy o statusie i właścicielu
```
</details>

### pytest_full_log

- Opis: full pytest run (exit 1) with coverage report
- SHA-256 wejścia: `4aae93090b8f2d9f06a7f3721c98ff906bb166061cc75ec1c58ace65a4e528fb`
- Znaki: surowe 17013, po redakcji 16940
- `done_reason`: length
- Fakty: 3/13 zachowane, 10 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: JSONDecodeError, AssertionError, tests/test_eval_enrich.py:28, benchmarks/eval_enrich.py:185, tests/test_hook_script.py:75, local/share/uv/python/cpython-3.13-macos-aarch64-none/lib/python3.13/pathlib/_local.py:546, local/share/uv/python/cpython-3.13-macos-aarch64-none/lib/python3.13/pathlib/_abc.py:632, local/share/uv/python/cpython-3.13-macos-aarch64-none/lib/python3.13/pathlib/_local.py:537, tests/test_hook_script.py:122, tests/test_hook_script.py:135

<details><summary>streszczenie (B)</summary>

````
```json
{
  "summary": "Test suite ran with 4 failures: one dataset validation error due to line count mismatch, and three FileNotFoundError crashes reading test records from paths that do not exist.",
  "failures": [
    {
      "filename": "tests/test_eval_enrich.py",
      "line_number": 55,
      "error_name": "EvalDatasetError",
      "error_message": "[REDACTED_PATH] Systems/Private_Coding_Projects/windup-gate/data/eval_enrich/tasks.jsonl:55: expected_lines src/windup_gate/specialists/intent.py:33-136 exceeds file length (131 lines)",
      "context": "Task 'tests' defined line ranges 33-136 but file has only 131 lines",
      "path_details": {
        "file": "/[REDACTED_PATH] Systems/Private_Coding_Projects/windup-gate/data/eval_enrich/tasks.jsonl",
        "repo_root": "/[REDACTED_PATH] Systems/Private_CodingProjects/windup-gate"
      }
    },
    {
````
</details>

### src_server_py

- Opis: full source file src/windup_gate/server.py
- SHA-256 wejścia: `c50ad8abd2947e22d3629284f417731a93ba1cd5867aa4f89de4194a98188f78`
- Znaki: surowe 24875, po redakcji 24945
- `done_reason`: length
- Fakty: 0/17 zachowane, 17 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: SpecialistError, ValueError, UnicodeEncodeError, DaemonBusyError, RuntimeError, BrokenPipeError, ConnectionResetError, UnicodeDecodeError, JSONDecodeError, RecursionError, ConnectionRefusedError, FileNotFoundError, OSError, PermissionError, TypeError, HTTPException, TimeoutError

<details><summary>streszczenie (B)</summary>

```
This context note describes a Python script (`windup-gate` related) implementing a secure, local-only HTTP and Unix-socket server that serves a preflight system for router routing decisions. Key details include:

**Functionality**:
- Serves only on `127.0.0.1`, `localhost`, or local Unix sockets (never network exposure).
- Loads a `BuiltGate` with lazy-warmed specialists in memory.
- Supports HTTP POST `/preflight` for preflight checks and HTTP GET `/health` for health checks.
- Uses `Bearer` token auth via HTTP headers; Unix sockets rely on permissions (0o600).

**Security & Validation**:
- Rejects non-loopback hosts, credentials in URLs, malformed JSON, non-finite floats, and invalid timeouts.
- Implements `strict_json` parsing with custom `reject_json_constant` and `_parse_finite_float`.
- Prevents TOCTOU races via flock locks on Unix sockets across processes.
- Validates content length (max 512KB for responses, configurable per request) and body size limits.

**Architecture**:
- `GateService`: Core logic with thread-safe locking (`lock_timeout` default 5
```
</details>

### src_cli_py

- Opis: full source file src/windup_gate/cli.py
- SHA-256 wejścia: `4b8a5e3cd4e595eb897fdfa133e971bfcf614188672d65baec97e1410c5a6fa1`
- Znaki: surowe 20434, po redakcji 20430
- `done_reason`: length
- Fakty: 2/5 zachowane, 3 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: UnicodeEncodeError, ValueError, OSError

<details><summary>streszczenie (B)</summary>

````
```text
CLI output is pure JSON on stdout; operational errors go to stderr.

import argparse
import json
import re
import sys
import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

from windup_gate.config import (
    DEFAULT_ROUTER_MODEL,
    ConfigError,
    GateConfig,
    LanguageSettings,
    SpecialistConfig,
    build_gate,
    load_config,
)
from windup_gate.data import DatasetError
from windup_gate.server import (
    DEFAULT_CLIENT_TIMEOUT,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_REQUEST_TIMEOUT,
    create_server,
    preflight_via_daemon,
    read_auth_token,
    serve_until_signal,
)
from windup_gate.specialists.language import WindupLanguageSpecialist
from windup_gate.telemetry import (
    DEFAULT_EXPORT_PATH,
    DEFAULT_LOG_PATH,
    DEFAULT_SOURCE,
    TelemetryLogger,
    export_samples,
    redact_text,
)
from windup_gate.types import Decision, Request, has_lone_surrogate, serialize_decision

_BACKTICK_RUN = re.compile(r"`+")
_POLICY_FLAG_SPECS:
````
</details>

### src_config_py

- Opis: full source file src/windup_gate/config.py
- SHA-256 wejścia: `30c471490317f37cb425601aeb94d29e452b9d0017a5b0482034aae550cf9870`
- Znaki: surowe 20200, po redakcji 20199
- `done_reason`: stop
- Fakty: 0/6 zachowane, 6 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: ConfigError, ValueError, OSError, UnicodeError, TOMLDecodeError, ModelError

<details><summary>streszczenie (B)</summary>

````
```toml
router:
  kind: tfidf
  model: models/intent.joblib

policy:
  min_score: 0.8
  max_chars: 512

specialists:
  - label: windup_language
    kind: windup_language
    enabled: true
    model: models/language.weights

  - label: tool_hints
    kind: tool_hints
    catalog: tools/catalog.json
    threshold: 0.7
```

**Line Numbers:** `router` starts at line 3, `policy` at line 11, `specialists` at line 23. The second specialist entry is on lines 30-34.

**Errors:** None provided in the context note; assuming valid input for this summary.
````
</details>

### src_ollama_helper_py

- Opis: full source file src/windup_gate/specialists/ollama_helper.py
- SHA-256 wejścia: `840c1c71153bd7ba2fbd0eb1ef333dbecbbb542dfb76db4fc4096ed2f1a4956d`
- Znaki: surowe 8860, po redakcji 8859
- `done_reason`: length
- Fakty: 2/11 zachowane, 9 zgubione przez model, 0 usunięte przez redakcję
- Zgubione fakty: ValueError, OverflowError, HTTPError, URLError, HTTPException, TimeoutError, OSError, UnicodeDecodeError, JSONDecodeError

<details><summary>streszczenie (B)</summary>

````
```text
Context: Enrich specialist calls a local loopback Ollama server for short helper notes.

Input Data:
- File path: Not provided (code snippet only).
- Line numbers: 1 through 260 (estimated based on structure).
- Error names: SpecialistInputError, SpecialistRuntimeError.

Key Functions:
- _validate_loopback_url: Validates Ollama URL scheme (http), host (127.0.0.1 or localhost), no credentials, bare origin.
- OllamaHelperSettings: Dataclass for settings (model, url, timeout, etc.) with validation logic.
- _NoRedirectHandler: Custom HTTPRedirectHandler raising SpecialistRuntimeError on redirects.
- _build_input_text: Concatenates request text and target text if both exist.
- _call_ollama_chat: Sends POST request to Ollama chat endpoint, handles JSON parsing, validates response structure.

System Prompt: "You are a concise local helper preparing an unverified context note for another LLM..."

Usage:
- Specialist runs on local machine calling Ollama at http://127.0.0.1:11434 (default).
````
</details>

## Smoke test klasy `OllamaHelperSpecialist`

Status: ok (przypadek `src_ollama_helper_py`)

## Ręczna ocena i werdykt

### Przegląd streszczeń (ręczny)

- **Echo zamiast streszczenia:** `git_log_p_2` i `src_cli_py` (oraz `diff_pr60_ollama_helper`,
  `diff_pr61_select_tests` przy limicie 256 tokenów) — model przepisuje surowe wejście
  zamiast je streszczać.
- **Obcięcie:** 9/10 odpowiedzi ma `done_reason=length` przy domyślnym `num_predict=256`.
- **Halucynacje i spekulacje:**
  - `src_config_py`: model wypisał wymyślony plik TOML (`router: kind: tfidf ...`) z zmyślonymi
    numerami linii zamiast streszczać kod Pythona `config.py`,
  - `pytest_full_log` (256 tokenów): „three FileNotFoundError" — w rzeczywistości 2×
    FileNotFoundError, 1× AssertionError i 1× EvalDatasetError; pominął sedno błędu walidacji,
  - `src_ollama_helper_py`: „Line numbers: 1 through 260 (estimated…)" — zmyślone.
- **Luka redakcji (prywatność):** ścieżki `/private/var/folders/.../pytest-of-<użytkownik>/...`
  (tmp macOS) nie są maskowane przez reguły `telemetry._PATH_RULES` (obejmują tylko `/Users`,
  `/home`, `~`, `C:\Users`) — pełna ścieżka z nazwą użytkownika trafiła do wejścia modelu
  i do streszczenia; weryfikowalne w artefakcie `reports/ollama-helper-ab-1024.json`
  (streszczenie przypadku `pytest_full_log`). Kandyduje do osobnej poprawki redakcji;
  poza zakresem WG-051.

### Kontrolny pomiar z `num_predict=1024` (4 przypadki)

Dodatkowy przebieg (wynik zapisany do osobnego katalogu, nie nadpisuje głównego raportu):

```
.venv/bin/python benchmarks/eval_ollama_helper.py --max-output-tokens 1024 \
  --cases diff_pr64_daemon_wire,diff_pr60_ollama_helper,pytest_full_log,src_server_py \
  --output-dir /tmp/wg051-ab-1024 --skip-smoke
```

Surowy JSON tego runu jest dołączony do repo: `reports/ollama-helper-ab-1024.json`.

| Przypadek | Tokeny B | `done_reason` | Fakty zachowane |
|---|---|---|---|
| diff_pr64_daemon_wire | 1024 | length | 2/8 |
| diff_pr60_ollama_helper | 795 | stop | 4/12 |
| pytest_full_log | 682 | stop | 4/13 |
| src_server_py | 230 | stop | 1/17 |

Nawet przy 4× wyższym limicie wyjścia zachowanie faktów pozostaje niskie (najlepiej 4/13),
a model potrafi zakończyć generowanie za wcześnie (`src_server_py`: 230 tokenów, 1/17 faktów).
Streszczenie logu pytest przy 1024 tokenach było w większości zgodne z faktami, ale wciąż
z błędami w szczegółach.

### Werdykt

**Negatywny — `ollama_helper` zostaje wyłączony domyślnie; wynik nie uzasadnia także wariantu
„ograniczamy do dużych wejść" w obecnej konfiguracji.**

1. Przy domyślnych ustawieniach produkcyjnych specjalista w ogóle nie przyjmie tych wejść:
   wszystkie 10 przypadków przekracza `max_input_chars=8000`, a w 9/10 przypadkach czas
   odpowiedzi (13,5–51,7 s) przekracza `timeout_seconds=15` (jeden przypadek, 13,5 s,
   jest poniżej progu).
2. Przy podniesionych limitach redukcja tokenów jest duża (~88–98%), ale kluczowe fakty
   (nazwy błędów, `plik:linia`) giną w ~90% przypadków (średnio 9,4% zachowanych przy 256
   tokenach; najlepiej ~31% przy 1024), a model halucynuje szczegóły i bywa, że przepisuje
   surowe wejście zamiast streszczać.
3. Narzut czasu lokalnego: średnio ~29 s na przypadek (łącznie ~5 min na 10 przypadkach),
   zanim duży LLM cokolwiek zobaczy.

Decyzja o usunięciu kodu specjalisty (`specialists/ollama_helper.py`, rejestracji w `config.py`,
testów i wpisów w dokumentacji) należy do Macieja; pomiar nie daje podstaw do włączania go.

### Ograniczenia pomiaru

- Tokeny wariantu A to szacunek tokenizerem `bonsai-2:4b`, nie rzeczywisty tokenizer dużego
  LLM; czas wariantu A nie był mierzony (model zewnętrzny).
- Przypadki pochodzą z artefaktów tego repo (diffy, log pytest, pliki źródłowe), nie z realnych
  promptów użytkownika (próbka z WG-045 jeszcze niezebrana).
- Pojedynczy przebieg na modelu; odpowiedzi modelu lokalnego są stochastyczne.
