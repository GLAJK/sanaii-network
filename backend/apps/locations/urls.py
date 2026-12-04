from django.urls import path

from .views import SupportedCityListView

urlpatterns = [
    path("locations/cities", SupportedCityListView.as_view(), name="supported-city-list"),
]
