from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('dashboard', views.AnalyticsDashboardView.as_view(), name='dashboard'),
    path('refresh', views.AnalyticsRefreshView.as_view(), name='refresh'),
]
