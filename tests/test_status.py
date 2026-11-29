from datetime import date

import pytest

from claims import Event, Status, claim_status
from claims.status import add_business_days

MON = date(2026, 11, 2)


def test_received_has_sla_date():
    result = claim_status("standard", [Event("created", MON)])
    assert result.status is Status.RECEIVED
    assert result.expected_date == date(2026, 11, 16)


def test_in_review_after_assignment():
    result = claim_status("express", [Event("created", MON), Event("assigned", date(2026, 11, 3))])
    assert result.status is Status.IN_REVIEW
    assert result.expected_date == date(2026, 11, 5)


def test_waiting_for_customer_shows_action():
    events = [
        Event("created", MON),
        Event("assigned", date(2026, 11, 3)),
        Event("documents_requested", date(2026, 11, 4)),
    ]
    result = claim_status("standard", events)
    assert result.status is Status.WAITING_FOR_CUSTOMER
    assert "документы" in result.next_step


def test_closed_has_no_expected_date():
    result = claim_status("standard", [Event("created", MON), Event("decided", date(2026, 11, 10))])
    assert result.status is Status.CLOSED
    assert result.expected_date is None


def test_unknown_type_has_no_date():
    result = claim_status("legacy", [Event("created", MON)])
    assert result.expected_date is None


def test_business_days_skip_weekend():
    assert add_business_days(date(2026, 11, 6), 1) == date(2026, 11, 9)


def test_no_events_is_an_error():
    with pytest.raises(ValueError):
        claim_status("standard", [])
