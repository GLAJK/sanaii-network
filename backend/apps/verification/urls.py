from django.urls import path

from .views import (
    CompanyVerificationListCreateView,
    CraftsmanApplicationCreateView,
    CraftsmanApplicationDetailView,
    CraftsmanApplicationDocumentsUploadView,
    MyCompanyVerificationsView,
    MyCraftsmanApplicationsView,
)

urlpatterns = [
    path("craftsman-applications", CraftsmanApplicationCreateView.as_view(), name="craftsman-application-create"),
    path("craftsman-applications/me", MyCraftsmanApplicationsView.as_view(), name="craftsman-application-my-list"),
    path("craftsman-applications/<uuid:id>", CraftsmanApplicationDetailView.as_view(), name="craftsman-application-detail"),
    path(
        "craftsman-applications/<uuid:id>/documents",
        CraftsmanApplicationDocumentsUploadView.as_view(),
        name="craftsman-application-documents",
    ),
    path("company-verifications", CompanyVerificationListCreateView.as_view(), name="company-verification-create"),
    path("company-verifications/me", MyCompanyVerificationsView.as_view(), name="company-verification-my-list"),
]
