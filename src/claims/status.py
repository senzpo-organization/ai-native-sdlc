"""Статус заявки для личного кабинета.

Реализует work/0001-claim-status/plan.md: события заявки отображаются
в один из четырёх статусов, к статусу добавляются следующий шаг и
ожидаемая дата по SLA типа заявки.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class Status(StrEnum):
    RECEIVED = "received"
    IN_REVIEW = "in_review"
    WAITING_FOR_CUSTOMER = "waiting_for_customer"
    CLOSED = "closed"


# SLA рассмотрения в рабочих днях по типу заявки.
SLA_DAYS: dict[str, int] = {
    "standard": 10,
    "express": 3,
}

NEXT_STEP: dict[Status, str] = {
    Status.RECEIVED: "Заявку возьмёт в работу специалист",
    Status.IN_REVIEW: "Специалист проверяет документы",
    Status.WAITING_FOR_CUSTOMER: "Загрузите недостающие документы",
    Status.CLOSED: "Решение отправлено на почту",
}

# Последнее событие заявки определяет статус.
_EVENT_TO_STATUS: dict[str, Status] = {
    "created": Status.RECEIVED,
    "assigned": Status.IN_REVIEW,
    "documents_requested": Status.WAITING_FOR_CUSTOMER,
    "documents_received": Status.IN_REVIEW,
    "decided": Status.CLOSED,
}


@dataclass(frozen=True)
class Event:
    kind: str
    on: date


@dataclass(frozen=True)
class ClaimStatus:
    status: Status
    next_step: str
    expected_date: date | None


def add_business_days(start: date, days: int) -> date:
    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def claim_status(claim_type: str, events: list[Event]) -> ClaimStatus:
    if not events:
        raise ValueError("у заявки нет событий")

    known = [e for e in events if e.kind in _EVENT_TO_STATUS]
    if not known:
        raise ValueError("нет известных событий заявки")

    last = max(known, key=lambda e: e.on)
    status = _EVENT_TO_STATUS[last.kind]

    expected: date | None = None
    if status is not Status.CLOSED and claim_type in SLA_DAYS:
        created = [e.on for e in events if e.kind == "created"]
        start = min(created) if created else last.on
        expected = add_business_days(start, SLA_DAYS[claim_type])

    return ClaimStatus(status=status, next_step=NEXT_STEP[status], expected_date=expected)
