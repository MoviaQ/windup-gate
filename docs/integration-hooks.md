# Integracja WindUp Gate jako lokalny daemon i hook przed LLM

WindUp Gate v2 może działać jako lekki lokalny daemon (`windup-gate serve`) nasłuchujący
wyłącznie na `127.0.0.1` lub na lokalnym gnieździe Unix (`0600`). Daemon utrzymuje w pamięci
załadowany router oraz leniwie rozgrzanych specjalistów (np. `windup-language-recog`), dzięki
czemu kolejne wywołania nie ponoszą kosztu zimnego startu PyTorch ani scikit-learn.

Dokument zawiera gotowe przykłady konfiguracji projektu — **nie modyfikujemy** globalnej
konfiguracji systemu ani narzędzi użytkownika.

## 1. Uruchomienie lokalnego daemona

### Przez gniazdo Unix (zalecane lokalnie)

```bash
PYTHONPATH="../language-recognition/public/windup-language-recog" \
  .venv/bin/windup-gate serve --config gate.toml --socket /tmp/windup-gate.sock
```

Gniazdo otrzymuje uprawnienia `0600` (dostęp tylko dla bieżącego użytkownika) i jest
automatycznie usuwane po zatrzymaniu serwera (`SIGINT` / `SIGTERM`). Uwaga: na macOS
ścieżka gniazda `AF_UNIX` ma limit systemowy 104 bajtów — używaj krótkich ścieżek typu
`/tmp/windup-gate.sock` lub `$XDG_RUNTIME_DIR/windup-gate.sock`.

### Przez lokalny loopback TCP

```bash
.venv/bin/windup-gate serve --config gate.toml --host 127.0.0.1 --port 8765
```

Daemon odrzuca adresy inne niż loopback (`127.0.0.1` / `localhost`) — nigdy nie wystawia
usługi na sieć.

## 2. Minimalne API HTTP

### `GET /health`

```bash
curl --silent --unix-socket /tmp/windup-gate.sock http://localhost/health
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

Przyjmuje JSON zgodny z `Request` (`text`, opcjonalnie `target_text`, `requires_history`,
`workspace`, `extra`) i zwraca JSON zgodny z `Decision`:

```bash
curl --silent --unix-socket /tmp/windup-gate.sock \
  -H 'Content-Type: application/json' \
  -d '{"text": "Jaki to język?", "target_text": "Bonjour tout le monde"}' \
  http://localhost/preflight
```

## 3. Wywołanie z CLI z bezpiecznym fallbackiem

```bash
.venv/bin/windup-gate preflight "Znajdź błąd w tym kodzie" \
  --workspace "$PWD" \
  --socket /tmp/windup-gate.sock \
  --timeout 1.5 \
  --include-context-block
```

Albo przez TCP loopback:

```bash
.venv/bin/windup-gate preflight "Znajdź błąd w tym kodzie" \
  --workspace "$PWD" \
  --url http://127.0.0.1:8765 \
  --timeout 1.5
```

**Gwarancja fail-open:** jeżeli daemon nie działa, przekroczy `--timeout` lub zwróci błąd,
`windup-gate preflight` **nie blokuje** użytkownika — kończy się kodem `0`, wypisuje
diagnostykę na `stderr`, a na `stdout` zwraca jawny `Decision` z `route: "fallback"`
(`reason: "daemon_unavailable"` lub `"daemon_timeout"`, `completed: false`) i nienaruszonym
oryginalnym promptem w `request`.

## 4. Przykład hooka `UserPromptSubmit` (np. Claude Code / narzędzia agentowe)

Poniższy przykład pokazuje bezpieczny skrypt hooka projektu (np. zapisany lokalnie jako
`.claude/hooks/windup-gate-preflight.sh` i podpięty w lokalnym `.claude/settings.local.json`,
bez dotykania globalnych ustawień w `~/.claude/`).

### Skrypt hooka (`.claude/hooks/windup-gate-preflight.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

# Narzędzie agentowe przekazuje JSON zdarzenia UserPromptSubmit na stdin.
PAYLOAD="$(cat)"
PROMPT="$(printf '%s' "$PAYLOAD" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("prompt", ""))')"
WORKSPACE="$(printf '%s' "$PAYLOAD" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("cwd", ""))')"

# Szybkie zapytanie do lokalnego daemona; jeśli daemon nie działa, zwracamy brak kontekstu
# i nigdy nie blokujemy wysłania oryginalnego promptu do LLM.
DECISION="$(
  .venv/bin/windup-gate preflight "$PROMPT" \
    ${WORKSPACE:+--workspace "$WORKSPACE"} \
    --socket /tmp/windup-gate.sock \
    --timeout 1.0 \
    --include-context-block 2>/dev/null || true
)"

[ -z "$DECISION" ] && exit 0

# Wstrzykuj wyłącznie zweryfikowany context_block dla route == "enrich".
printf '%s' "$DECISION" | python3 -c '
import json, sys
data = json.load(sys.stdin)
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
            "command": "bash .claude/hooks/windup-gate-preflight.sh",
            "timeout": 2
          }
        ]
      }
    ]
  }
}
```

Wskazówka wydajnościowa: jeśli hook uruchamia się przy każdym prompcie, bezpośrednie
wywołanie `curl --unix-socket /tmp/windup-gate.sock` omija narzut startu interpretera Pythona
(~95 ms) i schodzi do ~1–3 ms.

## 5. Pomiar latencji: ciepły daemon vs zimne CLI

Pomiar wykonany lokalnie (2026-12-14, macOS arm64, Python 3.13.5, `models/intent.joblib`
+ rzeczywiste lokalne wagi `windup-language-recog/model.pt`, bez sieci, prompt
`Jaki to język?` + tekst docelowy po polsku):

| Ścieżka | Powtórzenia | p50 | p95 | Uwagi |
|---|---:|---:|---:|---|
| Zimne CLI (`windup-gate preflight --language-model ...`) | 3 | 2284,95 ms | 3308,49 ms | Każde wywołanie ładuje Python + scikit-learn + PyTorch + wagi (67,9 MB) |
| Pierwsze wywołanie języka przez daemon (zimny PyTorch w daemonie) | 1 | 1066,73 ms | — | Jednorazowy koszt leniwego załadowania wag w pamięci daemona |
| Ciepły daemon przez CLI (`windup-gate preflight --socket ...`) | 5 | 97,87 ms | 111,11 ms | Klient CLI nie importuje `sklearn` ani `torch`; dominuje start Pythona |
| Ciepły daemon przez klienta Python (`preflight_via_daemon` / Unix socket) | 30 | 1,44 ms | 2,15 ms | Wagi i router już w RAM-ie; pełna decyzja `route="local"` |

Ograniczenia pomiaru: dotyczy jednego komputera i konkretnych wag lokalnych; nie mierzy
czasu odpowiedzi dużego LLM ani przyszłego adaptera `anna-grep` (WG-022/WG-023).
