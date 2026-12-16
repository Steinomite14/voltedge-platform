
# Importerer værktøjer til API, sikkerhed og logning.
import os
import secrets
import logging

from fastapi import APIRouter, Header, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.partner_integration.service import (
    get_partner_sessions
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/partners",
    tags=["Partner Integration"]
)


@router.get("/{partner_id}/sessions")
def read_partner_sessions(
    partner_id: str,
    x_api_key: str | None = Header(default=None)
):
    """
    Giver godkendte partnere adgang til deres
    egne afsluttede ladesessioner.
    """

    # Finder den relevante nøgle for partneren.
    key_names = {
        "PARTNER-A": "PARTNER_A_API_KEY",
        "PARTNER-B": "PARTNER_B_API_KEY"
    }

    key_name = key_names.get(partner_id)
    expected_key = os.getenv(key_name) if key_name else None

    # Kontrollerer partnerens identitet.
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
            detail="Invalid partner credentials"
        )

    try:
        result = get_partner_sessions(partner_id)

        logger.info(
            "Partner accessed sessions: partner=%s",
            partner_id
        )

        return result

    except SQLAlchemyError:

        logger.error("Partner database operation failed")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )
