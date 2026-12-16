
# Importerer datatyper til hændelser og måleværdier.
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

# Importerer SQLAlchemys databaseværktøjer.
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.base import Base


# ---------------------------------------------------------
# RÅ LEVERANDØRDATA
# ---------------------------------------------------------

class RawEvent(Base):
    """
    Gemmer de oprindelige data fra en registreret leverandør.

    Gør det muligt at undersøge, hvordan en hændelse
    er blevet modtaget og behandlet.
    """

    __tablename__ = "raw_events"

    __table_args__ = (
        CheckConstraint(
            "processing_status IN "
            "('received', 'processed', 'rejected', 'duplicate')",
            name="ck_raw_event_processing_status"
        ),
    )

    raw_event_id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    vendor_id: Mapped[str] = mapped_column(
        ForeignKey("vendor_profiles.vendor_id"),
        nullable=False,
        index=True
    )

    # Bevarer leverandørens oprindelige JSON-data.
    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Registrerer, hvordan hændelsen er blevet behandlet.
    processing_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="received"
    )

    # Gemmer årsagen, hvis en hændelse afvises.
    rejection_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )


# ---------------------------------------------------------
# NORMALISEREDE HÆNDELSER
# ---------------------------------------------------------

class CanonicalEventRecord(Base):
    """
    Gemmer hændelser, der er normaliseret og valideret
    gennem ladestanderintegrationens ACL.
    """

    __tablename__ = "canonical_events"

    __table_args__ = (
        CheckConstraint(
            "schema_version = 1",
            name="ck_canonical_schema_version"
        ),
        CheckConstraint(
            "event_type IN ("
            "'ChargerStatusChanged', "
            "'SessionStartReceived', "
            "'MeterReadingReceived', "
            "'SessionEndReceived', "
            "'ChargerErrorReported', "
            "'HeartbeatReceived')",
            name="ck_canonical_event_type"
        ),
    )

    # Genbruger event-ID fra vores fælles datakontrakt.
    # Primærnøglen forhindrer gentagen lagring af samme ID.
    event_id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True
    )

    # Sikrer sporbarhed tilbage til leverandørens rådata.
    raw_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("raw_events.raw_event_id"),
        nullable=False,
        unique=True
    )

    charger_id: Mapped[str] = mapped_column(
        ForeignKey("chargers.charger_id"),
        nullable=False,
        index=True
    )

    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    schema_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1
    )

    # Tidspunktet, hvor hændelsen fandt sted.
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )

    # Gemmer den komplette standardiserede hændelse.
    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )

    # Tidspunktet, hvor platformen gemte hændelsen.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


# ---------------------------------------------------------
# TELEMETRIDATA
# ---------------------------------------------------------

class TelemetryRecord(Base):
    """
    Gemmer strukturerede telemetridata fra A7.1 og A7.2.

    Dataene skal senere anvendes til driftsmonitorering,
    Machine Learning og Business Intelligence.
    """

    __tablename__ = "telemetry"

    __table_args__ = (
        CheckConstraint(
            "power_kw >= 0",
            name="ck_telemetry_power"
        ),
        CheckConstraint(
            "voltage_v >= 0",
            name="ck_telemetry_voltage"
        ),
        CheckConstraint(
            "current_a >= 0",
            name="ck_telemetry_current"
        ),
        CheckConstraint(
            "energy_delivered_kwh >= 0",
            name="ck_telemetry_energy"
        ),
        CheckConstraint(
            "status IN ('available', 'occupied', 'faulted')",
            name="ck_telemetry_status"
        ),
    )

    # Knytter målingen til den standardiserede hændelse.
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("canonical_events.event_id"),
        primary_key=True
    )

    # Effekt målt i kilowatt.
    power_kw: Mapped[Decimal | None] = mapped_column(
        Numeric,
        nullable=True
    )

    # Spænding målt i volt.
    voltage_v: Mapped[Decimal | None] = mapped_column(
        Numeric,
        nullable=True
    )

    # Strømstyrke målt i ampere.
    current_a: Mapped[Decimal | None] = mapped_column(
        Numeric,
        nullable=True
    )

    # Akkumuleret leveret energi målt i kWh.
    energy_delivered_kwh: Mapped[Decimal | None] = mapped_column(
        Numeric,
        nullable=True
    )

    # Ladestanderens standardiserede status.
    status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    # Eventuel fejlkode fra ladestanderen.
    error_code: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )
