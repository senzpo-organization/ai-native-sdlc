#!/usr/bin/env bash
# Запуск агента на одну задачу: получает промпт, выполняет и завершается.
# Команда агента берётся из AGENT_CMD, промпт передаётся последним аргументом.
# AGENT_CMD может содержать флаги с кавычками, например:
#   AGENT_CMD="codex exec -s workspace-write"
#   AGENT_CMD='claude -p --permission-mode acceptEdits --allowedTools "Bash(make:*)" "Bash(git diff:*)" "Bash(git log:*)" --'
# Агенту нужно разрешить писать файлы: без -s workspace-write Codex работает только
# на чтение, а Claude Code без --permission-mode ждёт подтверждения. Флаг
# --allowedTools принимает несколько значений, поэтому команда Claude кончается на --.
# Использование: scripts/agent.sh <файл-с-промптом> [доп. контекст...]
set -euo pipefail
: "${AGENT_CMD:?Задайте AGENT_CMD, например AGENT_CMD=\"codex exec -s workspace-write\"}"
prompt_file="$1"; shift || true
# Промпт читаем до перехода в корень, чтобы относительный путь работал из любого каталога.
prompt="$(cat "$prompt_file")"
cd "$(dirname "$0")/.."

# Контекст задачи пишем прямо в промпт: агенту не нужно читать переменные окружения.
if [[ -n "${WORK_ITEM:-}" ]]; then
  item="$WORK_ITEM"
  if [[ ! -d "$item" ]]; then
    item="$(find work -maxdepth 1 -type d -name "${WORK_ITEM}-*" | sort | head -n1)"
  fi
  prompt+=$'\n\n'"WORK_ITEM=${item:-$WORK_ITEM}"
fi
if [[ -n "${AGENT_TASK_MODE:-}" ]]; then
  prompt+=$'\n'"AGENT_TASK_MODE=$AGENT_TASK_MODE"
fi
for extra in "$@"; do prompt+=$'\n\n'"$extra"; done

export AGENT_SESSION=1
# bash -c разбирает кавычки внутри AGENT_CMD так же, как командная строка.
exec bash -c "$AGENT_CMD \"\$1\"" agent "$prompt"
