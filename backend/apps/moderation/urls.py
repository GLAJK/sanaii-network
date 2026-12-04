from django.urls import path

from .views import MyReportsListView, ReportCreateView

urlpatterns = [
    path("reports", ReportCreateView.as_view(), name="report-create"),
    path("reports/me", MyReportsListView.as_view(), name="report-my-list"),
]
