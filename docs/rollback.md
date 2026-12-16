# Rollback Procedure

## Formål

Rollback-proceduren skal understøtte gendannelse af en tidligere
fungerende version af VoltEdge-platformen ved fejl efter deployment.

Proceduren understøtter løsningens robusthed, dataintegritet
og driftsstabilitet.

## 1. Identifikation af fejl

Fejl kan identificeres gennem:

- GitHub Actions
- Automatiserede tests
- API smoke tests
- Container health checks
- Applikationslogs
- Overvågning af datakvalitet

Ved kritiske fejl stoppes yderligere deployment.

## 2. Application rollback

Identificer en tidligere fungerende commit:

```bash
git log --oneline -10
```

Opret en separat branch fra den fungerende version:

```bash
git switch -c rollback/recovery <commit-id>
```

Kontroller, at applikationsversionen er kompatibel med
den eksisterende databasestruktur.

Byg og start applikationen igen:

```bash
docker compose build backend
docker compose up -d --no-deps backend
```

Kontroller containerstatus og logs:

```bash
docker compose ps
docker compose logs --tail=100 backend
```

Afvikl relevante API smoke tests og kontroller,
at ladesessioner og afregningsdata fortsat er tilgængelige.

## 3. Database backup

Inden ændringer af databasestrukturen bør der oprettes
en backup af PostgreSQL-databasen.

```powershell
New-Item -ItemType Directory -Force -Path backups
docker compose exec database pg_dump -U voltedge_user -d voltedge -Fc -f /tmp/voltedge_backup.dump
docker compose cp database:/tmp/voltedge_backup.dump ./backups/voltedge_backup.dump
```

Backupfiler skal opbevares sikkert og må ikke
committes til GitHub.

## 4. Database rollback

Databasemigrationer administreres gennem Alembic.

Den aktuelle migrationsversion kan identificeres med:

```bash
docker compose exec backend alembic current
```

Migrationshistorikken kan vises med:

```bash
docker compose exec backend alembic history
```

En downgrade må kun gennemføres efter vurdering af
datatab, kompatibilitet og migrationsafhængigheder.

Ved behov for gendannelse fra backup skal denne først
valideres i en separat database.

Eksisterende databasevolumes må ikke slettes som en
del af en almindelig application rollback.

## 5. Begrænsninger

Rollback-proceduren er manuel og endnu ikke afprøvet
i prototypen.

Automatiseret rollback, løbende databasebackup,
point-in-time recovery og disaster recovery er ikke
implementeret.

Disse funktioner anbefales ved produktionsimplementering.
