from django.urls import path

from .views import (
    JobQuotesListCreateView,
    QuoteAcceptView,
    QuoteDetailView,
    QuoteRejectView,
    QuoteWithdrawView,
)

urlpatterns = [
    path("jobs/<uuid:id>/quotes", JobQuotesListCreateView.as_view(), name="job-quotes"),
    path("quotes/<uuid:id>", QuoteDetailView.as_view(), name="quote-detail"),
    path("quotes/<uuid:id>/accept", QuoteAcceptView.as_view(), name="quote-accept"),
    path("quotes/<uuid:id>/reject", QuoteRejectView.as_view(), name="quote-reject"),
    path("quotes/<uuid:id>/withdraw", QuoteWithdrawView.as_view(), name="quote-withdraw"),
]
