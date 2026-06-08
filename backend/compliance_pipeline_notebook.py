# Databricks notebook source
# MAGIC %md
# MAGIC # ☁️ CloudGuard AI — Cloud Compliance & EDA Pipeline
# MAGIC > **AI-Based Cloud Compliance Risk Detection & Exploratory Data Analysis using PySpark**  
# MAGIC 
# MAGIC This notebook is pre-configured to run on any standard Databricks Cluster. It executes:
# MAGIC 1. **Exploratory Data Analysis (EDA)** with interactive visualization charts.
# MAGIC 2. **Rule-Based Compliance Evaluation** utilizing distributed PySpark DataFrame filters.
# MAGIC 3. **AI Anomaly Detection** using scikit-learn's Isolation Forest on user profile aggregation.
# MAGIC 4. **AWS S3 Output Publishing** writing live reports back to S3 for real-time dashboard updates.

# COMMAND ----------

# MAGIC %md
# MAGIC ## ⚙️ Step 1 — Setup S3 Ingestion Parameters
# MAGIC Input the name of your AWS S3 bucket below. Databricks will query the input logs from S3, run the analytics, and output results.

# COMMAND ----------

# TODO: REPLACE WITH YOUR SPECIFIC AWS S3 BUCKET NAME
AWS_S3_BUCKET = "cloudguard-compliance-logs" 

INPUT_LOGS_KEY = "input/cloud_logs.json"
OUTPUT_DIR_KEY = "output"

