# VoltEdge – faglig kontekst til rapport og AI

Status 16. december 2026. Dette er teknisk arbejdsdokumentation, ikke en teorikilde eller et færdigt rapportafsnit. Brug eksamenscase, pensum og gruppens rapport til at begrunde teorier og kontrollere strategiske mål. Koden er empiri for implementeringen. Arbejd på `feature/mvp-implementation`, ikke `main`. Kontrollér seneste commit og konkrete filer før formuleringer om implementeret funktionalitet.

## 1. Problem, scope og arkitekturprincipper

Fragmenterede leverandørformater og integrationer gør data vanskelige at genbruge på tværs af drift og økonomi. MVP'en standardiserer ladestanderdata, understøtter en ensartet sessionslivscyklus og udstiller et begrænset partner-API. Intern analytics og Power BI er det primære beslutningsværktøj. K1/K2/K3 betegner prioriterede kapabiliteter; de er realiseret som tre tilsvarende bounded contexts. ML og analytics er understøttende moduler, ikke automatisk nye bounded contexts.

| Princip | Konkret realisering | Begrænsning / trade-off |
|---|---|---|
| Separation of Concerns | Separate mapper, router/service/domain/models, ML separat fra ingestion | Ikke alle moduler har samme lagdeling |
| Loose Coupling | CanonicalEvent isolerer K3 fra leverandørformater; ML batch uafhængig af API-kald | Synkront K1-kald til K3 og fælles database giver afhængigheder |
| High Cohesion | Sessionens regler samlet i ChargingSession | K2 læser K3's ORM-model direkte |
| Single Source of Truth | K3 ejer sessions- og afregningsgrundlaget logisk | Ikke separat database pr. domæne |
| Traceability | Raw event, canonical event, måling og start/slut-eventreferencer | Ikke komplet finansiel afstemning |
| Idempotens | Event-ID og ON CONFLICT; modelresultat pr. event og version | Kendt problem ved afvist K3-event, se afsnit 7 |
| Security by Design / Least Privilege | API-nøgler, validering, scope, lokale porte, constraints | BI-læserolle, TLS, central secrets og scanning endnu ikke demonstreret |

Modulær monolit frem for microservices: mindre deployment- og integrationskompleksitet; ikke uafhængig skalering eller fuld data-/fejlisolation. Eventorienteret datamodel og synkron intern servicebehandling, **ikke** event sourcing, asynkron eventbus eller fuld CQRS. Analytics views og partnerprojektion er read models, ikke i sig selv CQRS.

## 2. Strategic DDD og Context Mapping

Ubiquitous Language: Vendor, Charger, Connector, Canonical Event, Charging Session, Partner, Billing Basis. Hardwareleverandør leverer hardware/telemetri; forretningspartner anvender platformens services. Partneronboarding er det strategiske tidsmål; ladestanderintegration er en separat kapabilitet. Verificér subdomæneklassifikation (core/supporting/generic) mod rapportens Business Architecture; koden alene fastlægger den ikke.

```mermaid
flowchart LR
 VA[Vendor A] --> ACL[ACL - leverandøradaptere]
 VB[Vendor B] --> ACL
 subgraph K1[BC1 Charger Integration]
 ACL --> CE[CanonicalEvent v1]
 end
 CE -->|synkront servicekald| K3[BC3 Charging Session Management]
 K3 -->|læser ORM-model| K2[BC2 Partner Integration]
 K2 -->|REST read model| P[Partnere]
 CE --> T[Telemetri]
 T --> ML[ML batch]
 K3 --> AN[Analytics views]
 ML --> AN
 O[Onboardingscenarier] --> AN
 AN -.-> BI[Power BI]
```

ACL oversætter ChargeFlows W/Wh og NordCharges kW/kWh til fælles kW/kWh, status og eventtyper. CanonicalEvent er en versioneret integrationskontrakt (kan diskuteres som Published Language), ikke nødvendigvis et formaliseret Shared Kernel i Evans' betydning. K1 er upstream for K3; K3 er upstream for K2. K2 har en direkte læseafhængighed til K3; kald det ikke en fuldt isoleret Open Host Service mellem interne domæner. K2 tilbyder et standardiseret eksternt API. Kilde: `app/charger_integration/adapters.py`, `app/shared/contracts/charger_events.py`, de tre modulers services.

## 3. Tactical DDD – hvad findes faktisk i koden?

