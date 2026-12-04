from django.urls import path

from .views import (
    MyCertificateDeleteView,
    MyCertificateListCreateView,
    MyPortfolioDetailView,
    MyPortfolioImageDeleteView,
    MyPortfolioImagesUploadView,
    MyPortfolioListCreateView,
    MySkillDeleteView,
    MySkillListCreateView,
)

urlpatterns = [
    path("craftsmen/me/portfolio", MyPortfolioListCreateView.as_view(), name="my-portfolio-list"),
    path("craftsmen/me/portfolio/<uuid:id>", MyPortfolioDetailView.as_view(), name="my-portfolio-detail"),
    path("craftsmen/me/portfolio/<uuid:id>/images", MyPortfolioImagesUploadView.as_view(), name="my-portfolio-images"),
    path(
        "craftsmen/me/portfolio/<uuid:id>/images/<uuid:image_id>",
        MyPortfolioImageDeleteView.as_view(),
        name="my-portfolio-image-delete",
    ),
    path("craftsmen/me/skills", MySkillListCreateView.as_view(), name="my-skills-list"),
    path("craftsmen/me/skills/<uuid:id>", MySkillDeleteView.as_view(), name="my-skill-delete"),
    path("craftsmen/me/certificates", MyCertificateListCreateView.as_view(), name="my-certificates-list"),
    path("craftsmen/me/certificates/<uuid:id>", MyCertificateDeleteView.as_view(), name="my-certificate-delete"),
]
