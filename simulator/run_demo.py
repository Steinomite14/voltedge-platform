
# Importerer værktøjer til syntetiske data og API-kald.
import json

from datetime import datetime, timedelta, timezone
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4


BASE_URL = "http://127.0.0.1:8000/api/v1/chargers/events"


def send_event(vendor_id, payload, api_key):
    """Sender en hændelse til VoltEdges platform."""

    request = Request(
        url=f"{BASE_URL}/{vendor_id}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=10) as response:

            result = json.loads(response.read())

            print(
                vendor_id,
                response.status,
                result["status"],
                result.get("session")
            )

            return result

    except HTTPError as error:

        print(
            vendor_id,
            error.code,
            error.read().decode("utf-8")
        )

        return None


def run_demo():
    """Simulerer komplette ladesessioner fra to leverandører."""

    key_a = getpass("API key for ChargeFlow: ")
    key_b = getpass("API key for NordCharge: ")

    demo_id = str(uuid4())

    # Simulerer en afsluttet opladning på 30 minutter.
    start = datetime.now(timezone.utc) - timedelta(minutes=30)

    print("\n--- ChargeFlow session ---")

    payload_a = {
        "messageId": f"{demo_id}-A-START",
        "type": "StartTransaction",
        "stationId": "CH-001",
        "connectorId": 1,
        "transactionId": f"{demo_id}-SESSION-A",
        "timestamp": start.isoformat(),
        "energyWh": 0,
        "state": "Charging"
    }

    send_event("VENDOR-A", payload_a, key_a)

    # Måling efter 15 minutters opladning.
    measurement_a = {
        **payload_a,
        "messageId": f"{demo_id}-A-METER",
        "type": "MeterValues",
        "timestamp": (
            start + timedelta(minutes=15)
        ).isoformat(),
        "powerW": 11000,
        "voltage": 230,
        "current": 16,
        "energyWh": 2750
    }

    send_event("VENDOR-A", measurement_a, key_a)

    # Afslutter sessionen efter 30 minutter.
    end_a = {
        **payload_a,
        "messageId": f"{demo_id}-A-END",
        "type": "StopTransaction",
        "timestamp": (
            start + timedelta(minutes=30)
        ).isoformat(),
        "energyWh": 5500,
        "state": "Available"
    }

    send_event("VENDOR-A", end_a, key_a)

    print("\n--- NordCharge session ---")

    payload_b = {
        "event_id": f"{demo_id}-B-START",
        "event": "session_started",
        "device_id": "CH-002",
        "connector_id": 1,
        "session_id": f"{demo_id}-SESSION-B",
        "occurred_at": start.isoformat(),
        "energy_kwh": 0,
        "status": "occupied"
    }

    send_event("VENDOR-B", payload_b, key_b)

    measurement_b = {
        **payload_b,
        "event_id": f"{demo_id}-B-METER",
        "event": "measurement",
        "occurred_at": (
            start + timedelta(minutes=15)
        ).isoformat(),
        "power_kw": 11,
        "voltage_v": 230,
        "current_a": 16,
        "energy_kwh": 2.75
    }

    send_event("VENDOR-B", measurement_b, key_b)

    end_b = {
        **payload_b,
        "event_id": f"{demo_id}-B-END",
        "event": "session_ended",
        "occurred_at": (
            start + timedelta(minutes=30)
        ).isoformat(),
        "energy_kwh": 5.5,
        "status": "available"
    }

    send_event("VENDOR-B", end_b, key_b)

    # Kontrollerer, at en afslutning ikke behandles to gange.
    print("\n--- Duplicate session end ---")

    send_event("VENDOR-A", end_a, key_a)

    # Kontrollerer ugyldig adgang.
    print("\n--- Invalid API key ---")

    send_event("VENDOR-B", payload_b, "invalid-key")


if __name__ == "__main__":
    run_demo()
