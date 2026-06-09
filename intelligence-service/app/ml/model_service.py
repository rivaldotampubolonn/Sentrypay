from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import xgboost as xgb

from app.core.config import settings
from app.schemas import FraudInferenceRequest, FraudInferenceResponse


class FraudModelService:
    def __init__(self) -> None:
        self.model = xgb.XGBClassifier()
        self.feature_names: list[str] = [
            "amount",
            "mcc",
            "hour",
            "day_of_week",
            "is_chip_used",
            "has_errors",
            "latitude",
            "longitude",
            "device_hash",
            "card_hash"
        ]
        self._is_loaded = False

    def _load_metadata(self) -> None:
        metadata_path = Path(settings.model_metadata_path)
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.feature_names = metadata.get("feature_names", self.feature_names)

    def _ensure_model_loaded(self) -> None:
        if self._is_loaded:
            return

        model_path = Path(settings.model_path)
        if model_path.exists():
            self.model.load_model(str(model_path))
            self._load_metadata()
            self._is_loaded = True

    @staticmethod
    def _stable_hash(value: str) -> int:
        return abs(hash(value)) % 10000

    @staticmethod
    def _extract_time_features(timestamp: str) -> tuple[int, int]:
        try:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            return parsed.hour, parsed.weekday()
        except ValueError:
            return 0, 0

    def _to_feature_vector(self, payload: FraudInferenceRequest) -> np.ndarray:
        timestamp_hour, day_of_week = self._extract_time_features(payload.timestamp)
        # Map 23 features expected by the model with default fallback values
        amount = payload.amount
        feature_map: dict[str, Any] = {
            "amount": amount,
            "mcc": payload.mcc or 0,
            "hour": timestamp_hour,
            "day_of_week": day_of_week,
            "is_chip_used": 0,
            "has_errors": 0,
            "latitude": payload.latitude or 0.0,
            "longitude": payload.longitude or 0.0,
            "device_hash": self._stable_hash(payload.device_id),
            "card_hash": self._stable_hash(payload.card_id),
            # Enriched card features (defaults)
            "credit_limit": 0.0,
            "card_age_days": 0.0,
            "has_chip": 0,
            "card_on_dark_web": 0,
            # Enriched user features (defaults)
            "current_age": 30.0,
            "per_capita_income": 50000.0,
            "credit_score": 600.0,
            "num_credit_cards": 2.0,
            # Engineered features (approximations)
            "amount_to_credit_ratio": amount / 1.0,  # credit_limit unknown
            "amount_to_income_ratio": amount / (50000.0 / 365 + 1),
            "credit_score_normalized": (600 - 300) / (850 - 300),
            "age_group": 1,  # 25-35 bracket
            "geo_distance": 0.0,
        }
        return np.array([[feature_map.get(name, 0) for name in self.feature_names]], dtype=np.float32)

    def predict(self, payload: FraudInferenceRequest) -> FraudInferenceResponse:
        self._ensure_model_loaded()

        if not self._is_loaded:
            heuristic_probability = min(0.99, payload.amount / 4000)
            risk_reasons = ["fallback_heuristic_model"]
            if payload.mcc in {4829, 6011, 6211}:
                heuristic_probability += 0.1
                risk_reasons.append("high_risk_mcc")
            heuristic_probability = min(heuristic_probability, 0.99)
            return FraudInferenceResponse(
                fraud_probability=float(heuristic_probability),
                is_fraud=heuristic_probability >= settings.fraud_threshold,
                risk_reasons=risk_reasons
            )

        features = self._to_feature_vector(payload)
        probability = float(self.model.predict_proba(features)[0, 1])

        risk_reasons = []
        if payload.amount > 1500:
            risk_reasons.append("large_amount")
        if payload.mcc in {4829, 6011, 6211}:
            risk_reasons.append("high_risk_mcc")
        if probability >= settings.fraud_threshold:
            risk_reasons.append("model_detected_anomaly")

        return FraudInferenceResponse(
            fraud_probability=probability,
            is_fraud=probability >= settings.fraud_threshold,
            risk_reasons=risk_reasons or ["normal_behavior"]
        )


fraud_model_service = FraudModelService()
