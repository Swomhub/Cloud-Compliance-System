"""
Django URL Configuration for CloudGuard AI
"""
from django.urls import path
from cloudguard import views

urlpatterns = [
    # Main dashboard (server-side rendered)
    path('', views.dashboard, name='dashboard'),
    path('risks/', views.risks_page, name='risks'),
    path('analytics/', views.analytics_page, name='analytics'),
    path('pipeline/', views.pipeline_page, name='pipeline'),

    # Django proxy endpoints (forward to FastAPI — avoids CORS from browser)
    path('api/compliance-score/', views.api_compliance_score, name='api_score'),
    path('api/risks/', views.api_risks, name='api_risks'),
    path('api/stats/', views.api_stats, name='api_stats'),
    path('api/run-pipeline/', views.api_run_pipeline, name='api_pipeline'),
]
