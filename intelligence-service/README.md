# SentryPay Intelligence Service

Real-time fraud detection microservice powered by XGBoost. Part of the SentryPay Nexus platform.

## Features

- **XGBoost fraud classifier** trained on 1,000 labeled transactions (23 enriched features)
- **Heuristic fallback** when no trained model is available
- **Data enrichment pipeline** joining transactions, cards, and user data
- **FastAPI REST API** for real-time fraud inference
- **Face verification endpoint** (OpenCV-based)

## Quick Start

### 1. Build & Run (Docker)

```bash
# From the Sentrypay root directory
docker compose build intelligence-service
docker compose up -d intelligence-service
```

### 2. Run the Full ML Pipeline (Data → Train → Model)

```bash
# Step 1: Run data pipeline (creates EDA + training CSV)
docker compose run --rm intelligence-service python -m app.ml.data_pipeline

# Step 2: Train the model
docker compose run --rm intelligence-service python -u -m app.ml.train_model

# Verify artifacts
ls ./intelligence-service/models/
# Expected: xgboost_fraud_model.json, model_metadata.json, processed/
```

### 3. Verify Label Parsing

```bash
docker compose run --rm intelligence-service python -c "
from app.ml.data_pipeline import load_labels
import pathlib
df = load_labels(pathlib.Path('/datasets/train_fraud_labels.json'))
print(f'rows={len(df)} fraud={int(df[\"is_fraud\"].sum())}')
print(df['is_fraud'].value_counts().to_dict())
"
```

Expected: `fraud` > 0 (currently ~499 fraud labels in the dataset).

### 4. End-to-End Gateway Test

```bash
# Start the full stack
docker compose up -d --build

# Login (username: analyst, password: Analyst@2026!)
TOKEN=$(curl -s -X POST -H "Content-Type: application/json" \
  -d '{"username":"analyst","password":"Analyst@2026!"}' \
  http://localhost:4000/api/auth/login | jq -r '.accessToken')

# Submit a test transaction
curl -s -X POST http://localhost:4000/api/transactions/submit \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d @sample_txn.json

# Check Postgres for the inference result
docker compose exec -T postgres psql -U sentrypay -d sentrypay \
  -c "SELECT id, amount, fraud_probability, is_fraud FROM transactions ORDER BY transaction_ts DESC LIMIT 5;"
```

**PowerShell alternative:**

```powershell
# Login
$body = '{"username":"analyst","password":"Analyst@2026!"}'
$r = Invoke-WebRequest -Uri http://localhost:4000/api/auth/login -Method POST -ContentType 'application/json' -Body $body -UseBasicParsing
$token = ($r.Content | ConvertFrom-Json).accessToken

# Submit transaction
$txn = Get-Content -Raw .\sample_txn.json
Invoke-WebRequest -Uri http://localhost:4000/api/transactions/submit -Method POST -ContentType 'application/json' -Headers @{Authorization="Bearer $token"} -Body $txn -UseBasicParsing
```

## API Endpoints

* **GET**
  * **Path**: `/health`
  * **Auth**: No
  * **Description**: Service health check
* **POST**
  * **Path**: `/v1/inference/fraud`
  * **Auth**: No
  * **Description**: Fraud probability inference
* **POST**
  * **Path**: `/v1/vision/verify-face`
  * **Auth**: No
  * **Description**: Face verification (base64 images)

### POST `/v1/inference/fraud`

**Request:**
```json
{
  "transaction_id": "uuid-string",
  "amount": 2500.0,
  "merchant": "Store Name",
  "mcc": 5732,
  "latitude": -6.2,
  "longitude": 106.8,
  "device_id": "device-001",
  "card_id": "card-001",
  "timestamp": "2026-05-16T12:00:00Z"
}
```

**Response:**
```json
{
  "fraudProbability": 0.7087,
  "isFraud": true,
  "riskReasons": ["large_amount", "model_detected_anomaly"]
}
```

## ML Pipeline Details

### Data Sources

* `transactions_data.csv`: Raw transaction records (~1.2GB)
* `cards_data.csv`: Card metadata (chip, dark web, credit limit)
* `users_data.csv`: User profiles (age, income, credit score, location)
* `train_fraud_labels.json`: Fraud labels keyed by transaction ID (~159MB)

### Feature Engineering (23 features)

* Transaction: `amount`, `mcc`, `hour`, `day_of_week`, `is_chip_used`, `has_errors`
* Device/Card: `device_hash`, `card_hash`, `latitude`, `longitude`
* Card Enriched: `credit_limit`, `card_age_days`, `has_chip`, `card_on_dark_web`
* User Enriched: `current_age`, `per_capita_income`, `credit_score`, `num_credit_cards`
* Engineered: `amount_to_credit_ratio`, `amount_to_income_ratio`, `credit_score_normalized`, `age_group`, `geo_distance`

### Model Configuration

- **Algorithm:** XGBoost (`binary:logistic`)
- **Trees:** 40 estimators, max depth 5
- **Learning rate:** 0.08
- **Class balancing:** `scale_pos_weight` = 4.0 (auto-calculated)
- **Fraud threshold:** 0.65 (configurable via `FRAUD_THRESHOLD`)
- **Training sample:** 1,000 rows (200 fraud / 800 non-fraud, stratified)

## Running Tests

```bash
# Mount tests directory and run
docker compose run --rm \
  -v ${PWD}/intelligence-service/tests:/app/tests \
  intelligence-service python -m unittest discover -v -s /app/tests
```

Expected output: `Ran 9 tests ... OK`

## Environment Variables

* **`APP_ENV`**
  * **Default**: `development`
  * **Description**: Application environment
* **`MODEL_PATH`**
  * **Default**: `./models/xgboost_fraud_model.json`
  * **Description**: Trained model file path
* **`MODEL_METADATA_PATH`**
  * **Default**: `./models/model_metadata.json`
  * **Description**: Model metadata path
* **`PROCESSED_OUTPUT_DIR`**
  * **Default**: `./models/processed`
  * **Description**: Pipeline output directory
* **`FRAUD_THRESHOLD`**
  * **Default**: `0.65`
  * **Description**: Score threshold for fraud flag
* **`DATASET_DIR`**
  * **Default**: `./datasets`
  * **Description**: Raw dataset directory
* **`TRAINING_CHUNK_SIZE`**
  * **Default**: `250000`
  * **Description**: CSV chunk size for pipeline
* **`MAX_TRAINING_ROWS`**
  * **Default**: `1000`
  * **Description**: Max rows for training

## Project Structure

```
intelligence-service/
├── app/
│   ├── core/
│   │   └── config.py          # Settings from environment
│   ├── ml/
│   │   ├── data_pipeline.py   # ETL: load, enrich, EDA
│   │   ├── model_service.py   # Inference service (XGBoost + fallback)
│   │   └── train_model.py     # Training script
│   ├── vision/
│   │   └── face_verification.py
│   ├── main.py                # FastAPI app
│   └── schemas.py             # Pydantic request/response models
├── models/
│   ├── xgboost_fraud_model.json
│   ├── model_metadata.json
│   └── processed/
│       ├── training_features.csv
│       └── eda_summary.json
├── tests/
│   ├── test_data_pipeline.py
│   └── test_model_service.py
├── .env.example
├── Dockerfile
└── requirements.txt
```

## Security Notes

- Secrets (JWT, DB passwords) are configured via environment variables in `docker-compose.yml`
- For production, use Docker secrets or a vault service (e.g., HashiCorp Vault, AWS Secrets Manager)
- The `.env.example` files contain only template values — never commit real secrets
- The demo credentials (`analyst` / `Analyst@2026!`) are for local development only
