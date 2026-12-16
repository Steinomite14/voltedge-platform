
# Importerer datatyper til onboardingforløb.
from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Integer,
    String
)

from sqlalchemy.orm import Mapped, mapped_column

from app.shared.base import Base


class PartnerOnboardingRecord(Base):
    """
    Gemmer simulerede onboardingforløb til
    strategisk og økonomisk analyse.
    """

    __tablename__ = "partner_onboarding"

    __table_args__ = (
        CheckConstraint(
            "completed_at >= started_at",
            name="ck_onboarding_dates"
        ),
        CheckConstraint(
            "manual_hours >= 0",
            name="ck_onboarding_hours"
        ),
        CheckConstraint(
            "scenario IN ('baseline', 'target')",
            name="ck_onboarding_scenario"
        ),
    )

    # Entydig identifikation af onboardingforløbet.
    onboarding_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True
    )

    # Identifikation af den fiktive partner.
    partner_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    partner_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    # Skelner mellem før- og efterscenarie.
    scenario: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    started_at: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    completed_at: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    # Registrerer det antagne manuelle ressourceforbrug.
    manual_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    # Sikrer tydelig markering af syntetiske data.
    is_simulated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True
    )
