# Importerer sessionsstyring fra K3.
from app.session_management.service import process_session_event
from app.session_management.domain import SessionRuleError

# Importerer værktøjer til logning og fejlhåndtering.
import logging
from decimal import DecimalException

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

# Importerer vores databaseforbindelse.
from app.shared.database import engine

# Importerer leverandører og ladestandere.
from app.charger_integration.models import (
    VendorProfile,
    Charger,
    Connector
)

# Importerer vores event- og telemetrimodeller.
from app.charger_integration.event_models import (
    RawEvent,
    CanonicalEventRecord,
    TelemetryRecord
)

# Importerer vores Anti-Corruption Layer.
from app.charger_integration.adapters import (
    normalize_vendor_event
)


logger = logging.getLogger(__name__)


def reject_event(raw_event, reason):
    """Registrerer en afvist hændelse uden følsomme oplysninger."""

    raw_event.processing_status = "rejected"
    raw_event.rejection_reason = reason

    logger.warning(
        "Event rejected: vendor=%s raw_event=%s reason=%s",
        raw_event.vendor_id,
        raw_event.raw_event_id,
        reason
    )

    return {
        "status": "rejected",
        "reason": reason
    }


def process_vendor_event(vendor_id: str, payload: dict):
    """
    Modtager, normaliserer og gemmer leverandørdata.

    Understøtter sporbarhed, datakvalitet,
    ejerskabskontrol og dubletkontrol.
    """

    with Session(engine) as db:
        with db.begin():

            # Kontrollerer, om leverandøren er registreret.
            vendor = db.get(VendorProfile, vendor_id)

            if vendor is None or not vendor.is_active:
                return {
                    "status": "forbidden",
                    "reason": "Vendor not registered or inactive"
                }

            # Gemmer den oprindelige hændelse.
            raw_event = RawEvent(
                vendor_id=vendor_id,
                payload=payload,
                processing_status="received"
            )

            db.add(raw_event)
            db.flush()

            # Oversætter leverandørens data til fælles format.
            try:
                event = normalize_vendor_event(
                    vendor_id,
                    payload
                )

            except (
                ValueError,
                KeyError,
                TypeError,
                DecimalException
            ):
                return reject_event(
                    raw_event,
                    "Invalid vendor event"
                )

            # Kontrollerer ejerskab over ladestanderen.
            charger = db.get(Charger, event.charger_id)

            if charger is None or charger.vendor_id != vendor_id:
                return reject_event(
                    raw_event,
                    "Charger not assigned to vendor"
                )

            # Kontrollerer, om connectoren findes.
            if event.connector_id is not None:

                connector = db.get(
                    Connector,
                    (event.charger_id, event.connector_id)
                )

                if connector is None:
                    return reject_event(
                        raw_event,
                        "Unknown connector"
                    )

            # Konverterer hændelsen til JSON-kompatible data.
            normalized_payload = event.model_dump(mode="json")

            # Sikrer atomisk behandling af events og sessioner.
            try:
                with db.begin_nested():
                    # Databasen forhindrer gentagen lagring af samme event-ID.
                    statement = insert(CanonicalEventRecord).values(
                        event_id=event.event_id,
                        raw_event_id=raw_event.raw_event_id,
                        charger_id=event.charger_id,
                        event_type=event.event_type.value,
                        schema_version=event.schema_version,
                        timestamp=event.timestamp,
                        payload=normalized_payload
                    )

                    statement = statement.on_conflict_do_nothing(
                        index_elements=["event_id"]
                    ).returning(CanonicalEventRecord.event_id)

                    inserted_id = db.execute(statement).scalar_one_or_none()

                    # Håndterer gentagne leverancer.
                    if inserted_id is None:

                        existing = db.get(
                            CanonicalEventRecord,
                            event.event_id
                        )

                        # Samme ID må ikke bruges til ændrede data.
                        if existing.payload != normalized_payload:
                            return reject_event(
                                raw_event,
                                "Conflicting event ID"
                            )

                        raw_event.processing_status = "duplicate"

                        return {
                            "status": "duplicate",
                            "event_id": str(event.event_id)
                        }


                    # Udtrækker telemetri fra A7.1 og A7.2.
                    measurements = {
                        "power_kw": event.power_kw,
                        "voltage_v": event.voltage_v,
                        "current_a": event.current_a,
                        "energy_delivered_kwh": event.energy_delivered_kwh,
                        "status": (
                            event.status.value
                            if event.status is not None
                            else None
                        ),
                        "error_code": event.error_code
                    }

                    # Gemmer telemetri, hvis hændelsen indeholder data.
                    if any(value is not None for value in measurements.values()):
                        db.add(
                            TelemetryRecord(
                                event_id=event.event_id,
                                **measurements
                            )
                        )

                    # Sender hændelsen videre til K3 én enkelt gang.
                    session_result = process_session_event(
                        db, event
                    )


            except SessionRuleError as error:
                logger.warning(
                    "Session event rejected: event=%s reason=%s",
                    event.event_id,
                    str(error)
                )

                return reject_event(
                    raw_event,
                    str(error)
                )

            # Registrerer hændelsen som færdigbehandlet.
            raw_event.processing_status = "processed"

            logger.info(
                "Event processed: vendor=%s event=%s",
                vendor_id,
                event.event_id
            )

            # Returnerer resultatet fra K1 og K3.
            return {
                "status": "processed",
                "event_id": str(event.event_id),
                "event": normalized_payload,
                "session": session_result
            }
