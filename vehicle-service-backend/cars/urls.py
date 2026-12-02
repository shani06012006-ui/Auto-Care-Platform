from django.urls import path

from .views import (
    BrandListView,
    CarDetailView,
    CarFilterOptionsView,
    CarListView,
    CompareCarsView,
    FeaturedCarsView,
    LatestCarsView,
)

urlpatterns = [
    path("cars/", CarListView.as_view(), name="car-list"),
    path("cars/featured/", FeaturedCarsView.as_view(), name="car-featured"),
    path("cars/latest/", LatestCarsView.as_view(), name="car-latest"),
    path("cars/compare/", CompareCarsView.as_view(), name="car-compare"),
    path("cars/filter-options/", CarFilterOptionsView.as_view(), name="car-filter-options"),
    path("cars/<int:pk>/", CarDetailView.as_view(), name="car-detail"),
    path("brands/", BrandListView.as_view(), name="brand-list"),
]