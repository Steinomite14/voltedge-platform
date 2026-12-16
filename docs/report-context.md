# VoltEdge – faglig kontekst til rapport og AI

Afsluttende MVP-status, december 2026. Dette er teknisk arbejdsdokumentation, ikke en teorikilde eller et færdigt rapportafsnit. Brug eksamenscase, pensum og gruppens rapport til at begrunde teorier og kontrollere strategiske mål. Koden er empiri for implementeringen. Anvend `main`, som indeholder den samlede MVP. Kontrollér seneste commit og konkrete filer før formuleringer om implementeret funktionalitet.

## 1. Problem, scope og arkitekturprincipper

Fragmenterede leverandørformater og integrationer gør data vanskelige at genbruge på tværs af drift og økonomi. MVP'en standardiserer ladestanderdata, understøtter en ensartet sessionslivscyklus og udstiller et begrænset partner-API. Intern analytics og Power BI er det primære beslutningsværktøj. K1/K2/K3 betegner prioriterede kapabiliteter; de er realiseret som tre tilsvarende bounded contexts. ML og analytics er understøttende moduler, ikke automatisk nye bounded contexts.

| Princip | Konkret realisering | Begrænsning / trade-off |
|---|---|---|
| Separation of Concerns | Separate mapper, router/service/domain/models, ML separat fra ingestion | Ikke alle moduler har samme lagdeling |
| Loose Coupling | CanonicalEvent isolerer K3 fra leverandørformater; ML batch uafhængig af API-kald | Synkront K1-kald til K3 og fælles database giver afhængigheder |
| High Cohesion | Sessionens regler samlet i ChargingSession | K2 læser K3's ORM-model direkte |
| Single Source of Truth | K3 ejer sessions- og afregningsgrundlaget logisk | Ikke separat database pr. domæne |
| Traceability | Raw event, canonical event, måling og start/slut-eventreferencer | Ikke komplet finansiel afstemning |
| Idempotens | Event-ID og ON CONFLICT; modelresultat pr. event og version | Historisk transaktionsfejl rettet og manuelt integrationstestet; se afsnit 7 |
| Security by Design / Least Privilege | API-nøgler, validering, scope, lokale porte, constraints | Sikkerhedsscanning implementeret; BI-læserolle kræver lokal opsætning; TLS og central secrets management er afgrænset |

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
 AN --> BI[Power BI]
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

Forenklet fysisk ER-diagram; ikke alle kolonner vises. Partner_onboarding er en separat scenarietabel uden FK til de to hardcodede K2-partnere. Connector-relationen til sessions håndteres i kode; der er ikke en sammensat connector-FK i sessionstabellen. Sessions kobles til øvrig telemetri analytisk via vendor_id, charger_id, connector_id og vendor_session_id fra canonical payload; start/slut har eksplicitte FK'er. Alembic-versionstabellen er teknisk metadata, ikke forretningsdata. Kilde: `app/charger_integration/models.py`, `event_models.py`, `app/session_management/models.py`, `app/anomaly_detection/models.py`, `app/analytics/onboarding_models.py`, migrationer.

A7-kobling: A7.1 telemetri/status; A7.2 session, identitet, tid og energi; A7.3 forenklet tarif/afregningsgrundlag; A7.4 enkelte felter til firmware, heartbeat og error code, men ikke komplet incident/maintenance-model; A7.5 eksterne data ikke integreret. Registry-felter er ikke ensbetydende med at status eller heartbeat løbende opdateres. Rå JSONB bevarer originaldata; relationelle modeller gør centrale felter analyserbare. Tidszoner valideres, analytics-datoer i Europe/Copenhagen. Registreringstid og historisk simuleret eventtid er forskellige; deres differens er ikke realistisk latency.

## 5. ML, Analytics og KPI'er

