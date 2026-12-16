
# Importerer datatyper til ML-resultater.
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    String,
    Uuid,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from app.shared.base import Base


class AnomalyResult(Base):
    """
    Gemmer resultatet af analysen af en telemetrimåling.

    Event-ID sikrer sporbarhed tilbage til den
    oprindelige standardiserede hændelse.
    """

    __tablename__ = "anomaly_results"

    event_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("telemetry.event_id"),
        primary_key=True
    )

    # Gør det muligt at gemme resultater fra flere modelversioner.
    model_version: Mapped[str] = mapped_column(
        String(50),
        primary_key=True
    )

    # Angiver, om modellen har identificeret en afvigelse.
    is_anomaly: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    # Gemmer modellens decision score.
    anomaly_score: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Registrerer tidspunktet for analysen.
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
