#!/usr/bin/env bash
# Запуск агента на одну задачу: получает промпт, выполняет и завершается.
# Агент выбирается переменной AGENT_CMD,
# промпт передаётся последним аргументом. Примеры:
#   AGENT_CMD="claude -p"  AGENT_CMD="codex exec"  AGENT_CMD="gemini -p"
# Использование: scripts/agent.sh <файл-с-промптом> [доп. контекст...]
set -euo pipefail
: "${AGENT_CMD:?Задайте AGENT_CMD, например AGENT_CMD=\"codex exec\"}"
prompt_file="$1"; shift || true
prompt="$(cat "$prompt_file")"
for extra in "$@"; do prompt+=$'\n\n'"$extra"; done
export AGENT_SESSION=1
# shellcheck disable=SC2086
exec $AGENT_CMD "$prompt"
