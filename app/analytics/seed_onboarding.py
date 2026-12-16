
# Importerer værktøjer til simulerede onboardingdata.
import random

from datetime import date, timedelta

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.shared.database import engine

from app.analytics.onboarding_models import (
    PartnerOnboardingRecord
)


def seed_onboarding():
    """
    Genererer sammenlignelige onboardingforløb
    før og efter den foreslåede løsning.

    Alle værdier er scenarieantagelser og ikke
    faktiske historiske data fra VoltEdge.
    """

    rng = random.Random(42)

    partner_types = [
        "Municipality",
        "Parking Operator",
        "Fleet Operator"
    ]

    records = []

    for index in range(1, 21):

        partner_id = f"SIM-PARTNER-{index:03d}"

        partner_type = partner_types[
            (index - 1) % len(partner_types)
        ]

        start = date(2026, 6, 1) + timedelta(
            days=index * 3
        )

        # Før-scenarie med fragmenterede integrationer.
        baseline_days = rng.randint(60, 120)
        baseline_hours = rng.randint(40, 100)

        records.append({
            "onboarding_id": f"BASELINE-{index:03d}",
            "partner_id": partner_id,
            "partner_type": partner_type,
            "scenario": "baseline",
            "started_at": start,
            "completed_at": start + timedelta(
                days=baseline_days
            ),
            "manual_hours": baseline_hours,
            "is_simulated": True
        })

        # Efterscenarie med standardiseret partner-API.
        target_days = rng.randint(14, 28)
        target_hours = rng.randint(10, 30)

        records.append({
            "onboarding_id": f"TARGET-{index:03d}",
            "partner_id": partner_id,
            "partner_type": partner_type,
            "scenario": "target",
            "started_at": start,
            "completed_at": start + timedelta(
                days=target_days
            ),
            "manual_hours": target_hours,
            "is_simulated": True
        })


    with Session(engine) as db:

        with db.begin():

            # Opretter onboardingforløbene i databasen.
            statement = insert(
                PartnerOnboardingRecord
            ).values(records)

            # Undgår dubletter ved gentagne kørsler.
            statement = statement.on_conflict_do_nothing(
                index_elements=["onboarding_id"]
            )

            # Returnerer ID'er for faktisk indsatte rækker.
            statement = statement.returning(
                PartnerOnboardingRecord.onboarding_id
            )

            inserted_ids = db.execute(
                statement
            ).scalars().all()

    # Beregner antallet af faktisk indsatte rækker.
    print(
        f"Onboarding records inserted: {len(inserted_ids)}"
    )


if __name__ == "__main__":

    seed_onboarding()
