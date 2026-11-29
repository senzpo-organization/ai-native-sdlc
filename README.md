# AI-native SDLC: пример

Цикл разработки, в котором агент работает на каждом этапе: от описания задачи до
мониторинга продакшена. Каждый этап оставляет файл в git, шлюз не даёт агенту
нарушать правила проекта, а люди принимают решения в нескольких точках.

Пример к статье [«AI-native SDLC»](https://senzpo.ru/motions/ai-native-sdlc).
Работает с любым агентом, который запускается из командной строки.

## Настройка

Нужны Python 3.11+, `make` и `git`.

```bash
git clone https://github.com/senzpo-organization/ai-native-sdlc
cd ai-native-sdlc
make install
```

Укажите, каким агентом выполнять шаги. Нужна команда, которая запускает агента на одну
задачу: он получает промпт, выполняет его и завершается, не дожидаясь ответа человека.
Агенту нужно разрешить писать файлы в репозитории: в этом режиме Codex по умолчанию
работает только на чтение, а Claude Code ждёт подтверждения, которое некому дать.

```bash
export AGENT_CMD="codex exec -s workspace-write"
# или Claude Code: make - для проверок, git diff и git log - для ревью
export AGENT_CMD='claude -p --permission-mode acceptEdits --allowedTools "Bash(make:*)" "Bash(git diff:*)" "Bash(git log:*)" --'
```

## Прогнать демо

```bash
make demo
```

Агент и ключ API не нужны. Демо покажет, что блокирует шлюз, как CI ловит код
без одобренного плана, как детектор превращает выброс метрики в новую задачу
и что ловят evals. Вместо агента в evals работает заглушка с заранее записанными ответами.

## Прогнать цикл с агентом

Новая задача - отмена заявки клиентом.

1. **Описать задачу.** Заполните `intent.md`, поставьте `Status: accepted`.

   ```bash
   make work NAME=claim-cancel    # → work/0002-claim-cancel/intent.md
   ```

2. **Спецификация.** Агент пишет `spec.md`, вы его ревьюите.

   ```bash
   WORK_ITEM=0002 AGENT_TASK_MODE=readonly bash scripts/agent.sh prompts/spec-from-intent.md
   ```

3. **План.** Агент пишет `plan.md`, вы его одобряете строкой `Status: approved`.

   ```bash
   WORK_ITEM=0002 AGENT_TASK_MODE=readonly bash scripts/agent.sh prompts/plan-from-spec.md
   ```

4. **Код.** До одобрения плана шлюз не пустит агента в `src/`.

   ```bash
   git switch -c agent/0002-claim-cancel
   WORK_ITEM=0002 bash scripts/agent.sh prompts/implement.md
   ```

5. **Проверка.** Тесты, линтер и проверка, что код сделан по одобренному плану.

   ```bash
   make verify
   ```

6. **PR.** Откройте PR с `Work item: work/0002-claim-cancel` в описании. CI и агентное
   ревью проверят его, merge может сделать только владелец кода.

После релиза детектор следит за метрикой и при выходе за границу сам заводит
новую задачу в `work/` (`make monitor` - на примере данных).

Проверить своего агента на наборе задач:

```bash
make evals
```

## Взять за основу

1. Замените `src/` и `tests/` своим кодом, перепишите `AGENTS.md`.
2. Поправьте правила шлюза в `policy/policy.toml`.
3. Добавьте в `evals/cases/` задачи из своей работы.

Чтобы шаги запускались сами в GitHub Actions, задайте переменные репозитория
`AGENT_INSTALL`, `AGENT_CMD` и секрет с ключом API.

Как устроена каждая часть, правила шлюза, формат evals и workflows -
в [docs/how-it-works.md](docs/how-it-works.md).

Лицензия MIT.
