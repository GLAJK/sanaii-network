from django.urls import path

from .views import (
    CraftsmanDiscoveryListView,
    CraftsmanMapDataView,
    CraftsmanPublicDetailView,
    MyProfileAssistantView,
    MyProfileView,
    MyServiceAreaDeleteView,
    MyServiceAreaListCreateView,
)

urlpatterns = [
    path("profiles/me", MyProfileView.as_view(), name="profile-me"),
    path("craftsmen", CraftsmanDiscoveryListView.as_view(), name="craftsman-list"),
    path("craftsmen/map", CraftsmanMapDataView.as_view(), name="craftsman-map"),
    path("craftsmen/me/service-areas", MyServiceAreaListCreateView.as_view(), name="craftsman-service-areas"),
    path("craftsmen/me/service-areas/<uuid:id>", MyServiceAreaDeleteView.as_view(), name="craftsman-service-area-delete"),
    path("craftsmen/me/profile-assistant", MyProfileAssistantView.as_view(), name="craftsman-profile-assistant"),
    path("craftsmen/<uuid:id>", CraftsmanPublicDetailView.as_view(), name="craftsman-detail"),
]
