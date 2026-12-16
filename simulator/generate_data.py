
# Importerer værktøjer til datagenerering og API-kald.
import argparse
import json
import random

from datetime import datetime, timedelta, timezone
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4


BASE_URL = "http://127.0.0.1:8000/api/v1/chargers/events"


def send_event(vendor_id, payload, api_key):
    """
    Sender en hændelse gennem VoltEdges eksisterende API.
    """

    request = Request(
        url=f"{BASE_URL}/{vendor_id}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key
        },
        method="POST"
    )

    with urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def generate_measurements(rng):
    """
    Genererer normale målinger og simulerede afvigelser.
    """

    voltage = rng.gauss(230, 3)
    current = rng.gauss(16, 0.8)

    # Beregner effekt ved simuleret trefaset opladning.
    power = 3 * voltage * current / 1000

    # Introducerer afvigelser i cirka 5 % af sessionerne.
    if rng.random() < 0.05:

        anomaly_type = rng.choice([
            "high_voltage",
            "high_current",
            "low_power"
        ])

        if anomaly_type == "high_voltage":
            voltage = rng.uniform(270, 290)
            power = 3 * voltage * current / 1000

        elif anomaly_type == "high_current":
            current = rng.uniform(27, 32)
            power = 3 * voltage * current / 1000

        elif anomaly_type == "low_power":
            power = rng.uniform(3, 5)

    return (
        round(power, 3),
        round(voltage, 2),
        round(current, 2)
    )


def generate_session(vendor_id, start, rng):
    """
    Genererer en komplet session i leverandørens
    oprindelige dataformat.
    """

    session_id = str(uuid4())

    duration = rng.randint(15, 120)

    middle = start + timedelta(minutes=duration / 2)
    end = start + timedelta(minutes=duration)

    power, voltage, current = generate_measurements(rng)

    # Beregner samlet energi ved antaget konstant effekt.
    total_wh = round(power * 1000 * duration / 60)
    middle_wh = round(total_wh / 2)

    # ChargeFlow anvender watt og watt-timer.
    if vendor_id == "VENDOR-A":

        base = {
            "stationId": "CH-001",
            "connectorId": 1,
            "transactionId": session_id
        }

        return [
            {
                **base,
                "messageId": f"{session_id}-START",
                "type": "StartTransaction",
                "timestamp": start.isoformat(),
                "energyWh": 0,
                "state": "Charging"
            },
            {
                **base,
                "messageId": f"{session_id}-METER",
                "type": "MeterValues",
                "timestamp": middle.isoformat(),
                "powerW": round(power * 1000),
                "voltage": voltage,
                "current": current,
                "energyWh": middle_wh,
                "state": "Charging"
            },
            {
                **base,
                "messageId": f"{session_id}-END",
                "type": "StopTransaction",
                "timestamp": end.isoformat(),
                "energyWh": total_wh,
                "state": "Available"
            }
        ]

    # NordCharge anvender kilowatt og kilowatt-timer.
    base = {
        "device_id": "CH-002",
        "connector_id": 1,
        "session_id": session_id
    }

    return [
        {
            **base,
            "event_id": f"{session_id}-START",
            "event": "session_started",
            "occurred_at": start.isoformat(),
            "energy_kwh": 0,
            "status": "occupied"
        },
        {
            **base,
            "event_id": f"{session_id}-METER",
            "event": "measurement",
            "occurred_at": middle.isoformat(),
            "power_kw": power,
            "voltage_v": voltage,
            "current_a": current,
            "energy_kwh": middle_wh / 1000,
            "status": "occupied"
        },
        {
            **base,
            "event_id": f"{session_id}-END",
            "event": "session_ended",
            "occurred_at": end.isoformat(),
            "energy_kwh": total_wh / 1000,
            "status": "available"
        }
    ]


def run_simulation(session_count, smoke_test=False):
    """
    Genererer historiske sessioner gennem K1 og K3.
    """

    rng = random.Random(42)

    keys = {
        "VENDOR-A": getpass("API key for ChargeFlow: "),
        "VENDOR-B": getpass("API key for NordCharge: ")
    }

    now = datetime.now(timezone.utc)

    # Bruger en separat periode til den lille funktionstest.
    if smoke_test:
        period_start = now - timedelta(days=1)
        available_slots = 5
    else:
        period_start = now - timedelta(days=90)
        available_slots = 89 * 6

    completed = 0
    duplicates = 0
    rejected = 0

    vendors = ["VENDOR-A", "VENDOR-B"]

    for vendor_index, vendor_id in enumerate(vendors):

        count = session_count // 2

        if vendor_index == 0:
            count += session_count % 2

        # Separate tidsvinduer for hver ladestander.
        # Undgår overlappende sessioner inden for kørslen.
        slots = sorted(
            rng.sample(range(available_slots), count)
        )

        for slot in slots:

            start = period_start + timedelta(
                hours=slot * 4,
                minutes=rng.randint(0, 60)
            )

            events = generate_session(
                vendor_id, start, rng
            )

            # Sender start, måling og afslutning.
            for event in events:

                result = send_event(
                    vendor_id,
                    event,
                    keys[vendor_id]
                )

                if result["status"] != "processed":
                    raise RuntimeError(
                        f"Unexpected event result: {result}"
                    )

            if result.get("session", {}).get("status") != "completed":
                raise RuntimeError(
                    "Session was not completed"
                )

            completed += 1

            # Tester gentagne eventleverancer.
            if completed % 25 == 0:

                duplicate = send_event(
                    vendor_id,
                    events[-1],
                    keys[vendor_id]
                )

                if duplicate["status"] != "duplicate":
                    raise RuntimeError(
                        "Duplicate was not recognized"
                    )

                duplicates += 1

            # Tester afvisning af ugyldige hændelser.
            if completed % 50 == 0:

                invalid_event = events[0].copy()

                if vendor_id == "VENDOR-A":
                    invalid_event["messageId"] = str(uuid4())
                    invalid_event["timestamp"] = "invalid"
                else:
                    invalid_event["event_id"] = str(uuid4())
                    invalid_event["occurred_at"] = "invalid"

                try:
                    send_event(
                        vendor_id,
                        invalid_event,
                        keys[vendor_id]
                    )

                except HTTPError as error:

                    if error.code != 422:
                        raise

                    rejected += 1

                else:
                    raise RuntimeError(
                        "Invalid event was accepted"
                    )

            if completed % 50 == 0:
                print(
                    f"Completed: {completed}/{session_count}"
                )

    print("\n--- Simulation completed ---")

    print(json.dumps({
        "completed_sessions": completed,
        "primary_events": completed * 3,
        "duplicate_events": duplicates,
        "rejected_events": rejected
    }, indent=4))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sessions",
        type=int,
        default=1000
    )

    parser.add_argument(
        "--smoke-test",
        action="store_true"
    )

    args = parser.parse_args()

    max_sessions = 10 if args.smoke_test else 1068

    if not 1 <= args.sessions <= max_sessions:
        parser.error(
            f"Sessions must be between 1 and {max_sessions}"
        )

    run_simulation(
        args.sessions,
        args.smoke_test
    )
