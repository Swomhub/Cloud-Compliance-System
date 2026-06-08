# 📖 CloudGuard AI — AWS & Databricks Real-Time Deployment Manual

Welcome! This step-by-step manual is designed specifically for **beginners**. It outlines exactly where to go, what to click, and how to configure both **Amazon Web Services (AWS)** and **Databricks** to run your cloud compliance pipeline.

No prior experience with AWS or Databricks is required!

---

## 🗺️ Architectural Overview

Before starting, let's understand the flow:
1. **Logs Ingestion**: Your server generates cloud activity logs and uploads them to your **AWS S3 Input Bucket** (`s3://<your-bucket-name>/input/`).
2. **Databricks PySpark Analysis**: A Databricks Spark cluster runs our PySpark code (`compliance_pipeline_notebook.py`), reads S3 logs, performs Exploratory Data Analysis (EDA) charts, and executes security calculations.
3. **AWS S3 Output Storage**: Databricks writes compliance results directly back to your **AWS S3 Output Bucket** (`s3://<your-bucket-name>/output/`).
4. **Live Real-time Dashboard**: The local FastAPI application polls S3 metadata (checking for changes) and instantly pushes new data to your Django web browser dashboard via a **WebSocket Connection**.

---

## 🛠️ Phase 1 — Provision AWS S3 Storage (AWS Console)

We will create a secure S3 storage bucket to hold the input log files and final compliance report JSON objects.

