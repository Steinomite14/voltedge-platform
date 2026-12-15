
# Importerer databaseværktøjer og eksisterende modeller.
from sqlalchemy.orm import Session

from app.shared.database import engine
from app.charger_integration.models import (
    VendorProfile,
    Charger,
    Connector
)


def seed_demo_data():
    """
    Opretter fiktive leverandører og ladestandere.

    Dataene anvendes til demonstration af VoltEdges MVP
    og tager udgangspunkt i A7 fra eksamenscasen.
    """

    vendors = [
        {
            "vendor_id": "VENDOR-A",
            "name": "ChargeFlow",
            "charger_id": "CH-001"
        },
        {
            "vendor_id": "VENDOR-B",
            "name": "NordCharge",
            "charger_id": "CH-002"
        }
    ]

    with Session(engine) as db:
        with db.begin():

            for vendor in vendors:

                # Opretter leverandøren, hvis den ikke findes.
                if db.get(VendorProfile, vendor["vendor_id"]) is None:
                    db.add(
                        VendorProfile(
                            vendor_id=vendor["vendor_id"],
                            name=vendor["name"],
                            mapping_rules={},
                            is_active=True
                        )
                    )

                db.flush()

                # Opretter en ladestander til leverandøren.
                if db.get(Charger, vendor["charger_id"]) is None:
                    db.add(
                        Charger(
                            charger_id=vendor["charger_id"],
                            vendor_id=vendor["vendor_id"],
                            location_id="LOC-COPENHAGEN",
                            status="available",
                            firmware_version="1.0.0"
                        )
                    )

                db.flush()

                # Opretter ladestanderens connector.
                if db.get(
                    Connector,
                    (vendor["charger_id"], 1)
                ) is None:
                    db.add(
                        Connector(
                            charger_id=vendor["charger_id"],
                            connector_id=1,
                            status="available"
                        )
                    )

    print("Demo data created successfully")


if __name__ == "__main__":
    seed_demo_data()