| Mønster | Konkret kode og fortolkning |
|---|---|
| Entity | `VendorProfile`, `Charger`, `Connector`, `ChargingSessionRecord` har identitet i persistensmodellen. ORM-klasser er ikke nødvendigvis rige domæneobjekter. |
| Aggregate / Aggregate Root | `ChargingSession` i `app/session_management/domain.py` er modelleret som aggregate root for sessionslivscyklussen. Identitet ligger i `ChargingSessionRecord` (UUID); domænedataclass har ikke selv ID. Derfor en forenklet realisering, ikke fuld DDD aggregate-infrastruktur. |
| Value Objects | `Decimal`, tidsstempler og enums repræsenterer værdier, men der er ikke implementeret særskilte Money/Energy value-object-klasser. Undgå at påstå andet. |
| Domain logic | `register_measurement()`, `validate_measurement()`, `complete()` håndhæver aktiv session, kronologi, ikke-negativ og ikke-faldende energi samt endelig måling. |
| Application service | `process_session_event(db,event)` finder/rekonstruerer domæneobjektet, kalder regler og persisterer resultat. SQLAlchemy Session og direkte queries; ingen særskilt Repository-interface eller Unit of Work-abstraktion. |
| Events | CanonicalEvent og eventtype-enum. Leverandørhændelser er integrationshændelser; ikke alle er interne domain events. Ingen dedikeret domain-event dispatcher. |
| Factory | Session oprettes i service; ingen separat Factory-klasse. |
| ML service | `analyze_telemetry()` er en understøttende analyseservice; ikke del af K3's invariants. |

### Event Storming omsat til kode

```mermaid
stateDiagram-v2
 [*] --> Active: SessionStartReceived
 Active --> Active: MeterReadingReceived / register_measurement
 Active --> Completed: SessionEndReceived / complete
 Completed --> [*]
```

K1 normaliserer og kontrollerer leverandør/ladestander/connector. K3 opretter session ved start, opdaterer akkumuleret energi ved meter, afslutter ved end og beregner pris. Fast simuleret tarif 3 DKK/kWh, Decimal og ROUND_HALF_UP til 2 decimaler. Eksempel 5,5 kWh × 3 = 16,50 DKK. Sessionsregler afviser ukendt session, ny start med eksisterende identitet, faldende energi, forkert kronologi og ændring efter afslutning. Den vedvarende identitet er unik kombination af vendor, charger, connector og vendor_session_id, med separat intern UUID. Eksisterende session låses med `with_for_update()`. Ingen rigtig faktura, moms, roamingafregning eller settlement.

## 4. Datamodel og visualisering

```mermaid
erDiagram
 VENDOR_PROFILES ||--o{ CHARGERS : owns
 VENDOR_PROFILES ||--o{ RAW_EVENTS : sends
 CHARGERS ||--o{ CONNECTORS : contains
 CHARGERS ||--o{ CANONICAL_EVENTS : concerns
 RAW_EVENTS ||--o| CANONICAL_EVENTS : normalized_to
 CANONICAL_EVENTS ||--o| TELEMETRY : measurement
 VENDOR_PROFILES ||--o{ CHARGING_SESSIONS : vendor
 CHARGERS ||--o{ CHARGING_SESSIONS : charger
 CANONICAL_EVENTS ||--o{ CHARGING_SESSIONS : start_event
 CANONICAL_EVENTS |o--o{ CHARGING_SESSIONS : end_event
 TELEMETRY ||--o{ ANOMALY_RESULTS : analyzed_by_version
 VENDOR_PROFILES {
 string vendor_id PK
 string name
 jsonb mapping_rules
 }
 CHARGERS {
 string charger_id PK
 string vendor_id FK
 string location_id
 string status
 }
 CONNECTORS {
 string charger_id PK,FK
 int connector_id PK
 string status
 }
 RAW_EVENTS {
 uuid raw_event_id PK
 string vendor_id FK
 jsonb payload
 string processing_status
 }
 CANONICAL_EVENTS {
 uuid event_id PK
 uuid raw_event_id FK
 string charger_id FK
 string event_type
 jsonb payload
 }
 TELEMETRY {
 uuid event_id PK,FK
 decimal power_kw
 decimal voltage_v
 decimal current_a
 decimal energy_delivered_kwh
 }
 CHARGING_SESSIONS {
 uuid session_id PK
 string vendor_id FK
 string charger_id FK
 int connector_id
 string vendor_session_id
 uuid start_event_id FK
 uuid end_event_id FK
 decimal energy_delivered_kwh
 decimal total_amount
 }
 ANOMALY_RESULTS {
 uuid event_id PK,FK
 string model_version PK
 boolean is_anomaly
 float anomaly_score
 }
 PARTNER_ONBOARDING {
 string onboarding_id PK
 string partner_id
 string scenario
 date started_at
 date completed_at
 int manual_hours
 boolean is_simulated
 }
```

