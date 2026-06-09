# Data provenance for Sentrypay

This document explains how the intelligence pipeline consumes datasets and how to verify provenance.

## Dataset Origin

The primary training dataset utilized in this project is sourced from the [Transactions Fraud Datasets](https://www.kaggle.com/datasets/computingvictor/transactions-fraud-datasets) repository on Kaggle.

- Source CSVs (mounted into the intelligence container):
  - `transactions_data.csv`
  - `cards_data.csv`
  - `users_data.csv`
  - `train_fraud_labels.json`

- Where the pipeline reads them:
  - See `intelligence-service/app/ml/data_pipeline.py` which loads files from `/datasets` (container) or `./` (when run locally with proper paths).

- How to verify after running pipeline:
  1. Run pipeline (example):

```powershell
cd C:\CODE\Web\Portofolio\Sentrypay
docker compose -f docker-compose.yml run --rm intelligence-service python -m app.ml.data_pipeline
```

  2. Check produced EDA summary (container path):

```powershell
docker compose -f docker-compose.yml run --rm intelligence-service sh -c 'cat /models/processed/eda_summary.json'
```

  3. `eda_summary.json` contains `data_sources_integrated` with absolute paths used.

- Notes:
  - No script in this repository generates or replaces the original CSVs; the pipeline reads the files you supply (see `eda_summary.json`).
  - For reproducibility, mount your datasets and optionally mount `/models` to host in `docker-compose.yml` so artifacts are persisted.
