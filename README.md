# 🌦 WeatherPulse — Real-Time Weather Data Engineering Pipeline

> **Production-style ETL pipeline** that fetches live weather data from OpenWeather API, stores it in PostgreSQL, and visualises analytics in a modern Streamlit dashboard.
> Built for Kottayam, Kerala — designed to impress.

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     WEATHER PIPELINE ARCHITECTURE               │
└─────────────────────────────────────────────────────────────────┘

  ┌────────────────┐
  │  OpenWeather   │  ← Real-time REST API (current weather)
  │      API       │
  └───────┬────────┘
          │  HTTP GET (retry + timeout)
          ▼
  ┌────────────────┐
  │   EXTRACT      │  src/extract.py
  │                │  • Fetch with exponential-backoff retries
  │  data/raw/     │  • Save timestamped JSON (data lake style)
  │  *.json        │  • Full logging
  └───────┬────────┘
          │  Raw dict payload
          ▼
  ┌────────────────┐
  │   TRANSFORM    │  src/transform.py
  │                │  • Parse & type-cast all fields
  │  pandas        │  • Derive temperature_f, weather_category
  │  DataFrame     │  • Attach date / hour / UTC timestamp
  └───────┬────────┘
          │  Typed DataFrame
          ▼
  ┌────────────────┐
  │   VALIDATE     │  src/validate.py
  │                │  • Schema enforcement
  │  Quality       │  • Null checks
  │  Gates         │  • Temperature range (-20 – 60 °C)
  │                │  • Duplicate timestamp prevention
  └───────┬────────┘
          │  Validated DataFrame
          ▼
  ┌────────────────┐
  │     LOAD       │  src/load.py
  │                │  • SQLAlchemy → PostgreSQL
  │  weather_fact  │  • Auto-creates table + views on first run
  │  table         │  • Idempotent (UNIQUE constraint on timestamp)
  └───────┬────────┘
          │
          ▼
  ┌────────────────┐
  │   PostgreSQL   │  weather_fact table
  │   Database     │  vw_daily_avg_temperature view
  │                │  vw_hottest_days view
  └───────┬────────┘
          │
          ▼
  ┌────────────────┐
  │  Streamlit     │  dashboard/app.py
  │  Dashboard     │  • KPI cards · Trend charts · Pie chart
  │  :8501         │  • Date range filter · Raw data explorer
  └────────────────┘
```

---

## 📂 Project Structure

```
weather_pipeline/
│
├── src/
│   ├── config.py       # Centralised env/settings loader + logger factory
│   ├── extract.py      # API fetch with retries, raw JSON persistence
│   ├── transform.py    # Raw → typed pandas DataFrame
│   ├── validate.py     # Quality gates (nulls, ranges, duplicates)
│   ├── load.py         # SQLAlchemy → PostgreSQL loader + DDL
│   └── main.py         # Orchestrator (single-run or --loop mode)
│
├── dashboard/
│   └── app.py          # Streamlit analytics dashboard (custom CSS)
│
├── data/
│   └── raw/            # Timestamped raw JSON files (data lake)
│
├── logs/
│   └── pipeline.log    # Rotating pipeline log
│
├── .env                # Environment configuration (git-ignored)
├── requirements.txt    # Python dependencies
├── Dockerfile          # Slim Python image
├── docker-compose.yml  # Full stack: PostgreSQL + Pipeline + Dashboard
└── README.md
```

---

## ⚙️ Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Extraction | `requests` | HTTP calls to OpenWeather API |
| Transformation | `pandas` | Data wrangling & enrichment |
| Validation | Pure Python | Quality gates |
| Loading | `SQLAlchemy` + `psycopg2` | PostgreSQL ORM / driver |
| Configuration | `python-dotenv` | Environment management |
| Observability | `logging` | Structured log output |
| Dashboard | `Streamlit` + `Plotly` | Interactive analytics UI |
| Database | `PostgreSQL 15` | Analytical data store |
| Containerisation | `Docker` + `docker-compose` | Reproducible deployment |

---

## 🚀 Setup & Run

### Prerequisites
- Python 3.11+
- PostgreSQL (local or Docker)
- [OpenWeather API key](https://openweathermap.org/api) (free tier works)

---

### 1 — Configure environment

Open the existing `.env` file in the project root and set your credentials:

```env
OPENWEATHER_API_KEY=<your_key_here>
DB_HOST=localhost
DB_PORT=5432
DB_NAME=weather_db
DB_USER=weather_user
DB_PASSWORD=weather_pass
```

---

### 2 — Install dependencies

**Mac/Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell or CMD):**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

---

### 3 — Run the ETL pipeline (single cycle)

Make sure you are in the project root, then run:
```bash
python src/main.py
```

Output:
```
2024-01-15 14:30:00 | INFO     | pipeline.main | ============================================================
2024-01-15 14:30:00 | INFO     | pipeline.main | Pipeline run started at 2024-01-15 14:30:00 UTC
2024-01-15 14:30:00 | INFO     | extract       | Fetching weather data for Kottayam, IN
2024-01-15 14:30:01 | INFO     | extract       | Raw payload saved → data/raw/weather_kottayam_20240115T143001Z.json
2024-01-15 14:30:01 | INFO     | transform     | Transformation complete – temp=29.4°C, humidity=82%, category=Cloudy
2024-01-15 14:30:01 | INFO     | validate      | All validation checks passed ✓
2024-01-15 14:30:01 | INFO     | load          | ✓ 1 row(s) inserted successfully.
2024-01-15 14:30:01 | INFO     | pipeline.main | [ DONE ] Pipeline completed in 1.23s | 1 row(s) loaded.
```

---

### 4 — Run continuously (every 10 min)

```bash
python src/main.py --loop
```

---

### 5 — Launch the dashboard

```bash
streamlit run dashboard/app.py
```

Open **http://localhost:8501** in your browser.

---

## 🐳 Docker

### Quick start (recommended)

```bash
# Build and start all services (PostgreSQL + Pipeline + Dashboard)
docker-compose up --build

