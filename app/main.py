
# Importerer API'et til ladestanderintegration.
from app.charger_integration.router import router as charger_router

# Importerer API'et til partnerintegration.
from app.partner_integration.router import router as partner_router

# Importerer værktøjer til vores REST API.
from fastapi import FastAPI, HTTPException

# Importerer SQLAlchemys databasefejl.
from sqlalchemy.exc import SQLAlchemyError

# Importerer vores fælles databaseforbindelse.
from app.shared.database import check_database_connection


# Initialiserer VoltEdges backend.
# FastAPI genererer automatisk API-dokumentation gennem Swagger UI.
app = FastAPI(
    title="VoltEdge Platform",
    description="Modulær integrationsplatform til VoltEdge Mobility",
    version="0.1.0"
)


# ---------------------------------------------------------
# PLATFORMENS FORSIDE
# ---------------------------------------------------------

@app.get("/")
def root():
    """
    Returnerer grundlæggende information om VoltEdge-platformen.
    Anvendes til at kontrollere, at backend er tilgængeligt.
    """

    return {
        "platform": "VoltEdge Mobility",
        "version": "0.1.0",
        "status": "running"
    }


# ---------------------------------------------------------
# HEALTH CHECK
# ---------------------------------------------------------

@app.get("/health")
def health_check():
    """
    Kontrollerer, om backendens API er tilgængeligt.

    Understøtter løsningsmål L4 om driftsstabilitet og
    ensartet monitorering af platformens komponenter.
    """

    return {
        "status": "healthy"
    }


# ---------------------------------------------------------
# BOUNDED CONTEXTS
# ---------------------------------------------------------

@app.get("/api/v1/contexts")
def get_contexts():
    """
    Returnerer en oversigt over løsningens tre bounded contexts.

    Opdelingen tager udgangspunkt i Domain-Driven Design
    og de tre prioriterede kapabiliteter fra Business Architecture.

    Endpointet indeholder foreløbige metadata og implementerer
    endnu ikke de enkelte domæners forretningslogik.
    """

    return {
        "bounded_contexts": [
            {
                # K1: Modtagelse, validering og normalisering
                # af leverandørspecifikke ladestanderdata.
                "id": "BC1",
                "capability": "K1",
                "name": "Charger Integration"
            },
            {
                # K2: Partnerregistrering, standardiserede
                # API-kontrakter og kontrolleret dataadgang.
                "id": "BC2",
                "capability": "K2",
                "name": "Partner Integration"
            },
            {
                # K3: Entydig sessionsidentifikation,
                # sessionsstyring, måleværdier og sporbarhed.
                "id": "BC3",
                "capability": "K3",
                "name": "Charging Session Management"
            }
        ]
    }


# ---------------------------------------------------------
# DATABASE HEALTH CHECK
# ---------------------------------------------------------

@app.get("/health/database")
def database_health_check():
    """
    Kontrollerer, om VoltEdges backend kan kommunikere
    med PostgreSQL.

    Understøtter løsningsmål L4 om driftsstabilitet
    og monitorering.
    """

    try:
        if check_database_connection():
            return {
                "database": "PostgreSQL",
                "status": "healthy"
            }

    except SQLAlchemyError:
        # Undgår at vise følsomme databaseoplysninger.
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    raise HTTPException(
        status_code=503,
        detail="Database health check failed"
    )
# Registrerer ladestanderintegrationens API.
app.include_router(charger_router)

# Registrerer ladestanderintegrationens API.
app.include_router(charger_router)

# Registrerer partnerintegrationens API.
app.include_router(partner_router)
