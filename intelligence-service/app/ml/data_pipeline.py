from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import settings


@dataclass(frozen=True)
class PreparedArtifacts:
    training_csv_path: Path
    eda_report_path: Path


def _stable_hash(value: str) -> int:
    return abs(hash(value)) % 10000


def _parse_amount(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^0-9\.-]", "", str(value))
    if not cleaned:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _parse_mcc(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    as_text = str(value).strip()
    if not as_text:
        return None
    parsed = pd.to_datetime(as_text, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    # Ensure the returned datetime is timezone-aware (UTC)
    dt = parsed.to_pydatetime()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _chip_to_flag(value: Any) -> int:
    if value is None:
        return 0
    text = str(value).lower()
    if "chip" in text and "swipe" not in text:
        return 1
    return 0


def _error_to_flag(value: Any) -> int:
    if value is None:
        return 0
    text = str(value).strip().lower()
    if text in {"", "none", "nan", "null", "[]"}:
        return 0
    return 1


def _parse_label_value(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)

    if isinstance(value, (int, float)):
        return 1 if float(value) > 0 else 0

    text = str(value).strip().lower()
    if not text:
        return 0

    positive_tokens = {"1", "true", "yes", "y", "fraud", "fraudulent", "positive"}
    negative_tokens = {"0", "false", "no", "n", "legit", "legitimate", "non-fraud", "nonfraud", "negative"}

    if text in positive_tokens or "fraud" in text:
        return 1
    if text in negative_tokens:
        return 0

    try:
        return 1 if float(text) > 0 else 0
    except Exception:
        return 1 if bool(text) else 0


def _extract_label_pairs(raw: Any) -> list[tuple[str, int]]:
    pairs: list[tuple[str, int]] = []

    if isinstance(raw, dict):
        lower_keys = {str(k).lower() for k in raw.keys()}
        id_keys = [k for k in raw.keys() if str(k).lower() in {"id", "transaction_id", "transactionid"}]
        label_keys = [k for k in raw.keys() if str(k).lower() in {"is_fraud", "fraud", "label", "target"}]

        if id_keys and label_keys:
            tx_id = str(raw[id_keys[0]])
            label_value = raw[label_keys[0]]
            label = int(bool(label_value)) if not isinstance(label_value, str) else int(label_value.strip() in {"1", "true", "yes"})
            pairs.append((tx_id, label))
            return pairs

        scalar_values = all(not isinstance(v, (dict, list)) for v in raw.values())
        if scalar_values and len(raw) > 1 and not ({"target", "labels", "data"} & lower_keys):
            for key, value in raw.items():
                pairs.append((str(key), _parse_label_value(value)))
            return pairs

        for nested in raw.values():
            pairs.extend(_extract_label_pairs(nested))
        return pairs

    if isinstance(raw, list):
        for item in raw:
            pairs.extend(_extract_label_pairs(item))

    return pairs


def load_labels(labels_path: Path) -> pd.DataFrame:
    logger = logging.getLogger(__name__)
    labels_raw: Any = json.loads(labels_path.read_text(encoding="utf-8"))

    # Strategy A: direct mapping {transaction_id: label, ...}
    if isinstance(labels_raw, dict):
        # If values are scalars (not nested), treat keys as tx ids
        scalar_values = all(not isinstance(v, (dict, list)) for v in labels_raw.values())
        if scalar_values and len(labels_raw) > 0:
            pairs = [(str(k), _parse_label_value(v)) for k, v in labels_raw.items()]
            labels_df = pd.DataFrame(pairs, columns=["transaction_id", "is_fraud"]) 
            labels_df["transaction_id"] = labels_df["transaction_id"].astype(str)
            labels_df["is_fraud"] = labels_df["is_fraud"].astype(int).clip(lower=0, upper=1)
            labels_df = labels_df.drop_duplicates(subset=["transaction_id"], keep="last")
            logger.info("Loaded %d labels (fraud=%d) using direct-mapping strategy", len(labels_df), int(labels_df["is_fraud"].sum()))
            return labels_df

    # Strategy B: common wrapper keys -> unwrap
    if isinstance(labels_raw, dict):
        for candidate in ("labels", "data", "targets", "target", "items", "rows"):
            if candidate in labels_raw:
                labels_raw = labels_raw[candidate]
                break

    # Fallback: recursive extractor
    pairs = _extract_label_pairs(labels_raw)

    if not pairs:
        raise ValueError("Could not extract transaction labels from train_fraud_labels.json")

    labels_df = pd.DataFrame(pairs, columns=["transaction_id", "is_fraud"])
    labels_df["transaction_id"] = labels_df["transaction_id"].astype(str)
    labels_df["is_fraud"] = labels_df["is_fraud"].astype(int).clip(lower=0, upper=1)
    labels_df = labels_df.drop_duplicates(subset=["transaction_id"], keep="last")
    logger.info("Loaded %d labels (fraud=%d) after recursive extraction", len(labels_df), int(labels_df["is_fraud"].sum()))
    return labels_df


def _build_training_sample(enriched_df: pd.DataFrame, max_rows: int) -> pd.DataFrame:
    if len(enriched_df) <= max_rows:
        return enriched_df.reset_index(drop=True)

    fraud_df = enriched_df[enriched_df["is_fraud"] == 1]
    non_fraud_df = enriched_df[enriched_df["is_fraud"] == 0]

    if fraud_df.empty:
        return enriched_df.iloc[:max_rows].reset_index(drop=True)

    target_fraud_rows = min(len(fraud_df), max(1, max_rows // 5))
    target_non_fraud_rows = max_rows - target_fraud_rows

    fraud_sample = fraud_df.sample(n=target_fraud_rows, random_state=42, replace=False)
    if len(non_fraud_df) > target_non_fraud_rows:
        non_fraud_sample = non_fraud_df.sample(n=target_non_fraud_rows, random_state=42, replace=False)
    else:
        non_fraud_sample = non_fraud_df

    sampled = pd.concat([fraud_sample, non_fraud_sample], ignore_index=True)
    sampled = sampled.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return sampled.iloc[:max_rows].reset_index(drop=True)


def _normalize_chunk(chunk: pd.DataFrame) -> pd.DataFrame:
    # Normalize incoming column names to predictable snake_case keys
    col_map = {}
    for col in chunk.columns:
        norm = re.sub(r"[^0-9a-z]+", "_", str(col).strip().lower()).strip("_")
        col_map[col] = norm
    chunk = chunk.rename(columns=col_map).copy()

    # Provide common alternative mappings for client/card id fields
    if "card_id" not in chunk.columns:
        if "card" in chunk.columns:
            chunk["card_id"] = chunk["card"]
        elif "cardid" in chunk.columns:
            chunk["card_id"] = chunk["cardid"]

    if "client_id" not in chunk.columns:
        if "client" in chunk.columns:
            chunk["client_id"] = chunk["client"]
        elif "clientid" in chunk.columns:
            chunk["client_id"] = chunk["clientid"]

    # Ensure transaction id column exists and is named consistently
    if "id" in chunk.columns and "transaction_id" not in chunk.columns:
        chunk = chunk.rename(columns={"id": "transaction_id"})
    if "transaction_id" not in chunk.columns and "txn_id" in chunk.columns:
        chunk = chunk.rename(columns={"txn_id": "transaction_id"})

    renamed = chunk

    # Normalize join keys to strings so downstream merges do not hit dtype mismatches
    if "card_id" in renamed.columns:
        renamed["card_id"] = renamed["card_id"].astype("string").fillna("")
    if "client_id" in renamed.columns:
        renamed["client_id"] = renamed["client_id"].astype("string").fillna("")

    # Coerce presence of expected columns before parsing
    if "transaction_id" not in renamed.columns:
        renamed["transaction_id"] = renamed.index.astype(str)

    renamed["transaction_id"] = renamed["transaction_id"].astype(str)
    renamed["amount_clean"] = renamed.get("amount", pd.Series(0, index=renamed.index)).apply(_parse_amount)
    renamed["mcc_clean"] = renamed.get("mcc", pd.Series(0, index=renamed.index)).apply(_parse_mcc)

    parsed_dates = renamed.get("date", pd.Series(None, index=renamed.index)).apply(_parse_datetime)
    renamed["hour"] = parsed_dates.apply(lambda dt: dt.hour if dt else 0)
    renamed["day_of_week"] = parsed_dates.apply(lambda dt: dt.weekday() if dt else 0)

    renamed["is_chip_used"] = renamed.get("use_chip", pd.Series(None, index=renamed.index)).apply(_chip_to_flag)
    renamed["has_errors"] = renamed.get("errors", pd.Series(None, index=renamed.index)).apply(_error_to_flag)

    renamed["latitude"] = 0.0
    renamed["longitude"] = 0.0
    renamed["device_hash"] = renamed.get("client_id", pd.Series("", index=renamed.index)).astype(str).apply(_stable_hash)
    renamed["card_hash"] = renamed.get("card_id", pd.Series("", index=renamed.index)).astype(str).apply(_stable_hash)

    # Keep client_id and card_id so joins with reference data work correctly
    prepared = renamed[
        [
            "transaction_id",
            "client_id",
            "card_id",
            "amount_clean",
            "mcc_clean",
            "hour",
            "day_of_week",
            "is_chip_used",
            "has_errors",
            "latitude",
            "longitude",
            "device_hash",
            "card_hash"
        ]
    ].rename(
        columns={
            "amount_clean": "amount",
            "mcc_clean": "mcc"
        }
    )

    prepared = prepared.fillna(0)
    return prepared


def _load_cards_data(dataset_dir: Path) -> pd.DataFrame:
    """Load cards_data.csv and prepare card features."""
    cards_path = dataset_dir / "cards_data.csv"
    if not cards_path.exists():
        return pd.DataFrame()
    
    cards_df = pd.read_csv(cards_path, usecols=["id", "client_id", "card_brand", "has_chip", "credit_limit", "acct_open_date", "card_on_dark_web"], dtype={"id": str, "client_id": str})
    cards_df = cards_df.rename(columns={"id": "card_id"})
    cards_df["card_id"] = cards_df["card_id"].astype("string").fillna("")
    cards_df["client_id"] = cards_df["client_id"].astype("string").fillna("")
    
    # Parse card open date and calculate age
    cards_df["acct_open_date"] = pd.to_datetime(cards_df["acct_open_date"], errors="coerce", utc=True)
    cards_df["card_age_days"] = (datetime.now(timezone.utc) - cards_df["acct_open_date"]).dt.days
    cards_df["card_age_days"] = cards_df["card_age_days"].fillna(0).clip(lower=0)
    
    cards_df["has_chip"] = cards_df["has_chip"].astype(str).apply(lambda x: 1 if str(x).lower() in {"true", "yes", "1"} else 0)
    cards_df["card_on_dark_web"] = cards_df["card_on_dark_web"].astype(str).apply(lambda x: 1 if str(x).lower() in {"true", "yes", "1"} else 0)
    cards_df["credit_limit"] = pd.to_numeric(cards_df["credit_limit"], errors="coerce").fillna(0)
    
    return cards_df[["card_id", "client_id", "credit_limit", "card_age_days", "has_chip", "card_on_dark_web"]]


def _load_users_data(dataset_dir: Path) -> pd.DataFrame:
    """Load users_data.csv and prepare user features."""
    users_path = dataset_dir / "users_data.csv"
    if not users_path.exists():
        return pd.DataFrame()
    
    users_df = pd.read_csv(users_path, usecols=["id", "current_age", "latitude", "longitude", "per_capita_income", "credit_score", "num_credit_cards"], dtype={"id": str})
    users_df = users_df.rename(columns={"id": "client_id"})
    users_df["client_id"] = users_df["client_id"].astype("string").fillna("")
    
    users_df["current_age"] = pd.to_numeric(users_df["current_age"], errors="coerce").fillna(30)
    users_df["user_home_latitude"] = pd.to_numeric(users_df["latitude"], errors="coerce").fillna(0)
    users_df["user_home_longitude"] = pd.to_numeric(users_df["longitude"], errors="coerce").fillna(0)
    users_df["per_capita_income"] = pd.to_numeric(users_df["per_capita_income"], errors="coerce").fillna(50000)
    users_df["credit_score"] = pd.to_numeric(users_df["credit_score"], errors="coerce").fillna(600)
    users_df["num_credit_cards"] = pd.to_numeric(users_df["num_credit_cards"], errors="coerce").fillna(2)
    
    return users_df[["client_id", "current_age", "user_home_latitude", "user_home_longitude", "per_capita_income", "credit_score", "num_credit_cards"]]


def _enrich_transaction_features(transactions: pd.DataFrame, cards: pd.DataFrame, users: pd.DataFrame) -> pd.DataFrame:
    """Enrich transaction features with card and user context."""
    enriched = transactions.copy()
    if "card_id" in enriched.columns:
        enriched["card_id"] = enriched["card_id"].astype("string").fillna("")
    if "client_id" in enriched.columns:
        enriched["client_id"] = enriched["client_id"].astype("string").fillna("")
    
    # Join with cards
    if not cards.empty:
        cards = cards.copy()
        cards["card_id"] = cards["card_id"].astype("string").fillna("")
        cards["client_id"] = cards["client_id"].astype("string").fillna("")
        enriched = enriched.merge(cards, on=["card_id", "client_id"], how="left")
    else:
        enriched["credit_limit"] = 0.0
        enriched["card_age_days"] = 0.0
        enriched["has_chip"] = 0
        enriched["card_on_dark_web"] = 0
    
    # Join with users
    if not users.empty:
        users = users.copy()
        users["client_id"] = users["client_id"].astype("string").fillna("")
        enriched = enriched.merge(users, on="client_id", how="left")
    else:
        enriched["current_age"] = 30.0
        enriched["user_home_latitude"] = 0.0
        enriched["user_home_longitude"] = 0.0
        enriched["per_capita_income"] = 50000.0
        enriched["credit_score"] = 600.0
        enriched["num_credit_cards"] = 2.0
    
    # Calculate new engineered features
    enriched["amount_to_credit_ratio"] = enriched["amount"] / (enriched["credit_limit"] + 1)
    enriched["amount_to_income_ratio"] = enriched["amount"] / (enriched["per_capita_income"] / 365 + 1)  # Daily income
    enriched["credit_score_normalized"] = (enriched["credit_score"] - 300) / (850 - 300)  # Normalize to 0-1
    enriched["age_group"] = pd.cut(enriched["current_age"], bins=[0, 25, 35, 50, 65, 150], labels=[0, 1, 2, 3, 4]).astype(int)
    
    # Geolocation: compute distance from user home to transaction (simplified euclidean)
    if "user_home_latitude" not in enriched.columns:
        enriched["user_home_latitude"] = 0.0
    if "user_home_longitude" not in enriched.columns:
        enriched["user_home_longitude"] = 0.0
    if "latitude" not in enriched.columns:
        enriched["latitude"] = 0.0
    if "longitude" not in enriched.columns:
        enriched["longitude"] = 0.0

    enriched["geo_distance"] = (
        ((enriched["latitude"] - enriched["user_home_latitude"]) ** 2 +
         (enriched["longitude"] - enriched["user_home_longitude"]) ** 2) ** 0.5
    )
    enriched["geo_distance"] = enriched["geo_distance"].fillna(0).clip(upper=100)  # Cap at 100 degrees
    
    # Fill any remaining NaN values
    enriched = enriched.fillna(0)
    
    return enriched


def prepare_training_data() -> PreparedArtifacts:
    """Load all data sources, enrich features, and prepare for training."""
    dataset_dir = Path(settings.dataset_dir)
    transactions_path = dataset_dir / "transactions_data.csv"
    labels_path = dataset_dir / "train_fraud_labels.json"

    if not transactions_path.exists() or not labels_path.exists():
        raise FileNotFoundError("Training datasets are missing from DATASET_DIR")

    # Load reference data
    labels_df = load_labels(labels_path)
    cards_df = _load_cards_data(dataset_dir)
    users_df = _load_users_data(dataset_dir)

    output_root = Path(settings.processed_output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    training_csv_path = output_root / "training_features.csv"
    eda_report_path = output_root / "eda_summary.json"
    
    if training_csv_path.exists():
        training_csv_path.unlink()

    total_rows = 0
    matched_rows = 0
    chunk_size = settings.training_chunk_size
    max_rows = settings.max_training_rows

    read_columns = ["id", "date", "client_id", "card_id", "amount", "use_chip", "mcc", "errors"]
    all_enriched_rows = []

    for chunk in pd.read_csv(transactions_path, usecols=read_columns, chunksize=chunk_size):
        total_rows += len(chunk)
        normalized = _normalize_chunk(chunk)
        joined = normalized.merge(labels_df, on="transaction_id", how="inner")
        
        if joined.empty:
            continue
        
        # Enrich with card and user features
        enriched = _enrich_transaction_features(joined, cards_df, users_df)
        all_enriched_rows.append(enriched)
        matched_rows += len(enriched)

        if matched_rows >= max_rows:
            break

    if matched_rows == 0:
        raise ValueError("No labeled rows found after joining transactions and labels")
    
    # Concatenate all matched rows for EDA, then build a balanced training sample.
    full_enriched_df = pd.concat(all_enriched_rows, ignore_index=True)
    training_df = _build_training_sample(full_enriched_df, max_rows)
    training_df.to_csv(training_csv_path, index=False)

    # Generate comprehensive EDA report from the full matched set.
    fraud_count = int((full_enriched_df["is_fraud"] == 1).sum())
    non_fraud_count = int((full_enriched_df["is_fraud"] == 0).sum())
    fraud_rate = fraud_count / len(full_enriched_df) if len(full_enriched_df) > 0 else 0
    training_sample_fraud_count = int((training_df["is_fraud"] == 1).sum())
    training_sample_non_fraud_count = int((training_df["is_fraud"] == 0).sum())
    
    # Top features used in training
    feature_columns = [
        "amount", "mcc", "hour", "day_of_week", "is_chip_used", "has_errors",
        "device_hash", "card_hash", "credit_limit", "card_age_days", "has_chip",
        "card_on_dark_web", "current_age", "per_capita_income", "credit_score",
        "num_credit_cards", "amount_to_credit_ratio", "amount_to_income_ratio",
        "credit_score_normalized", "age_group", "geo_distance"
    ]
    
    report = {
        "data_sources_integrated": {
            "transactions_data": str(transactions_path),
            "cards_data": str(dataset_dir / "cards_data.csv"),
            "users_data": str(dataset_dir / "users_data.csv"),
            "train_fraud_labels": str(labels_path)
        },
        "transactions_scanned": total_rows,
        "labeled_rows_used": matched_rows,
        "fraud_samples": fraud_count,
        "non_fraud_samples": non_fraud_count,
        "training_sample_fraud_samples": training_sample_fraud_count,
        "training_sample_non_fraud_samples": training_sample_non_fraud_count,
        "fraud_rate_percent": round(fraud_rate * 100, 2),
        "feature_count": len(feature_columns),
        "feature_names": feature_columns,
        "output_training_csv": str(training_csv_path),
        "generated_at_utc": datetime.now(timezone.utc).isoformat()
    }
    eda_report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return PreparedArtifacts(training_csv_path=training_csv_path, eda_report_path=eda_report_path)


if __name__ == "__main__":
    artifacts = prepare_training_data()
    print(f"Prepared training file: {artifacts.training_csv_path}")
    print(f"EDA summary: {artifacts.eda_report_path}")
