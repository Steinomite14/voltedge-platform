
# Importerer datatyper til vores databasemodeller.
from datetime import datetime

# Importerer SQLAlchemys databaseværktøjer.
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

# Importerer vores fælles tekniske grundklasse.
from app.shared.base import Base


# ---------------------------------------------------------
# LEVERANDØRPROFILER
# ---------------------------------------------------------

class VendorProfile(Base):
    """
    Gemmer leverandører og deres integrationsregler.

    Understøtter K1 og gør det muligt at håndtere forskellige
    leverandørers dataformater gennem vores kommende ACL.
    """

    __tablename__ = "vendor_profiles"

    vendor_id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    # Gemmer leverandørens mappingregler som JSON.
    mapping_rules: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


# ---------------------------------------------------------
# LADESTANDERE
# ---------------------------------------------------------

class Charger(Base):
    """
    Gemmer registrerede ladestandere.

    Datagrundlaget tager udgangspunkt i A7.1, A7.2 og A7.4.
    """

    __tablename__ = "chargers"

    __table_args__ = (
        CheckConstraint(
            "status IN ('available', 'occupied', 'faulted')",
            name="ck_charger_status"
        ),
    )

    charger_id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True
    )

    # Knytter ladestanderen til en registreret leverandør.
    vendor_id: Mapped[str] = mapped_column(
        ForeignKey("vendor_profiles.vendor_id"),
        nullable=False,
        index=True
    )

    # Lokationsreference fra A7.2.
    location_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # Ladestanderens aktuelle status fra A7.1.
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Firmwareversion fra A7.4.
    firmware_version: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    # Tidspunktet for seneste registrerede heartbeat.
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


# ---------------------------------------------------------
# CONNECTORS
# ---------------------------------------------------------

class Connector(Base):
    """
    Gemmer de enkelte stik på en ladestander.

    Understøtter connector-level states fra A7.1.
    """

    __tablename__ = "connectors"

    __table_args__ = (
        CheckConstraint(
            "connector_id >= 1",
            name="ck_connector_id"
        ),
        CheckConstraint(
            "status IN ('available', 'occupied', 'faulted')",
            name="ck_connector_status"
        ),
    )

    # En connector identificeres gennem ladestanderens ID
    # og connectorens nummer.
    charger_id: Mapped[str] = mapped_column(
        ForeignKey("chargers.charger_id"),
        primary_key=True
    )

    connector_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )
