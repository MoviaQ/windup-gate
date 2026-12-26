# Integracja WindUp Gate jako lokalny daemon i hook przed LLM

WindUp Gate v2 może działać jako lekki lokalny daemon (`windup-gate serve`) nasłuchujący
wyłącznie na `127.0.0.1` lub na lokalnym gnieździe Unix (`0600`). Daemon utrzymuje w pamięci
załadowany router oraz leniwie rozgrzanych specjalistów (np. `windup-language-recog`), dzięki
czemu kolejne wywołania nie ponoszą kosztu zimnego startu PyTorch ani scikit-learn.

Dokument zawiera gotowe przykłady konfiguracji projektu — **nie modyfikujemy** globalnej
konfiguracji systemu ani narzędzi użytkownika. Wzorcowa konfiguracja lokalna to
[`gate.toml.example`](../gate.toml.example) (skopiuj jako `gate.toml`).

## 1. Uruchomienie lokalnego daemona

### Przez gniazdo Unix w katalogu użytkownika (zalecane)

Unikaj współdzielonego `/tmp` na systemach wieloużytkownikowych. Umieść gniazdo w katalogu
należącym wyłącznie do bieżącego użytkownika (`0700`), np. `$XDG_RUNTIME_DIR` albo
`$HOME/.cache/windup-gate`:

```bash
SOCK_DIR="${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}"
mkdir -m 700 -p "$SOCK_DIR"

PYTHONPATH="../language-recognition/public/windup-language-recog" \
  .venv/bin/windup-gate serve --config gate.toml --socket "$SOCK_DIR/gate.sock"
```

Gniazdo jest tworzone z ograniczoną maską (`umask 0177` + `chmod 0600`), serwer odmawia
nadpisania aktywnego daemona ani zwykłego pliku, a po zatrzymaniu (`SIGINT`/`SIGTERM`)
usuwa wyłącznie własny i-węzeł gniazda. Klient przed połączeniem weryfikuje, że gniazdo
należy do bieżącego UID. Uwaga: na macOS ścieżka `AF_UNIX` ma limit systemowy 104 bajtów —
dobierz krótką ścieżkę w katalogu użytkownika.

Uwaga o zamykaniu: wątki obsługujące połączenia są wątkami daemon (`daemon_threads=True`),
więc zatrzymanie serwera nie czeka na długie zapytania w locie.

### Przez lokalny loopback TCP

```bash
.venv/bin/windup-gate serve --config gate.toml --host 127.0.0.1 --port 8765
```

Daemon odrzuca adresy inne niż loopback (`127.0.0.1` / `localhost`), weryfikuje nagłówek
`Host` (ochrona przed DNS rebinding) oraz wymaga `Content-Type: application/json` dla
`POST /preflight` (ochrona przed prostymi żądaniami cross-origin z przeglądarki).

#### Opcjonalny token Bearer (tylko TCP)

Bez tokena każdy lokalny proces może odpytać port. `--auth-token-env` przyjmuje **nazwę**
zmiennej środowiskowej (nigdy samą wartość); daemon wymaga wtedy nagłówka
`Authorization: Bearer <token>` dla `/health` i `/preflight`, a bez niego zwraca `401`.

```bash
export WINDUP_GATE_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
.venv/bin/windup-gate serve --config gate.toml --auth-token-env WINDUP_GATE_TOKEN
```

```bash
.venv/bin/windup-gate preflight --url http://127.0.0.1:8765 \
  --auth-token-env WINDUP_GATE_TOKEN -- "Znajdź błąd w tym kodzie"
```

Klient (np. hook) musi mieć tę samą zmienną w swoim środowisku. Token to drukowalne ASCII
bez spacji. Jeśli zmienna jest pusta lub nie istnieje, daemon i klient kończą się kodem `2`;
błędny token daje po stronie klienta fail-open `fallback` (`daemon_protocol_error`, HTTP 401).
Gniazdo Unix nie używa tokena — chronią je prawa `0600` i kontrola UID.

**Token nie uwierzytelnia serwera.** Gdy daemon nie działa, inny lokalny użytkownik może zająć
port i otrzymać token od klienta (a potem użyć go wobec prawdziwego daemona). Na komputerach
współdzielonych używaj `--socket`.

### Rozgrzewanie (`--warmup`)

`serve --warmup` po rozpoczęciu nasłuchu ładuje w tle skonfigurowanych specjalistów, którzy
to obsługują (dziś `windup_language`: wagi i jedna próbna inferencja). `/health` odpowiada
od razu; `/preflight` wysłany w trakcie rozgrzewania czeka na lock i może dostać `503` albo
przekroczyć timeout klienta (fail-open). Błąd rozgrzewania trafia na `stderr` i nie zatrzymuje
daemona.

