# ☁️ CloudGuard AI — Cloud Compliance & Risk Detection System

[![Python Version](https://img.shields.io/badge/Python-3.9+-blue.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Django](https://img.shields.io/badge/Django-6.0+-092e20.svg?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Scikit-Learn](https://img.shields.io/badge/scikit--learn-AI%20Anomaly-orange.svg?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)

**CloudGuard AI** is a state-of-the-art Cloud Compliance & Risk Detection system designed for high-performance log analysis and AI-driven anomaly detection. Built to process large-scale CloudTrail and AWS audit logs, the application runs 8 deterministic compliance rule engines alongside an unsupervised Isolation Forest machine learning model to automatically identify user behavior anomalies.

The frontend is served via a premium, dark-mode **Django 6.0** dashboard, interfacing with a high-performance **FastAPI** REST backend.

---

## 🗺️ Architecture Overview

The system follows a modern decoupled architecture where Django handles routing, server-side template rendering, and assets, while FastAPI serves high-performance REST endpoints and performs database integrations with SQLite.

```
                  ┌──────────────────────────────────────────┐
                  │           Browser / Client               │
                  └────────────────────┬─────────────────────┘
                                       │
                        HTTP Requests  │  (Port 8080)
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │       Django Frontend Web Server         │
                  └────────────────────┬─────────────────────┘
                                       │
                        Proxy API      │  Fetch Logs / Scores
                        Requests       │  (Port 8000)
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │            FastAPI REST API              │
                  └────────────────────┬─────────────────────┘
                                       │
                        Query / Write  │
                                       ▼
                  ┌──────────────────────────────────────────┐
                  │               SQLite DB                  │
                  └──────────────────────────────────────────┘
                                       ▲
                                       │ Read / Write
                  ┌────────────────────┴─────────────────────┐
                  │    Big Data Analytics & AI Pipeline      │
                  │      (Pandas + Isolation Forest)         │
                  └──────────────────────────────────────────┘
```

---

## 📁 Repository Structure

```
cloud-compliance-system/
├── backend/
│   ├── generate_big_data.py       → Step 1: Generates simulated CloudTrail logs (NDJSON format)
│   ├── spark_analyzer.py          → Step 2: Ingests logs, runs rule checks, and runs Isolation Forest AI
│   ├── main.py                    → Step 3: FastAPI REST API (runs on Port 8000)
│   ├── requirements.txt           → Core Python dependencies
│   ├── .env.example               → Template for environment credentials
│   └── Dockerfile                 → Dockerization script for local or cloud container hosting
│
├── django_frontend/
│   ├── manage.py                  → Django CLI utility
│   └── cloudguard/
│       ├── settings.py            → Django settings (reads from environment variables)
│       ├── urls.py                → Django dashboard URL routing
│       ├── views.py               → Views mapping and FastAPI proxy fetch logic
│       ├── templates/dashboard/   → Clean server-side HTML templates
│       └── static/
│           ├── css/style.css      │ Premium CSS system (smooth dark styling)
│           └── js/app.js          │ Dynamic UI micro-animations and data polling
│
├── terraform/                     → Infrastructure-as-Code for cloud provisioning
│   ├── main.tf                    → S3 bucket and IAM configurations
│   └── variables.tf               → Configuration variables for deployment
│
├── AWS_DEPLOYMENT.md              │ AWS App Runner deployment guide
│
└── DATABRICKS_DEPLOYMENT.md       │ PySpark Databricks integration manual
```

---

## 🔐 Security & Credentials Configuration

Before pushing to GitHub or running the code in production, ensure that you never commit real credential keys.

1. **Environment Variables**: Copy the sample environment template in the `backend` folder:
   ```bash
   cp backend/.env.example backend/.env
   ```
2. **Configure `.env`**: Fill in your actual AWS configurations in `backend/.env`.
   ```env
   USE_S3_STORAGE=true
   AWS_S3_BUCKET=your-compliance-s3-bucket-name
   AWS_ACCESS_KEY_ID=YOUR_AWS_ACCESS_KEY_ID
   AWS_SECRET_ACCESS_KEY=YOUR_AWS_SECRET_ACCESS_KEY
   AWS_DEFAULT_REGION=ap-south-1
   ```
3. **Git Ignore**: A pre-configured `.gitignore` handles shielding files like `.env`, `data/` logs, and compiled Python caches (`__pycache__/`) from being tracked by git.

---

## 🚀 Getting Started

Follow these step-by-step instructions to get your local environment set up and running:

### Step 1: Install Dependencies
Run the following commands to install backend requirements and core django packages:
```bash
cd backend
pip install -r requirements.txt
pip install django requests
```

### Step 2: Generate Simulated CloudTrail Logs
Synthesize a big-data log environment (generates 50,000 logs by default):
```bash
cd backend
python generate_big_data.py
```
*Output:*
```
[INFO] Generating 50,000 log records (8% risky)...
[SUCCESS] Dataset written to '../data/cloud_logs.json'
```

### Step 3: Run the Analytics & Machine Learning Pipeline
Analyze logs using chunked partition loads (mirroring distributed memory structures) and train the Isolation Forest anomaly detection model:
```bash
cd backend
python spark_analyzer.py
```
*Output:*
```
[ENGINE] Loaded 50,000 records across 10 partitions
[ENGINE] Running 8 rule-based compliance checks...
[AI] Training Isolation Forest on 52 user profiles...
[RESULT] Compliance Score: 0/100 (Grade: F)
[DB] Saved 11 risk records successfully.
```

### Step 4: Launch the FastAPI Backend
Start the high-performance API server (Port 8000):
```bash
cd backend
uvicorn main:app --reload --port 8000
```
* FastAPI Endpoint: [http://127.0.0.1:8000](http://127.0.0.1:8000)
* Interactive Swagger Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Step 5: Start the Django Frontend
In a separate terminal window, launch the user interface dashboard (Port 8080):
```bash
cd django_frontend
python manage.py runserver 8080
```
* Live Dashboard Webpage: [http://localhost:8080/](http://localhost:8080/)

---

## 🔍 Risk Engine & Detection Categories

The system checks for key cloud compliance violations and suspicious user behaviors:

| Severity | Risk Class | Detection Mechanism | Description |
| :--- | :--- | :--- | :--- |
| 🔴 **CRITICAL** | Public S3 Bucket | Rule-based (Pattern Match) | Identifies S3 buckets exposed to the public internet |
| 🔴 **CRITICAL** | Sensitive Data Exposed | Rule-based (Regex Engine) | Detects unmasked PII, AWS API keys, or credentials in logs |
| 🔴 **CRITICAL** | Audit StopLogging | Rule-based (CloudTrail Event) | Catches attempts to disable CloudTrail log collection |
| 🟠 **HIGH** | Privilege Escalation | Rule-based (IAM Event) | Detects policies granting wildcards (`*`) or full Admin access |
| 🟠 **HIGH** | Missing Encryption | Rule-based (Schema Check) | Alerts on unencrypted storage volumes or databases |
| 🟠 **HIGH** | Unusual Geo-Login | Rule-based (IP geolocation) | Triggers on logins originating from unsanctioned regions |
| 🟠 **HIGH** | Anomalous Behavior | Unsupervised Machine Learning | Isolation Forest flags users performing abnormal volume or type of actions |
| 🟡 **MEDIUM** | MFA Disabled | Rule-based (IAM Status) | Flags user accounts logging in without Multi-Factor Authentication |
| 🟡 **MEDIUM** | Brute Force Attacks | GroupBy / Aggregation | Detects excessive failed login attempts from a single IP source |

---

## ☁️ Production Deployment

For deploying the platform to AWS in production, refer to the included guides:
- 🚀 **[AWS Deployment Guide](file:///c:/Users/Omkar/Downloads/cloud-compliance-system/AWS_DEPLOYMENT.md)**: Deploy your FastAPI and Django environments using AWS App Runner.
- 📊 **[Databricks PySpark Integration Guide](file:///c:/Users/Omkar/Downloads/cloud-compliance-system/DATABRICKS_DEPLOYMENT.md)**: Scale the solution to production big data workloads using Apache Spark.

---

*Built with passion for security compliance, big data analytics, and cloud auditing.*