print(f"Bucket configured: s3a://{AWS_S3_BUCKET}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 📥 Step 2 — Ingestion & Schema Verification
# MAGIC We read the log files from the AWS S3 input bucket. PySpark will automatically infer the structure of our JSON-Lines data.

# COMMAND ----------

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, count, sum as spark_sum, countDistinct, when, round as spark_round, lit

# Initialize Spark Session (automatically available in Databricks as 'spark', this ensures local compatibility)
spark = SparkSession.builder.appName("CloudGuardComplianceEDA").getOrCreate()

# Load dataset
input_path = f"s3a://{AWS_S3_BUCKET}/{INPUT_LOGS_KEY}"
print(f"Reading from: {input_path}")

try:
    df = spark.read.json(input_path)
except Exception as e:
    print(f"S3 Direct read failed: {e}")
    print("Ensure S3 credentials/roles are attached. Falling back to local data/cloud_logs.json if verifying locally.")
    df = spark.read.json("file:/dbfs/FileStore/cloud_logs.json") # DBFS fallback

total_records = df.count()
print(f"Successfully ingested {total_records:,} cloud logs.")

# Show Schema
df.printSchema()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 📊 Step 3 — Exploratory Data Analysis (EDA)
# MAGIC Let's analyze the cloud logs to discover patterns and normal operational baselines before running compliance checks.
# MAGIC 
# MAGIC > **Tip**: Inside Databricks, click the **"+" (Add Visualization)** button on any table output below to generate beautiful visual interactive graphs!

# COMMAND ----------

# MAGIC %md
# MAGIC ### EDA 1: API Call Volume by AWS Service
# MAGIC We inspect which services are active in our infrastructure to see the distribution of events.

# COMMAND ----------

service_counts = df.groupBy("service").count().orderBy("count", ascending=False)

# display() is a native Databricks visualizer function that renders charts
display(service_counts)

# COMMAND ----------

# MAGIC %md
# MAGIC ### EDA 2: High-Risk API Actions
# MAGIC Let's inspect which specific actions are performed most frequently, focusing on sensitive calls like S3 policy updates, IAM changes, and CloudTrail deletions.

# COMMAND ----------

high_risk_actions = df.filter(col("action").isin(
    "PutBucketAcl", "AttachUserPolicy", "CreateUser", 
    "StopLogging", "DeleteTrail", "DisableKey"
)).groupBy("service", "action").count().orderBy("count", ascending=False)

display(high_risk_actions)

# COMMAND ----------

# MAGIC %md
# MAGIC ### EDA 3: Geographic Distribution of Requests
# MAGIC Let's visualize where our requests originate geographically to detect potential regional access anomalies.

# COMMAND ----------

region_distribution = df.groupBy("region").count().orderBy("count", ascending=False)

display(region_distribution)

# COMMAND ----------

# MAGIC %md
# MAGIC ### EDA 4: User Action Volumetrics & Failures
# MAGIC Inspecting which user accounts generate the most requests and their login success-to-failure rates.

# COMMAND ----------

user_failures = df.groupBy("user").agg(
    count("event_id").alias("total_events"),
    spark_sum(when(col("status") == "Failure", 1).otherwise(0)).alias("failures"),
    spark_sum("failed_attempts").alias("brute_force_attempts")
).orderBy("failures", ascending=False)

display(user_failures)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 🛡️ Step 4 — Native PySpark Compliance Evaluation
# MAGIC We perform 8 compliance checks using high-performance vectorized Spark DataFrame filter operations.

# COMMAND ----------

risks = []

def sample_records(filtered_df, cols):
    return [row.asDict() for row in filtered_df.select(*cols).limit(5).collect()]

# Rule 1: Public S3 Bucket
r1_df = df.filter(col("public_access") == True)
r1_c = r1_df.count()
if r1_c > 0:
    risks.append({
        "risk_type": "Public S3 Bucket", "severity": "CRITICAL", "count": int(r1_c),
        "description": f"{r1_c:,} S3 buckets are public. Data exfiltration risk.",
        "samples": sample_records(r1_df, ["event_id", "user", "resource_id", "timestamp"])
    })

# Rule 2: IAM Admin Access
r2_df = df.filter(col("admin_policy") == True)
r2_c = r2_df.count()
if r2_c > 0:
    risks.append({
        "risk_type": "IAM Admin Access Granted", "severity": "HIGH", "count": int(r2_c),
        "description": f"{r2_c:,} events show admin policy attachments.",
        "samples": sample_records(r2_df, ["event_id", "user", "action", "timestamp"])
    })

# Rule 3: MFA Not Enabled
r3_df = df.filter(col("mfa_enabled") == False)
r3_c = r3_df.count()
if r3_c > 0:
    risks.append({
        "risk_type": "MFA Not Enabled", "severity": "MEDIUM", "count": int(r3_c),
        "description": f"{r3_c:,} calls made without MFA.",
        "samples": sample_records(r3_df, ["event_id", "user", "service", "timestamp"])
    })

# Rule 4: Missing Encryption
r4_df = df.filter(col("encryption") == False)
r4_c = r4_df.count()
if r4_c > 0:
    risks.append({
        "risk_type": "Missing Encryption", "severity": "HIGH", "count": int(r4_c),
        "description": f"{r4_c:,} resources are unencrypted.",
        "samples": sample_records(r4_df, ["event_id", "user", "resource_type", "timestamp"])
    })

# Rule 5: Sensitive Data Not Masked
r5_df = df.filter(col("sensitive_data_masked") == False)
r5_c = r5_df.count()
if r5_c > 0:
    risks.append({
        "risk_type": "Sensitive Data Not Masked", "severity": "CRITICAL", "count": int(r5_c),
        "description": f"{r5_c:,} database operations exposed raw sensitive data.",
        "samples": sample_records(r5_df, ["event_id", "user", "resource_type", "timestamp"])
    })

# Rule 6: Suspicious API Activity
r6_df = df.filter((col("service") == "CloudTrail") & (col("action") == "StopLogging"))
r6_c = r6_df.count()
if r6_c > 0:
    risks.append({
        "risk_type": "Suspicious API Activity", "severity": "CRITICAL", "count": int(r6_c),
        "description": f"{r6_c:,} CloudTrail logging termination attempts.",
        "samples": sample_records(r6_df, ["event_id", "user", "source_ip", "timestamp"])
    })

# Rule 7: Unusual Geographic Login
RISKY_IPS = {"45.55.100.2", "103.21.244.0", "185.220.101.5"}
RISKY_REGS = {"cn-north-1", "ru-central1", "kp-region-1"}
r7_df = df.filter(col("source_ip").isin(list(RISKY_IPS)) | col("region").isin(list(RISKY_REGS)))
r7_c = r7_df.count()
if r7_c > 0:
    risks.append({
        "risk_type": "Login from Unusual Location", "severity": "HIGH", "count": int(r7_c),
        "description": f"{r7_c:,} suspicious regional/IP login operations.",
        "samples": sample_records(r7_df, ["event_id", "user", "source_ip", "region", "timestamp"])
    })

# Rule 8: Brute Force Failures
failed_attempts_df = df.filter(col("status") == "Failure")
brute_force_ips = failed_attempts_df.groupBy("source_ip") \
    .agg(spark_sum("failed_attempts").alias("total_failures")) \
    .filter(col("total_failures") > 10)
r8_c = brute_force_ips.count()
if r8_c > 0:
    total_failures = int(brute_force_ips.agg(spark_sum("total_failures")).collect()[0][0])
    risks.append({
        "risk_type": "Excessive Failed Logins (Brute Force)", "severity": "MEDIUM", "count": total_failures,
        "description": f"{r8_c} IPs show excessive brute force login failures ({total_failures} total).",
        "samples": [row.asDict() for row in brute_force_ips.limit(5).collect()]
    })

print(f"Rule evaluation completed. Seeded violations captured: {len(risks)}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 🤖 Step 5 — AI Anomaly Detection (Isolation Forest)
# MAGIC We cluster features on a per-user basis in Spark, aggregate the user behavior statistics, and train an Isolation Forest model to detect outlier users indicating active security threats.

# COMMAND ----------

from sklearn.ensemble import IsolationForest

# Group features at user scale in Spark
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

# Shift user aggregates to Pandas (safe size since user count is <1000)
user_features_pd = user_features_df.toPandas()

# Features array
feature_cols = ["total_events", "distinct_ips", "distinct_regions", "failed_events", "no_mfa_count", "public_access_count", "distinct_services", "failed_attempts_sum"]
X = user_features_pd[feature_cols].values

# Fit Isolation Forest
model = IsolationForest(n_estimators=200, contamination=0.05, random_state=42)
user_features_pd["anomaly_pred"]  = model.fit_predict(X)
user_features_pd["anomaly_score"] = model.score_samples(X)

anomalous = user_features_pd[user_features_pd["anomaly_pred"] == -1].sort_values("anomaly_score")
print(f"AI Model identified {len(anomalous)} anomalous user profiles.")

# Add to risks
for _, row in anomalous.iterrows():
    risks.append({
        "risk_type": "AI-Detected Anomalous User Behavior",
        "severity": "HIGH",
        "count": 1,
        "description": f"User '{row['user']}' flagged: {int(row['total_events'])} events across {int(row['distinct_regions'])} regions. Anomaly Score: {row['anomaly_score']:.3f}",
        "samples": [{
            "user": row["user"],
            "total_events": int(row["total_events"]),
            "distinct_ips": int(row["distinct_ips"]),
            "distinct_regions": int(row["distinct_regions"]),
            "failed_events": int(row["failed_events"]),
            "anomaly_score": round(float(row["anomaly_score"]), 4)
        }]
    })

# COMMAND ----------

# MAGIC %md
# MAGIC ## 💾 Step 6 — Scoring & S3 Export
# MAGIC Finally, we calculate the global compliance security rating and write the updated files directly to S3.

# COMMAND ----------

import boto3

# Calculate weights
weights = {"CRITICAL": 15, "HIGH": 8, "MEDIUM": 4, "LOW": 1}
deduction = sum(weights.get(r.get("severity", "LOW"), 1) for r in risks)
score = max(0, 100 - deduction)
grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"

compliance = {
    "score": score, "grade": grade, "total_risks": len(risks), "total_logs": total_records,
    "critical": sum(1 for r in risks if r.get("severity") == "CRITICAL"),
    "high": sum(1 for r in risks if r.get("severity") == "HIGH"),
    "medium": sum(1 for r in risks if r.get("severity") == "MEDIUM"),
    "low": sum(1 for r in risks if r.get("severity") == "LOW"),
    "generated_at": datetime.now(timezone.utc).isoformat()
}

# Serialize JSONs
score_json = json.dumps(compliance)
risks_json = json.dumps(risks)

print(f"\nFinal Compliance Posture Score: {score}/100 ({grade})")

# Write to S3 using boto3 directly from driver (compatible in Databricks clusters)
try:
    s3 = boto3.client("s3")
    s3.put_object(Bucket=AWS_S3_BUCKET, Key=f"{OUTPUT_DIR_KEY}/compliance_score.json", Body=score_json, ContentType="application/json")
    s3.put_object(Bucket=AWS_S3_BUCKET, Key=f"{OUTPUT_DIR_KEY}/risks.json", Body=risks_json, ContentType="application/json")
    print(f"\n[SUCCESS] Exported transformed metrics directly to s3://{AWS_S3_BUCKET}/{OUTPUT_DIR_KEY}/")
except Exception as e:
    print(f"\n[ERROR] Failed S3 direct export: {e}")
    print("Verify that your cluster has S3 write permissions attached to its IAM Role.")
