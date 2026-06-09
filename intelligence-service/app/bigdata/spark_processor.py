"""
SentryPay-Nexus — Big Data Batch Processor (PySpark)
====================================================

Multi-stage batch analytics pipeline that processes historical
transaction data to detect fraud patterns at scale.

Demonstrates Big Data concepts:
  - Multi-stage DAG (Extract → Transform → Analyze → Persist)
  - Window functions for time-series anomaly detection
  - Partitioning and distributed aggregation
  - Parquet output (columnar, compressed, production-grade)
  - Statistical profiling and velocity-based anomaly flagging

Usage:
    pip install pyspark
    python -m app.bigdata.spark_processor
    python -m app.bigdata.spark_processor --input /path/to/csv --output /path/to/results
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

try:
    from pyspark.sql import SparkSession, DataFrame
    from pyspark.sql import functions as F
    from pyspark.sql.window import Window
    from pyspark.sql.types import (
        StructType, StructField, StringType, DoubleType,
        IntegerType, TimestampType, BooleanType,
    )
except ModuleNotFoundError as error:
    raise ModuleNotFoundError(
        "PySpark is required. Install with: pip install pyspark\n"
        "Or use: pip install -r requirements-spark.txt"
    ) from error


# ---------------------------------------------------------------------------
# Schema Definition
# ---------------------------------------------------------------------------
TRANSACTION_SCHEMA = StructType([
    StructField("id", StringType(), nullable=False),
    StructField("date", StringType(), nullable=True),
    StructField("client_id", StringType(), nullable=True),
    StructField("card_id", StringType(), nullable=True),
    StructField("amount", StringType(), nullable=True),
    StructField("use_chip", StringType(), nullable=True),
    StructField("merchant_city", StringType(), nullable=True),
    StructField("merchant_state", StringType(), nullable=True),
    StructField("mcc", StringType(), nullable=True),
    StructField("errors", StringType(), nullable=True),
])


# ---------------------------------------------------------------------------
# Stage 1: Extract & Clean
# ---------------------------------------------------------------------------
def stage_extract_and_clean(spark: SparkSession, input_path: str) -> DataFrame:
    """
    Stage 1 — Read raw CSV and perform data cleansing.
    
    Handles: type casting, null handling, currency symbol stripping,
    timestamp parsing. This mirrors real-world ETL where raw data
    is messy and needs standardization before analytics.
    """
    print("\n" + "=" * 60)
    print("STAGE 1: Extract & Clean")
    print("=" * 60)

    raw_df = (
        spark.read
        .option("header", True)
        .option("inferSchema", False)
        .schema(TRANSACTION_SCHEMA)
        .csv(input_path)
    )

    print(f"  Raw records loaded: {raw_df.count():,}")

    # Clean amount: strip '$' and cast to double
    cleaned_df = (
        raw_df
        .withColumn("amount_clean",
            F.regexp_replace(F.col("amount"), r"[^0-9.\-]", "").cast(DoubleType())
        )
        .withColumn("mcc_clean", F.col("mcc").cast(IntegerType()))
        .withColumn("transaction_ts",
            F.to_timestamp(F.col("date"), "yyyy-MM-dd'T'HH:mm:ss")
        )
        .withColumn("has_error",
            F.when(
                (F.col("errors").isNull()) | 
                (F.trim(F.col("errors")) == "") |
                (F.trim(F.lower(F.col("errors"))).isin("none", "nan", "[]")),
                F.lit(False)
            ).otherwise(F.lit(True))
        )
        .withColumn("use_chip_flag",
            F.when(F.lower(F.col("use_chip")).contains("chip"), F.lit(1))
            .otherwise(F.lit(0))
        )
        .filter(F.col("amount_clean").isNotNull())
        .filter(F.col("amount_clean") > 0)
        .select(
            F.col("id").alias("transaction_id"),
            F.col("client_id"),
            F.col("card_id"),
            F.col("amount_clean").alias("amount"),
            F.col("mcc_clean").alias("mcc"),
            F.col("transaction_ts"),
            F.col("has_error"),
            F.col("use_chip_flag"),
        )
    )

    valid_count = cleaned_df.count()
    print(f"  Cleaned records: {valid_count:,}")
    print(f"  Dropped (invalid): {raw_df.count() - valid_count:,}")

    return cleaned_df


# ---------------------------------------------------------------------------
# Stage 2: Window-Based Feature Engineering
# ---------------------------------------------------------------------------
def stage_window_features(df: DataFrame) -> DataFrame:
    """
    Stage 2 — Apply window functions for time-series feature engineering.
    
    Demonstrates core Big Data concepts:
      - Partitioning by card_id for parallel per-card analysis
      - Window frames for rolling statistics
      - Lag functions for velocity detection
      - Running aggregates without full data shuffle
    """
    print("\n" + "=" * 60)
    print("STAGE 2: Window-Based Feature Engineering")
    print("=" * 60)

    # Window: per card, ordered by time
    card_window = Window.partitionBy("card_id").orderBy("transaction_ts")

    # Rolling window: last 10 transactions per card
    rolling_window = (
        Window.partitionBy("card_id")
        .orderBy("transaction_ts")
        .rowsBetween(-9, 0)
    )

    enriched_df = (
        df
        # Transaction sequence number per card
        .withColumn("txn_seq", F.row_number().over(card_window))

        # Previous transaction amount (for velocity detection)
        .withColumn("prev_amount", F.lag("amount", 1).over(card_window))

        # Time since previous transaction (seconds)
        .withColumn("prev_ts", F.lag("transaction_ts", 1).over(card_window))
        .withColumn("time_since_prev_sec",
            F.when(F.col("prev_ts").isNotNull(),
                F.unix_timestamp("transaction_ts") - F.unix_timestamp("prev_ts")
            ).otherwise(F.lit(None))
        )

        # Rolling statistics (last 10 transactions per card)
        .withColumn("rolling_avg_amount", F.avg("amount").over(rolling_window))
        .withColumn("rolling_std_amount", F.stddev("amount").over(rolling_window))
        .withColumn("rolling_max_amount", F.max("amount").over(rolling_window))
        .withColumn("rolling_txn_count", F.count("*").over(rolling_window))

        # Amount deviation from rolling average (z-score approximation)
        .withColumn("amount_zscore",
            F.when(
                (F.col("rolling_std_amount").isNotNull()) & 
                (F.col("rolling_std_amount") > 0),
                (F.col("amount") - F.col("rolling_avg_amount")) / F.col("rolling_std_amount")
            ).otherwise(F.lit(0.0))
        )

        # Amount jump ratio (current vs previous)
        .withColumn("amount_jump_ratio",
            F.when(
                (F.col("prev_amount").isNotNull()) & (F.col("prev_amount") > 0),
                F.col("amount") / F.col("prev_amount")
            ).otherwise(F.lit(1.0))
        )

        # Drop intermediate columns
        .drop("prev_ts")
    )

    print(f"  Features added: txn_seq, prev_amount, time_since_prev_sec,")
    print(f"    rolling_avg/std/max_amount, rolling_txn_count,")
    print(f"    amount_zscore, amount_jump_ratio")
    print(f"  Total records: {enriched_df.count():,}")

    return enriched_df


# ---------------------------------------------------------------------------
# Stage 3: Anomaly Flagging
# ---------------------------------------------------------------------------
def stage_anomaly_flagging(df: DataFrame) -> DataFrame:
    """
    Stage 3 — Rule-based anomaly detection using engineered features.
    
    Flags suspicious transactions based on multiple signals:
      - Statistical outliers (z-score > 2.5)
      - Rapid successive transactions (< 60 seconds apart)
      - Unusually large amount jumps (> 5x previous)
      - High-risk MCC codes (wire transfer, crypto, ATM)
      - Transaction errors present
    """
    print("\n" + "=" * 60)
    print("STAGE 3: Anomaly Flagging")
    print("=" * 60)

    HIGH_RISK_MCCS = [4829, 6011, 6211]  # Wire, ATM, Securities

    flagged_df = (
        df
        # Individual anomaly flags
        .withColumn("flag_amount_outlier",
            F.when(F.abs(F.col("amount_zscore")) > 2.5, F.lit(True))
            .otherwise(F.lit(False))
        )
        .withColumn("flag_rapid_succession",
            F.when(
                (F.col("time_since_prev_sec").isNotNull()) &
                (F.col("time_since_prev_sec") < 60),
                F.lit(True)
            ).otherwise(F.lit(False))
        )
        .withColumn("flag_amount_spike",
            F.when(F.col("amount_jump_ratio") > 5.0, F.lit(True))
            .otherwise(F.lit(False))
        )
        .withColumn("flag_high_risk_mcc",
            F.when(F.col("mcc").isin(HIGH_RISK_MCCS), F.lit(True))
            .otherwise(F.lit(False))
        )
        .withColumn("flag_has_error",
            F.col("has_error")
        )
        # Combined anomaly score (count of triggered flags)
        .withColumn("anomaly_score",
            F.col("flag_amount_outlier").cast(IntegerType()) +
            F.col("flag_rapid_succession").cast(IntegerType()) +
            F.col("flag_amount_spike").cast(IntegerType()) +
            F.col("flag_high_risk_mcc").cast(IntegerType()) +
            F.col("flag_has_error").cast(IntegerType())
        )
        .withColumn("is_anomaly",
            F.when(F.col("anomaly_score") >= 2, F.lit(True))
            .otherwise(F.lit(False))
        )
    )

    total = flagged_df.count()
    anomalies = flagged_df.filter(F.col("is_anomaly")).count()
    print(f"  Total transactions: {total:,}")
    print(f"  Anomalies flagged: {anomalies:,} ({anomalies/max(total,1)*100:.2f}%)")
    print(f"  Flag breakdown:")

    for flag_col in ["flag_amount_outlier", "flag_rapid_succession",
                      "flag_amount_spike", "flag_high_risk_mcc", "flag_has_error"]:
        cnt = flagged_df.filter(F.col(flag_col)).count()
        print(f"    {flag_col}: {cnt:,}")

    return flagged_df


# ---------------------------------------------------------------------------
# Stage 4: Aggregation & Profiling
# ---------------------------------------------------------------------------
def stage_card_profiling(df: DataFrame) -> DataFrame:
    """
    Stage 4 — Per-card behavioral profiling via distributed aggregation.
    
    Creates a risk profile per card by aggregating all transaction
    features, useful for downstream batch scoring and reporting.
    """
    print("\n" + "=" * 60)
    print("STAGE 4: Card-Level Risk Profiling")
    print("=" * 60)

    profile_df = (
        df.groupBy("card_id")
        .agg(
            F.count("*").alias("total_transactions"),
            F.sum("amount").alias("total_spend"),
            F.avg("amount").alias("avg_transaction_amount"),
            F.stddev("amount").alias("std_transaction_amount"),
            F.max("amount").alias("max_transaction_amount"),
            F.min("amount").alias("min_transaction_amount"),
            F.countDistinct("mcc").alias("unique_merchants_types"),
            F.sum(F.col("is_anomaly").cast(IntegerType())).alias("anomaly_count"),
            F.sum(F.col("flag_amount_outlier").cast(IntegerType())).alias("outlier_count"),
            F.sum(F.col("flag_rapid_succession").cast(IntegerType())).alias("rapid_txn_count"),
            F.sum(F.col("flag_high_risk_mcc").cast(IntegerType())).alias("high_risk_mcc_count"),
            F.sum(F.col("has_error").cast(IntegerType())).alias("error_count"),
            F.min("transaction_ts").alias("first_transaction"),
            F.max("transaction_ts").alias("last_transaction"),
        )
        .withColumn("anomaly_rate",
            F.round(F.col("anomaly_count") / F.col("total_transactions"), 4)
        )
        .withColumn("risk_tier",
            F.when(F.col("anomaly_rate") > 0.20, F.lit("CRITICAL"))
            .when(F.col("anomaly_rate") > 0.10, F.lit("HIGH"))
            .when(F.col("anomaly_rate") > 0.05, F.lit("MEDIUM"))
            .otherwise(F.lit("LOW"))
        )
        .orderBy(F.col("anomaly_rate").desc())
    )

    print(f"  Card profiles generated: {profile_df.count():,}")

    # Show risk tier distribution
    tier_dist = (
        profile_df.groupBy("risk_tier")
        .count()
        .orderBy("count", ascending=False)
        .collect()
    )
    for row in tier_dist:
        print(f"    {row['risk_tier']}: {row['count']:,} cards")

    return profile_df


# ---------------------------------------------------------------------------
# Stage 5: Persist Results
# ---------------------------------------------------------------------------
def stage_persist(
    flagged_df: DataFrame,
    profile_df: DataFrame,
    output_dir: str,
) -> dict:
    """
    Stage 5 — Write results to Parquet (production-grade columnar format).
    
    Parquet is the standard for Big Data persistence:
      - Columnar compression (much smaller than CSV)
      - Schema-embedded (self-describing)
      - Predicate pushdown support for efficient querying
      - Partitioned output for parallel reads
    """
    print("\n" + "=" * 60)
    print("STAGE 5: Persist Results (Parquet)")
    print("=" * 60)

    output_path = Path(output_dir)

    # Write flagged transactions (partitioned by anomaly status)
    flagged_path = str(output_path / "flagged_transactions")
    (
        flagged_df
        .select(
            "transaction_id", "card_id", "client_id", "amount", "mcc",
            "transaction_ts", "amount_zscore", "amount_jump_ratio",
            "time_since_prev_sec", "anomaly_score", "is_anomaly",
            "flag_amount_outlier", "flag_rapid_succession",
            "flag_amount_spike", "flag_high_risk_mcc", "flag_has_error",
        )
        .write
        .mode("overwrite")
        .partitionBy("is_anomaly")
        .parquet(flagged_path)
    )
    print(f"  ✓ Flagged transactions → {flagged_path}")

    # Write card risk profiles
    profiles_path = str(output_path / "card_risk_profiles")
    (
        profile_df
        .write
        .mode("overwrite")
        .partitionBy("risk_tier")
        .parquet(profiles_path)
    )
    print(f"  ✓ Card risk profiles → {profiles_path}")

    # Write batch summary as JSON
    total_txn = flagged_df.count()
    anomaly_txn = flagged_df.filter(F.col("is_anomaly")).count()

    summary = {
        "pipeline": "SentryPay-Nexus Big Data Batch Processor",
        "engine": "Apache Spark (PySpark)",
        "run_timestamp": datetime.utcnow().isoformat() + "Z",
        "input_records": total_txn,
        "anomalies_detected": anomaly_txn,
        "anomaly_rate_percent": round(anomaly_txn / max(total_txn, 1) * 100, 2),
        "card_profiles_generated": profile_df.count(),
        "output_format": "Parquet (columnar, compressed)",
        "output_paths": {
            "flagged_transactions": flagged_path,
            "card_risk_profiles": profiles_path,
        },
        "stages_completed": [
            "extract_and_clean",
            "window_features",
            "anomaly_flagging",
            "card_profiling",
            "persist_parquet",
        ],
    }

    summary_path = output_path / "batch_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"  ✓ Batch summary → {summary_path}")

    return summary


# ---------------------------------------------------------------------------
# Main Pipeline Orchestrator
# ---------------------------------------------------------------------------
def run_batch_pipeline(input_path: str, output_dir: str) -> None:
    """
    Execute the full 5-stage Big Data pipeline.
    
    Pipeline DAG:
      CSV → [Extract & Clean] → [Window Features] → [Anomaly Flags]
                                                         ↓
                                              [Card Profiling]
                                                         ↓
                                              [Persist Parquet]
    """
    print("╔══════════════════════════════════════════════════════════╗")
    print("║     SentryPay-Nexus — Big Data Batch Processor          ║")
    print("║     Engine: Apache Spark (PySpark)                      ║")
    print("╚══════════════════════════════════════════════════════════╝")

    spark = (
        SparkSession.builder
        .appName("SentryPay-Nexus-BigData-Pipeline")
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.driver.memory", "2g")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    try:
        # Stage 1: Extract & Clean
        cleaned_df = stage_extract_and_clean(spark, input_path)
        cleaned_df.cache()

        # Stage 2: Window-based feature engineering
        featured_df = stage_window_features(cleaned_df)

        # Stage 3: Anomaly flagging
        flagged_df = stage_anomaly_flagging(featured_df)
        flagged_df.cache()

        # Stage 4: Card-level risk profiling
        profile_df = stage_card_profiling(flagged_df)

        # Stage 5: Persist to Parquet
        summary = stage_persist(flagged_df, profile_df, output_dir)

        print("\n" + "=" * 60)
        print("PIPELINE COMPLETE")
        print("=" * 60)
        print(f"  Total records processed: {summary['input_records']:,}")
        print(f"  Anomalies detected: {summary['anomalies_detected']:,}")
        print(f"  Anomaly rate: {summary['anomaly_rate_percent']}%")
        print(f"  Card profiles: {summary['card_profiles_generated']:,}")

    finally:
        spark.stop()


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SentryPay-Nexus Big Data Batch Pipeline (PySpark)",
    )
    parser.add_argument(
        "--input",
        default="/datasets/transactions_data.csv",
        help="Path to transaction CSV input",
    )
    parser.add_argument(
        "--output",
        default="/models/batch_results",
        help="Output directory for Parquet results",
    )
    args = parser.parse_args()

    run_batch_pipeline(args.input, args.output)
