# Breathe ESG — Emissions Data Review Platform

A Django REST + React prototype that ingests enterprise emissions data from three real-world sources (SAP, utility meters, Concur travel), normalizes it, and surfaces a review dashboard for analyst sign-off before audit.

**Live:** [https://your-app.railway.app](https://your-app.railway.app)  
**Login:** `analyst` / `demo1234`

---

## Project Structure

```
breathe-esg/
├── backend/              # Django REST API
│   ├── breathe_esg/      # Django project settings, urls, wsgi
│   ├── tenants/          # Tenant and TenantUser models
│   ├── ingestion/        # DataSource, IngestionRun, file parsers
│   │   └── parsers/
│   │       ├── sap_parser.py      # SAP IDoc flat file / CSV
│   │       ├── utility_parser.py  # Green Button utility CSV
│   │       └── travel_parser.py   # Concur SAE CSV
│   ├── activity/         # ActivityRow, AuditLog, analyst workflow
│   │   └── management/commands/seed_demo.py
│   └── requirements.txt
├── frontend/             # React + Vite
│   └── src/
│       ├── App.jsx       # Auth context, routing, sidebar
│       ├── pages/
│       │   ├── Dashboard.jsx   # Main analyst view with filters + table
│       │   ├── RowDetail.jsx   # Full row view, edit, audit log
│       │   ├── Upload.jsx      # File upload UI
│       │   └── Login.jsx
│       └── index.css
├── docs/
│   ├── MODEL.md          # Data model and design decisions
│   ├── DECISIONS.md      # Every ambiguity resolved
│   ├── TRADEOFFS.md      # Three deliberate omissions
│   └── SOURCES.md        # Research per data source
└── sample_data/
    ├── sap_migo_export_q1.csv
    ├── utility_bills_q1.csv
    └── concur_sae_q1_2024.csv
```

---

## Local Setup

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate   # or venv\Scripts\activate on Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# Opens on http://localhost:5173
```

The Vite dev server proxies `/api/*` to `localhost:8000` automatically.

---

## Deployment (Railway)

1. Create a Railway project with two services: Django (backend) and Vite (frontend)
2. Add a PostgreSQL plugin to the Django service
3. Set environment variables in Railway dashboard:
   ```
   SECRET_KEY=<generate with: python -c "import secrets; print(secrets.token_hex(50))">
   DEBUG=False
   ALLOWED_HOSTS=your-app.up.railway.app
   CORS_ALLOWED_ORIGINS=https://your-frontend.up.railway.app
   ```
4. Railway auto-detects the Procfile:
   ```
   release: python manage.py migrate && python manage.py seed_demo
   web: gunicorn breathe_esg.wsgi --bind 0.0.0.0:$PORT
   ```
5. For the frontend, set `VITE_API_URL` to your backend Railway URL

---

## API Endpoints

```
POST   /api/auth/login/              JWT login
GET    /api/tenants/me/              Current user + tenant

POST   /api/ingestion/upload/        Upload a file (multipart/form-data)
GET    /api/ingestion/runs/          List ingestion runs
GET    /api/ingestion/sources/       List data sources

GET    /api/activity/rows/           List activity rows (with filters)
GET    /api/activity/rows/{id}/      Row detail with audit log
PATCH  /api/activity/rows/{id}/      Edit co2e_kg or analyst_note
POST   /api/activity/rows/{id}/approve/   Approve a row
POST   /api/activity/rows/{id}/flag/      Flag with reason
GET    /api/activity/summary/        Dashboard metrics
```

### Upload endpoint

```bash
curl -X POST http://localhost:8000/api/ingestion/upload/ \
  -H "Authorization: Bearer <token>" \
  -F "file=@sample_data/sap_migo_export_q1.csv" \
  -F "source_type=SAP"
```

Response:
```json
{
  "run_id": "uuid",
  "status": "COMPLETED",
  "rows_created": 10,
  "rows_skipped": 0,
  "errors": 0
}
```

---

## The Three Parsers

### SAP Parser (`sap_parser.py`)
- Handles German headers (MENGE, MEINS, BUDAT, WERKS) and English equivalents
- Parses YYYYMMDD dates (SAP's internal date format)
- Maps SAP unit codes: L→litres, M3→m3, KG→kg, TO→1000kg
- Detects fuel type from material description with keyword matching
- Applies DEFRA 2023 emission factors per fuel type
- Uses plant code lookup (mirrors SAP T001W table)

### Utility Parser (`utility_parser.py`)
- Handles Green Button CSV format
- **Key step:** Prorates billing periods across calendar months by day count
- Supports country-specific grid emission factors (UK, US, IN, DE, AU)
- Handles meter multipliers

### Travel Parser (`travel_parser.py`)
- Handles Concur SAE CSV
- For flights without DISTANCE: computes haversine great-circle from IATA codes
- DEFRA 2023 flight factors: short-haul (0.255), long-haul (0.195), RFI 1.9 for >8000km
- Business class ×2.0, First class ×4.0 vs economy
- Hotels: 20.8 kg CO₂e/night; cars: 0.168 kg CO₂e/km

---

## Interview Defense Notes

**"Why file upload instead of live API for SAP?"**  
Enterprise clients don't give you live SAP access during onboarding. The realistic flow is a sustainability manager exporting from ME2M or MIGO and sharing the file. OData/BAPI requires VPN, firewall exceptions, and Basis team involvement — weeks of procurement.

**"Why prorate utility billing periods?"**  
If a bill runs Feb 15–Mar 14 and you assign it all to February, you overstate Feb emissions by ~50% and understate March. Proration by days is the correct approach. We create two ActivityRow records from one source row, each tagged to the correct calendar period.

**"How do you compute flight distances?"**  
Haversine formula on IATA airport lat/lon coordinates. It's the standard great-circle distance formula. Accurate to ~0.5% for corporate routes, which is well within emission factor uncertainty.

**"Why DEFRA 2023 factors?"**  
DEFRA is the authoritative source for UK GHG reporting. The 2023 edition is current. We store the factor source on every row so auditors can verify exactly which version was used.

**"Why raw_data JSON?"**  
If our normalization has a bug, we can reprocess from the original without re-upload. The raw row is ground truth. It also makes auditor questions trivial — we can show exactly what the source contained.

**"How do you prevent duplicate imports?"**  
`source_row_id` is a unique key per (tenant, source_type). Database-level unique constraint. Re-uploading the same file returns `rows_skipped` count, not errors.
