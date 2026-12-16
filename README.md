# VoltEdge Platform

Modulær integrations- og dataplatform til eksamensprojektet om VoltEdge Mobility A/S. Formålet er at reducere kompleksiteten i et fragmenteret systemlandskab og skabe et ensartet internt beslutningsgrundlag. Alle driftsdata er syntetiske; projektet er en MVP, ikke et produktionssystem.

**Udviklingsbranch:** `feature/mvp-implementation`. Til rapportarbejde: læs [docs/report-context.md](docs/report-context.md) og verificér altid den aktuelle kode på denne branch.

## Arkitektur

```mermaid
flowchart LR
 A[ChargeFlow] --> K1[K1 Charger Integration / ACL]
 B[NordCharge] --> K1
 K1 -->|CanonicalEvent| K3[K3 Session Management]
 K1 --> DB[(PostgreSQL)]
 K3 --> DB
 DB --> K2[K2 Partner Integration]
 K2 --> P[Eksterne partnere]
 DB --> ML[Isolation Forest batch]
 ML --> DB
 O[Simuleret partneronboarding] --> DB
 DB --> V[Analytics SQL views]
 V -.-> BI[Power BI - planlagt]
```

Python 3.12, FastAPI, Pydantic, SQLAlchemy, PostgreSQL 16, Alembic, Docker Compose, pytest, NumPy og scikit-learn. Én backend, én fysisk database, tre bounded contexts og understøttende analysemoduler. Ingen broker eller uafhængigt deployede microservices.

## Projektstruktur

| Sti | Ansvar |
|---|---|
| `app/charger_integration/` | K1: leverandøradaptere, validering, rådata, canonical events, telemetri |
| `app/session_management/` | K3: sessionslivscyklus, domæneregler, afregningsgrundlag |
| `app/partner_integration/` | K2: partner-API og adgangsafgrænsning |
| `app/shared/` | Fælles integrationskontrakt og teknisk databasefundament |
| `app/anomaly_detection/` | ML-træning, batchanalyse, resultater og evaluering |
| `app/analytics/` | Onboardingscenarier og analyseviews (verificér efter lokal push) |
| `migrations/` | Alembic databaseændringer |
| `simulator/` | Leverandørsimulation, demo og større datasæt |
| `tests/` | Automatiserede tests |
| `powerbi/` | Planlagt BI-leverance |

## Lokal opstart (PowerShell)

Klon repository med autoriseret adgang, og checkout udviklingsbranchen. Kopiér `.env.example` til `.env` **kun ved første opsætning**, og udfyld databaseindstillinger samt fire separate API-nøgler. Del aldrig `.env` eller rigtige nøgler. Generér eksempelvis hver nøgle med `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.charger_integration.seed
```

Swagger: http://127.0.0.1:8000/docs. Health checks: `/health`, `/health/database`. API: `POST /api/v1/chargers/events/{vendor_id}` og `GET /api/v1/partners/{partner_id}/sessions`, begge med `X-API-Key`. Partner A ser CH-001, partner B CH-002.

```powershell
python simulator/run_demo.py
python simulator/generate_data.py --sessions 10 --smoke-test
# Kun hvis større datasæt ønskes; hver kørsel tilføjer nye sessioner:
python simulator/generate_data.py --sessions 1000
docker compose exec backend python -m app.anomaly_detection.service
docker compose exec backend python -m app.anomaly_detection.evaluation
# Efter analytics-filer og migration er pushet:
docker compose exec backend python -m app.analytics.seed_onboarding
docker compose exec backend python -m app.analytics.create_views
```

Lokale tests: opret/aktivér Python 3.12-venv, installér `python -m pip install -r requirements.txt`, kør `python -m pytest tests/ -v`. Stop miljøet med `docker compose -f docker-compose.yml -f docker-compose.dev.yml stop` (data bevares). Undgå `down -v`, medmindre databasen bevidst skal slettes.

## Status og begrænsninger pr. 16. december 2026

K1, K2, K3 og ML er demonstreret lokalt; seneste observerede ML-batch gav samlet 1.018 analyserede målinger og 61 modelafvigelser (5,99 %). Onboardingscenarier er demonstreret lokalt (20 partnere i to scenarier). Analytics-views er designet, men lokal kørsel endnu ikke bekræftet. CI/CD, BI-læserolle, Power BI-rapport og afsluttende integrationstest er resterende arbejde. GitHub-koden indeholdt ved dokumentets udarbejdelse domæner og ML, men endnu ikke de nye lokale analytics-filer. Opdatér status efter push/test.

Ingen fuld OCPP, dynamisk partneradministration, fakturering/settlement, realtids-ML, clouddeployment eller dokumenterede faktiske besparelser. Se den faglige kontekst for detaljer og kendte svagheder.
