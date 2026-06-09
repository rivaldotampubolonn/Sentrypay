from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    model_path: str = os.getenv("MODEL_PATH", "./models/xgboost_fraud_model.json")
    model_metadata_path: str = os.getenv("MODEL_METADATA_PATH", "./models/model_metadata.json")
    fraud_threshold: float = float(os.getenv("FRAUD_THRESHOLD", "0.65"))
    dataset_dir: str = os.getenv("DATASET_DIR", "./datasets")
    processed_output_dir: str = os.getenv("PROCESSED_OUTPUT_DIR", "./models/processed")
    training_chunk_size: int = int(os.getenv("TRAINING_CHUNK_SIZE", "250000"))
    max_training_rows: int = int(os.getenv("MAX_TRAINING_ROWS", "1000"))


settings = Settings()
