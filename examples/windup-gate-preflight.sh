#!/usr/bin/env bash
# Szablon hooka UserPromptSubmit dla WindUp Gate (tryb daemona, fail-open).
# Skopiuj do .claude/hooks/windup-gate-preflight.sh i nadaj prawo wykonywania.
# Skrypt nigdy nie blokuje promptu: przy każdym błędzie kończy się kodem 0
# i nic nie wypisuje, a dla route == "enrich" wypisuje zweryfikowany context_block.

set -uo pipefail

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-${PWD:-}}"
GATE_BIN="${WINDUP_GATE_BIN:-$PROJECT_DIR/.venv/bin/windup-gate}"

[ -x "$GATE_BIN" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

if [ -n "${WINDUP_GATE_SOCKET:-}" ]; then
  SOCK_PATH="$WINDUP_GATE_SOCKET"
elif [ -n "${XDG_RUNTIME_DIR:-}" ]; then
  SOCK_PATH="$XDG_RUNTIME_DIR/gate.sock"
elif [ -n "${HOME:-}" ]; then
  SOCK_PATH="$HOME/.cache/windup-gate/gate.sock"
else
  exit 0
fi

PAYLOAD="$(cat 2>/dev/null || true)"
[ -n "$PAYLOAD" ] || exit 0

# Append a sentinel so command substitution keeps trailing newlines. Invalid
# JSON, non-string fields or NUL-containing values fail the helper -> exit 0.
json_field() {
  printf '%s' "$PAYLOAD" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(1)
value = data.get(sys.argv[1], "") if isinstance(data, dict) else ""
if not isinstance(value, str) or "\x00" in value:
    sys.exit(1)
sys.stdout.write(value + "\x1f")
' "$1" 2>/dev/null
}

if ! PROMPT_RAW="$(json_field prompt)"; then
  exit 0
fi
PROMPT="${PROMPT_RAW%$'\x1f'}"
if ! WORKSPACE_RAW="$(json_field cwd)"; then
  exit 0
fi
WORKSPACE="${WORKSPACE_RAW%$'\x1f'}"

[ -n "$PROMPT" ] || exit 0

# `--` chroni prompty zaczynające się od "-" przed interpretacją jako flagi CLI.
ARGS=(
  preflight
  --socket "$SOCK_PATH"
  --timeout 1.5
  --include-context-block
)
if [ -n "$WORKSPACE" ]; then
  ARGS+=(--workspace "$WORKSPACE")
fi

if ! DECISION="$("$GATE_BIN" "${ARGS[@]}" -- "$PROMPT" 2>/dev/null)"; then
  exit 0
fi
[ -n "$DECISION" ] || exit 0

# Wstrzykuj wyłącznie context_block dla route == "enrich"; każdy błąd = brak outputu.
printf '%s' "$DECISION" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    if (
        isinstance(data, dict)
        and data.get("route") == "enrich"
        and isinstance(data.get("context_block"), str)
        and data["context_block"]
    ):
        print(data["context_block"])
except Exception:
    pass
' 2>/dev/null || true

exit 0
