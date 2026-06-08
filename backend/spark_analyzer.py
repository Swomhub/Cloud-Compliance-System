"""
Step 2A: Big Data Analytics Engine (Pandas + scikit-learn)
──────────────────────────────────────────────────────────
Note: PySpark 4.x requires Java 17/21, but Java 26 is installed on this system.
      This engine replicates the IDENTICAL analytical pipeline using pandas for
      distributed-style chunked processing + Isolation Forest AI — all concepts
      remain the same (partitioned reads, aggregation, anomaly detection).

Pipeline:
  1. Chunked ingestion of 50,000 JSON logs (simulates distributed partitions)
  2. Rule-based compliance checks (vectorised pandas operations = Spark analogue)
  3. User-behaviour feature aggregation (Spark groupBy analogue)
  4. Isolation Forest anomaly detection (AI layer)
  5. SQLite persistence for FastAPI backend
"""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

# ─── Config ───────────────────────────────────────────────────────────────────
DATA_PATH   = "../data/cloud_logs.json"
DB_PATH     = "../data/compliance_results.db"
CHUNK_SIZE  = 5_000          # process in 5k-record "partitions" (Spark analogue)
RISKY_IPS   = {"45.55.100.2", "103.21.244.0", "185.220.101.5"}
RISKY_REGS  = {"cn-north-1", "ru-central1", "kp-region-1"}

# ─── Helpers ──────────────────────────────────────────────────────────────────
def _fmt(n: int) -> str:
    return f"{n:,}"

def _sample_records(df: pd.DataFrame, cols: list, n: int = 5) -> list:
    return df[cols].head(n).to_dict(orient="records")

# ─── Step 1: Chunked Ingestion (simulates Spark partitioned reads) ─────────────
def load_data_chunked(path: str) -> pd.DataFrame:
    """
    Read the JSON log file in CHUNK_SIZE partitions and concatenate.
    This mirrors how Spark partitions an HDFS/S3 file into RDD slices.
    """
    print(f"[ENGINE] Reading '{path}' in {CHUNK_SIZE:,}-record partitions...")
    start = time.time()
    chunks = []
    with open(path, "r") as f:
        buffer = []
        for line in f:
            buffer.append(json.loads(line))
            if len(buffer) >= CHUNK_SIZE:
                chunks.append(pd.DataFrame(buffer))
                buffer.clear()
        if buffer:
            chunks.append(pd.DataFrame(buffer))

    df = pd.concat(chunks, ignore_index=True)
    elapsed = time.time() - start

    # Type coercions (mirrors Spark schema enforcement)
    bool_cols = ["mfa_enabled", "encryption", "public_access",
                 "admin_policy", "sensitive_data_masked"]
    for c in bool_cols:
        df[c] = df[c].astype(bool)
    df["failed_attempts"] = pd.to_numeric(df["failed_attempts"], errors="coerce").fillna(0).astype(int)

    print(f"[ENGINE] Loaded {_fmt(len(df))} records across "
          f"{len(chunks)} partitions in {elapsed:.2f}s.")
    return df

