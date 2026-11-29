#!/usr/bin/env python3
"""Детектор выхода метрики за контрольные границы.

Считает среднее и стандартное отклонение по базовой линии (последние
`window` точек перед проверяемым хвостом) и применяет правила Western Electric:

  WE1  одна точка за 3σ                         → уровень 3sigma
  WE2  2 из 3 последних точек за 2σ, одна сторона → уровень 2sigma
  WE4  8 последних точек по одну сторону среднего → уровень 2sigma (дрейф)
  WE3  4 из 5 последних точек за 1σ, одна сторона → уровень 1sigma

Если действие уровня — diagnose или propose, детектор пишет intent.md
в work/NNNN-incident-<metric>/ по шаблону первого этапа. Дальше находка
идёт по циклу, как любой другой замысел. Агент (AGENT_CMD) подключается
отдельным шагом в CI и получает только права своего уровня.

  detect.py monitor/sample_metrics.csv [--bands monitor/bands.yaml] [--write]
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TAIL = 8  # точек, которые проверяются правилами


@dataclass(frozen=True)
class Finding:
    tier: str | None
    rule: str
    mean: float
    sigma: float
    latest: float
    latest_date: str


def _side(values: list[float], mean: float, k: float, sigma: float) -> tuple[int, int]:
    above = sum(v > mean + k * sigma for v in values)
    below = sum(v < mean - k * sigma for v in values)
    return above, below


def evaluate(points: list[tuple[str, float]], window: int) -> Finding:
    if len(points) < window + TAIL:
        raise ValueError(f"нужно минимум {window + TAIL} точек, есть {len(points)}")

    values = [v for _, v in points]
    # Базовая линия — окно перед проверяемым хвостом, чтобы аномалия не сдвигала границы.
    baseline = values[-(window + TAIL) : -TAIL]
    mean = statistics.fmean(baseline)
    sigma = statistics.pstdev(baseline) or 1e-9

    last_date, latest = points[-1]

    def finding(tier: str | None, rule: str) -> Finding:
        return Finding(tier, rule, mean, sigma, latest, last_date)

    if abs(latest - mean) > 3 * sigma:
        return finding("3sigma", "WE1: точка за 3σ")
    a, b = _side(values[-3:], mean, 2, sigma)
    if a >= 2 or b >= 2:
        return finding("2sigma", "WE2: 2 из 3 точек за 2σ")
    last8 = values[-8:]
    if all(v > mean for v in last8) or all(v < mean for v in last8):
        return finding("2sigma", "WE4: 8 точек по одну сторону среднего (дрейф)")
    a, b = _side(values[-5:], mean, 1, sigma)
    if a >= 4 or b >= 4:
        return finding("1sigma", "WE3: 4 из 5 точек за 1σ")
    return finding(None, "в пределах границ")


def read_points(path: Path) -> list[tuple[str, float]]:
    with open(path, newline="", encoding="utf-8") as f:
        return [(row["date"], float(row["value"])) for row in csv.DictReader(f)]


def next_work_number(root: Path) -> int:
    numbers = [int(p.name[:4]) for p in (root / "work").glob("[0-9][0-9][0-9][0-9]-*")]
    return max(numbers, default=0) + 1


def write_intent(f: Finding, bands: dict, root: Path = ROOT) -> Path:
    metric = bands["metric"]
    tier = bands["tiers"][f.tier]
    number = next_work_number(root)
    folder = root / "work" / f"{number:04d}-incident-{metric.replace('_', '-')}"
    folder.mkdir(parents=True, exist_ok=False)
    routes = ", ".join(tier.get("routes", [])) or "только диагностика, без изменений"
    tools = ", ".join(tier.get("tools", [])) or "по уровню"
    text = f"""# Intent: {metric} вышла за контрольные границы
Author: monitor/detect.py ({date.today().isoformat()}). Status: draft

## Проблема
{f.rule}. Последнее значение {f.latest:.4f} на {f.latest_date};
базовая линия: среднее {f.mean:.4f}, σ {f.sigma:.4f} по {bands["window"]} точкам.

## Предлагаемое действие
Уровень {f.tier}, действие `{tier["action"]}`.
Разрешённые маршруты: {routes}. Инструменты агента: {tools}.

## Затронутые системы
Определяет агент на шаге диагностики.

## Открытые вопросы
- Причина: нестабильный тест, регрессия или изменение окружения?
- Нужен ли eval на этот класс инцидента?
"""
    (folder / "intent.md").write_text(text, encoding="utf-8")
    return folder / "intent.md"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("metrics", type=Path)
    parser.add_argument("--bands", type=Path, default=ROOT / "monitor" / "bands.yaml")
    parser.add_argument("--write", action="store_true", help="писать intent.md при diagnose/propose")
    args = parser.parse_args()

    bands = yaml.safe_load(args.bands.read_text(encoding="utf-8"))
    f = evaluate(read_points(args.metrics), bands["window"])

    if f.tier is None:
        print(f"OK {bands['metric']}: {f.rule}")
        return 0

    action = bands["tiers"][f.tier]["action"]
    print(f"{f.tier} {bands['metric']}: {f.rule} → action={action}")
    print(f"tier={f.tier}")
    if action in ("diagnose", "propose") and args.write:
        path = write_intent(f, bands)
        print(f"intent={path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
