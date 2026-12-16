# VoltEdge Platform

Modulær integrations- og dataplatform udviklet som eksamensprojekt
på professionsbacheloruddannelsen i Økonomi og IT.

Løsningen adresserer VoltEdge Mobility A/S' fragmenterede
systemlandskab gennem standardiserede integrationer, konsistent
databehandling og et fælles økonomisk og operationelt beslutningsgrundlag.

Projektet er en fungerende MVP baseret på syntetiske data og er
ikke et produktionsklart system.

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
 DB --> ML[Isolation Forest]
 ML --> DB
 O[Simuleret partneronboarding] --> DB
 DB --> V[Analytics SQL Views]
 V --> BI[Power BI]
```

Løsningen er implementeret som en modulær monolit med tre
bounded contexts, én backend og én fælles PostgreSQL-database.

## Teknologier

- Python 3.12
- FastAPI og Pydantic
- SQLAlchemy og PostgreSQL 16
- Alembic
- Docker og Docker Compose
- Scikit-learn og NumPy
- Power BI
- Pytest
- GitHub Actions
- pip-audit og Trivy

## Projektstruktur

| Sti | Ansvar |
|---|---|
| app/charger_integration/ | K1: Leverandørintegration, ACL og normalisering |
| app/partner_integration/ | K2: Partner-API og adgangskontrol |
| app/session_management/ | K3: Sessionsbehandling og afregningsgrundlag |
| app/shared/ | Fælles datakontrakter og databasefundament |
| app/anomaly_detection/ | Maskinlæring og afvigelsesdetektion |
| app/analytics/ | Analytics views og onboardingscenarier |
| migrations/ | Databasemigrationer |
| simulator/ | Simulering og syntetisk datagenerering |
| tests/ | Automatiserede tests |
| powerbi/ | Power BI-rapport |
| docs/ | Teknisk og faglig dokumentation |
| .github/workflows/ | CI/CD og automatiserede sikkerhedskontroller |

## Lokal installation

Klon repositoryet med autoriseret adgang, og checkout `main`.

Forudsætninger:

- Git
- Docker Desktop med Docker Compose
- Python 3.12
- Power BI Desktop til BI-rapporten

Repositoryet er privat. Eksaminator og censor skal have adgang.

Kopiér .env.example til .env ved første installation.
Udfyld databaseindstillinger og separate API-nøgler til leverandører
og partnere.

Adgangsoplysninger må ikke versionsstyres eller deles.

Start løsningen:

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.charger_integration.seed
```

Swagger:
http://127.0.0.1:8000/docs

Centrale endpoints:

- GET /health
- GET /health/database
- GET /api/v1/contexts
- POST /api/v1/chargers/events/{vendor_id}
- GET /api/v1/partners/{partner_id}/sessions

Leverandør- og partnerendpoints kræver X-API-Key.

## Simulering og datagenerering

```powershell
python simulator/run_demo.py
python simulator/generate_data.py --sessions 10 --smoke-test
```

Et større syntetisk datasæt kan genereres med:

```powershell
python simulator/generate_data.py --sessions 1000
```

Hver kørsel tilføjer nye data til databasen.

## Machine Learning

Isolation Forest anvendes til at identificere afvigelser i
ladestandernes effekt, spænding og strømstyrke.

```powershell
docker compose exec backend python -m app.anomaly_detection.service
docker compose exec backend python -m app.anomaly_detection.evaluation
```

Modellen anvender syntetiske træningsdata og batchbehandling.
Den identificerer statistiske afvigelser, ikke dokumenterede
hardwarefejl eller fremtidige nedbrud.

## Business Intelligence

Analytics views etableres gennem:

```powershell
docker compose exec backend python -m app.analytics.seed_onboarding
docker compose exec backend python -m app.analytics.create_views
```

Power BI anvender fem analytiske SQL-views i schemaet `analytics`:

- `v_sessions`
- `v_event_quality`
- `v_telemetry`
- `v_onboarding`
- `v_chargers`