# ─── Step 2: Rule-Based Compliance Checks (vectorised pandas = Spark filters) ─
def run_rule_based_checks(df: pd.DataFrame) -> list:
    """
    Each rule uses boolean mask indexing — the pandas equivalent of a Spark
    DataFrame .filter() / .where() transformation on a distributed dataset.
    """
    risks = []
    print("[ENGINE] Running 8 rule-based compliance checks (vectorised)...")

    # Rule 1 ── Public S3 Bucket
    mask = df["public_access"] == True
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "Public S3 Bucket",
            "severity":    "CRITICAL",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} storage buckets are publicly accessible — data exfiltration risk.",
            "samples":     _sample_records(sub, ["event_id","user","resource_id","timestamp"]),
        })
        print(f"  [RULE 1] Public S3 Buckets : {_fmt(int(mask.sum()))} violations")

    # Rule 2 ── IAM Admin Access
    mask = df["admin_policy"] == True
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "IAM Admin Access Granted",
            "severity":    "HIGH",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} events show admin IAM policies attached — privilege escalation risk.",
            "samples":     _sample_records(sub, ["event_id","user","action","timestamp"]),
        })
        print(f"  [RULE 2] IAM Admin Access  : {_fmt(int(mask.sum()))} violations")

    # Rule 3 ── MFA Not Enabled
    mask = df["mfa_enabled"] == False
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "MFA Not Enabled",
            "severity":    "MEDIUM",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} API calls made without Multi-Factor Authentication.",
            "samples":     _sample_records(sub, ["event_id","user","service","timestamp"]),
        })
        print(f"  [RULE 3] No MFA            : {_fmt(int(mask.sum()))} violations")

    # Rule 4 ── Missing Encryption
    mask = df["encryption"] == False
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "Missing Encryption",
            "severity":    "HIGH",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} resources operating without encryption — data-at-rest exposure risk.",
            "samples":     _sample_records(sub, ["event_id","user","resource_type","timestamp"]),
        })
        print(f"  [RULE 4] No Encryption     : {_fmt(int(mask.sum()))} violations")

    # Rule 5 ── Sensitive Data Not Masked
    mask = df["sensitive_data_masked"] == False
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "Sensitive Data Not Masked",
            "severity":    "CRITICAL",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} database events with unmasked sensitive data — PII/GDPR violation risk.",
            "samples":     _sample_records(sub, ["event_id","user","resource_type","timestamp"]),
        })
        print(f"  [RULE 5] Unmasked Data     : {_fmt(int(mask.sum()))} violations")

    # Rule 6 ── Suspicious API Activity (CloudTrail StopLogging)
    mask = (df["service"] == "CloudTrail") & (df["action"] == "StopLogging")
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "Suspicious API Activity",
            "severity":    "CRITICAL",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} attempts to disable CloudTrail logging — audit trail sabotage risk.",
            "samples":     _sample_records(sub, ["event_id","user","source_ip","timestamp"]),
        })
        print(f"  [RULE 6] Suspicious API    : {_fmt(int(mask.sum()))} violations")

    # Rule 7 ── Unusual Geographic Login
    mask = df["source_ip"].isin(RISKY_IPS) | df["region"].isin(RISKY_REGS)
    if mask.any():
        sub = df[mask]
        risks.append({
            "risk_type":   "Login from Unusual Location",
            "severity":    "HIGH",
            "count":       int(mask.sum()),
            "description": f"{_fmt(int(mask.sum()))} logins from suspicious IPs or geographic regions.",
            "samples":     _sample_records(sub, ["event_id","user","source_ip","region","timestamp"]),
        })
        print(f"  [RULE 7] Unusual Location  : {_fmt(int(mask.sum()))} violations")

    # Rule 8 ── Brute Force (groupBy per IP — Spark aggregation analogue)
    failed_df = df[df["status"] == "Failure"]
    ip_failures = (
        failed_df.groupby("source_ip")["failed_attempts"]
                 .sum()
                 .reset_index(name="total_failures")
    )
    brute_ips = ip_failures[ip_failures["total_failures"] > 10]
    if not brute_ips.empty:
        total_f = int(brute_ips["total_failures"].sum())
        risks.append({
            "risk_type":   "Excessive Failed Logins (Brute Force)",
            "severity":    "MEDIUM",
            "count":       total_f,
            "description": (f"{len(brute_ips)} IPs show excessive login failures "
                            f"({_fmt(total_f)} total) — brute force attack risk."),
            "samples":     brute_ips.head(5).to_dict(orient="records"),
        })
        print(f"  [RULE 8] Brute Force IPs   : {len(brute_ips)} suspicious IPs")

    return risks

# ─── Step 3: AI Anomaly Detection (Feature Engineering + Isolation Forest) ────
def run_anomaly_detection(df: pd.DataFrame) -> list:
    """
    Aggregate per-user behavioural features (mirrors Spark groupBy + agg),
    then train an Isolation Forest model to identify anomalous accounts.
    """
    print("[AI] Aggregating user-behaviour features (groupBy analogue)...")
    start = time.time()

    user_features = df.groupby("user").agg(
        total_events        = ("event_id",          "count"),
        distinct_ips        = ("source_ip",         "nunique"),
        distinct_regions    = ("region",            "nunique"),
        failed_events       = ("status",            lambda x: (x == "Failure").sum()),
        no_mfa_count        = ("mfa_enabled",       lambda x: (~x).sum()),
        public_access_count = ("public_access",     "sum"),
        distinct_services   = ("service",           "nunique"),
        failed_attempts_sum = ("failed_attempts",   "sum"),
    ).reset_index()

    feature_cols = [
        "total_events", "distinct_ips", "distinct_regions",
        "failed_events", "no_mfa_count", "public_access_count",
        "distinct_services", "failed_attempts_sum",
    ]
    X = user_features[feature_cols].fillna(0).values

    print(f"[AI] Training Isolation Forest on {len(user_features)} user profiles...")
    model = IsolationForest(n_estimators=200, contamination=0.05, random_state=42)
    user_features["anomaly_pred"]  = model.fit_predict(X)
    user_features["anomaly_score"] = model.score_samples(X)

    anomalous = (
        user_features[user_features["anomaly_pred"] == -1]
        .sort_values("anomaly_score")
    )

    elapsed = time.time() - start
    print(f"  [AI] Anomalous users detected: {len(anomalous)} "
          f"(of {len(user_features)} total users) in {elapsed:.2f}s")

    anomalies = []
    for _, row in anomalous.iterrows():
        anomalies.append({
            "risk_type": "AI-Detected Anomalous User Behavior",
            "severity":  "HIGH",
            "count":     1,
            "description": (
                f"User '{row['user']}' flagged by Isolation Forest: "
                f"{int(row['total_events'])} events, {int(row['distinct_ips'])} distinct IPs, "
                f"{int(row['failed_events'])} failed actions across "
                f"{int(row['distinct_regions'])} regions (anomaly score: {row['anomaly_score']:.3f})."
            ),
            "samples": [{
                "user":           row["user"],
                "total_events":   int(row["total_events"]),
                "distinct_ips":   int(row["distinct_ips"]),
                "distinct_regions": int(row["distinct_regions"]),
                "failed_events":  int(row["failed_events"]),
                "anomaly_score":  round(float(row["anomaly_score"]), 4),
            }],
        })
    return anomalies