Forenklet fysisk ER-diagram; ikke alle kolonner vises. Partner_onboarding er en separat scenarietabel uden FK til de to hardcodede K2-partnere. Connector-relationen til sessions håndteres i kode; der er ikke en sammensat connector-FK i sessionstabellen. Sessions kobles til øvrig telemetri analytisk via vendor_id, charger_id, connector_id og vendor_session_id fra canonical payload; start/slut har eksplicitte FK'er. Alembic-versionstabellen er teknisk metadata, ikke forretningsdata. Kilde: `app/charger_integration/models.py`, `event_models.py`, `app/session_management/models.py`, `app/anomaly_detection/models.py`, `app/analytics/onboarding_models.py` (lokal), migrationer.

A7-kobling: A7.1 telemetri/status; A7.2 session, identitet, tid og energi; A7.3 forenklet tarif/afregningsgrundlag; A7.4 enkelte felter til firmware, heartbeat og error code, men ikke komplet incident/maintenance-model; A7.5 eksterne data ikke integreret. Registry-felter er ikke ensbetydende med at status eller heartbeat løbende opdateres. Rå JSONB bevarer originaldata; relationelle modeller gør centrale felter analyserbare. Tidszoner valideres, analytics-datoer i Europe/Copenhagen. Registreringstid og historisk simuleret eventtid er forskellige; deres differens er ikke realistisk latency.

## 5. ML, Analytics og KPI'er

Isolation Forest, 100 træer, 1.000 syntetiske normalobservationer, seed 42, contamination 0,03. Tre features: power_kw, voltage_v, current_a. Normaldata omkring 230 V og 16 A, beregnet trefaset effekt omkring 11 kW. Batch analyserer processed MeterReadingReceived med tre komplette features; der er ikke et eksplicit occupied-filter. Resultat gemmes for hver måling og modelversion, både normal og afvigende. Negativ decision score indikerer afvigelse, ikke sandsynlighed. Modellen trænes igen pr. batch; ingen modelregistry. Evaluation: 500 normal + 100 kunstige afvigelser, separat seed; accuracy, precision, recall, F1 og confusion matrix. Faktiske metrikværdier skal hentes fra en kørsel, ikke opfindes. Modellen detekterer afvigelser, ikke nedbrud eller årsager; syntetisk evaluering kan overvurdere generalisering. Kilde: `app/anomaly_detection/model.py`, `service.py`, `evaluation.py`, tests.

Observeret lokalt: 1.018 analyserede målinger, 61 klassificeret afvigende (5,99 %); ikke dokumenteret fejlrate. Simulatoren sender start/meter/end gennem API, og introducerer dubletter og ugyldige hændelser. Én stor kørsel med 1.000 sessioner + smoke-test med 10; tidligere data ligger også i databasen. Testdata er ikke faktiske VoltEdge-data.

Analytics-schema med planlagte/udleverede views (kørsel endnu ikke bekræftet): `v_sessions` (økonomi), `v_event_quality` (modtagne events), `v_telemetry` (godkendte events, ML og sessionkobling), `v_onboarding` (scenarier), `v_chargers` (register). Kilde: `app/analytics/create_views.py` efter push. Samme database, ikke fysisk warehouse. BI skal bruge begrænset læseadgang til views, ikke appens ejerlogin. Planlæg tre sider: Strategic, Financial og Operational. Undgå at summere sessionsbeløb efter en 1:N join med telemetri; bevar sessionsgrain. ML-rate = afvigelser / analyserede målinger; afvisningsrate = afviste / modtagne events; dubletter separat. Billing completeness er en sporbarhedsindikator, ikke fuld afstemning. Oppetid, MTTR, MTBF og faktisk ressourcebesparelse kræver yderligere data.