### Step 1.1: Log in to AWS and Navigate to S3
1. Open your web browser and navigate to the [AWS Management Console](https://aws.amazon.com/console/).
2. Log in with your AWS Account Credentials (Root or IAM User).
3. At the very top of the screen, locate the search bar. Type **S3** and click the first option named **S3 (Scalable Storage in the Cloud)**.

### Step 1.2: Create Your S3 Bucket
1. On the S3 Dashboard, click the prominent orange button named **Create bucket** on the right side.
2. In the **General Configuration** section:
   - **Bucket name**: Type a globally unique name (for example: `cloudguard-compliance-logs-yourname`). *Note: Bucket names must be all lowercase, contain no spaces, and be unique across all AWS users globally.*
   - **AWS Region**: Select the region closest to you. We recommend using **US East (N. Virginia) `us-east-1`** or **US West (Oregon) `us-west-2`**. Remember this region; you will need it later!
3. Leave all other default settings exactly as they are (including **Block all public access** enabled, which is standard security best practice!).
4. Scroll to the very bottom of the page and click the orange **Create bucket** button.

### Step 1.3: Create "input" and "output" Folders
1. You will be returned to the S3 bucket list. Click the name of the bucket you just created.
2. Inside your bucket dashboard, click the **Create folder** button.
3. Under **Folder name**, type `input` (lowercase). Click **Create folder** at the bottom.
4. Click the **Create folder** button again. Under **Folder name**, type `output` (lowercase). Click **Create folder** at the bottom.

Your S3 storage structure is now complete! 🎉
- Log location: `s3://<your-bucket-name>/input/`
- Results location: `s3://<your-bucket-name>/output/`

---

## 🔐 Phase 2 — Generate AWS Security Credentials

To let your local dashboard and Databricks read/write S3 files, you need AWS Access Keys.

### Step 2.1: Go to IAM (Identity & Access Management)
1. In the search bar at the top of the AWS Console, search for **IAM** and click on it.
2. On the left sidebar menu, click on **Users**.
3. If you already have a user, click its name. If not, click **Create user**:
   - **User name**: Type `cloudguard-admin`. Click **Next**.
   - **Set permissions**: Select **Attach policies directly**.
   - In the policy search list, search for **AmazonS3FullAccess**. Check the box next to it.
   - Click **Next**, then click **Create user**.

### Step 2.2: Create Access Keys
1. In the **Users** list, click on your newly created user (`cloudguard-admin`).
2. Navigate to the **Security credentials** tab.
3. Scroll down to the **Access keys** section and click **Create access key**.
4. Select **Local code** (or **Other**), click **Next**.
5. Click **Create access key**.
6. ⚠️ **IMPORTANT**: You will see your **Access Key ID** and **Secret Access Key**. 
   - Click **Download .csv file** to save them securely.
   - *Warning: This is the only time you will ever be shown your Secret Access Key. If you close this page without copying it, you will have to delete this key and generate a new one!*

---

## 🧱 Phase 3 — Configure Your Local Dashboard (FastAPI & Django)

We will connect your local computer to your S3 bucket.

### Step 3.1: Create your `.env` Environment File
1. Open your project codebase on your computer.
2. Inside the `backend/` directory, create a new text file and name it exactly: `.env`
3. Paste the following configuration, substituting your AWS keys and bucket name:

```env
# Enable Cloud-Native S3 Storage
USE_S3_STORAGE=true
AWS_S3_BUCKET=cloudguard-compliance-logs-yourname

# AWS Credentials (Paste the keys you downloaded in Phase 2)
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MG/bPxRfiCYEXAMP
AWS_DEFAULT_REGION=us-east-1
```

*Note: The local FastAPI backend will automatically load these credentials from the `.env` file upon startup and establish the real-time S3 change monitoring.*

---

## ⚡ Phase 4 — Import & Run in Databricks

Now we will configure the distributed PySpark engine inside Databricks.

### Step 4.1: Log in to Databricks
1. Log in to your Databricks Workspace (AWS, Azure, GCP, or Databricks Community Edition).
2. On the left sidebar menu, click on **Workspaces** (represented by a folder icon).

### Step 4.2: Import the Interactive Compliance Notebook
1. Navigate to your user workspace directory: **Workspace** -> **Users** -> **`your-email@corp.com`**.
2. Click the **three dots (...)** next to your username folder, then click **Import** -> **File**.
3. Browse and select the file `backend/compliance_pipeline_notebook.py` from this project.
4. Databricks will automatically parse the file and convert it into a gorgeous, cell-based notebook!

### Step 4.3: Configure S3 Credentials in Databricks
To let your Databricks Spark cluster connect to S3, you need to input your AWS keys.
1. At the top of your imported Notebook, locate **Cell 1** where it sets `AWS_S3_BUCKET`. Change the value to match your S3 bucket name:
   ```python
   AWS_S3_BUCKET = "cloudguard-compliance-logs-yourname"
   ```
2. To hook up credentials securely in Databricks, we configure the Spark cluster session. Locate the cluster selection dropdown in the top bar of the notebook, and ensure a cluster is selected.
3. If you want to connect S3 using Access Keys directly inside the notebook (helpful for beginners), add these lines to the top of **Cell 2** (the Ingestion cell):
   ```python
   # Mount S3 Access Credentials directly into the active Spark Session
   spark.sparkContext._jsc.hadoopConfiguration().set("fs.s3a.access.key", "YOUR_AWS_ACCESS_KEY_ID")
   spark.sparkContext._jsc.hadoopConfiguration().set("fs.s3a.secret.key", "YOUR_AWS_SECRET_ACCESS_KEY")
   spark.sparkContext._jsc.hadoopConfiguration().set("fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
   ```
   *(Replace `YOUR_AWS_ACCESS_KEY_ID` and `YOUR_AWS_SECRET_ACCESS_KEY` with the keys you generated in Phase 2)*

---

## 🚀 Running Your Real-Time Compliance Scanning Pipeline

Let's test the entire pipeline!

### Step 5.1: Generate Logs and Upload to S3
1. Open a command terminal on your computer.
2. Run the big data generator to simulate 50,000 log records and upload them directly to your S3 input folder:
   ```bash
   cd backend
   pip install -r requirements.txt
   python generate_big_data.py --upload --bucket cloudguard-compliance-logs-yourname
   ```
3. Look at your terminal output. You should see:
   ```
   [INFO] Generating 50,000 log records (8% risky)...
   [SUCCESS] Dataset written to '../data/cloud_logs.json'
   [AWS S3] Uploading '../data/cloud_logs.json' to 's3://cloudguard-compliance-logs-yourname/input/cloud_logs.json'...
   [SUCCESS] Log dataset uploaded to s3://cloudguard-compliance-logs-yourname/input/cloud_logs.json
   ```

### Step 5.2: Start the Web Dashboard Servers Local
1. Keep the local backend running. Run the FastAPI server:
   ```bash
   cd backend
   uvicorn main:app --reload --port 8000
   ```
2. Open a **second terminal** and run the Django frontend server:
   ```bash
   cd django_frontend
   python manage.py runserver 8080
   ```
3. Open your browser and navigate to **`http://localhost:8080/`**.
4. In the bottom sidebar, you will see a badge showing: **`S3 Store: cloudguard-compliance-logs-yourname`** with a green dot. The dashboard is now connected to S3 and listening for changes in real-time!

### Step 5.3: Run the Databricks Processing Pipeline
1. Go back to your Databricks Notebook in your web browser.
2. Click **Run All** in the top-right corner of the notebook.
3. Watch the cells execute:
   - **Step 3 (EDA)**: You will see gorgeous, interactive tables and graphs generated automatically in Databricks showing log frequencies, regional maps, and user failed attempts.
   - **Step 4 & 5**: The distributed Spark engine filters the logs and runs the Isolation Forest AI.
   - **Step 6**: The final calculated outputs are written back to S3.
4. **The Magic Moment**: Keep your **`http://localhost:8080/`** browser tab visible next to your Databricks tab. The moment the Databricks notebook finishes its last cell and writes the outputs, **your local dashboard will instantly shift and animate in real-time**!
   - The compliance gauge ring will slide and count to the new score.
   - The interactive Chart.js charts will update their shapes with fluid transitions.
   - The detailed list of detected risk cards will inject on-screen with clean fade-in animations!

You have successfully published, processed, and built a real-time AWS & Databricks compliance dashboard! 🎓🚀
