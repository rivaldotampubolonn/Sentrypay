import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app.ml.data_pipeline import _build_training_sample, load_labels


class LabelParsingTests(unittest.TestCase):
    def test_load_labels_handles_target_wrapper_and_text_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            labels_path = Path(tmp_dir) / "train_fraud_labels.json"
            labels_path.write_text(
                json.dumps(
                    {
                        "target": {
                            "txn-1": "Yes",
                            "txn-2": "No",
                            "txn-3": "fraud",
                            "txn-4": "legit",
                        }
                    }
                ),
                encoding="utf-8",
            )

            labels_df = load_labels(labels_path)
            label_map = dict(zip(labels_df["transaction_id"], labels_df["is_fraud"]))

            self.assertEqual(label_map["txn-1"], 1)
            self.assertEqual(label_map["txn-2"], 0)
            self.assertEqual(label_map["txn-3"], 1)
            self.assertEqual(label_map["txn-4"], 0)

    def test_build_training_sample_keeps_positive_rows(self) -> None:
        rows = []
        for index in range(12):
            rows.append(
                {
                    "transaction_id": f"txn-{index}",
                    "is_fraud": 1 if index in {2, 9} else 0,
                    "amount": 10.0 + index,
                }
            )
        enriched_df = pd.DataFrame(rows)

        sampled_df = _build_training_sample(enriched_df, max_rows=5)

        self.assertLessEqual(len(sampled_df), 5)
        self.assertGreaterEqual(int((sampled_df["is_fraud"] == 1).sum()), 1)


if __name__ == "__main__":
    unittest.main()
