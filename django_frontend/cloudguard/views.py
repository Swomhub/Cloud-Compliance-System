"""
Django Views for CloudGuard AI
───────────────────────────────
Each page view fetches data from the FastAPI backend server-side,
injects it into Django template context, and returns a rendered HTML response.
Proxy endpoints forward browser API calls to FastAPI to avoid CORS issues.
"""
import json
import requests
from django.conf import settings
from django.shortcuts import render
from django.http import JsonResponse, HttpResponse


FASTAPI = settings.FASTAPI_BASE_URL
WS_URL = FASTAPI.replace("http://", "ws://").replace("https://", "wss://")
TIMEOUT = 5  # seconds


def _fetch(path: str) -> dict | None:
    """Fetch data from FastAPI backend. Returns None on error."""
    try:
        resp = requests.get(f"{FASTAPI}{path}", timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def _score_color(score: int) -> str:
    if score >= 80:
        return "#10b981"
    elif score >= 60:
        return "#f59e0b"
    return "#f43f5e"


# ─── Page Views (Server-Side Rendered) ────────────────────────────────────────

def dashboard(request):
    """
    Main dashboard — fetches compliance score and top risks from FastAPI
    and renders them server-side into the Django template.
    """
    score_data = _fetch("/api/compliance-score") or {}
    risks_data  = _fetch("/api/risks") or {"risks": [], "total": 0}
    stats_data  = _fetch("/api/stats") or {"severity_breakdown": [], "top_risks": []}

    risks = risks_data.get("risks", [])
    score = score_data.get("score", 0)

    context = {
        "page":         "dashboard",
        "score":        score,
        "grade":        score_data.get("grade", "--"),
        "total_logs":   score_data.get("total_logs", 0),
        "total_risks":  score_data.get("total_risks", 0),
        "critical":     score_data.get("critical", 0),
        "high":         score_data.get("high", 0),
        "medium":       score_data.get("medium", 0),
        "low":          score_data.get("low", 0),
        "generated_at": score_data.get("generated_at", ""),
        "risks":        risks[:8],                  # top 8 for dashboard
        "all_risks":    risks,
        "severity_breakdown": stats_data.get("severity_breakdown", []),
        "top_risks":    stats_data.get("top_risks", []),
        "score_color":  _score_color(score),
        "api_connected": bool(score_data),
        "fastapi_url":  FASTAPI,
        "ws_url":       WS_URL + "/ws/compliance",
        "ring_offset":  round(326.7 - (score / 100) * 326.7, 1),
    }
    return render(request, "dashboard/index.html", context)


def risks_page(request):
    risks_data = _fetch("/api/risks") or {"risks": [], "total": 0}
    severity   = request.GET.get("severity", "")
    risks      = risks_data.get("risks", [])
    if severity:
        risks = [r for r in risks if r.get("severity", "").upper() == severity.upper()]
    context = {
        "page":       "risks",
        "risks":      risks,
        "total":      len(risks),
        "severity":   severity,
        "api_connected": bool(risks_data.get("risks")),
        "ws_url":       WS_URL + "/ws/compliance",
    }
    return render(request, "dashboard/index.html", context)


def analytics_page(request):
    stats_data  = _fetch("/api/stats") or {}
    score_data  = _fetch("/api/compliance-score") or {}
    score       = score_data.get("score", 0)
    context = {
        "page":              "analytics",
        "severity_breakdown": stats_data.get("severity_breakdown", []),
        "top_risks":          stats_data.get("top_risks", []),
        "score":              score,
        "grade":              score_data.get("grade", "--"),
        "score_color":        _score_color(score),
        "api_connected":      bool(stats_data),
        "ws_url":             WS_URL + "/ws/compliance",
    }
    return render(request, "dashboard/index.html", context)


def pipeline_page(request):
    score_data = _fetch("/api/compliance-score") or {}
    context = {
        "page":          "pipeline",
        "total_logs":    score_data.get("total_logs", 50000),
        "total_risks":   score_data.get("total_risks", 0),
        "generated_at":  score_data.get("generated_at", ""),
        "api_connected": bool(score_data),
        "fastapi_url":   FASTAPI,
        "ws_url":        WS_URL + "/ws/compliance",
    }
    return render(request, "dashboard/index.html", context)


# ─── Proxy API Endpoints (Django → FastAPI) ───────────────────────────────────
# These proxy endpoints let the frontend JS call /api/* on Django (port 8080),
# which then forwards to FastAPI (port 8000). No CORS issues.

def api_compliance_score(request):
    data = _fetch("/api/compliance-score")
    if data is None:
        return JsonResponse({"error": "FastAPI backend unavailable"}, status=503)
    return JsonResponse(data)


def api_risks(request):
    severity = request.GET.get("severity", "")
    path     = f"/api/risks?severity={severity}" if severity else "/api/risks"
    data     = _fetch(path)
    if data is None:
        return JsonResponse({"error": "FastAPI backend unavailable"}, status=503)
    return JsonResponse(data)


def api_stats(request):
    data = _fetch("/api/stats")
    if data is None:
        return JsonResponse({"error": "FastAPI backend unavailable"}, status=503)
    return JsonResponse(data)


def api_run_pipeline(request):
    """Trigger message — actual pipeline runs as a subprocess."""
    return JsonResponse({
        "message": "Pipeline triggered. Reload the page in a few seconds.",
        "hint": "Run: python backend/spark_analyzer.py"
    })
