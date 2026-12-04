from django.urls import path

from .views import CompanyPublicDetailView

urlpatterns = [
    path("companies/<uuid:id>", CompanyPublicDetailView.as_view(), name="company-detail"),
]