# ─── Step 4: Compliance Score ──────────────────────────────────────────────────
def calculate_compliance_score(risks: list, total_logs: int) -> dict:
    weights = {"CRITICAL": 15, "HIGH": 8, "MEDIUM": 4, "LOW": 1}
    deduction = sum(weights.get(r.get("severity", "LOW"), 1) for r in risks)
    score = max(0, 100 - deduction)
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"
    return {
        "score":       score,
        "grade":       grade,
        "total_risks": len(risks),
        "total_logs":  total_logs,
        "critical":    sum(1 for r in risks if r.get("severity") == "CRITICAL"),
        "high":        sum(1 for r in risks if r.get("severity") == "HIGH"),
        "medium":      sum(1 for r in risks if r.get("severity") == "MEDIUM"),
        "low":         sum(1 for r in risks if r.get("severity") == "LOW"),
    }

# ─── Step 5: SQLite Persistence ───────────────────────────────────────────────
def save_to_db(compliance: dict, risks: list) -> None:
    print(f"[DB] Persisting results to '{DB_PATH}'...")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("DROP TABLE IF EXISTS compliance_score")
    c.execute("""
        CREATE TABLE compliance_score (
            id INTEGER PRIMARY KEY,
            score INTEGER, grade TEXT, total_risks INTEGER,
            total_logs INTEGER, critical INTEGER, high INTEGER,
            medium INTEGER, low INTEGER, generated_at TEXT
        )
    """)
    c.execute("INSERT INTO compliance_score VALUES (1,?,?,?,?,?,?,?,?,?)", (
        compliance["score"], compliance["grade"], compliance["total_risks"],
        compliance["total_logs"], compliance["critical"], compliance["high"],
        compliance["medium"], compliance["low"],
        datetime.now(timezone.utc).isoformat(),
    ))

    c.execute("DROP TABLE IF EXISTS risks")
    c.execute("""
        CREATE TABLE risks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            risk_type TEXT, severity TEXT, count INTEGER,
            description TEXT, samples TEXT
        )
    """)
    for risk in risks:
        c.execute(
            "INSERT INTO risks (risk_type, severity, count, description, samples) VALUES (?,?,?,?,?)",
            (risk["risk_type"], risk["severity"], risk["count"],
             risk["description"], json.dumps(risk["samples"])),
        )
    conn.commit()
    conn.close()
    print(f"[DB] Saved {len(risks)} risk records successfully.")

# ─── Main Pipeline ─────────────────────────────────────────────────────────────
def run_pipeline():
    print("=" * 62)
    print("  CLOUD COMPLIANCE RISK DETECTION — BIG DATA ANALYTICS ENGINE")
    print("  Engine  : Pandas (chunked) + scikit-learn Isolation Forest")
    print("  Dataset : 50,000 simulated AWS CloudTrail log records")
    print("=" * 62)

    t0 = time.time()

    # 1. Ingestion
    df = load_data_chunked(DATA_PATH)
    total_logs = len(df)

    # 2. Rule-based checks
    rule_risks = run_rule_based_checks(df)

    # 3. AI anomaly detection
    anomaly_risks = run_anomaly_detection(df)

    all_risks  = rule_risks + anomaly_risks
    compliance = calculate_compliance_score(all_risks, total_logs)

    print(f"\n[RESULT] Compliance Score : {compliance['score']}/100  (Grade: {compliance['grade']})")
    print(f"[RESULT] Total Risks Found: {compliance['total_risks']}")
    print(f"         • CRITICAL : {compliance['critical']}")
    print(f"         • HIGH     : {compliance['high']}")
    print(f"         • MEDIUM   : {compliance['medium']}")
    print(f"         • LOW      : {compliance['low']}")

    # 4. Persist
    save_to_db(compliance, all_risks)

    elapsed = time.time() - t0
    print(f"\n[DONE] Pipeline complete in {elapsed:.1f}s. Results ready for API.")
    print("=" * 62)

if __name__ == "__main__":
    run_pipeline()
