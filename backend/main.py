"""
Upgraded FastAPI Backend Server
───────────────────────────────
Includes:
- Hybrid storage engine (Local SQLite fallback or direct Amazon S3 JSON fetches).
- Real-time S3 change monitoring using fast ETag metadata queries.
- WebSocket server `/ws/compliance` to push instant, live metrics updates to browsers.
- Real-time background execution endpoint `/api/run-pipeline`.
"""
import os
import sys
import json
import sqlite3
import asyncio
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# Import S3 helper from same directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aws_s3_helper

# Load dotenv if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DB_PATH = "../data/compliance_results.db"

# ─── environment variables ──────────────────────────────────────────────────
# To enable S3 Storage Mode, set USE_S3_STORAGE=true and AWS_S3_BUCKET=<name> in your env
USE_S3_STORAGE = os.getenv("USE_S3_STORAGE", "false").lower() == "true"
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "")

app = FastAPI(
    title="CloudGuard AI Compliance API Server",
    description="Real-Time Big Data Cloud Compliance Anomaly Detection API",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── S3 Cache Layer (to serve HTTP APIs without repeating S3 downloads) ──
S3_COMPLIANCE_CACHE: Dict[str, Any] = {}
S3_RISKS_CACHE: List[Any] = []
S3_STATS_CACHE: Dict[str, Any] = {}
LAST_SEEN_ETAGS = {"score": None}
PIPELINE_RUNNING = False

# ─── SQLite Helpers ──────────────────────────────────────────────────────────
def get_db():
    if not os.path.exists(DB_PATH):
        raise HTTPException(
            status_code=503,
            detail="Local database not found. Please run: python spark_analyzer.py"
        )
    return sqlite3.connect(DB_PATH)

# ─── WebSocket Connection Manager ─────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"[WEBSOCKET] Client connected. Active clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            print(f"[WEBSOCKET] Client disconnected. Active clients: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                # Gracefully skip stale or closed sockets
                pass

manager = ConnectionManager()

# ─── WebSocket Endpoint ──────────────────────────────────────────────────────
@app.websocket("/ws/compliance")
async def websocket_compliance(websocket: WebSocket):
    """Establishes real-time push channel to client browsers."""
    await manager.connect(websocket)
    try:
        # Send initial data immediately upon connect so client gets fast screen render
        initial_payload = {
            "event": "connection_established",
            "storage_mode": "AWS_S3" if USE_S3_STORAGE else "SQLite",
            "bucket": AWS_S3_BUCKET if USE_S3_STORAGE else None,
            "pipeline_running": PIPELINE_RUNNING
        }
        await websocket.send_json(initial_payload)
        
        # Keep connection open
        while True:
            # We can receive ping/pong messages here if needed
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"[WEBSOCKET] Error: {e}")
        manager.disconnect(websocket)

# ─── Background S3 Polling Task ────────────────────────────────────────────────
async def monitor_s3_changes():
    """
    Periodically queries the AWS S3 output directory.
    If the compliance_score.json file changes (checked via ETag metadata),
    it pulls the new files, caches them, and broadcasts them to the active WebSockets.
    """
    global S3_COMPLIANCE_CACHE, S3_RISKS_CACHE, S3_STATS_CACHE, LAST_SEEN_ETAGS
    
    if not USE_S3_STORAGE:
        print("[MONITOR] S3 Storage disabled. Server is running in local SQLite mode.")
        return

    if not AWS_S3_BUCKET:
        print("[MONITOR] S3 Storage enabled but AWS_S3_BUCKET env variable is empty!")
        return

    print(f"[MONITOR] Starting S3 monitor. Ingesting from s3://{AWS_S3_BUCKET}/output/ every 3s")
    
    while True:
        try:
            # Check ETag without downloading
            etag = aws_s3_helper.get_s3_object_etag(AWS_S3_BUCKET, "output/compliance_score.json")
            
            if etag and etag != LAST_SEEN_ETAGS["score"]:
                print(f"[MONITOR] S3 Change Detected! ETag: {LAST_SEEN_ETAGS['score']} -> {etag}")
                LAST_SEEN_ETAGS["score"] = etag

                # Fetch fresh contents
                score_str = aws_s3_helper.read_s3_object_content(AWS_S3_BUCKET, "output/compliance_score.json")
                risks_str = aws_s3_helper.read_s3_object_content(AWS_S3_BUCKET, "output/risks.json")

                if score_str and risks_str:
                    score_data = json.loads(score_str)
                    risks_data = json.loads(risks_str)

                    # Update Server Caches
                    S3_COMPLIANCE_CACHE = score_data
                    S3_RISKS_CACHE = risks_data

                    # Aggregate Stats in memory for Charts
                    severity_counts = {}
                    top_categories = {}
                    for r in risks_data:
                        sev = r.get("severity", "LOW")
                        severity_counts[sev] = severity_counts.get(sev, 0) + 1
                        
                        cat = r.get("risk_type", "Other")
                        top_categories[cat] = top_categories.get(cat, 0) + r.get("count", 1)

                    S3_STATS_CACHE = {
                        "severity_breakdown": [{"severity": k, "count": v} for k, v in severity_counts.items()],
                        "top_risks": [{"risk_type": k, "count": v} for k, v in sorted(top_categories.items(), key=lambda x: x[1], reverse=True)[:8]]
                    }

                    # Broadcast the payload to all WebSocket connections
                    broadcast_payload = {
                        "event": "s3_updated",
                        "storage_mode": "AWS_S3",
                        "compliance_score": S3_COMPLIANCE_CACHE,
                        "risks": S3_RISKS_CACHE,
                        "stats": S3_STATS_CACHE,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
                    await manager.broadcast(broadcast_payload)
                    print(f"[MONITOR] Live real-time update broadcasted to dashboard!")

        except Exception as e:
            print(f"[MONITOR] Error during S3 checking loop: {e}")

        await asyncio.sleep(3)  # Poll S3 every 3 seconds

@app.on_event("startup")
async def startup_event():
    # Spawn S3 monitor task on start
    asyncio.create_task(monitor_s3_changes())

# ─── REST endpoints ──────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "title": "CloudGuard AI Compliance API Server",
        "storage_mode": "AWS_S3" if USE_S3_STORAGE else "SQLite",
        "s3_bucket": AWS_S3_BUCKET if USE_S3_STORAGE else None,
        "status": "running"
    }

