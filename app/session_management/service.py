
# Importerer værktøjer til databaseforespørgsler.
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.shared.contracts.charger_events import (
    CanonicalEvent,
    ChargerEventType
)

from app.session_management.domain import (
    ChargingSession,
    SessionRuleError
)

from app.session_management.models import ChargingSessionRecord


# Fast simuleret pris pr. kWh.
DEFAULT_TARIFF = Decimal("3.00")


def process_session_event(db: Session, event: CanonicalEvent):
    """
    Behandler standardiserede sessionshændelser fra K1.

    Genbruger den eksisterende databasetransaktion,
    så hændelsen og sessionsændringen gemmes samlet.
    """

    session_events = (
        ChargerEventType.SESSION_STARTED,
        ChargerEventType.METER_READING,
        ChargerEventType.SESSION_ENDED
    )

    # Ignorerer hændelser, der ikke vedrører sessionsstyring.
    if event.event_type not in session_events:
        return None

    # Finder sessionen ud fra leverandørens identifikation.
    statement = select(ChargingSessionRecord).where(
        ChargingSessionRecord.vendor_id == event.vendor_id,
        ChargingSessionRecord.charger_id == event.charger_id,
        ChargingSessionRecord.connector_id == event.connector_id,
        ChargingSessionRecord.vendor_session_id
        == event.vendor_session_id
    ).with_for_update()

    record = db.execute(statement).scalar_one_or_none()

    # Opretter en ny session.
    if event.event_type == ChargerEventType.SESSION_STARTED:

        if record is not None:
            raise SessionRuleError(
                "Session already exists"
            )

        record = ChargingSessionRecord(
            vendor_session_id=event.vendor_session_id,
            vendor_id=event.vendor_id,
            charger_id=event.charger_id,
            connector_id=event.connector_id,
            start_time=event.timestamp,
            last_event_at=event.timestamp,
            energy_delivered_kwh=Decimal("0"),
            tariff_per_kwh=DEFAULT_TARIFF,
            start_event_id=event.event_id,
            status="active"
        )

        db.add(record)
        db.flush()

        return {
            "session_id": str(record.session_id),
            "status": record.status
        }

    # Målinger og afslutninger kræver en eksisterende session.
    if record is None:
        raise SessionRuleError(
            "Session not found"
        )

    # Genskaber sessionens domæneobjekt.
    charging_session = ChargingSession(
        start_time=record.start_time,
        last_event_at=record.last_event_at,
        energy_delivered_kwh=record.energy_delivered_kwh,
        tariff_per_kwh=record.tariff_per_kwh,
        status=record.status,
        end_time=record.end_time,
        duration_seconds=record.duration_seconds,
        total_amount=record.total_amount
    )

    # Behandler nye måleværdier.
    if event.event_type == ChargerEventType.METER_READING:

        charging_session.register_measurement(
            event.energy_delivered_kwh,
            event.timestamp
        )

    # Afslutter sessionen.
    elif event.event_type == ChargerEventType.SESSION_ENDED:

        charging_session.complete(
            event.energy_delivered_kwh,
            event.timestamp
        )

        record.end_event_id = event.event_id

    # Gemmer resultatet af domænelogikken.
    record.energy_delivered_kwh = (
        charging_session.energy_delivered_kwh
    )

    record.last_event_at = charging_session.last_event_at
    record.status = charging_session.status
    record.end_time = charging_session.end_time
    record.duration_seconds = charging_session.duration_seconds
    record.total_amount = charging_session.total_amount

    return {
        "session_id": str(record.session_id),
        "status": record.status,
        "energy_delivered_kwh": str(
            record.energy_delivered_kwh
        ),
        "total_amount": (
            str(record.total_amount)
            if record.total_amount is not None
            else None
        )
    }
