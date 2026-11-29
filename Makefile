PY ?= python3

.PHONY: install hooks test lint verify artifacts demo evals monitor work

install:
	$(PY) -m pip install -r requirements-dev.txt

# Шлюз в pre-commit для агентов без хуков перед действием (срабатывает при AGENT_SESSION=1).
hooks:
	ln -sf ../../policy/pre-commit .git/hooks/pre-commit

# Новая задача из шаблона: make work NAME=claim-cancel
work:
	bash scripts/new_work.sh $(NAME)

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check .

# Проверка артефактов: изменения src/ относительно main покрыты одобренным планом.
# Ссылка на задачу ищется в PR_BODY и в имени ветки (по умолчанию текущей).
artifacts:
	@if git rev-parse --verify -q origin/main >/dev/null; then \
		BRANCH="$${BRANCH:-$$(git rev-parse --abbrev-ref HEAD)}" $(PY) scripts/check_artifacts.py --base origin/main; \
	else echo "нет origin/main — проверка артефактов пропущена"; fi

verify: test lint artifacts

demo:
	bash scripts/demo.sh

evals:
	$(PY) evals/run.py

monitor:
	$(PY) monitor/detect.py monitor/sample_metrics.csv
