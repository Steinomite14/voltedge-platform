
# Importerer værktøjer til automatiserede tests.
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.session_management.domain import (
    ChargingSession,
    SessionRuleError
)


def create_session():
    """Opretter en syntetisk ladesession til test."""

    start = datetime(
        2026, 12, 15, 12, 0,
        tzinfo=timezone.utc
    )

    return ChargingSession(
        start_time=start,
        last_event_at=start
    )


def test_session_started():
    """Kontrollerer sessionens starttilstand."""

    session = create_session()

    assert session.status == "active"
    assert session.energy_delivered_kwh == Decimal("0")


def test_register_measurement():
    """Kontrollerer registrering af energiforbrug."""

    session = create_session()

    session.register_measurement(
        Decimal("2.5"),
        session.start_time + timedelta(minutes=15)
    )

    assert session.energy_delivered_kwh == Decimal("2.5")


def test_complete_session():
    """Kontrollerer afslutning, varighed og afregning."""

    session = create_session()

    session.complete(
        Decimal("5.5"),
        session.start_time + timedelta(minutes=30)
    )

    assert session.status == "completed"
    assert session.duration_seconds == 1800
    assert session.total_amount == Decimal("16.50")


def test_decreasing_energy():
    """Kontrollerer, at energiforbruget ikke kan falde."""

    session = create_session()

    session.register_measurement(
        Decimal("3"),
        session.start_time + timedelta(minutes=15)
    )

    with pytest.raises(SessionRuleError):

        session.register_measurement(
            Decimal("2"),
            session.start_time + timedelta(minutes=20)
        )


def test_out_of_order_event():
    """Kontrollerer afvisning af ældre hændelser."""

    session = create_session()

    session.register_measurement(
        Decimal("3"),
        session.start_time + timedelta(minutes=15)
    )

    with pytest.raises(SessionRuleError):

        session.register_measurement(
            Decimal("4"),
            session.start_time + timedelta(minutes=10)
        )


def test_completed_session_cannot_change():
    """Kontrollerer, at afsluttede sessioner ikke ændres."""

    session = create_session()

    session.complete(
        Decimal("5.5"),
        session.start_time + timedelta(minutes=30)
    )

    with pytest.raises(SessionRuleError):

        session.register_measurement(
            Decimal("6"),
            session.start_time + timedelta(minutes=40)
        )
