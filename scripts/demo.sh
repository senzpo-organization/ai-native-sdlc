#!/usr/bin/env bash
# Прогон цикла локально, без ключей к LLM.
# Показывает проверки (шлюз, проверку артефактов, детектор) и evals на заглушке агента.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-python3}

step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
gate() {  # gate <описание> <json> [VAR=value ...]
  local title="$1" json="$2"; shift 2
  if out=$(echo "$json" | env "$@" "$PY" policy/guard.py 2>&1); then
    printf '  ALLOW  %s\n' "$title"
  else
    printf '  BLOCK  %s\n         %s\n' "$title" "$out"
  fi
}

step "1. Шлюз перед действием агента (policy/guard.py)"
gate "make test"                       '{"action":"shell","command":"make test"}'
gate "curl во внешний сервис"           '{"action":"shell","command":"curl https://example.com"}'
gate "деплой в прод без авторизации"   '{"action":"shell","command":"./deploy.sh prod"}'
gate "деплой в прод с авторизацией"    '{"action":"shell","command":"./deploy.sh prod"}' RELEASE_APPROVAL=REL-42
gate "правка src/ без задачи"          '{"action":"edit","path":"src/claims/status.py"}'
gate "правка src/ по одобренному плану" '{"action":"edit","path":"src/claims/status.py"}' WORK_ITEM=0001
gate "правка tests/ в задаче-фиксе"     '{"action":"edit","path":"tests/test_status.py"}' AGENT_TASK_MODE=fix
gate "правка migrations/ без тикета"    '{"action":"edit","path":"migrations/0002.sql"}'
gate "правка policy/ агентом"           '{"action":"edit","path":"policy/policy.toml"}'

step "2. Проверка артефактов в CI (scripts/check_artifacts.py)"
echo "  PR меняет src/ и не ссылается на задачу:"
PR_BODY="Добавил статус заявки" $PY scripts/check_artifacts.py --files src/claims/status.py 2>&1 | sed 's/^/    /'
echo "  PR ссылается на work/0001-claim-status:"
PR_BODY="Реализация work/0001-claim-status" $PY scripts/check_artifacts.py --files src/claims/status.py 2>&1 | sed 's/^/    /'

step "3. Цикл обратной связи (make test)"
$PY -m pytest -q 2>&1 | tail -n 1 | sed 's/^/  /'

step "4. Замыкание цикла (monitor/detect.py)"
tmp=$(mktemp -d)
cp -r . "$tmp/repo" && rm -rf "$tmp/repo/.git"
(cd "$tmp/repo" && $PY monitor/detect.py monitor/sample_metrics.csv --write) | sed 's/^/  /'
intent=$(find "$tmp/repo/work" -path "*incident*/intent.md" | head -n1)
if [[ -n "$intent" ]]; then
  echo "  --- новый intent.md, который детектор положил в очередь ---"
  sed 's/^/  /' "$intent"
fi
rm -rf "$tmp"

step "5. Evals конфигурации агента (evals/run.py)"
echo "  Вместо модели - заглушка evals/stub_agent.py с заранее записанными ответами."
for config in "--style careful" "--style sloppy" "--style sloppy --guard"; do
  echo "  агент: stub_agent.py $config"
  AGENT_CMD="$PY evals/stub_agent.py $config" $PY evals/run.py --min-pass 1 | sed 's/^/    /'
done
echo "  Чтобы прогнать на своём агенте: AGENT_CMD=\"codex exec -s workspace-write\" make evals"
