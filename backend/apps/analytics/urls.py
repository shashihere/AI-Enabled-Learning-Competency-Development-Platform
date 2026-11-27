from django.urls import path

from apps.analytics.views import (
    DashboardAnalyticsView,
    DepartmentAnalyticsView,
    ReportsView,
)

urlpatterns = [
    path("dashboard/", DashboardAnalyticsView.as_view(), name="analytics-dashboard"),
    path("departments/", DepartmentAnalyticsView.as_view(), name="analytics-departments"),
    path("reports/", ReportsView.as_view(), name="analytics-reports"),
]
