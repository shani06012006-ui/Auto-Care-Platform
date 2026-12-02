from django.db.models import Count, Q
from rest_framework import generics
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .filters import SORT_OPTIONS, apply_car_filters
from .models import BodyType, Brand, CarCondition, CarStatus, Car, FuelType, Transmission
from .pagination import CarPagination
from .serializers import BrandSerializer, CarDetailSerializer, CarListSerializer

MIN_COMPARE = 2
MAX_COMPARE = 3
FEATURED_LIMIT = 6
LATEST_LIMIT = 8


def public_car_queryset():
    """Published cars with their brand and images loaded in as few queries as possible."""
    return (
        Car.objects.select_related("brand")
        .prefetch_related("images")
        .filter(is_published=True)
    )


def available_car_queryset():
    """Only cars a customer can buy right now."""
    return public_car_queryset().filter(status=CarStatus.AVAILABLE)


class CarListView(generics.ListAPIView):
    """GET /api/cars/ : browse and search. Only available cars are listed."""

    serializer_class = CarListSerializer
    permission_classes = [AllowAny]
    pagination_class = CarPagination

    def get_queryset(self):
        queryset = available_car_queryset()
        return apply_car_filters(queryset, self.request.query_params)


class CarDetailView(generics.RetrieveAPIView):
    """
    GET /api/cars/{id}/ : full details and images.
    Sold or reserved cars are still viewable, so customers see their status.
    Unpublished cars return 404.
    """

    serializer_class = CarDetailSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return public_car_queryset()


class FeaturedCarsView(generics.ListAPIView):
    """GET /api/cars/featured/ : highlighted cars for the home page."""

    serializer_class = CarListSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return available_car_queryset().filter(is_featured=True)[:FEATURED_LIMIT]


class LatestCarsView(generics.ListAPIView):
    """GET /api/cars/latest/ : newest available arrivals."""

    serializer_class = CarListSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return available_car_queryset().order_by("-created_at")[:LATEST_LIMIT]


class CompareCarsView(APIView):
    """GET /api/cars/compare/?ids=1,2,3 : side-by-side specifications for 2 to 3 cars."""

    permission_classes = [AllowAny]

    def get(self, request):
        raw_ids = request.query_params.get("ids", "")
        try:
            ids = [int(value) for value in raw_ids.split(",") if value.strip()]
        except ValueError:
            raise ValidationError({"ids": "Use comma-separated numeric car IDs."})

        ids = list(dict.fromkeys(ids))  # removes duplicate IDs but keeps their order

        if len(ids) < MIN_COMPARE:
            raise ValidationError({"ids": "Select at least two cars to compare."})
        if len(ids) > MAX_COMPARE:
            raise ValidationError({"ids": "You can compare up to three cars at a time."})

        cars_by_id = {car.pk: car for car in public_car_queryset().filter(pk__in=ids)}
        missing = [car_id for car_id in ids if car_id not in cars_by_id]
        if missing:
            raise NotFound(f"Car(s) not found: {missing}")

        ordered_cars = [cars_by_id[car_id] for car_id in ids]
        serializer = CarDetailSerializer(
            ordered_cars, many=True, context={"request": request}
        )
        return Response({"cars": serializer.data})


class BrandListView(generics.ListAPIView):
    """GET /api/brands/ : active brands with the number of available cars."""

    serializer_class = BrandSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return Brand.objects.filter(is_active=True).annotate(
            car_count=Count(
                "cars",
                filter=Q(cars__is_published=True, cars__status=CarStatus.AVAILABLE),
            )
        )


class CarFilterOptionsView(APIView):
    """GET /api/cars/filter-options/ : choices for filter dropdowns on the frontend."""

    permission_classes = [AllowAny]

    def get(self, request):
        def to_options(choices_class):
            return [{"value": value, "label": label} for value, label in choices_class.choices]

        return Response(
            {
                "conditions": to_options(CarCondition),
                "fuel_types": to_options(FuelType),
                "transmissions": to_options(Transmission),
                "body_types": to_options(BodyType),
                "sort_options": [
                    {"value": value, "label": label}
                    for value, (_ordering, label) in SORT_OPTIONS.items()
                ],
            }
        )