Isolation Forest, 100 træer, 1.000 syntetiske normalobservationer, seed 42, contamination 0,03. Tre features: power_kw, voltage_v, current_a. Normaldata omkring 230 V og 16 A, beregnet trefaset effekt omkring 11 kW. Batch analyserer processed MeterReadingReceived med tre komplette features; der er ikke et eksplicit occupied-filter. Resultat gemmes for hver måling og modelversion, både normal og afvigende. Negativ decision score indikerer afvigelse, ikke sandsynlighed. Modellen trænes igen pr. batch; ingen modelregistry. Evaluation: 500 normal + 100 kunstige afvigelser, separat seed; accuracy, precision, recall, F1 og confusion matrix. Faktiske metrikværdier skal hentes fra en kørsel, ikke opfindes. Modellen detekterer afvigelser, ikke nedbrud eller årsager; syntetisk evaluering kan overvurdere generalisering. Kilde: `app/anomaly_detection/model.py`, `service.py`, `evaluation.py`, tests.

Observeret lokalt: 1.018 analyserede målinger, 61 klassificeret afvigende (5,99 %); ikke dokumenteret fejlrate. Simulatoren sender start/meter/end gennem API, og introducerer dubletter og ugyldige hændelser. Én stor kørsel med 1.000 sessioner + smoke-test med 10; tidligere data ligger også i databasen. Testdata er ikke faktiske VoltEdge-data.

Implementeret analytics-schema med fem SQL-views: `v_sessions` (økonomi), `v_event_quality` (modtagne events), `v_telemetry` (godkendte events, ML og sessionkobling), `v_onboarding` (scenarier), `v_chargers` (register). Kilde: `app/analytics/create_views.py`. Samme database, ikke fysisk warehouse. BI skal anvende en separat læserolle, som oprettes lokalt efter vejledningen i afsnit 7. BI-leverancen er struktureret omkring Strategic, Financial og Operational Performance. Undgå at summere sessionsbeløb efter en 1:N join med telemetri; bevar sessionsgrain. ML-rate = afvigelser / analyserede målinger; afvisningsrate = afviste / modtagne events; dubletter separat. Billing completeness er en sporbarhedsindikator, ikke fuld afstemning. Oppetid, MTTR, MTBF og faktisk ressourcebesparelse kræver yderligere data.

Partneronboarding: 20 fiktive partnere i to matchede scenarier (40 rækker), baseline 90,15 dage og 69,45 arbejdstimer i gennemsnit; target 19,70 dage og 19,40 timer. Simuleret forskel 70,45 dage og 50,05 timer pr. partner; reduktion ca. 78,15 % og 72,07 %. Ved antaget 500 DKK/time og 20 partnere er potentiel frigjort ressourceværdi 500.500 DKK før investering og drift. Ikke kontant besparelse, ikke målt onboarding eller realiseret gevinst. K2 har ikke et dynamisk onboardingworkflow. Casens ambition måneder til uger skal verificeres i original case; talintervaller og timesats er egne antagelser.

## 6. DevSecOps og deployment

GitHub Actions er implementeret i `.github/workflows/ci.yml`.
Pipelinen starter ved push til main og feature branches samt
pull requests mod main.

```mermaid
flowchart TD
 A[Git Push / Pull Request] --> B[Automated Python Tests]
 A --> C[Dependency Security Scan]
 B --> D[Docker Build]
 C --> D
 D --> E[Trivy Security Scan]
 E --> F[Automated Test Deployment]
 F --> G[Alembic Migrations]
 G --> H[Analytics Views]
 H --> I[API Smoke Tests]
 I --> J[Cleanup]
```

| Område | Implementeret | Begrænsning |
|---|---|---|
| CI | GitHub Actions, pytest og Docker build | Ingen dokumenteret belastningstest |
| Dependency security | pip-audit | Afhænger af kendte sårbarheder |
| Container security | Trivy, HIGH og CRITICAL | Sårbarheder uden rettelser rapporteres separat |
| CD | Automatisk deployment til midlertidigt testmiljø | Ingen produktionsdeployment |
| Database | Alembic og automatisk oprettelse af analytics views | Ingen automatisk databasegendannelse |
| Smoke tests | API, health endpoints og databaseforbindelse | Ikke fuld end-to-end-validering |
| Branch protection | Regler og statuskontroller konfigureret | Ikke håndhævet grundet abonnement |
| Rollback | Manuel procedure i docs/rollback.md | Ikke praktisk valideret |
| BI-sikkerhed | Begrænset læseadgang til analytics views | Ingen fuld produktionsmæssig identitetsstyring |

