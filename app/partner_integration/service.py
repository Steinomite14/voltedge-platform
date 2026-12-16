
# Importerer værktøjer til databaseforespørgsler.
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.shared.database import engine
from app.session_management.models import ChargingSessionRecord


# Foruddefinerede partnere til vores MVP.
# Hver partner har kun adgang til udvalgte ladestandere.
PARTNER_SCOPES = {
    "PARTNER-A": {
        "name": "Kommune A",
        "charger_ids": ["CH-001"]
    },
    "PARTNER-B": {
        "name": "Kommune B",
        "charger_ids": ["CH-002"]
    }
}


def get_partner_sessions(partner_id: str):
    """
    Returnerer afsluttede ladesessioner fra de
    ladestandere, som partneren har adgang til.
    """

    partner = PARTNER_SCOPES[partner_id]

    with Session(engine) as db:

        # Afgrænser dataadgangen direkte i databaseforespørgslen.
        statement = select(ChargingSessionRecord).where(
            ChargingSessionRecord.charger_id.in_(
                partner["charger_ids"]
            ),
            ChargingSessionRecord.status == "completed"
        ).order_by(
            ChargingSessionRecord.start_time.desc()
        )

        records = db.execute(statement).scalars().all()

        # Opretter en separat visning af sessionsdata.
        # Interne eventreferencer og leverandørdata udstilles ikke.
        sessions = [
            {
                "session_id": str(record.session_id),
                "charger_id": record.charger_id,
                "start_time": record.start_time.isoformat(),
                "end_time": record.end_time.isoformat(),
                "duration_seconds": record.duration_seconds,
                "energy_delivered_kwh": str(
                    record.energy_delivered_kwh
                ),
                "total_amount": str(record.total_amount),
                "currency": "DKK",
                "status": record.status
            }
            for record in records
        ]

        return {
            "partner_id": partner_id,
            "partner_name": partner["name"],
            "session_count": len(sessions),
            "sessions": sessions
        }
