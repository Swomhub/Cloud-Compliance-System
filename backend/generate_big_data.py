"""
Step 1: Big Data Generator
Generates a large-scale simulated AWS CloudTrail-like JSON log dataset.
Seeds the data with specific compliance risks at random intervals.
"""
import json
import random
import uuid
import argparse
import os
import sys
from datetime import datetime, timedelta

# Import S3 helper from same directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aws_s3_helper

# ─── Constants ────────────────────────────────────────────────────────────────
NORMAL_USERS       = [f"user_{i}@corp.com" for i in range(1, 51)]
ADMIN_USERS        = ["admin@corp.com", "superuser@corp.com"]
NORMAL_REGIONS     = ["us-east-1", "us-west-2", "eu-west-1"]
SUSPICIOUS_REGIONS = ["cn-north-1", "ru-central1", "kp-region-1"]
NORMAL_IPS         = [f"192.168.{random.randint(1,10)}.{random.randint(1,254)}" for _ in range(30)]
SUSPICIOUS_IPS     = ["45.55.100.2", "103.21.244.0", "185.220.101.5"]
SERVICES           = ["S3", "IAM", "EC2", "RDS", "Lambda", "CloudTrail", "KMS"]
API_ACTIONS = {
    "S3":          ["GetObject", "PutObject", "DeleteObject", "ListBucket", "PutBucketAcl"],
    "IAM":         ["CreateUser", "AttachUserPolicy", "DeleteUser", "GetUser", "AddUserToGroup"],
    "EC2":         ["DescribeInstances", "StartInstances", "StopInstances", "TerminateInstances"],
    "RDS":         ["DescribeDBInstances", "CreateDBInstance", "DeleteDBInstance"],
    "Lambda":      ["InvokeFunction", "CreateFunction", "DeleteFunction"],
    "CloudTrail":  ["LookupEvents", "StartLogging", "StopLogging", "DeleteTrail"],
    "KMS":         ["Encrypt", "Decrypt", "GenerateDataKey", "DisableKey"],
}
RESOURCE_TYPES     = ["s3_bucket", "iam_user", "ec2_instance", "rds_instance", "lambda_function"]

# ─── Helpers ──────────────────────────────────────────────────────────────────
def random_timestamp(days_back: int = 30) -> str:
    now = datetime.utcnow()
    delta = timedelta(
        days=random.randint(0, days_back),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )
    return (now - delta).isoformat() + "Z"

def make_normal_event() -> dict:
    service = random.choice(SERVICES)
    action  = random.choice(API_ACTIONS[service])
    return {
        "event_id":        str(uuid.uuid4()),
        "timestamp":       random_timestamp(),
        "user":            random.choice(NORMAL_USERS),
        "service":         service,
        "action":          action,
        "source_ip":       random.choice(NORMAL_IPS),
        "region":          random.choice(NORMAL_REGIONS),
        "resource_type":   random.choice(RESOURCE_TYPES),
        "resource_id":     f"res-{uuid.uuid4().hex[:8]}",
        "status":          "Success",
        "mfa_enabled":     True,
        "encryption":      True,
        "public_access":   False,
        "admin_policy":    False,
        "failed_attempts": 0,
        "sensitive_data_masked": True,
        "risk_type":       None,
        "severity":        None,
    }

# ─── Risk Event Factories ────────────────────────────────────────────────────
def make_public_s3_event() -> dict:
    e = make_normal_event()
    e.update(service="S3", action="PutBucketAcl", public_access=True,
             resource_type="s3_bucket", risk_type="Public S3 Bucket", severity="CRITICAL")
    return e

def make_admin_iam_event() -> dict:
    e = make_normal_event()
    e.update(service="IAM", action="AttachUserPolicy", admin_policy=True,
             resource_type="iam_user", user=random.choice(ADMIN_USERS),
             risk_type="IAM Admin Access Granted", severity="HIGH")
    return e

def make_unusual_login_event() -> dict:
    e = make_normal_event()
    e.update(source_ip=random.choice(SUSPICIOUS_IPS),
             region=random.choice(SUSPICIOUS_REGIONS),
             risk_type="Login from Unusual Location", severity="HIGH")
    return e

def make_no_mfa_event() -> dict:
    e = make_normal_event()
    e.update(mfa_enabled=False, risk_type="MFA Not Enabled", severity="MEDIUM")
    return e

def make_no_encryption_event() -> dict:
    e = make_normal_event()
    e.update(encryption=False, risk_type="Missing Encryption", severity="HIGH")
    return e

def make_failed_logins_event() -> dict:
    e = make_normal_event()
    e.update(status="Failure", failed_attempts=random.randint(5, 20),
             risk_type="Excessive Failed Logins", severity="MEDIUM")
    return e

def make_unmasked_sensitive_data_event() -> dict:
    e = make_normal_event()
    e.update(sensitive_data_masked=False, service="RDS", resource_type="rds_instance",
             risk_type="Sensitive Data Not Masked", severity="CRITICAL")
    return e

def make_suspicious_api_event() -> dict:
    e = make_normal_event()
    e.update(action="StopLogging", service="CloudTrail",
             source_ip=random.choice(SUSPICIOUS_IPS),
             risk_type="Suspicious API Activity", severity="CRITICAL")
    return e

RISK_FACTORIES = [
    make_public_s3_event,
    make_admin_iam_event,
    make_unusual_login_event,
    make_no_mfa_event,
    make_no_encryption_event,
    make_failed_logins_event,
    make_unmasked_sensitive_data_event,
    make_suspicious_api_event,
]