Seneste lokale validering viste 26 best?ede Python-tests.
GitHub Actions har gennemført CI og automatiseret testdeployment
med grønne statuskontroller.

Trivy identificerede tidligere alvorlige sårbarheder i Linux-
systempakker. Dockerfile blev opdateret, hvorefter scanningen
blev konfigureret risikobaseret. Alvorlige sårbarheder med
tilgængelige rettelser kan blokere pipelinen, mens en separat
ikke-blokerende scanning rapporterer alle HIGH og CRITICAL fund.

En grøn pipeline dokumenterer best?ede konfigurerede kontroller,
ikke fravær af sårbarheder.

CD demonstreres gennem automatiseret udrulning til et isoleret
testmiljø på GitHub Actions. Miljøet fjernes efter testen.
Der er ikke etableret et permanent staging- eller produktionsmiljø.
Docker-imaget genbygges i deploymentjobbet frem for at genbruge
præcis det tidligere sikkerhedsscannede image.

Sikkerhed understøttes desuden gennem API-nøgler, inputvalidering,
scope, databasebegrænsninger, lokale porte og adskillelse af
adgangsoplysninger fra kildekoden. TLS, central secrets management
og stærkere identitetsstyring anbefales ved produktionsmodning.
Eventuelt eksponerede udviklingsnøgler bør roteres.

## 7. Kendte svagheder, kvalitetssikring og bevidste fravalg

### Transaktionsintegritet

Under udviklingen blev der identificeret fire historiske sessioner,
hvor både start- og sluthændelser var registreret som rejected,
selvom sessionerne var afsluttet.

Ved den observerede databasekontrol var der 1.016 sessioner,
hvoraf 1.012 havde komplet afregningsgrundlag efter den
implementerede sporbarhedsindikator. Det svarer til 99,61 procent.

De historiske fejl er forenelige med tidligere dobbelt kald
til sessionsbehandlingen, men den præcise årsag er ikke endeligt
bevist alene gennem databaseobservationerne.

En separat svaghed blev identificeret i K1's transaktionshåndtering:
canonical events og telemetri kunne blive gemt før K3's savepoint.

Dette er rettet i app/charger_integration/service.py.
Canonical event, telemetri og sessionsbehandling ligger nu
inden for samme nested transaction.

Ved en afvist sessionstransaktion rulles disse ændringer tilbage,
mens raw event og afvisningsårsag bevares.

Rettelsen blev manuelt integrationstestet i PostgreSQL med en
målehændelse til en ikke-eksisterende session:

| Kontrol | Observeret resultat |
|---|---|
| Processing status | rejected |
| Rejection reason | Session not found |
| Canonical events | 0 |
| Telemetry records | 0 |
| Manuel integrationstest | Bestået |

Rettelsen er pushet til GitHub, og den eksisterende CI-pipeline
er efterfølgende bestået.

De fire historiske sessioner er bevaret. Kodeændringen reparerer
ikke automatisk eksisterende data eller tidligere afviste events.

Den manuelle integrationstest er ikke implementeret som en
permanent automatiseret regressionstest.

### Power BI og økonomisk datagrundlag

Power BI-rapportens PBIX-fil findes i repositoryet. Publicering i Power BI Service skal verificeres separat.
Rapportfilen findes i repositoryets powerbi-mappe.

Rapporten indeholder:

- Strategic Performance
- Financial Performance
- Operational Performance

Power BI anvender analytiske views. En begrænset læserolle skal oprettes lokalt ved en ny installation.
Rapporten er et internt beslutningsværktøj og ikke et
fuldstændigt ?konomi-, fakturerings- eller afregningssystem.

Billing completeness er en sporbarhedsindikator og ikke
dokumentation for fuld finansiel afstemning.

Onboardingscenarier og økonomiske beregninger er syntetiske.
Potentielle ressourcebesparelser er ikke realiserede gevinster.
Den publicerede rapports automatiske dataopdatering er ikke
dokumenteret som implementeret.


#### Reproducerbar BI-opsætning

Efter databasemigrationer, datagenerering og ML-batch køres:

