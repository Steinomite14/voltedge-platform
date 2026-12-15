
# Importerer værktøjer til automatiseret test.
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.shared.contracts.charger_events import CanonicalEvent


def create_event_data():
    """Opretter syntetiske testdata baseret på A7."""

    return {
        "event_id": uuid4(),
        "event_type": "MeterReadingReceived",
        "vendor_id": "VENDOR-A",
        "charger_id": "CH-001",
        "connector_id": 1,
        "vendor_session_id": "SESSION-001",
        "timestamp": datetime.now(timezone.utc),
        "power_kw": 11,
        "voltage_v": 230,
        "current_a": 16,
        "energy_delivered_kwh": 5.5
    }


def test_valid_event():
    """Kontrollerer, at gyldige data accepteres."""

    event = CanonicalEvent(**create_event_data())

    assert event.power_kw == 11


def test_negative_power():
    """Kontrollerer, at negativ effekt afvises."""

    data = create_event_data()
    data["power_kw"] = -11

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)


def test_missing_session_id():
    """Kontrollerer, at manglende sessionsreference afvises."""

    data = create_event_data()
    del data["vendor_session_id"]

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)


def test_unknown_field():
    """Kontrollerer, at ukendte datafelter afvises."""

    data = create_event_data()
    data["unknown_field"] = "invalid"

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)


def test_missing_measurements():
    """Kontrollerer, at tomme målehændelser afvises."""

    data = create_event_data()

    for field in (
        "power_kw",
        "voltage_v",
        "current_a",
        "energy_delivered_kwh"
    ):
        del data[field]

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)


def test_missing_timezone():
    """Kontrollerer, at tidspunkter uden tidszone afvises."""

    data = create_event_data()
    data["timestamp"] = datetime(2026, 12, 15, 12, 0)

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)


def test_unsupported_schema_version():
    """Kontrollerer, at ukendte kontraktversioner afvises."""

    data = create_event_data()
    data["schema_version"] = 2

    with pytest.raises(ValidationError):
        CanonicalEvent(**data)
