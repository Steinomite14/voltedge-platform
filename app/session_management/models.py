
# Importerer datatyper til ladesessioner.
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    UniqueConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Uuid
)

from sqlalchemy.orm import Mapped, mapped_column

from app.shared.base import Base


class ChargingSessionRecord(Base):
    """
    Gemmer VoltEdges ladesessioner og afregningsgrundlag.

    Datamodellen tager udgangspunkt i A7.2 og A7.3.
    Sessionsstyring er ansvarlig for disse data.
    """

    __tablename__ = "charging_sessions"

    __table_args__ = (
        UniqueConstraint(
            "vendor_id",
            "charger_id",
            "connector_id",
            "vendor_session_id",
            name="uq_vendor_charging_session"
        ),
        CheckConstraint(
            "status IN ('active', 'completed')",
            name="ck_session_status"
        ),
        CheckConstraint(
            "energy_delivered_kwh >= 0",
            name="ck_session_energy"
        ),
        CheckConstraint(
            "tariff_per_kwh >= 0",
            name="ck_session_tariff"
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_session_amount"
        ),
        CheckConstraint(
            "end_time IS NULL OR end_time >= start_time",
            name="ck_session_time"
        )
    )

    # VoltEdges interne sessions-ID.
    session_id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    # Leverandørens oprindelige sessionsreference.
    vendor_session_id: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    vendor_id: Mapped[str] = mapped_column(
        ForeignKey("vendor_profiles.vendor_id"),
        nullable=False
    )

    charger_id: Mapped[str] = mapped_column(
        ForeignKey("chargers.charger_id"),
        nullable=False
    )

    connector_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    last_event_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    duration_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    energy_delivered_kwh: Mapped[Decimal] = mapped_column(
        Numeric, nullable=False, default=Decimal("0")
    )

    # Simpel tarif til demonstration af afregning.
    tariff_per_kwh: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("3.00")
    )

    total_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 2), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active"
    )

    # Referencer til de standardiserede hændelser.
    start_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("canonical_events.event_id"),
        nullable=False
    )

    end_event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("canonical_events.event_id"),
        nullable=True
    )
