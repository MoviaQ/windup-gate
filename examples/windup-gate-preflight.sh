#!/usr/bin/env bash
# Szablon hooka UserPromptSubmit dla WindUp Gate (tryb daemona, fail-open).
# Skopiuj do .claude/hooks/windup-gate-preflight.sh i nadaj prawo wykonywania.
# Skrypt nigdy nie blokuje promptu: przy każdym błędzie kończy się kodem 0
# i nic nie wypisuje, a dla route == "enrich" wypisuje zweryfikowany context_block.

set -uo pipefail

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}"
GATE_BIN="${WINDUP_GATE_BIN:-$PROJECT_DIR/.venv/bin/windup-gate}"
SOCK_PATH="${WINDUP_GATE_SOCKET:-${XDG_RUNTIME_DIR:-$HOME/.cache/windup-gate}/gate.sock}"

[ -x "$GATE_BIN" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

PAYLOAD="$(cat 2>/dev/null || true)"
[ -n "$PAYLOAD" ] || exit 0

PROMPT="$(
  printf '%s' "$PAYLOAD" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    prompt = data.get("prompt", "") if isinstance(data, dict) else ""
    if isinstance(prompt, str):
        print(prompt)
except Exception:
    pass
' 2>/dev/null || true
)"
WORKSPACE="$(
  printf '%s' "$PAYLOAD" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    cwd = data.get("cwd", "") if isinstance(data, dict) else ""
    if isinstance(cwd, str):
        print(cwd)
except Exception:
    pass
' 2>/dev/null || true
)"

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

DECISION="$("$GATE_BIN" "${ARGS[@]}" -- "$PROMPT" 2>/dev/null || true)"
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
