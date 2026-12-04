from django.urls import path

from .views import CompanyTeamMatchView, EstimatePriceView, JobMatchesView

urlpatterns = [
    path("jobs/<uuid:id>/matches", JobMatchesView.as_view(), name="job-matches"),
    path("jobs/<uuid:id>/team-match", CompanyTeamMatchView.as_view(), name="job-team-match"),
    path("jobs/estimate-price", EstimatePriceView.as_view(), name="job-estimate-price"),
]