# ─── Load Existing Records for Append Mode ────────────────────────────────────
def load_existing_records(bucket_or_path: str, key: str, is_s3: bool, wrap_records: bool) -> list:
    """
    Downloads and parses existing log files from S3 or local paths to enable additive runs.
    """
    existing = []
    content = None
    
    if is_s3:
        print(f"[INFO] Querying S3 for existing dataset at s3://{bucket_or_path}/{key}...")
        content = aws_s3_helper.read_s3_object_content(bucket_or_path, key)
    else:
        if os.path.exists(bucket_or_path):
            print(f"[INFO] Querying local storage for existing logs at '{bucket_or_path}'...")
            try:
                with open(bucket_or_path, "r", encoding="utf-8") as f:
                    content = f.read()
            except Exception as e:
                print(f"[WARNING] Failed to read local file: {e}")
                
    if content:
        try:
            if wrap_records:
                data = json.loads(content)
                existing = data.get("Records", [])
            else:
                for line in content.strip().split("\n"):
                    if line.strip():
                        existing.append(json.loads(line))
            print(f"[SUCCESS] Loaded {len(existing):,} existing log records.")
        except Exception as e:
            print(f"[WARNING] Failed to parse existing logs: {e}. Starting fresh.")
    else:
        print("[INFO] No existing logs found. Starting fresh.")
    return existing

# ─── Main Generator ───────────────────────────────────────────────────────────
def generate_dataset(total_records: int = 50000, risk_ratio: float = 0.08, output_path: str = "../data/cloud_logs.json", wrap_records: bool = False, append_mode: bool = False, bucket: str = None, s3_key: str = "input/cloud_logs.json") -> None:
    """
    Generate a large-scale JSON log dataset.
    total_records: Number of log entries to generate (simulating Big Data volume).
    risk_ratio:    Fraction of logs that contain a seeded compliance risk.
    wrap_records:  If True, wraps in real AWS CloudTrail structure {"Records": [...]}.
    append_mode:   If True, pulls existing S3 or local logs first and aggregates.
    """
    existing_records = []
    if append_mode:
        is_s3 = bool(bucket)
        existing_records = load_existing_records(bucket if is_s3 else output_path, s3_key, is_s3, wrap_records)

    print(f"[INFO] Generating {total_records:,} new log records ({risk_ratio*100:.0f}% risky)...")
    new_records = []
    num_risky = int(total_records * risk_ratio)
    num_normal = total_records - num_risky

    for _ in range(num_normal):
        new_records.append(make_normal_event())

    for _ in range(num_risky):
        factory = random.choice(RISK_FACTORIES)
        new_records.append(factory())

    # Combine existing and new records
    combined_records = existing_records + new_records
    
    # Sort by timestamp so logs are chronological (standard for audits)
    combined_records.sort(key=lambda x: x.get("timestamp", ""))

    # Ensure output directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        if wrap_records:
            # Real AWS CloudTrail single object format
            f.write(json.dumps({"Records": combined_records}, indent=2))
        else:
            # Line-delimited JSON-Lines (NDJSON), optimized for big data PySpark
            for record in combined_records:
                f.write(json.dumps(record) + "\n")

    print(f"[SUCCESS] Dataset written to '{output_path}'")
    print(f"  - Newly Generated: {total_records:,}")
    print(f"  - Total Aggregate: {len(combined_records):,}")
    print(f"  - Format         : {'AWS CloudTrail Wrapped Object' if wrap_records else 'Line-delimited JSON-Lines (NDJSON)'}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CloudGuard AI Big Data Generator")
    parser.add_argument("--count", type=int, default=50000, help="Number of records to generate (default: 50000)")
    parser.add_argument("--risks", type=float, default=0.08, help="Fraction of records containing compliance risks (default: 0.08)")
    parser.add_argument("--output", type=str, default="../data/cloud_logs.json", help="Local output file path (default: ../data/cloud_logs.json)")
    parser.add_argument("--wrap", action="store_true", help="Wrap events in Real CloudTrail format")
    parser.add_argument("--upload", action="store_true", help="Upload the generated file to AWS S3")
    parser.add_argument("--append", action="store_true", help="Append new records to existing dataset in S3 or local file")
    parser.add_argument("--bucket", type=str, help="AWS S3 bucket name to upload the generated logs")
    parser.add_argument("--key", type=str, default="input/cloud_logs.json", help="S3 destination key (default: input/cloud_logs.json)")

    args = parser.parse_args()

    # Generate logs locally (handles S3 download inside if append is enabled)
    generate_dataset(
        total_records=args.count,
        risk_ratio=args.risks,
        output_path=args.output,
        wrap_records=args.wrap,
        append_mode=args.append,
        bucket=args.bucket if args.upload else None,
        s3_key=args.key
    )

    # Perform AWS S3 upload if requested
    if args.upload:
        if not args.bucket:
            print("[ERROR] S3 Upload requested, but --bucket was not specified.")
            sys.exit(1)
        
        success = aws_s3_helper.upload_file_to_s3(args.output, args.bucket, args.key)
        if success:
            print(f"[SUCCESS] Expanded log dataset uploaded to s3://{args.bucket}/{args.key}")
        else:
            print("[ERROR] S3 log upload failed. Please verify your AWS credentials.")
