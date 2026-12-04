from django.urls import path

from .views import (
    JobCancelView,
    JobClassifyPreviewView,
    JobCloseView,
    JobDetailView,
    JobImagesUploadView,
    JobListCreateView,
)

urlpatterns = [
    path("jobs/classify", JobClassifyPreviewView.as_view(), name="job-classify"),
    path("jobs", JobListCreateView.as_view(), name="job-list-create"),
    path("jobs/<uuid:id>", JobDetailView.as_view(), name="job-detail"),
    path("jobs/<uuid:id>/images", JobImagesUploadView.as_view(), name="job-images-upload"),
    path("jobs/<uuid:id>/close", JobCloseView.as_view(), name="job-close"),
    path("jobs/<uuid:id>/cancel", JobCancelView.as_view(), name="job-cancel"),
]
