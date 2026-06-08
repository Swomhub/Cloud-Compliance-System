# 🚀 AWS Production Deployment Manual — CloudGuard AI

Welcome! This beginner-friendly manual shows you exactly how to publish your web dashboard (FastAPI backend + Django frontend) to **Amazon Web Services (AWS)** using **AWS App Runner** (Amazon's most modern, simple, and serverless container deployment platform). 

Once deployed, your compliance dashboard will be publicly accessible from an HTTPS URL and fully integrated with your S3 bucket!

---

## 🗺️ Cloud Deployment Architecture

```
                       AWS PUBLIC INTERNET
                                │
             ┌──────────────────┴──────────────────┐
             ▼ (Port 8443 HTTPS)                   ▼ (Port 8443 HTTPS)
┌──────────────────────────┐          ┌──────────────────────────┐
│   AWS App Runner Server  │          │   AWS App Runner Server  │
│   - Django Dashboard UI  │          │   - FastAPI backend API  │
│   (gunicorn container)   │          │   (uvicorn container)    │
└──────────────────────────┘          └──────────────────────────┘
             │                                     │
             │ Connects via HTTPS                  │ Direct S3 Reads
             └───────────────────> ────────────────┘
                                           │
                                           ▼
                              ┌──────────────────────────┐
                              │     AWS S3 Storage       │
                              │ (compliance_score.json)  │
                              └──────────────────────────┘
```

---

## 📁 Part 1 — How to Push Your Code to GitHub

AWS App Runner connects directly to **GitHub** and automatically deploys your project whenever you push a change.

### Step 1.1: Install Git & Log In
1. Download and install [Git for Windows](https://git-scm.com/download/win) if you haven't already.
2. Open PowerShell or Command Prompt, and register your identity:
   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "your-email@example.com"
   ```

### Step 1.2: Create Your GitHub Repository
1. Log in to [GitHub](https://github.com/).
2. In the top-right corner, click the **`+`** icon and select **New repository**.
3. **Repository name**: Type `cloud-compliance-system`.
4. Choose **Private** (recommended for safety), leave other settings blank, and click **Create repository**.

### Step 1.3: Initialize Git and Push Your Project
1. Open PowerShell and go to your project root folder:
   ```bash
   cd c:\Users\Omkar\Downloads\cloud-compliance-system
   ```
2. Create a `.gitignore` file so we don't upload private credential keys:
   ```bash
   New-Item .gitignore -Value "**/__pycache__/\nbackend/.env\ndata/\n.git/"
   ```
3. Initialize git, stage your files, and push them to GitHub:
   ```bash
   git init
   git branch -M main
   git add .
   git commit -m "Initialize CloudGuard S3 Sockets Production Release"
   
   # Link to your repository (Replace with your actual GitHub URL!)
   git remote add origin https://github.com/your-github-username/cloud-compliance-system.git
   git push -u origin main
   ```

---

## 🚀 Part 2 — Deploy Backend API (AWS App Runner)

We will deploy your FastAPI backend. App Runner will read your `backend/Dockerfile` automatically and build the server.

### Step 2.1: Locate App Runner in AWS
1. Log in to your [AWS Management Console](https://aws.amazon.com/console/).
2. In the top search bar, type **App Runner** and click the first service result.
3. Click the orange button named **Create service**.

### Step 2.2: Link GitHub Repository
1. Under **Source**: Select **Source code repository**.
2. Under **Connect to GitHub**: Click **Add new** (if you haven't connected AWS to your GitHub yet) and follow the simple on-screen authorization prompts.
3. Under **Repository**: Select your `cloud-compliance-system` repository.
4. Under **Branch**: Select `main`.
5. Under **Deployment settings**: Select **Automatic** (this ensures any future git pushes instantly redeploy your site!). Click **Next**.

### Step 2.3: Configure App Build Settings
1. Under **Configure build**: Select **Use a configuration file**.
2. Scroll down and enter:
   - **Runtime**: Select **Python 3**.
   - **Build command**: Leave blank (our `Dockerfile` handles this).
   - **Start command**: Leave blank.
   - **Port**: Type **`8000`** (this is the port FastAPI listens on!). Click **Next**.

### Step 2.4: Service Configuration (Environment & IAM)
1. **Service name**: Type `cloudguard-backend-api`.
2. Scroll to the **Environment variables** section. We must add the `.env` settings here so the cloud server knows where to fetch S3 logs:
   - Click **Add environment variable** and add these 5 variables:
     * `USE_S3_STORAGE` = `true`
     * `AWS_S3_BUCKET` = `<bucket-name>`
     * `AWS_ACCESS_KEY_ID` = *(Your AWS Access Key ID)*
     * `AWS_SECRET_ACCESS_KEY` = *(Your AWS Secret Access Key)*
     * `AWS_DEFAULT_REGION` = `ap-south-1` (or your S3 region code)
3. Scroll to the bottom, click **Next**, verify your settings, and click **Create & deploy**.

AWS will build your container and give you a public URL (e.g., `https://xxxxxx.ap-south-1.awsapprunner.com`). **Copy this URL!** You will need it for the frontend.

---

## 🖥️ Part 3 — Deploy Frontend Dashboard (AWS App Runner)

Now we will deploy the Django user interface.

### Step 3.1: Create Frontend Service
1. On the AWS App Runner console, click **Create service** again.
2. Select the same GitHub repository and `main` branch. Click **Next**.
3. Under **Configure build**: Select **Use a configuration file**.
4. Scroll down and enter:
   - **Runtime**: Select **Python 3**.
   - **Port**: Type **`8080`** (this is the port Django/Gunicorn listens on!). Click **Next**.

### Step 3.2: Configure Dashboard Environment
1. **Service name**: Type `cloudguard-dashboard-ui`.
2. Scroll to **Environment variables**. Add this 1 variable:
   - `FASTAPI_BASE_URL` = *(Paste the Backend API URL you copied in Part 2, for example: `https://xxxxxx.ap-south-1.awsapprunner.com`)*
3. Scroll to the bottom, click **Next**, and click **Create & deploy**.

Once deployed, AWS will give you a public URL for your Django dashboard. **Click it, and your live cloud dashboard is open to the world!** 🌎🎉

---

## 📈 Part 4 — Additive Logs Generation (Append Mode)

Currently, the log generator has been upgraded with **Append Mode** (`--append`). Every time you run it, it pulls the existing S3 records, appends the new logs chronologically, and uploads them, letting you stack data dynamically (50k -> 100k -> 150k logs).

### How to Run an Additive Upload

To generate another 50,000 logs and append them directly in your AWS S3 bucket:
1. Open PowerShell and run this command:
   ```bash
   cd backend
   python generate_big_data.py --count 50000 --upload --append --bucket cloud-compliance-530138265825-ap-south-1-an
   ```

2. Watch the terminal logs verify the S3 merge:
   ```
   [INFO] Querying S3 for existing dataset at s3://<bucket-name>/input/cloud_logs.json...
   [SUCCESS] Loaded 50,000 existing log records.
   [INFO] Generating 50,000 new log records (8% risky)...
   [SUCCESS] Dataset written to '../data/cloud_logs.json'
     - Newly Generated: 50,000
     - Total Aggregate: 100,000
     - Format         : Line-delimited JSON-Lines (NDJSON)
   [AWS S3] Uploading '../data/cloud_logs.json' to 's3://<bucket-name>/input/cloud_logs.json'...
   [SUCCESS] Expanded log dataset uploaded to s3://<bucket-name>/input/cloud_logs.json
   ```

3. **Run Databricks**: 
   - Open your Databricks cluster notebook and click **Run All**.
   - Because PySpark natively processes dynamically sized datasets, the Databricks engine will ingest the full 100,000 logs, run identical analysis, and write the updated compliance score and risks back to S3.
   - **Your live AWS Dashboard URL will instantly update on-screen in real-time**!
