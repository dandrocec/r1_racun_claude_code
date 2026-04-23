FROM python:3.12-slim

# Sistemske ovisnosti: fonts za ReportLab PDF (UTF-8 podrška)
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Ovisnosti odvojeno od koda radi cache slojeva
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kod aplikacije
COPY . .

# Direktorij za SQLite bazu (montira se kao volume)
RUN mkdir -p /app/data

ENV DB_PATH=/app/data/racun.db \
    FLASK_ENV=production \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# Gunicorn: 2 workera, timeout 120s za PDF generiranje
CMD ["gunicorn", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "app:app"]
