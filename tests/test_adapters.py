
# Importerer værktøjer til automatiserede tests.
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.charger_integration.adapters import normalize_vendor_event


def vendor_a_payload():
    """Opretter syntetiske måledata fra leverandør A."""

    return {
        "messageId": "MSG-001",
        "type": "MeterValues",
        "stationId": "CH-001",
        "connectorId": 1,
        "transactionId": "SESSION-A-001",
        "timestamp": "2026-12-15T12:30:00Z",
        "powerW": 11000,
        "voltage": 230,
        "current": 16,
        "energyWh": 5500,
        "state": "Charging"
    }


def vendor_b_payload():
    """Opretter syntetiske måledata fra leverandør B."""

    return {
        "event_id": "EVT-001",
        "event": "measurement",
        "device_id": "CH-002",
        "connector_id": 1,
        "session_id": "SESSION-B-001",
        "occurred_at": "2026-12-15T12:30:00Z",
        "power_kw": 11,
        "voltage_v": 230,
        "current_a": 16,
        "energy_kwh": 5.5,
        "status": "occupied"
    }


def test_vendor_a_normalization():
    """Kontrollerer omregningen fra W og Wh."""

    event = normalize_vendor_event(
        "VENDOR-A",
        vendor_a_payload()
    )

    assert event.power_kw == Decimal("11")
    assert event.energy_delivered_kwh == Decimal("5.5")
    assert event.status.value == "occupied"


def test_vendor_b_normalization():
    """Kontrollerer normalisering af leverandør B."""

    event = normalize_vendor_event(
        "VENDOR-B",
        vendor_b_payload()
    )

    assert event.power_kw == Decimal("11")
    assert event.energy_delivered_kwh == Decimal("5.5")


def test_same_measurement_format():
    """Kontrollerer ensartede måleværdier fra begge leverandører."""

    event_a = normalize_vendor_event(
        "VENDOR-A",
        vendor_a_payload()
    )

    event_b = normalize_vendor_event(
        "VENDOR-B",
        vendor_b_payload()
    )

    assert event_a.power_kw == event_b.power_kw
    assert event_a.voltage_v == event_b.voltage_v
    assert event_a.current_a == event_b.current_a
    assert event_a.status == event_b.status
    assert event_a.energy_delivered_kwh == (
        event_b.energy_delivered_kwh
    )


def test_stable_event_id():
    """Kontrollerer at gentagne leverancer får samme ID."""

    first = normalize_vendor_event(
        "VENDOR-A",
        vendor_a_payload()
    )

    second = normalize_vendor_event(
        "VENDOR-A",
        vendor_a_payload()
    )

    assert first.event_id == second.event_id


def test_unknown_vendor():
    """Kontrollerer at ukendte leverandører afvises."""

    with pytest.raises(ValueError):
        normalize_vendor_event(
            "UNKNOWN",
            vendor_a_payload()
        )


def test_negative_measurement():
    """Kontrollerer at ugyldige måleværdier afvises."""

    payload = vendor_a_payload()
    payload["powerW"] = -11000

    with pytest.raises(ValidationError):
        normalize_vendor_event("VENDOR-A", payload)


def test_different_vendors_have_different_event_ids():
    """Kontrollerer at leverandører har adskilte event-ID'er."""

    payload_a = vendor_a_payload()
    payload_b = vendor_b_payload()

    payload_a["messageId"] = "MSG-001"
    payload_b["event_id"] = "MSG-001"

    event_a = normalize_vendor_event("VENDOR-A", payload_a)
    event_b = normalize_vendor_event("VENDOR-B", payload_b)

    assert event_a.event_id != event_b.event_id