# Run in background
docker-compose up -d --build

# View pipeline logs
docker-compose logs -f pipeline

# Run pipeline in continuous loop mode
docker-compose --profile loop up pipeline_loop
```

### Access
| Service | URL |
|---|---|
| Streamlit Dashboard | http://localhost:8501 |
| PostgreSQL | localhost:5432 |

### Individual Docker commands

```bash
# Build image
docker build -t weather-pipeline .

# Run single pipeline cycle
docker run --env-file .env -e DB_HOST=<host> weather-pipeline

# Run dashboard only
docker run --env-file .env -e DB_HOST=<host> \
  -p 8501:8501 weather-pipeline \
  streamlit run dashboard/app.py --server.port=8501 --server.address=0.0.0.0
```

---

## 🗄️ Database Schema

```sql
-- Main fact table
CREATE TABLE weather_fact (
    id                  SERIAL PRIMARY KEY,
    city                VARCHAR(100),
    country             VARCHAR(10),
    temperature_c       NUMERIC(6,2),
    temperature_f       NUMERIC(6,2),
    feels_like_c        NUMERIC(6,2),
    humidity            NUMERIC(5,2),
    pressure            NUMERIC(7,2),
    wind_speed          NUMERIC(6,2),
    wind_deg            NUMERIC(6,2),
    weather_main        VARCHAR(50),
    weather_description VARCHAR(150),
    weather_category    VARCHAR(50),
    visibility          NUMERIC(10,2),
    cloudiness          NUMERIC(5,2),
    date                DATE,
    hour                SMALLINT,
    timestamp           TIMESTAMP UNIQUE,
    ingested_at         TIMESTAMP DEFAULT NOW()
);

-- Bonus analytical views
CREATE VIEW vw_daily_avg_temperature ...
CREATE VIEW vw_hottest_days ...
```

---

## 📊 Dashboard Features

| Feature | Description |
|---|---|
| 🎨 Custom CSS | Dark cinematic theme, Syne + DM Sans fonts |
| 📊 KPI Cards | Temperature, Humidity, Wind, Pressure, Cloudiness |
| 📈 Trend Charts | Temperature line, Humidity bars, Wind speed, Pressure area |
| 🥧 Category Pie | Weather category distribution (donut chart) |
| 🗺 Summary Card | Latest reading with all metrics |
| 📅 Date Filter | Sidebar date range picker |
| 📋 Raw Explorer | Sortable data table + CSV download |
| 🔥 Bonus Analytics | Daily averages chart, hottest days table |
| 🔄 Live Refresh | Sidebar refresh button with 5-min cache |

---

## 🧠 Pipeline Data Flow

```
OpenWeather JSON
    │
    ├── city, name, country (sys.country)
    ├── main.temp          → temperature_c (°C), temperature_f (°F)
    ├── main.feels_like    → feels_like_c
    ├── main.humidity      → humidity (%)
    ├── main.pressure      → pressure (hPa)
    ├── wind.speed         → wind_speed (m/s)
    ├── wind.deg           → wind_deg (°)
    ├── weather[0].main    → weather_main → weather_category
    ├── weather[0].desc    → weather_description
    ├── visibility         → visibility (m)
    ├── clouds.all         → cloudiness (%)
    └── dt (Unix)          → timestamp, date, hour
```

---

## 📁 Raw Data Lake

Each pipeline run saves a timestamped JSON snapshot:

```
data/raw/
├── weather_kottayam_20240115T120000Z.json
├── weather_kottayam_20240115T130000Z.json
└── weather_kottayam_20240115T140000Z.json
```

This acts as an immutable raw layer — you can replay/re-process historical data at any time.

---

## 📝 Logging

All pipeline stages log to both console and `logs/pipeline.log`:

```
2024-01-15 14:30:00 | INFO     | extract       | Fetching weather data for Kottayam, IN
2024-01-15 14:30:01 | INFO     | transform     | Transformation complete – temp=29.4°C
2024-01-15 14:30:01 | INFO     | validate      | All validation checks passed ✓
2024-01-15 14:30:01 | INFO     | load          | ✓ 1 row(s) inserted successfully.
```

---

## 🎯 Resume Description

> **Weather Data Engineering Pipeline** — End-to-end ETL system built with Python 3.11, PostgreSQL, SQLAlchemy, and Streamlit. Extracts real-time weather data from OpenWeather API with retry mechanisms and timeout handling, stores raw JSON in a data lake structure, transforms and validates records through schema enforcement and range checks, then loads clean data into PostgreSQL. Features a production-grade Streamlit analytics dashboard with custom CSS theming, KPI cards, interactive Plotly charts, and date-range filtering. Fully Dockerized with docker-compose orchestration for PostgreSQL, pipeline, and dashboard services. Implements clean architecture principles with modular layers (Extract → Transform → Validate → Load), structured logging, and idempotent database operations.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit changes: `git commit -m 'Add your feature'`
4. Push: `git push origin feature/your-feature`
5. Open a Pull Request

---

## 📄 License

MIT License — free to use for personal and commercial projects.
