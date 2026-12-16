
# Bruger Python 3.12 som fundament for vores container.
FROM python:3.12-slim

# Opdaterer systempakker for at reducere kendte sikkerhedssårbarheder.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Undgår unødvendige cachefiler fra Python.
ENV PYTHONDONTWRITEBYTECODE=1

# Sikrer, at vi kan se vores logs med det samme.
ENV PYTHONUNBUFFERED=1

# Opretter en arbejdsmappe inde i containeren.
WORKDIR /app

# Kopierer listen over vores Python-pakker.
COPY requirements.txt .

# Installerer de nødvendige Python-pakker.
RUN pip install --no-cache-dir -r requirements.txt

# Kopierer vores VoltEdge-backend ind i containeren.
COPY app ./app

# Kopierer Alembics konfiguration og databasemigrationer.
COPY alembic.ini .
COPY migrations ./migrations

# Dokumenterer, hvilken port vores backend bruger.
EXPOSE 8000

# Starter vores FastAPI-backend.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
