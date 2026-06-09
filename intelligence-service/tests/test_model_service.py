import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.ml.model_service import FraudModelService
from app.schemas import FraudInferenceRequest


class ModelServiceFallbackTests(unittest.TestCase):
    """Tests for FraudModelService when no model file is available."""

    def setUp(self) -> None:
        self.service = FraudModelService()
        self.service._is_loaded = False
        # Point to a non-existent model so heuristic fallback is used
        self._patcher = patch("app.ml.model_service.settings", type("S", (), {
            "model_path": "/nonexistent/model.json",
            "model_metadata_path": "/nonexistent/metadata.json",
            "fraud_threshold": 0.65,
        })())
        self._patcher.start()

    def tearDown(self) -> None:
        self._patcher.stop()

    def test_heuristic_fallback_returns_response(self) -> None:
        payload = FraudInferenceRequest(
            transaction_id="txn-001",
            amount=150.0,
            merchant="Coffee Shop",
            mcc=5812,
            device_id="dev-001",
            card_id="card-001",
            timestamp="2026-05-16T12:00:00Z",
        )
        result = self.service.predict(payload)
        self.assertIsNotNone(result.fraud_probability)
        self.assertIn("fallback_heuristic_model", result.risk_reasons)

    def test_high_risk_mcc_adds_reason(self) -> None:
        payload = FraudInferenceRequest(
            transaction_id="txn-002",
            amount=100.0,
            merchant="Wire Transfer",
            mcc=4829,
            device_id="dev-002",
            card_id="card-002",
            timestamp="2026-05-16T12:00:00Z",
        )
        result = self.service.predict(payload)
        self.assertIn("high_risk_mcc", result.risk_reasons)

    def test_large_amount_increases_heuristic_probability(self) -> None:
        """In heuristic mode, larger amounts produce higher fraud probability."""
        payload_small = FraudInferenceRequest(
            transaction_id="txn-003",
            amount=50.0,
            merchant="Store",
            device_id="dev-003",
            card_id="card-003",
            timestamp="2026-05-16T12:00:00Z",
        )
        payload_large = FraudInferenceRequest(
            transaction_id="txn-004",
            amount=3500.0,
            merchant="Store",
            device_id="dev-003",
            card_id="card-003",
            timestamp="2026-05-16T12:00:00Z",
        )
        result_small = self.service.predict(payload_small)
        result_large = self.service.predict(payload_large)
        self.assertGreater(result_large.fraud_probability, result_small.fraud_probability)


class FeatureVectorTests(unittest.TestCase):
    """Tests for feature vector construction."""

    def setUp(self) -> None:
        self.service = FraudModelService()
        # Use the full 23-feature list that the trained model expects
        self.service.feature_names = [
            "amount", "mcc", "hour", "day_of_week", "is_chip_used",
            "has_errors", "latitude", "longitude", "device_hash", "card_hash",
            "credit_limit", "card_age_days", "has_chip", "card_on_dark_web",
            "current_age", "per_capita_income", "credit_score", "num_credit_cards",
            "amount_to_credit_ratio", "amount_to_income_ratio",
            "credit_score_normalized", "age_group", "geo_distance",
        ]

    def test_feature_vector_has_correct_shape(self) -> None:
        payload = FraudInferenceRequest(
            transaction_id="txn-010",
            amount=250.0,
            merchant="TestMerchant",
            mcc=5411,
            latitude=-6.2,
            longitude=106.8,
            device_id="dev-010",
            card_id="card-010",
            timestamp="2026-05-16T14:30:00Z",
        )
        vector = self.service._to_feature_vector(payload)
        self.assertEqual(vector.shape, (1, 23))

    def test_timestamp_features_extracted(self) -> None:
        hour, dow = self.service._extract_time_features("2026-05-16T14:30:00Z")
        self.assertEqual(hour, 14)
        self.assertEqual(dow, 5)  # Saturday

    def test_stable_hash_deterministic(self) -> None:
        h1 = self.service._stable_hash("device-001")
        h2 = self.service._stable_hash("device-001")
        self.assertEqual(h1, h2)
        self.assertGreaterEqual(h1, 0)
        self.assertLess(h1, 10000)


class TrainedModelTests(unittest.TestCase):
    """Tests that verify inference with a real trained model (if available)."""

    def test_model_loads_and_predicts(self) -> None:
        model_path = Path("/models/xgboost_fraud_model.json")
        metadata_path = Path("/models/model_metadata.json")

        if not model_path.exists():
            self.skipTest("No trained model file found — skipping integration test")

        service = FraudModelService()
        payload = FraudInferenceRequest(
            transaction_id="txn-integration-001",
            amount=2500.0,
            merchant="Test Store",
            mcc=5732,
            latitude=-6.2,
            longitude=106.8,
            device_id="dev-int-001",
            card_id="card-int-001",
            timestamp="2026-05-16T02:00:00Z",
        )
        result = service.predict(payload)
        self.assertGreaterEqual(result.fraud_probability, 0.0)
        self.assertLessEqual(result.fraud_probability, 1.0)
        self.assertIsInstance(result.is_fraud, bool)
        self.assertIsInstance(result.risk_reasons, list)


if __name__ == "__main__":
    unittest.main()
