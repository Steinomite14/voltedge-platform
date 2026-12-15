
# Importerer værktøjer til HTTP-kald og syntetiske data.
import json

from datetime import datetime, timezone
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4


# Adressen på VoltEdges integrations-API.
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
                result["status"]
            )

    except HTTPError as error:
        print(
            vendor_id,
            error.code,
            error.read().decode("utf-8")
        )


def run_demo():
    """
    Simulerer forskellige leverandørformater baseret
    på datagrundlaget i eksamenscasens A7.
    """

    # Indlæser API-nøgler uden at vise dem i terminalen.
    key_a = getpass("API key for ChargeFlow: ")
    key_b = getpass("API key for NordCharge: ")

    timestamp = datetime.now(timezone.utc).isoformat()

    # Sikrer nye hændelses-ID'er ved hver demokørsel.
    demo_id = str(uuid4())

    # Leverandør A anvender watt og watt-timer.
    payload_a = {
        "messageId": f"{demo_id}-A",
        "type": "MeterValues",
        "stationId": "CH-001",
        "connectorId": 1,
        "transactionId": f"{demo_id}-SESSION-A",
        "timestamp": timestamp,
        "powerW": 11000,
        "voltage": 230,
        "current": 16,
        "energyWh": 5500,
        "state": "Charging"
    }

    # Leverandør B anvender kilowatt og kilowatt-timer.
    payload_b = {
        "event_id": f"{demo_id}-B",
        "event": "measurement",
        "device_id": "CH-002",
        "connector_id": 1,
        "session_id": f"{demo_id}-SESSION-B",
        "occurred_at": timestamp,
        "power_kw": 11,
        "voltage_v": 230,
        "current_a": 16,
        "energy_kwh": 5.5,
        "status": "occupied"
    }

    # Test 1: Gyldige data fra begge leverandører.
    print("\n--- Valid events ---")

    send_event("VENDOR-A", payload_a, key_a)
    send_event("VENDOR-B", payload_b, key_b)

    # Test 2: Gentagen levering af samme hændelse.
    print("\n--- Duplicate event ---")

    send_event("VENDOR-A", payload_a, key_a)

    # Test 3: Ugyldig negativ effekt.
    print("\n--- Invalid measurement ---")

    invalid_payload = payload_a.copy()
    invalid_payload["messageId"] = f"{demo_id}-INVALID"
    invalid_payload["powerW"] = -11000

    send_event("VENDOR-A", invalid_payload, key_a)

    # Test 4: Forsøg på adgang til en anden leverandørs ladestander.
    print("\n--- Unauthorized charger ---")

    wrong_charger = payload_a.copy()
    wrong_charger["messageId"] = f"{demo_id}-WRONG"
    wrong_charger["stationId"] = "CH-002"

    send_event("VENDOR-A", wrong_charger, key_a)

    # Test 5: Forkert API-nøgle.
    print("\n--- Invalid API key ---")

    send_event("VENDOR-A", payload_a, "invalid-key")


if __name__ == "__main__":
    run_demo()
