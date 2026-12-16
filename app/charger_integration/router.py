
# Importerer værktøjer til API, sikkerhed og logning.
import os
import secrets
import logging

from fastapi import APIRouter, Header, HTTPException
from sqlalchemy.exc import SQLAlchemyError

# Importerer vores integrationsservice.
from app.charger_integration.service import process_vendor_event


# Opretter logning til registrering af systemfejl.
logger = logging.getLogger(__name__)


# Opretter API'et til ladestanderintegration.
router = APIRouter(
    prefix="/api/v1/chargers",
    tags=["Charger Integration"]
)


@router.post("/events/{vendor_id}")
def receive_event(
    vendor_id: str,
    payload: dict,
    x_api_key: str | None = Header(default=None)
):
    """
    Modtager data fra eksterne ladestanderleverandører.

    Kontrollerer leverandørens API-nøgle, før dataene
    sendes videre til vores integrationsservice.
    """

    # Finder den relevante API-nøgle for leverandøren.
    key_names = {
        "VENDOR-A": "VENDOR_A_API_KEY",
        "VENDOR-B": "VENDOR_B_API_KEY"
    }

    key_name = key_names.get(vendor_id)

    expected_key = os.getenv(key_name) if key_name else None

    # Afviser ukendte leverandører og forkerte API-nøgler.
    if (
        not expected_key
        or not x_api_key
        or not secrets.compare_digest(
            x_api_key.encode("utf-8"),
            expected_key.encode("utf-8")
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid vendor credentials"
        )

    # Sender godkendte data videre til integrationsservicen.
    try:
        result = process_vendor_event(
            vendor_id,
            payload
        )

    except SQLAlchemyError:

        # Registrerer databasefejl uden at afsløre
        # følsomme databaseoplysninger.
        logger.error("Database operation failed")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    # Afviser leverandører uden gyldig adgang.
    if result["status"] == "forbidden":
        raise HTTPException(
            status_code=403,
            detail=result["reason"]
        )

    # Afviser ugyldige leverandørdata.
    if result["status"] == "rejected":
        raise HTTPException(
            status_code=422,
            detail=result["reason"]
        )

    # Returnerer resultatet af databehandlingen.
    return result
