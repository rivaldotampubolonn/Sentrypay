from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import xgboost as xgb

from app.core.config import settings
from app.ml.data_pipeline import prepare_training_data


def train_and_save_model() -> None:
    print("[train_model] preparing training data...")
    artifacts = prepare_training_data()
    print(f"[train_model] training CSV: {artifacts.training_csv_path}")
    training_df = pd.read_csv(artifacts.training_csv_path)

    if training_df.empty:
        raise ValueError("Prepared training dataset is empty")

    print(f"[train_model] training rows: {len(training_df)}")

    feature_columns = [
        "amount",
        "mcc",
        "hour",
        "day_of_week",
        "is_chip_used",
        "has_errors",
        "latitude",
        "longitude",
        "device_hash",
        "card_hash",
        "credit_limit",
        "card_age_days",
        "has_chip",
        "card_on_dark_web",
        "current_age",
        "per_capita_income",
        "credit_score",
        "num_credit_cards",
        "amount_to_credit_ratio",
        "amount_to_income_ratio",
        "credit_score_normalized",
        "age_group",
        "geo_distance"
    ]

    missing_columns = [column for column in feature_columns + ["is_fraud"] if column not in training_df.columns]
    if missing_columns:
        raise ValueError(f"Prepared dataset missing required columns: {missing_columns}")

    X = training_df[feature_columns].fillna(0)
    y = training_df["is_fraud"].astype(int)

    fraud_count = max(int((y == 1).sum()), 1)
    non_fraud_count = max(int((y == 0).sum()), 1)
    scale_pos_weight = non_fraud_count / fraud_count

    model = xgb.XGBClassifier(
        n_estimators=40,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        objective="binary:logistic",
        eval_metric="aucpr",
        scale_pos_weight=scale_pos_weight,
        random_state=42
    )

    print("[train_model] fitting model...")
    model.fit(X, y)

    model_path = Path(settings.model_path)
    metadata_path = Path(settings.model_metadata_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[train_model] saving model to {model_path}")
    # Save booster directly for load_model compatibility
    model.get_booster().save_model(str(model_path))
    metadata = {
        "feature_names": feature_columns,
        "scale_pos_weight": scale_pos_weight,
        "sample_size": len(training_df),
        "prepared_training_path": str(artifacts.training_csv_path),
        "eda_report_path": str(artifacts.eda_report_path)
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"[train_model] wrote metadata to {metadata_path}")
    print("[train_model] done")


if __name__ == "__main__":
    train_and_save_model()
