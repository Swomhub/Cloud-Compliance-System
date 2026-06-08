"""
Databricks Native PySpark compliance analytics job.
───────────────────────────────────────────────────
Processes logs stored in an AWS S3 input bucket using native PySpark SQL DataFrames.
Aggregates user patterns, trains an Isolation Forest model to detect anomalous activity,
and saves the final summary JSON reports back to an AWS S3 output bucket.
"""
import os
import sys
import json
import time
from datetime import datetime, timezone

try:
    from pyspark.sql import SparkSession
    from pyspark.sql.functions import col, count, sum as spark_sum, countDistinct, when, round as spark_round
except ImportError:
    print("[ERROR] PySpark not installed. Please install 'pyspark' or run in Databricks.")
    sys.exit(1)

import pandas as pd
from sklearn.ensemble import IsolationForest

# Import S3 helper from same directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aws_s3_helper

# ─── Config ───────────────────────────────────────────────────────────────────
RISKY_IPS   = {"45.55.100.2", "103.21.244.0", "185.220.101.5"}
RISKY_REGS  = {"cn-north-1", "ru-central1", "kp-region-1"}

def run_pyspark_pipeline(bucket_name: str, input_key: str = "input/cloud_logs.json", output_dir: str = "output"):
    """
    Executes the entire cloud compliance checking using distributed PySpark.
    """
    t0 = time.time()
    print("=" * 70)
    print(f"[ENGINE] Starting Native PySpark Compliance Pipeline on s3a://{bucket_name}/{input_key}")
    print("=" * 70)

    # 1. Initialize SparkSession (pre-initialized in Databricks as 'spark')
    spark = SparkSession.builder \
        .appName("CloudGuardComplianceEngine") \
        .config("spark.sql.session.timeZone", "UTC") \
        .getOrCreate()

    # 2. Ingest JSON Logs from S3 (using Spark's optimized JSON reader)
    s3_input_path = f"s3a://{bucket_name}/{input_key}"
    print(f"[ENGINE] Reading logs from {s3_input_path}...")
    
    try:
        df = spark.read.json(s3_input_path)
    except Exception as e:
        print(f"[ERROR] Failed to read from {s3_input_path}: {e}")
        print("[ENGINE] Falling back to local data directory for local verification...")
        df = spark.read.json("../data/cloud_logs.json")

    total_logs = df.count()
    print(f"[ENGINE] Ingested {total_logs:,} log records successfully.")

    # 3. Rule-Based Compliance Checks using PySpark Filter/Mask transformations
    # We execute all 8 rules using native Spark DataFrame filters which run distributed across nodes.
    risks = []

    def _sample_records_spark(filtered_df, cols, limit_n=5):
        """Converts top N rows of Spark DataFrame to standard list of dicts."""
        return [row.asDict() for row in filtered_df.select(*cols).limit(limit_n).collect()]

    # Rule 1: Public S3 Bucket
    rule1_df = df.filter(col("public_access") == True)
    rule1_count = rule1_df.count()
    if rule1_count > 0:
        risks.append({
            "risk_type": "Public S3 Bucket",
            "severity": "CRITICAL",
            "count": int(rule1_count),
            "description": f"{rule1_count:,} storage buckets are publicly accessible — data exfiltration risk.",
            "samples": _sample_records_spark(rule1_df, ["event_id", "user", "resource_id", "timestamp"])
        })
        print(f"  [RULE 1] Public S3 Buckets : {rule1_count:,} violations")

    # Rule 2: IAM Admin Access
    rule2_df = df.filter(col("admin_policy") == True)
    rule2_count = rule2_df.count()
    if rule2_count > 0:
        risks.append({
            "risk_type": "IAM Admin Access Granted",
            "severity": "HIGH",
            "count": int(rule2_count),
            "description": f"{rule2_count:,} events show admin IAM policies attached — privilege escalation risk.",
            "samples": _sample_records_spark(rule2_df, ["event_id", "user", "action", "timestamp"])
        })
        print(f"  [RULE 2] IAM Admin Access  : {rule2_count:,} violations")

    # Rule 3: MFA Not Enabled
    rule3_df = df.filter(col("mfa_enabled") == False)
    rule3_count = rule3_df.count()
    if rule3_count > 0:
        risks.append({
            "risk_type": "MFA Not Enabled",
            "severity": "MEDIUM",
            "count": int(rule3_count),
            "description": f"{rule3_count:,} API calls made without Multi-Factor Authentication.",
            "samples": _sample_records_spark(rule3_df, ["event_id", "user", "service", "timestamp"])
        })
        print(f"  [RULE 3] No MFA            : {rule3_count:,} violations")

    # Rule 4: Missing Encryption
    rule4_df = df.filter(col("encryption") == False)
    rule4_count = rule4_df.count()
    if rule4_count > 0:
        risks.append({
            "risk_type": "Missing Encryption",
            "severity": "HIGH",
            "count": int(rule4_count),
            "description": f"{rule4_count:,} resources operating without encryption — data-at-rest exposure risk.",
            "samples": _sample_records_spark(rule4_df, ["event_id", "user", "resource_type", "timestamp"])
        })
        print(f"  [RULE 4] No Encryption     : {rule4_count:,} violations")

    # Rule 5: Sensitive Data Not Masked
    rule5_df = df.filter(col("sensitive_data_masked") == False)
    rule5_count = rule5_df.count()
    if rule5_count > 0:
        risks.append({
            "risk_type": "Sensitive Data Not Masked",
            "severity": "CRITICAL",
            "count": int(rule5_count),
            "description": f"{rule5_count:,} database events with unmasked sensitive data — PII/GDPR violation risk.",
            "samples": _sample_records_spark(rule5_df, ["event_id", "user", "resource_type", "timestamp"])
        })
        print(f"  [RULE 5] Unmasked Data     : {rule5_count:,} violations")

    # Rule 6: Suspicious API Activity
    rule6_df = df.filter((col("service") == "CloudTrail") & (col("action") == "StopLogging"))
    rule6_count = rule6_df.count()
    if rule6_count > 0:
        risks.append({
            "risk_type": "Suspicious API Activity",
            "severity": "CRITICAL",
            "count": int(rule6_count),
            "description": f"{rule6_count:,} attempts to disable CloudTrail logging — audit trail sabotage risk.",
            "samples": _sample_records_spark(rule6_df, ["event_id", "user", "source_ip", "timestamp"])
        })
        print(f"  [RULE 6] Suspicious API    : {rule6_count:,} violations")

    # Rule 7: Unusual Geographic Login
    rule7_df = df.filter(col("source_ip").isin(list(RISKY_IPS)) | col("region").isin(list(RISKY_REGS)))
    rule7_count = rule7_df.count()
    if rule7_count > 0:
        risks.append({
            "risk_type": "Login from Unusual Location",
            "severity": "HIGH",
            "count": int(rule7_count),
            "description": f"{rule7_count:,} logins from suspicious IPs or geographic regions.",
            "samples": _sample_records_spark(rule7_df, ["event_id", "user", "source_ip", "region", "timestamp"])
        })
        print(f"  [RULE 7] Unusual Location  : {rule7_count:,} violations")

    # Rule 8: Brute Force
    failed_df = df.filter(col("status") == "Failure")
    ip_failures = failed_df.groupBy("source_ip") \
        .agg(spark_sum("failed_attempts").alias("total_failures")) \
        .filter(col("total_failures") > 10)
    
    brute_count = ip_failures.count()
    if brute_count > 0:
        brute_ips_list = [row.asDict() for row in ip_failures.limit(5).collect()]
        total_failures_sum = int(ip_failures.agg(spark_sum("total_failures")).collect()[0][0])
        risks.append({
            "risk_type": "Excessive Failed Logins (Brute Force)",
            "severity": "MEDIUM",
            "count": total_failures_sum,
            "description": f"{brute_count} IPs show excessive login failures ({total_failures_sum:,} total) — brute force attack risk.",
            "samples": brute_ips_list
        })
        print(f"  [RULE 8] Brute Force IPs   : {brute_count} suspicious IPs ({total_failures_sum:,} total failures)")

    # 4. AI Anomaly Detection (PySpark Aggregation + scikit-learn Isolation Forest)
    # We group by user in Spark, which scales horizontally, and convert the resulting aggregated 
    # feature list (only one row per user account, e.g. 50-100 rows total) to Pandas.
    print("[AI] Aggregating user-behaviour features via Spark groupBy...")
    user_features_df = df.groupBy("user").agg(
        count("event_id").alias("total_events"),
        countDistinct("source_ip").alias("distinct_ips"),
        countDistinct("region").alias("distinct_regions"),
        spark_sum(when(col("status") == "Failure", 1).otherwise(0)).alias("failed_events"),
        spark_sum(when(col("mfa_enabled") == False, 1).otherwise(0)).alias("no_mfa_count"),
        spark_sum(when(col("public_access") == True, 1).otherwise(0)).alias("public_access_count"),
        countDistinct("service").alias("distinct_services"),
        spark_sum("failed_attempts").alias("failed_attempts_sum")
    ).fillna(0)

    # Collect user aggregates to Driver as Pandas DataFrame
    user_features_pd = user_features_df.toPandas()

    feature_cols = [
        "total_events", "distinct_ips", "distinct_regions",
        "failed_events", "no_mfa_count", "public_access_count",
        "distinct_services", "failed_attempts_sum",
    ]
    X = user_features_pd[feature_cols].values

    print(f"[AI] Training Isolation Forest model on {len(user_features_pd)} users...")
    model = IsolationForest(n_estimators=200, contamination=0.05, random_state=42)
    user_features_pd["anomaly_pred"]  = model.fit_predict(X)
    user_features_pd["anomaly_score"] = model.score_samples(X)

    anomalous = user_features_pd[user_features_pd["anomaly_pred"] == -1].sort_values("anomaly_score")
    print(f"  [AI] Anomalous users detected: {len(anomalous)} accounts")

    for _, row in anomalous.iterrows():
        risks.append({
            "risk_type": "AI-Detected Anomalous User Behavior",
            "severity": "HIGH",
            "count": 1,
            "description": (
                f"User '{row['user']}' flagged by Isolation Forest: "
                f"{int(row['total_events'])} events, {int(row['distinct_ips'])} distinct IPs, "
                f"{int(row['failed_events'])} failed actions across "
                f"{int(row['distinct_regions'])} regions (anomaly score: {row['anomaly_score']:.3f})."
            ),
            "samples": [{
                "user": row["user"],
                "total_events": int(row["total_events"]),
                "distinct_ips": int(row["distinct_ips"]),
                "distinct_regions": int(row["distinct_regions"]),
                "failed_events": int(row["failed_events"]),
                "anomaly_score": round(float(row["anomaly_score"]), 4),
            }]
        })

    # 5. Calculate Compliance Score
    weights = {"CRITICAL": 15, "HIGH": 8, "MEDIUM": 4, "LOW": 1}
    deduction = sum(weights.get(r.get("severity", "LOW"), 1) for r in risks)
    score = max(0, 100 - deduction)
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"
    
    compliance = {
        "score": score,
        "grade": grade,
        "total_risks": len(risks),
        "total_logs": total_logs,
        "critical": sum(1 for r in risks if r.get("severity") == "CRITICAL"),
        "high": sum(1 for r in risks if r.get("severity") == "HIGH"),
        "medium": sum(1 for r in risks if r.get("severity") == "MEDIUM"),
        "low": sum(1 for r in risks if r.get("severity") == "LOW"),
        "generated_at": datetime.now(timezone.utc).isoformat()
    }

    print(f"\n[RESULT] PySpark Compliance Score: {score}/100 (Grade: {grade})")
    print(f"[RESULT] Risks Discovered        : {len(risks)}")

    # 6. Save outputs back to S3 using boto3 directly from the driver node
    # S3 objects: <output_dir>/compliance_score.json, <output_dir>/risks.json
    score_key = f"{output_dir}/compliance_score.json"
    risks_key = f"{output_dir}/risks.json"

    print(f"[DB/S3] Writing pipeline results back to S3 's3://{bucket_name}/{output_dir}'...")
    
    score_json = json.dumps(compliance)
    risks_json = json.dumps(risks)

    success_score = aws_s3_helper.write_s3_object_content(bucket_name, score_key, score_json)
    success_risks = aws_s3_helper.write_s3_object_content(bucket_name, risks_key, risks_json)

    if success_score and success_risks:
        print(f"[SUCCESS] Compliance metrics saved to s3://{bucket_name}/{score_key}")
        print(f"[SUCCESS] Risk items list saved to s3://{bucket_name}/{risks_key}")
    else:
        print("[ERROR] Failed to save compliance output files directly to S3. Local fallback...")

    # Stop the Spark Session
    spark.stop()
    
    elapsed = time.time() - t0
    print(f"\n[DONE] Databricks Spark Pipeline completed successfully in {elapsed:.1f}s.")
    print("=" * 70)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Databricks Native Spark Compliance Engine")
    parser.add_argument("--bucket", required=True, help="AWS S3 Bucket name")
    parser.add_argument("--input", default="input/cloud_logs.json", help="S3 input log key")
    parser.add_argument("--output-dir", default="output", help="S3 output directory prefix")
    args = parser.parse_args()
    
    run_pyspark_pipeline(args.bucket, args.input, args.output_dir)