Partneronboarding: 20 fiktive partnere i to matchede scenarier (40 rækker), baseline 90,15 dage og 69,45 arbejdstimer i gennemsnit; target 19,70 dage og 19,40 timer. Simuleret forskel 70,45 dage og 50,05 timer pr. partner; reduktion ca. 78,15 % og 72,07 %. Ved antaget 500 DKK/time og 20 partnere er potentiel frigjort ressourceværdi 500.500 DKK før investering og drift. Ikke kontant besparelse, ikke målt onboarding eller realiseret gevinst. K2 har ikke et dynamisk onboardingworkflow. Casens ambition måneder til uger skal verificeres i original case; talintervaller og timesats er egne antagelser.

## 6. DevSecOps og deployment

```mermaid
flowchart LR
 DEV[VS Code / Git feature branch] --> GH[GitHub]
 GH -.-> CI[Planlagt GitHub Actions build og test]
 subgraph LOCAL[Docker Compose lokalt]
 API[FastAPI backend] --> DB[(PostgreSQL 16 / named volume)]
 end
 DEV --> API
 SIM[Simulator / localhost] --> API
 DB -.-> BI[Planlagt Power BI read-only]
```

| Område | Implementeret / observeret | Resterende |
|---|---|---|
| Development | Git feature branch, requirements, Dockerfile, Compose, dev hot reload | Merge/review og opdateret README |
| Security | .env ignoreret, eksempel uden API-nøgler, per-vendor/per-partner key, compare_digest, scope, Pydantic, DB constraints | Rotér eksponerede dev-nøgler; TLS, central secrets, non-root, dependency/image scanning, stærkere auth er forbedringer |
| Operations | Lokal API bind 127.0.0.1, intern DB, named volume, healthcheck, pool_pre_ping, logning, 401/422/503 | BI read-only rolle, overvågning/alarmer, backup/restore og rollback-test |
| Automation | pytest, Alembic, simulatorer, ML batch og seed scripts | CI/CD workflow med build/test, dokumenteret deployment; ingen bekræftet automatisk produktionsdeployment |

24 pytest-tests bestået observeret før to ekstra evalueringstests blev tilføjet; verificér aktuelt antal ved ny kørsel. GitHub viser kode, ikke lokale PostgreSQL-rækker eller automatisk beståede tests. Test både korrekt/ukorrekt API-key, partner-scope, duplicates, sessionsinvariants, migrationer og ML. Ingen påstand om sikkerhedscertificering. Kilder: `Dockerfile`, `docker-compose.yml`, `docker-compose.dev.yml`, `.gitignore`, `.env.example`, routers, `app/shared/database.py`, `tests/`.

## 7. Kendte svagheder og bevidste fravalg

- K1 indsætter canonical event og telemetri før nested transaction omkring K3. En afvist K3-transition kan derfor efterlade canonical/telemetri, og retry kan fejlagtigt blive duplicate. Analytics/ML filtrerer processed råevents, men det er ikke en fuld rettelse. Flyt relevante inserts ind i samme savepoint og integrationstest rollback; bevar rå afvisning til audit. Historiske rækker kræver særskilt vurdering.
- Tidligere dobbelt kald til sessionsservice blev rettet; én registrering af charger-router efter lokal rettelse. Kontroller på ny branch. AI-assisteret kode kræver menneskelig review.
- Ingen komplet OCPP, eventbus, microservices, partnerportal, dynamic partner registry, komplet fakturering, real-time ML, warehouse eller clouddeployment. Partnere/scopes hardcodet og K2 query uden pagination. Samme database er enkel, men giver ressource- og schemaafhængighed.
- SQL views oprettes af versionsstyret script, ikke Alembic; rækkefølge og reproducerbar opstart skal dokumenteres. Status for views, BI-rolle, CI/CD og endelig BI skal opdateres efter test.

## 8. Instruktion til gruppens AI

Læs først README og dette dokument, derefter den faktiske branch og relevante kildefiler. Brug pensum til teori og kildehenvisninger, case til krav og empirisk kontekst, kode til implementeringspåstande. Angiv filsti og gerne linjenummer/commit som teknisk evidens. Skeln mellem implementeret, lokalt demonstreret, designet og planlagt. Beskriv ikke mønstre som fuldt realiserede, hvis de blot er inspiration. Opfind ikke økonomiske gevinster, testresultater, kilder eller sidetal. Foreslå diagrammer med præcis afgrænsning (logisk arkitektur, fysisk deployment, ERD eller kontekstkort); undgå at sammenblande dem. Skriv korte analytiske afsnit: valg → konkret kode → forretningsværdi → trade-off. Kontrollér sammenhæng med gruppens problemformulering og L1–L4 i rapporten.
