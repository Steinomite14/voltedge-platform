
# Importerer datatyper til vores domænelogik.
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP


class SessionRuleError(ValueError):
    """Anvendes ved brud på sessionens forretningsregler."""


@dataclass
class ChargingSession:
    """
    Aggregate Root for VoltEdges ladesessioner.

    Håndterer sessionens livscyklus og sikrer,
    at afregningsgrundlaget er konsistent.
    """

    start_time: datetime
    last_event_at: datetime
    energy_delivered_kwh: Decimal = Decimal("0")
    tariff_per_kwh: Decimal = Decimal("3.00")

    status: str = "active"
    end_time: datetime | None = None
    duration_seconds: int | None = None
    total_amount: Decimal | None = None

    def validate_measurement(self, energy, timestamp):
        """Kontrollerer sessionens tilstand og måleværdier."""

        if self.status != "active":
            raise SessionRuleError(
                "Session is already completed"
            )

        if timestamp < self.last_event_at:
            raise SessionRuleError(
                "Event received out of order"
            )

        if energy is not None:

            if not energy.is_finite() or energy < 0:
                raise SessionRuleError(
                    "Invalid energy measurement"
                )

            if energy < self.energy_delivered_kwh:
                raise SessionRuleError(
                    "Energy cannot decrease"
                )

    def register_measurement(self, energy, timestamp):
        """Opdaterer sessionens akkumulerede energiforbrug."""

        self.validate_measurement(energy, timestamp)

        if energy is not None:
            self.energy_delivered_kwh = energy

        self.last_event_at = timestamp

    def complete(self, energy, timestamp):
        """Afslutter sessionen og beregner afregningsbeløbet."""

        if energy is None:
            raise SessionRuleError(
                "Final energy measurement required"
            )

        self.register_measurement(energy, timestamp)

        self.end_time = timestamp

        self.duration_seconds = int(
            (self.end_time - self.start_time).total_seconds()
        )

        # Beregner prisen med Decimal for præcis valutaafrunding.
        self.total_amount = (
            self.energy_delivered_kwh * self.tariff_per_kwh
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        self.status = "completed"