Ved en ny installation skal en separat databasebruger med
begrænset læseadgang oprettes. Se
[BI-opsætning](docs/report-context.md#power-bi-og-okonomisk-datagrundlag).

Rapporten indeholder tre sider:

- Strategic Performance
- Financial Performance
- Operational Performance

Rapportfil:
[VoltEdge Management Dashboard.pbix](powerbi/VoltEdge%20Management%20Dashboard.pbix).

### Lokal Power BI-forbindelse

| Parameter | Værdi |
|---|---|
| Datakilde | PostgreSQL |
| Server | 127.0.0.1:5433 |
| Database | voltedge (standard fra .env) |
| Bruger | powerbi_reader |
| Schema | analytics |

Åbn PBIX-filen i Power BI Desktop, opdatér datakildeindstillinger
og legitimationsoplysninger, og vælg Refresh.

Adgangskoden oprettes lokalt og må ikke versionsstyres.

Publicering og automatisk refresh i Power BI Service
skal verificeres separat.

Onboardingtider, ressourcebesparelser og økonomiske gevinster
er scenariebaserede og må ikke fortolkes som realiserede resultater.

Den lokale database og dens indhold versionsstyres ikke i Git.

## CI/CD og DevSecOps

GitHub Actions gennemfører automatiserede kontroller ved push
til main og feature branches samt pull requests mod main.

```mermaid
flowchart TD
 A[Push / Pull Request] --> B[Automated Python Tests]
 A --> C[Dependency Security Scan]
 B --> D[Docker Build]
 C --> D
 D --> E[Trivy Security Scan]
 E --> F[Automated Test Deployment]
 F --> G[Database Migrations]
 G --> H[Create Analytics Views]
 H --> I[API Smoke Tests]
 I --> J[Cleanup]
```

Pipelinen omfatter:

- 26 automatiserede Python-tests ved seneste validering.
- Sikkerhedsscanning af Python-afhængigheder med pip-audit.
- Automatisk Docker build.
- Risikobaseret containerscanning med Trivy.
- Rapportering af alvorlige sårbarheder uden tilgængelige rettelser.
- Automatisk deployment til et midlertidigt testmiljø.
- Databasemigrationer og etablering af analytics views.
- API smoke tests.
- Containerlogs ved fejl og automatisk oprydning.

CD er afgrænset til et midlertidigt testmiljø.
Produktionsdeployment er ikke implementeret.

Docker-imaget genbygges i testdeploymentet. Der anvendes
ikke et versionsstyret release-image på tværs af alle jobs.

Branch protection er konfigureret, men håndhævelsen er begrænset
af GitHub-abonnementet. Statuskontroller gennemgås derfor manuelt
inden merge.

## Test og dataintegritet

Lokale automatiserede tests:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

K1 og K3 anvender atomisk transaktionsbehandling, så canonical
events, telemetri og sessionsændringer rulles tilbage ved
afviste sessionshændelser. Den oprindelige råhændelse bevares.

Rettelsen er valideret gennem en manuel PostgreSQL-integrationstest.
Testen er ikke en permanent del af CI-pipelinen.

Fire historiske testsessioner med inkonsistent afregningsgrundlag
er bevaret som dokumentation for tidligere udviklingsfejl.

## Rollback og drift

En manuel rollback- og databasegendannelsesprocedure findes i:

[docs/rollback.md](docs/rollback.md)

Proceduren er dokumenteret, men ikke praktisk valideret.

Stop det lokale miljø uden at slette data:

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml stop
```

Undgå docker compose down -v i det lokale miljø, da kommandoen
kan slette databasens volume.

## Afgrænsninger

- Ingen fuld OCPP-implementering.
- Ingen selvstændigt deployede microservices eller eventbus.
- Ingen dynamisk partneradministration.
- Ingen komplet fakturering eller settlement.
- Ingen realtidsbaseret maskinlæring.
- Ingen dokumenteret belastningstest.
- Ingen automatiseret produktionsdeployment.
- Ingen automatiseret rollback eller løbende databasebackup.
- Ingen dokumenterede realiserede økonomiske gevinster.

En bestået sikkerhedsscanning er ikke dokumentation for,
at løsningen er fri for sårbarheder.

## Sammenhæng mellem løsningsmål og implementering

| Mål | Teknisk bidrag | Begrænsning |
|---|---|---|
| L1 | Standardiseret partner-API og onboardingscenarier | Faktisk onboardingtid er ikke målt |
| L2 | ACL og fælles CanonicalEvent-kontrakt | To simulerede leverandørformater |
| L3 | Sessionsregler, eventreferencer og afregningsgrundlag | Ikke fuld finansiel afstemning |
| L4 | Health checks, logning, ML, BI og CI/CD | Ingen dokumenteret produktionsoppetid |

## Anvendelse af generativ AI

ChatGPT er anvendt som faglig og teknisk sparringspartner
i udviklingen af VoltEdge-platformen, herunder:

- Arkitekturdesign og Domain-Driven Design.
- Kodeforslag og implementering.
- Fejlfinding og kvalitetssikring.
- Automatiserede tests og CI/CD.
- Machine Learning og Business Intelligence.
- Teknisk dokumentation.

Udviklingen er primært gennemført som manuel AI-assisteret
programmering i Visual Studio Code, hvor projektgruppen har
gennemgået, implementeret og testet kodeforslag lokalt.

ChatGPT har desuden assisteret med enkelte dokumentationsændringer
direkte gennem GitHub.

Kvalitetssikringen omfatter automatiserede tests, manuel API-
og databasevalidering samt GitHub Actions.

Projektgruppen har ansvaret for de endelige tekniske valg,
løsningens funktionalitet og dokumentation.

Den separate AI-deklaration i rapportens bilag beskriver
gruppens samlede anvendelse af AI.

## Faglig dokumentation

Se [docs/report-context.md](docs/report-context.md) for sammenhængen
mellem arkitektur, Domain-Driven Design, datamodeller, økonomi,
Business Intelligence, Machine Learning og DevSecOps.

Projektstatus: Funktionel MVP, december 2026.