## 2. Minimalne API HTTP

### `GET /health`

```bash
curl --silent --unix-socket "${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock" \
  http://localhost/health
```

Przykładowa odpowiedź (`200 OK`):

```json
{
  "status": "ok",
  "router_loaded": true,
  "router_error": null,
  "router_labels": ["code_help", "detect_language", "other", "summarize", "translate"],
  "specialists": ["detect_language"]
}
```

### `POST /preflight`

Wymaga `Content-Type: application/json`. Przyjmuje JSON zgodny z `Request` (`text`,
opcjonalnie `target_text`, `requires_history`, absolutna ścieżka `workspace`, `extra`)
i zwraca JSON zgodny z `Decision`:

```bash
curl --silent --unix-socket "${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock" \
  -H 'Content-Type: application/json' \
  -d '{"text": "Jaki to język?", "target_text": "Bonjour tout le monde"}' \
  http://localhost/preflight
```

## 3. Wywołanie z CLI z bezpiecznym fallbackiem

```bash
.venv/bin/windup-gate preflight \
  --workspace "$PWD" \
  --socket "${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock" \
  --timeout 1.5 \
  --include-context-block \
  -- "Znajdź błąd w tym kodzie"
```

Albo przez TCP loopback:

```bash
.venv/bin/windup-gate preflight \
  --workspace "$PWD" \
  --url http://127.0.0.1:8765 \
  --timeout 1.5 \
  -- "Znajdź błąd w tym kodzie"
```

Zawsze umieszczaj `--` przed treścią promptu, aby prompty zaczynające się od `-` (np. `-h`
albo `--min-score`) nie były interpretowane jako flagi CLI. Ścieżka `--workspace` jest
automatycznie rozwiązywana do ścieżki absolutnej przed wysłaniem do daemona.

**Gwarancja fail-open:** jeżeli daemon nie działa, przekroczy `--timeout` lub zwróci błąd
protokołu, `windup-gate preflight` **nie blokuje** użytkownika — kończy się kodem `0`,
wypisuje diagnostykę na `stderr`, a na `stdout` zwraca jawny `Decision` z `route: "fallback"`
(`reason: "daemon_unavailable"`, `"daemon_timeout"` lub `"daemon_protocol_error"`,
`handler: null`, `completed: false`) i nienaruszonym oryginalnym promptem w `request`.

### Telemetria w trybie daemona

Przy połączeniu `--socket` albo `--url` telemetria działa po stronie **daemona**
uruchomionego z `serve --telemetry-log PATH` (opcjonalnie `--telemetry-no-text` i
`--telemetry-keep-paths`), a **nie** po stronie klienta `preflight --socket`. Klient
przesyła tylko żądanie i nie zapisuje lokalnie logów; CLI odrzuca połączenie flag
`--telemetry-log`/`--telemetry-no-text`/`--telemetry-keep-paths` (oraz `--config`,
`--model`, `--language-model` i flag polityki) z `--socket`/`--url`. Zapisane logi można
przygotować do ręcznego etykietowania przez `windup-gate export-logs` (domyślnie z
`data/private/logs.jsonl`).

## 4. Przykład hooka `UserPromptSubmit` (np. Claude Code / narzędzia agentowe)

Poniższy przykład pokazuje bezpieczny skrypt hooka projektu (skopiowany lokalnie jako
`.claude/hooks/windup-gate-preflight.sh` i podpięty w lokalnym `.claude/settings.local.json`,
bez dotykania globalnych ustawień w `~/.claude/`). Źródło szablonu:
[`examples/windup-gate-preflight.sh`](../examples/windup-gate-preflight.sh).

### Skrypt hooka (`.claude/hooks/windup-gate-preflight.sh`)

Szablon jest wykonywalny i domyślnie działa fail-open: gdy brakuje binarnego CLI, daemona
albo poprawnego JSON, kończy się kodem `0` i nic nie wypisuje. Prompt przekazuje po `--`
jako osobny argument (`-- "$PROMPT"`), więc wartości zaczynające się od `-` nie są
interpretowane jako flagi CLI. Dla `route == "enrich"` wypisuje wyłącznie zweryfikowany
`context_block`; dla pozostałych tras nie wstrzykuje niczego.

```bash
mkdir -p .claude/hooks
cp examples/windup-gate-preflight.sh .claude/hooks/windup-gate-preflight.sh
chmod +x .claude/hooks/windup-gate-preflight.sh
```

Skrypt czyta `CLAUDE_PROJECT_DIR` (w razie braku `$PWD`), `WINDUP_GATE_SOCKET` (domyślnie
`${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock`) i opcjonalnie `WINDUP_GATE_BIN`.

