
# Importerer værktøjer til præcise beregninger og event-ID.
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

# Importerer vores fælles datakontrakt.
from app.shared.contracts.charger_events import CanonicalEvent


# ---------------------------------------------------------
# FÆLLES OVERSÆTTELSE AF HÆNDELSESTYPER
# ---------------------------------------------------------

VENDOR_A_EVENT_TYPES = {
    "StatusNotification": "ChargerStatusChanged",
    "StartTransaction": "SessionStartReceived",
    "MeterValues": "MeterReadingReceived",
    "StopTransaction": "SessionEndReceived",
    "Error": "ChargerErrorReported",
    "Heartbeat": "HeartbeatReceived"
}

VENDOR_A_STATUSES = {
    "Available": "available",
    "Charging": "occupied",
    "Faulted": "faulted"
}

VENDOR_B_EVENT_TYPES = {
    "status": "ChargerStatusChanged",
    "session_started": "SessionStartReceived",
    "measurement": "MeterReadingReceived",
    "session_ended": "SessionEndReceived",
    "error": "ChargerErrorReported",
    "heartbeat": "HeartbeatReceived"
}


# ---------------------------------------------------------
# FÆLLES HJÆLPEFUNKTIONER
# ---------------------------------------------------------

def create_event_id(vendor_id: str, source_event_id: str):
    """
    Opretter et stabilt event-ID ud fra leverandørens
    identitet og oprindelige hændelses-ID.

    Samme hændelse får samme ID ved gentagne leverancer.
    """

    if not isinstance(source_event_id, str):
        raise ValueError("Invalid source event ID")

    if not source_event_id.strip():
        raise ValueError("Missing source event ID")

    return uuid5(
        NAMESPACE_URL,
        f"voltedge/{vendor_id}/{source_event_id}"
    )


def convert_to_kilo(value):
    """
    Omregner watt til kilowatt eller watt-timer
    til kilowatt-timer.
    """

    if value is None:
        return None

    return Decimal(str(value)) / Decimal("1000")


# ---------------------------------------------------------
# LEVERANDØR A – CHARGEFLOW
# ---------------------------------------------------------

class VendorAAdapter:
    """
    Oversætter ChargeFlows simulerede dataformat
    til VoltEdges fælles datakontrakt.
    """

    vendor_id = "VENDOR-A"

    def normalize(self, payload: dict) -> CanonicalEvent:

        # Oversætter leverandørens hændelsestype.
        event_type = VENDOR_A_EVENT_TYPES[payload["type"]]

        # Oversætter leverandørens status, hvis den findes.
        status = payload.get("state")

        if status is not None:
            status = VENDOR_A_STATUSES[status]

        return CanonicalEvent(
            event_id=create_event_id(
                self.vendor_id,
                payload["messageId"]
            ),
            event_type=event_type,
            vendor_id=self.vendor_id,
            charger_id=payload["stationId"],
            connector_id=payload.get("connectorId"),
            vendor_session_id=payload.get("transactionId"),
            timestamp=payload["timestamp"],
            status=status,

            # Leverandør A anvender watt og watt-timer.
            power_kw=convert_to_kilo(payload.get("powerW")),
            voltage_v=payload.get("voltage"),
            current_a=payload.get("current"),
            energy_delivered_kwh=convert_to_kilo(
                payload.get("energyWh")
            ),
            error_code=payload.get("errorCode")
        )


# ---------------------------------------------------------
# LEVERANDØR B – NORDCHARGE
# ---------------------------------------------------------

class VendorBAdapter:
    """
    Oversætter NordCharges simulerede dataformat
    til VoltEdges fælles datakontrakt.
    """

    vendor_id = "VENDOR-B"

    def normalize(self, payload: dict) -> CanonicalEvent:

        return CanonicalEvent(
            event_id=create_event_id(
                self.vendor_id,
                payload["event_id"]
            ),
            event_type=VENDOR_B_EVENT_TYPES[payload["event"]],
            vendor_id=self.vendor_id,
            charger_id=payload["device_id"],
            connector_id=payload.get("connector_id"),
            vendor_session_id=payload.get("session_id"),
            timestamp=payload["occurred_at"],
            status=payload.get("status"),

            # Leverandør B anvender allerede kW og kWh.
            power_kw=payload.get("power_kw"),
            voltage_v=payload.get("voltage_v"),
            current_a=payload.get("current_a"),
            energy_delivered_kwh=payload.get("energy_kwh"),
            error_code=payload.get("error_code")
        )


# ---------------------------------------------------------
# VALG AF LEVERANDØRADAPTER
# ---------------------------------------------------------

ADAPTERS = {
    "VENDOR-A": VendorAAdapter(),
    "VENDOR-B": VendorBAdapter()
}


def normalize_vendor_event(
    vendor_id: str,
    payload: dict
) -> CanonicalEvent:
    """
    Vælger den relevante adapter og returnerer
    en standardiseret hændelse.
    """

    if vendor_id not in ADAPTERS:
        raise ValueError("Unsupported vendor")

    adapter = ADAPTERS[vendor_id]

    return adapter.normalize(payload)
