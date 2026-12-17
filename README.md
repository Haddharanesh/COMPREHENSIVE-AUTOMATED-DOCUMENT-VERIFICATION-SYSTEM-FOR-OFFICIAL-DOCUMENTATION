# COMPREHENSIVE-AUTOMATED-DOCUMENT-VERIFICATION-SYSTEM-FOR-OFFICIAL-DOCUMENTATION

# DocIntel — AI-Assisted Official Document Analysis

Preliminary AI screening for **Aadhaar**, **PAN**, and **Driving License** images. The system analyses visual anomalies, OCR field consistency, Error Level Analysis (ELA), optional CNN tampering classification, and Random Forest risk scoring.

> **Important:** This product provides **preliminary AI-assisted screening**. It does **not** officially verify government-issued documents, does **not** query UIDAI / NSDL / transport databases, and must not be treated as legal proof of authenticity.

## Stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Recharts, Lucide |
| Backend | FastAPI, Pydantic, SQLAlchemy, OpenCV, Pillow, NumPy |
| OCR | EasyOCR (local) |
| ML | PyTorch CNN + scikit-learn Random Forest |
| Database | MySQL / PostgreSQL / SQLite |

## Project structure

```
frontend/                 Next.js App Router UI
backend/
  app/api/                REST endpoints
  app/image_processing/   Preprocess + ELA
  app/ocr/                EasyOCR extraction
  app/document_analysis/  Visual features + validation
  app/ml/                 CNN + Random Forest + training scripts
  app/reports/            JSON + PDF reports
  datasets/               Place labelled images here
  trained_models/         Saved .pt / .joblib artifacts
```

## Deploy on Dokploy (`analysis.hadcreation.in`)

**Do not use Nixpacks** — this is a monorepo (Next.js + FastAPI), so Nixpacks cannot detect a single language.

### Option A — Application + Dockerfile (recommended for your current app)

1. Open the Dokploy application settings.
2. Change **Build Type** from `Nixpacks` → **`Dockerfile`**.
3. Dockerfile path: `Dockerfile` (repo root).
4. Port: **`3000`**
5. Domain: **`analysis.hadcreation.in`**
6. Add environment variables from `.env.production.example`:
   - `DATABASE_URL`
   - `SECRET_KEY`
   - `ENCRYPTION_KEY`
   - `CORS_ORIGINS=https://analysis.hadcreation.in`
7. Redeploy.

### Option B — Docker Compose application

1. Create a **Docker Compose** app in Dokploy (not a Nixpacks Application).
2. Compose file: `docker-compose.yml`
3. Assign domain to the **frontend** service.
4. Set the same environment variables, then deploy.

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # or use the provided .env

# Optional: bootstrap Random Forest with synthetic labelled features
python -m app.ml.train_risk_classifier --synthetic

uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 2. Frontend

```bash
cd frontend
npm install
copy .env.local.example .env.local
npm run dev
```

UI: [http://localhost:3000](http://localhost:3000)

Register an account, then upload a document from **Upload**.

### 3. Database

Set `DATABASE_URL` in `backend/.env`:

```env
# MySQL
DATABASE_URL=mysql://user:pass@host:3306/document_analysis

# PostgreSQL
# DATABASE_URL=postgresql+psycopg2://docuser:docpass@localhost:5432/doc_analysis

# SQLite (local fallback)
# DATABASE_URL=sqlite:///./storage/app.db
```

Tables are created on API startup (`create_all`). Optional Alembic migrations:

```bash
cd backend
alembic upgrade head
```

## API endpoints

| Method | Path | Description |
| --- | --- | --- |
| POST | `/api/auth/register` | Create user |
| POST | `/api/auth/login` | JWT login |
| POST | `/api/documents/upload` | Upload document (multipart) |
| POST | `/api/documents/analyze` | Run analysis (`?sync=true` for inline) |
| GET | `/api/documents/history` | History |
| GET | `/api/documents/{id}` | Detail |
| GET | `/api/documents/{id}/report` | JSON report |
| GET | `/api/documents/{id}/report/pdf` | PDF report |
| GET | `/api/documents/{id}/image/{kind}` | Private image (`original\|processed\|ela\|back`) |
| DELETE | `/api/documents/{id}` | Delete document + files |
| GET | `/api/dashboard/statistics` | Dashboard stats |
| GET | `/api/health` | Health + model availability |

## Model training

### Random Forest risk classifier

```bash
cd backend
python -m app.ml.train_risk_classifier --synthetic
# or labelled CSV with columns: FEATURE_NAMES... + label
python -m app.ml.train_risk_classifier --dataset datasets/risk_features.csv
```

Artifact: `trained_models/risk_random_forest.joblib`  
Metrics: `trained_models/risk_rf_metrics.json`

If the model file is missing, the API returns **Model Not Available** and a transparent heuristic labelled as non-ML screening (no fake trained confidence).

### CNN tampering classifier

1. Place genuine images in `datasets/genuine/`
2. Place manipulated images in `datasets/manipulated/`
3. Train:

```bash
cd backend
python -m app.ml.train_cnn \
  --genuine-dir datasets/genuine \
  --manipulated-dir datasets/manipulated \
  --epochs 10
```

Artifact: `trained_models/cnn_tampering.pt`  
Metrics (precision/recall/F1/confusion matrix): `trained_models/cnn_metrics.json`

Until trained, CNN responses explicitly say **Model Not Available** with training instructions.

## Security & privacy

- Auth required for all document operations
- Private image endpoints (no public file URLs)
- MIME / magic-byte validation on upload
- Sensitive numbers masked in API responses and reports
- No third-party OCR/AI uploads
- Configurable retention via `DOCUMENT_RETENTION_DAYS`
- Encrypt secrets with strong `SECRET_KEY` / `ENCRYPTION_KEY` in production and serve over HTTPS

## Analysis pipeline

1. Secure upload + signature validation  
2. OpenCV preprocessing (denoise, CLAHE, align, resize)  
3. EasyOCR field extraction (editable in UI)  
4. Font / layout / colour / texture anomaly indicators  
5. Error Level Analysis heatmap  
6. CNN prediction (if model loaded)  
7. Format / date / logical validation  
8. Random Forest (or labelled heuristic fallback) risk class  
9. JSON + PDF report  

Visual scores are **anomaly indicators**, not definitive forgery proof.

## Tests

```bash
cd backend
pytest -q
```

## License

For internal / educational use. Handle identity documents in accordance with applicable privacy law.
