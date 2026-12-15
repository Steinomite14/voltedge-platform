
# Importerer datatyper til vores standardiserede hændelser.
from decimal import Decimal
from enum import Enum
from typing import Literal
from uuid import UUID

# Importerer værktøjer til datavalidering.
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


# ---------------------------------------------------------
# HÆNDELSESTYPER
# ---------------------------------------------------------

class ChargerEventType(str, Enum):
    """Definerer de hændelser, integrationslaget understøtter."""

    STATUS_CHANGED = "ChargerStatusChanged"
    SESSION_STARTED = "SessionStartReceived"
    METER_READING = "MeterReadingReceived"
    SESSION_ENDED = "SessionEndReceived"
    ERROR_REPORTED = "ChargerErrorReported"
    HEARTBEAT = "HeartbeatReceived"


# ---------------------------------------------------------
# LADESTANDERSTATUS
# ---------------------------------------------------------

class ChargerStatus(str, Enum):
    """Standardiserer ladestanderstatus baseret på A7.1."""

    AVAILABLE = "available"
    OCCUPIED = "occupied"
    FAULTED = "faulted"


# ---------------------------------------------------------
# FÆLLES EVENT-KONTRAKT
# ---------------------------------------------------------

class CanonicalEvent(BaseModel):
    """
    Standardiseret integrationskontrakt mellem VoltEdges moduler.

    Datagrundlaget tager udgangspunkt i eksamenscasens
    A7.1 om realtime telemetri og A7.2 om charging sessions.
    """

    # Afviser ukendte felter og ugyldige tal.
    # Understøtter datakvalitet og Security by Design.
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        str_strip_whitespace=True
    )

    # Identifikation og versionering af hændelsen.
    event_id: UUID
    schema_version: Literal[1] = 1
    event_type: ChargerEventType

    # Identifikation af leverandør og ladestander.
    vendor_id: str = Field(min_length=1, max_length=100)
    charger_id: str = Field(min_length=1, max_length=100)

    connector_id: int | None = Field(
        default=None,
        ge=1
    )

    # Tidspunktet skal indeholde en tidszone.
    timestamp: AwareDatetime

    # Leverandørens sessionsreference.
    # K3 tildeler senere et internt sessions-ID.
    vendor_session_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    # Telemetridata fra A7.1.
    status: ChargerStatus | None = None

    power_kw: Decimal | None = Field(
        default=None,
        ge=0
    )

    voltage_v: Decimal | None = Field(
        default=None,
        ge=0
    )

    current_a: Decimal | None = Field(
        default=None,
        ge=0
    )

    # Akkumuleret leveret energi fra A7.2.
    energy_delivered_kwh: Decimal | None = Field(
        default=None,
        ge=0
    )

    # Fejlkode fra ladestanderen.
    error_code: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )


    # -----------------------------------------------------
    # VALIDERING AF HÆNDELSER
    # -----------------------------------------------------

    @model_validator(mode="after")
    def validate_event(self):
        """
        Kontrollerer, at hændelsen indeholder de oplysninger,
        som den pågældende hændelsestype kræver.
        """

        session_events = (
            ChargerEventType.SESSION_STARTED,
            ChargerEventType.METER_READING,
            ChargerEventType.SESSION_ENDED
        )

        # Sessionshændelser skal kunne knyttes til en session.
        if self.event_type in session_events:

            if self.vendor_session_id is None:
                raise ValueError(
                    "Session events require vendor_session_id"
                )

            if self.connector_id is None:
                raise ValueError(
                    "Session events require connector_id"
                )

        # En statusændring skal indeholde en status.
        if self.event_type == ChargerEventType.STATUS_CHANGED:

            if self.status is None:
                raise ValueError(
                    "Status events require status"
                )

        # En målehændelse skal indeholde mindst én måleværdi.
        if self.event_type == ChargerEventType.METER_READING:

            measurements = (
                self.power_kw,
                self.voltage_v,
                self.current_a,
                self.energy_delivered_kwh
            )

            if all(value is None for value in measurements):
                raise ValueError(
                    "Meter events require measurement data"
                )

        # En afsluttet session skal indeholde leveret energi.
        if self.event_type == ChargerEventType.SESSION_ENDED:

            if self.energy_delivered_kwh is None:
                raise ValueError(
                    "Completed sessions require delivered energy"
                )

        # En fejlregistrering skal indeholde en fejlkode.
        if self.event_type == ChargerEventType.ERROR_REPORTED:

            if self.error_code is None:
                raise ValueError(
                    "Error events require an error code"
                )

        return self
