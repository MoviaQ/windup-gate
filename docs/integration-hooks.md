# Integracja WindUp Gate jako lokalny daemon i hook przed LLM

WindUp Gate v2 może działać jako lekki lokalny daemon (`windup-gate serve`) nasłuchujący
wyłącznie na `127.0.0.1` lub na lokalnym gnieździe Unix (`0600`). Daemon utrzymuje w pamięci
załadowany router oraz leniwie rozgrzanych specjalistów (np. `windup-language-recog`), dzięki
czemu kolejne wywołania nie ponoszą kosztu zimnego startu PyTorch ani scikit-learn.

Dokument zawiera gotowe przykłady konfiguracji projektu — **nie modyfikujemy** globalnej
konfiguracji systemu ani narzędzi użytkownika.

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

## 4. Przykład hooka `UserPromptSubmit` (np. Claude Code / narzędzia agentowe)

Poniższy przykład pokazuje bezpieczny skrypt hooka projektu (zapisany lokalnie jako
`.claude/hooks/windup-gate-preflight.sh` i podpięty w lokalnym `.claude/settings.local.json`,
bez dotykania globalnych ustawień w `~/.claude/`).

### Skrypt hooka (`.claude/hooks/windup-gate-preflight.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}"
GATE_BIN="$PROJECT_DIR/.venv/bin/windup-gate"
SOCK_PATH="${WINDUP_GATE_SOCKET:-${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock}"

[ -x "$GATE_BIN" ] || exit 0
PAYLOAD="$(cat)"

PROMPT="$(printf '%s' "$PAYLOAD" | python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("prompt", ""))
except Exception:
    pass
')"
WORKSPACE="$(printf '%s' "$PAYLOAD" | python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("cwd", ""))
except Exception:
    pass
')"

[ -n "$PROMPT" ] || exit 0

# Szybkie zapytanie do lokalnego daemona; `--` chroni prompty zaczynające się od `-`.
DECISION="$(
  "$GATE_BIN" preflight \
    ${WORKSPACE:+--workspace "$WORKSPACE"} \
    --socket "$SOCK_PATH" \
    --timeout 1.5 \
    --include-context-block \
    -- "$PROMPT" 2>/dev/null || true
)"

[ -z "$DECISION" ] && exit 0

# Wstrzykuj wyłącznie zweryfikowany context_block dla route == "enrich".
printf '%s' "$DECISION" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if data.get("route") == "enrich" and data.get("context_block"):
    print(data["context_block"])
'
```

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
+ rzeczywiste lokalne wagi `windup-language-recog/model.pt`, bez sieci, prompt
`Jaki to język?` + tekst docelowy po polsku):

| Ścieżka | Powtórzenia (n) | Mediana | p95 / maks. | Uwagi |
|---|---:|---:|---:|---|
| Zimne CLI (`windup-gate preflight --language-model ...`) | 3 | 2284,95 ms | maks. 3308,49 ms | Każde wywołanie ładuje Python + scikit-learn + PyTorch + wagi (67,9 MB) |
| Pierwsze wywołanie języka przez daemon (zimny PyTorch w daemonie) | 1 | 1066,73 ms | — | Jednorazowy koszt leniwego załadowania wag w pamięci daemona |
| Ciepły daemon przez CLI (`windup-gate preflight --socket ...`) | 5 | 97,87 ms | maks. 111,11 ms | Klient CLI nie importuje `sklearn` ani `torch`; dominuje start Pythona |
| Ciepły daemon przez klienta Python (`preflight_via_daemon` / Unix socket) | 30 | 1,44 ms | p95 2,15 ms | Wagi i router już w RAM-ie; pełna decyzja `route="local"` |

Ograniczenia pomiaru: dla małych prób (`n=3`, `n=5`) podajemy medianę i maksimum zamiast
percentyla p95. Wyniki dotyczą jednego komputera i konkretnych wag lokalnych; nie mierzą
czasu odpowiedzi dużego LLM ani przyszłego adaptera `anna-grep` (WG-022/WG-023).