@app.get("/api/compliance-score")
def get_compliance_score():
    """Returns the overall compliance health score and metrics."""
    if USE_S3_STORAGE:
        if not S3_COMPLIANCE_CACHE:
            # Trigger initial fetch if empty
            score_str = aws_s3_helper.read_s3_object_content(AWS_S3_BUCKET, "output/compliance_score.json")
            if score_str:
                return json.loads(score_str)
            raise HTTPException(status_code=404, detail="S3 compliance output file not found yet.")
        return S3_COMPLIANCE_CACHE
    
    # SQLite local Mode fallback
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM compliance_score WHERE id=1")
    row = c.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="No compliance data found. Run the Spark pipeline first.")
    keys = ["id","score","grade","total_risks","total_logs","critical","high","medium","low","generated_at"]
    return dict(zip(keys, row))

@app.get("/api/risks")
def get_risks(severity: Optional[str] = None):
    """Returns all detected compliance risks, optionally filtered by severity."""
    if USE_S3_STORAGE:
        risks = S3_RISKS_CACHE
        if not risks:
            risks_str = aws_s3_helper.read_s3_object_content(AWS_S3_BUCKET, "output/risks.json")
            if risks_str:
                risks = json.loads(risks_str)
            else:
                return {"total": 0, "risks": [], "storage_mode": "S3"}
        
        if severity:
            filtered = [r for r in risks if r.get("severity", "").upper() == severity.upper()]
            return {"total": len(filtered), "risks": filtered, "storage_mode": "S3"}
        
        # Sort by severity priority
        sorted_risks = sorted(
            risks,
            key=lambda x: 1 if x.get("severity") == "CRITICAL" else 2 if x.get("severity") == "HIGH" else 3 if x.get("severity") == "MEDIUM" else 4
        )
        return {"total": len(sorted_risks), "risks": sorted_risks, "storage_mode": "S3"}

    # SQLite local Mode fallback
    conn = get_db()
    c = conn.cursor()
    if severity:
        c.execute("SELECT * FROM risks WHERE UPPER(severity)=UPPER(?)", (severity,))
    else:
        c.execute("SELECT * FROM risks ORDER BY CASE severity WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END")
    rows = c.fetchall()
    conn.close()
    keys = ["id","risk_type","severity","count","description","samples"]
    results = []
    for row in rows:
        d = dict(zip(keys, row))
        d["samples"] = json.loads(d["samples"])
        results.append(d)
    return {"total": len(results), "risks": results, "storage_mode": "SQLite"}

@app.get("/api/stats")
def get_stats():
    """Returns aggregated statistics for charts."""
    if USE_S3_STORAGE:
        if not S3_STATS_CACHE:
            # Compute stats on the fly from cached risks
            get_risks() # ensure cache is warm
        return S3_STATS_CACHE

    # SQLite local Mode fallback
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT severity, COUNT(*) as count FROM risks GROUP BY severity")
    severity_rows = c.fetchall()
    c.execute("SELECT risk_type, count FROM risks ORDER BY count DESC LIMIT 8")
    top_risks = c.fetchall()
    conn.close()
    return {
        "severity_breakdown": [{"severity": r[0], "count": r[1]} for r in severity_rows],
        "top_risks": [{"risk_type": r[0], "count": r[1]} for r in top_risks],
    }

# ─── Asynchronous Subprocess Pipeline Invocation ─────────────────────────────
async def run_pipeline_subprocess():
    """Spawns the local spark_analyzer.py analysis as a separate process."""
    global PIPELINE_RUNNING
    PIPELINE_RUNNING = True
    print("[SUBPROCESS] Triggered Local Analytics compliance engine...")
    await manager.broadcast({"event": "pipeline_status", "status": "running"})
    
    try:
        # Executes: python spark_analyzer.py
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "spark_analyzer.py",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        
        if proc.returncode == 0:
            print("[SUBPROCESS] Local Compliance engine execution succeeded!")
            await manager.broadcast({"event": "pipeline_status", "status": "success"})
        else:
            print(f"[SUBPROCESS] Local Compliance engine failed (code {proc.returncode})!")
            print(f"Error output: {stderr.decode()}")
            await manager.broadcast({"event": "pipeline_status", "status": "failed"})
    except Exception as e:
        print(f"[SUBPROCESS] Error running subprocess pipeline: {e}")
        await manager.broadcast({"event": "pipeline_status", "status": "failed"})
    finally:
        PIPELINE_RUNNING = False

@app.post("/api/run-pipeline")
async def run_pipeline():
    """
    REST Endpoint that starts a scanning job in the background.
    """
    global PIPELINE_RUNNING
    if PIPELINE_RUNNING:
        raise HTTPException(status_code=409, detail="A compliance scan is already running.")
    
    # Trigger background subprocess task
    asyncio.create_task(run_pipeline_subprocess())
    return {"message": "Pipeline scan initiated in background.", "status": "started"}

@app.get("/api/pipeline-status")
def get_pipeline_status():
    """Returns whether the pipeline is actively running."""
    return {"running": PIPELINE_RUNNING, "storage_mode": "AWS_S3" if USE_S3_STORAGE else "SQLite"}