```powershell
docker compose exec backend python -m app.analytics.seed_onboarding
docker compose exec backend python -m app.analytics.create_views
```

Opret en separat PostgreSQL-bruger fra terminalen:

```powershell
docker compose exec database psql -U voltedge_user -d voltedge
```

Anvend følgende SQL ved første opsætning:

```sql
CREATE ROLE powerbi_reader WITH LOGIN
NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

GRANT CONNECT ON DATABASE voltedge TO powerbi_reader;
GRANT USAGE ON SCHEMA analytics TO powerbi_reader;

GRANT SELECT ON
    analytics.v_sessions,
    analytics.v_event_quality,
    analytics.v_telemetry,
    analytics.v_onboarding,
    analytics.v_chargers
TO powerbi_reader;

ALTER ROLE powerbi_reader
SET default_transaction_read_only = on;
```

Hvis rollen allerede eksisterer, spring CREATE ROLE over.
Tilpas database- og ejernavn, hvis .env afviger fra standarden.

Angiv adgangskoden interaktivt i psql:

```
\password powerbi_reader
```

Kontrollér adgangsrettighederne:

```sql
SELECT
    has_table_privilege(
        'powerbi_reader', 'analytics.v_sessions', 'SELECT'
    ) AS can_read_analytics,
    has_table_privilege(
        'powerbi_reader', 'public.charging_sessions', 'SELECT'
    ) AS can_read_raw_data,
    has_table_privilege(
        'powerbi_reader', 'analytics.v_sessions', 'INSERT'
    ) AS can_insert;
```

Forventet resultat: true, false, false.

Kontrollér også eventuelle nedarvede eller PUBLIC-rettigheder,
hvis resultatet afviger. Read-only-indstillingen er et ekstra
sikkerhedslag, ikke en erstatning for korrekte grants.

Afslut psql med `\q`.

Power BI Desktop forbindes til PostgreSQL på
127.0.0.1:5433 med databasen voltedge og brugeren powerbi_reader.

Adgangskoder gemmes ikke i repositoryet.
Den lokale database er ikke en del af GitHub-leverancen.
Opsætningen er en dokumenteret procedure og skal valideres
ved en ny installation.


### Arkitekturmæssige og operationelle begrænsninger

- Ingen komplet OCPP-implementering.
- Ingen eventbus eller selvstændigt deployede microservices.
- Synkron afhængighed mellem K1 og K3.
- Fælles database som potentiel flaskehals og single point of failure.
- Ingen dokumenteret belastningstest eller uafhængig skalering.
- Eksisterende sessionsrækker beskyttes med with_for_update(),
  men samtidighed er ikke fuldt belastningstestet.
- Hardcodede partner-scopes og ingen dynamisk partneradministration.
- Ingen komplet fakturering, momsberegning eller settlement.
- Ingen realtidsbaseret ML eller dokumenteret prædiktion af nedbrud.
- Ingen fysisk data warehouse.
- Ingen produktionsdeployment.
- Ingen automatiseret rollback eller løbende databasebackup.
- SQL-views etableres gennem et separat versionsstyret script.
- AI-assisteret kode kræver menneskelig gennemgang og validering.

Disse begrænsninger skal behandles som faglige trade-offs og
videreudviklingsmuligheder, ikke som implementeret funktionalitet.

## 8. Instruktion til gruppens AI

Læs først README og dette dokument, derefter den faktiske branch og relevante kildefiler. Brug pensum til teori og kildehenvisninger, case til krav og empirisk kontekst, kode til implementeringspåstande. Angiv filsti og gerne linjenummer/commit som teknisk evidens. Skeln mellem implementeret, lokalt demonstreret, designet og planlagt. Beskriv ikke mønstre som fuldt realiserede, hvis de blot er inspiration. Opfind ikke økonomiske gevinster, testresultater, kilder eller sidetal. Foreslå diagrammer med præcis afgrænsning (logisk arkitektur, fysisk deployment, ERD eller kontekstkort); undgå at sammenblande dem. Skriv korte analytiske afsnit: valg → konkret kode → forretningsværdi → trade-off. Kontrollér sammenhæng med gruppens problemformulering og L1–L4 i rapporten.
