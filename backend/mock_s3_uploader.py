"""
Local S3 Compliance Mock Uploader
─────────────────────────────────
Developer utility to mock the Databricks PySpark engine output.
Generates randomized compliance reports and uploads them directly to AWS S3,
triggering the FastAPI ETag detection monitor and updating the dashboard in real-time.
"""
import os
import sys
import json
import random
from datetime import datetime, timezone

# Import S3 helper from same directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aws_s3_helper

def generate_mock_results(score: int) -> tuple:
    """Generates mock compliance score and risks data structures."""
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"
    
    mock_risks_pool = [
        {
            "risk_type": "Public S3 Bucket",
            "severity": "CRITICAL",
            "count": random.randint(1, 5),
            "description": "Storage buckets containing corporate customer assets are public.",
            "samples": [{"event_id": "e-1", "user": "admin@corp.com", "resource_id": "bucket-public-db"}]
        },
        {
            "risk_type": "IAM Admin Access Granted",
            "severity": "HIGH",
            "count": random.randint(1, 10),
            "description": "IAM Administrator Access policy attached to unusual user accounts.",
            "samples": [{"event_id": "e-2", "user": "user_23@corp.com", "action": "AttachUserPolicy"}]
        },
        {
            "risk_type": "MFA Not Enabled",
            "severity": "MEDIUM",
            "count": random.randint(10, 50),
            "description": "Cloud administrators are accessing AWS Console without MFA.",
            "samples": [{"event_id": "e-3", "user": "user_4@corp.com", "service": "IAM"}]
        },
        {
            "risk_type": "Missing Encryption",
            "severity": "HIGH",
            "count": random.randint(5, 20),
            "description": "EBS storage volumes are operating unencrypted.",
            "samples": [{"event_id": "e-4", "user": "superuser@corp.com", "resource_type": "ec2_instance"}]
        },
        {
            "risk_type": "Suspicious API Activity",
            "severity": "CRITICAL",
            "count": random.randint(1, 3),
            "description": "Repeated cloud logging StopLogging API calls originating from anomalous IPs.",
            "samples": [{"event_id": "e-5", "user": "bad-actor@corp.com", "source_ip": "185.220.101.5"}]
        }
    ]
    
    # Shuffle and select a subset of risks depending on score
    active_risks = []
    if score < 100:
        active_risks = random.sample(mock_risks_pool, k=min(len(mock_risks_pool), max(1, (100 - score) // 8)))
    
    compliance = {
        "score": score,
        "grade": grade,
        "total_risks": len(active_risks),
        "total_logs": 50000,
        "critical": sum(1 for r in active_risks if r.get("severity") == "CRITICAL"),
        "high": sum(1 for r in active_risks if r.get("severity") == "HIGH"),
        "medium": sum(1 for r in active_risks if r.get("severity") == "MEDIUM"),
        "low": sum(1 for r in active_risks if r.get("severity") == "LOW"),
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
    
    return compliance, active_risks

def upload_mock_to_s3(bucket: str, score: int):
    print("=" * 60)
    print(f"[MOCK] Simulating Databricks Run... Generating score: {score}")
    score_data, risks_data = generate_mock_results(score)
    
    score_json = json.dumps(score_data, indent=2)
    risks_json = json.dumps(risks_data, indent=2)
    
    print(f"[MOCK] Uploading mock files to S3 bucket 's3://{bucket}/output/'...")
    
    success_score = aws_s3_helper.write_s3_object_content(bucket, "output/compliance_score.json", score_json)
    success_risks = aws_s3_helper.write_s3_object_content(bucket, "output/risks.json", risks_json)
    
    if success_score and success_risks:
        print("[MOCK SUCCESS] Files uploaded successfully!")
        print(f"  - ETag Update triggered. FastAPI should detect change and push WebSocket broadcast now.")
    else:
        print("[MOCK ERROR] Upload failed. Check credentials and bucket name.")
    print("=" * 60)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Upload Mock Compliance Results to AWS S3")
    parser.add_argument("--bucket", required=True, help="AWS S3 Bucket name")
    parser.add_argument("--score", type=int, default=85, help="Simulated score between 0 and 100")
    
    args = parser.parse_args()
    upload_mock_to_s3(args.bucket, args.score)