### Lokalna konfiguracja projektu (`.claude/settings.local.json`)

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/.claude/hooks/windup-gate-preflight.sh\"",
            "timeout": 2
          }
        ]
      }
    ]
  }
}
```

Wskazówka wydajnościowa:
- Pierwsze wywołanie leniwego specjalisty PyTorch w daemonie (~1 s) może zbliżyć się do
  timeoutu hooka — uruchom daemona z `--warmup`.
- Bezpośrednie zapytanie `curl --unix-socket "$SOCK_PATH"` omija narzut startu interpretera
  Pythona (~95 ms) i schodzi do ~1–3 ms.

## 5. Pomiar latencji: ciepły daemon vs zimne CLI

Pomiar wykonany lokalnie (2026-12-14, macOS arm64, Python 3.13.5, `models/intent.joblib`
+ ówczesny lokalny checkpoint `.pt` (67,9 MB, przed przejściem upstream na `.npz`),
bez sieci, prompt `Jaki to język?` + tekst docelowy po polsku):

| Ścieżka | Powtórzenia (n) | Mediana | p95 / maks. | Uwagi |
|---|---:|---:|---:|---|
| Zimne CLI (`windup-gate preflight --language-model ...`) | 3 | 2284,95 ms | maks. 3308,49 ms | Każde wywołanie ładuje Python + scikit-learn + PyTorch + wagi (67,9 MB) |
| Pierwsze wywołanie języka przez daemon (zimny PyTorch w daemonie) | 1 | 1066,73 ms | — | Jednorazowy koszt leniwego załadowania wag w pamięci daemona |
| Ciepły daemon przez CLI (`windup-gate preflight --socket ...`) | 5 | 97,87 ms | maks. 111,11 ms | Klient CLI nie importuje `sklearn` ani `torch`; dominuje start Pythona |
| Ciepły daemon przez klienta Python (`preflight_via_daemon` / Unix socket) | 30 | 1,44 ms | p95 2,15 ms | Wagi i router już w RAM-ie; pełna decyzja `route="local"` |

Ograniczenia pomiaru: dla małych prób (`n=3`, `n=5`) podajemy medianę i maksimum zamiast
percentyla p95. Wyniki dotyczą jednego komputera i konkretnych wag lokalnych; nie mierzą
czasu odpowiedzi dużego LLM ani przyszłego adaptera `anna-grep` (WG-022/WG-023).

## 6. Tryb serwera MCP (`windup-gate mcp`, stdio, read-only)

Zamiast uruchamiać osobnego daemona i hook `UserPromptSubmit`, możesz wystawić lokalnych
specjalistów read-only oraz `gate_preflight` bezpośrednio jako serwer MCP przez `stdio`
(JSON-RPC 2.0 po `stdin`/`stdout`, logi diagnostyczne wyłącznie na `stderr`, zero sieci
i zero dodatkowych zależności):

```bash
# Tryb zero-config: 4 deterministyczne narzędzia koderskie + gate_preflight
.venv/bin/windup-gate mcp --workspace "$PWD"

# Z plikiem gate.toml (tylko włączeni offline specjaliści z configu + gate_preflight)
.venv/bin/windup-gate mcp --config gate.toml --workspace "$PWD"

# Z gate.toml ORAZ wbudowanymi narzędziami koderskimi
.venv/bin/windup-gate mcp --config gate.toml --workspace "$PWD" --coding-tools
```

Flaga `--workspace` ustawia domyślny katalog roboczy i jednocześnie działa jak granica
bezpieczeństwa (fail-closed: żadne wywołanie narzędzia nie może wyjść poza ten katalog,
również przez symlink). Wszystkie odpowiedzi przechodzą przez budżet `Policy` i redakcję
sekretów; `completed` wynosi `true` wyłącznie dla pomyślnego specjalisty `mode="solve"`
albo `route == "local"` w `gate_preflight`. Specjalista `ollama_helper` (wywołujący HTTP)
jest celowo pomijany w offline trybie MCP.

### Przykładowa konfiguracja klienta MCP (np. `.mcp.json` dla Claude Code / OpenCode)

```json
{
  "mcpServers": {
    "windup-gate": {
      "command": "/SCIEZKA/DO/windup-gate/.venv/bin/windup-gate",
      "args": ["mcp", "--workspace", "/SCIEZKA/DO/TWOJEGO/REPO"]
    }
  }
}
```

Jeśli chcesz dołożyć również skonfigurowanych specjalistów z `gate.toml` (np. `tool_hints`
lub `detect_language`), dodaj w `args`: `"--config", "/SCIEZKA/DO/gate.toml", "--coding-tools"`.
