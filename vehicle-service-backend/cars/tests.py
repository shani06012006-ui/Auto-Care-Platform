from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    BodyType,
    Brand,
    Car,
    CarCondition,
    CarImage,
    CarStatus,
    FuelType,
    Transmission,
)


def make_car(brand, **overrides):
    data = {
        "name": "Test Car",
        "brand": brand,
        "model": "Model",
        "condition": CarCondition.USED,
        "price": Decimal("850000.00"),
        "manufacturing_year": 2022,
        "mileage_km": 12000,
        "fuel_type": FuelType.PETROL,
        "transmission": Transmission.MANUAL,
        "body_type": BodyType.SEDAN,
        "engine_capacity_cc": 1497,
        "colour": "White",
        "seating_capacity": 5,
        "description": "A well-maintained car.",
    }
    data.update(overrides)
    return Car.objects.create(**data)


class CarCatalogueTests(APITestCase):

    def setUp(self):
        self.honda = Brand.objects.create(name="Honda")
        self.hyundai = Brand.objects.create(name="Hyundai")

        self.city = make_car(
            self.honda,
            name="Honda City ZX",
            model="City",
            price=Decimal("1250000.00"),
            transmission=Transmission.AUTOMATIC,
            is_featured=True,
        )
        self.creta = make_car(
            self.hyundai,
            name="Hyundai Creta SX",
            model="Creta",
            price=Decimal("1800000.00"),
            condition=CarCondition.NEW,
            fuel_type=FuelType.DIESEL,
            body_type=BodyType.SUV,
            is_featured=True,
        )
        self.sold = make_car(
            self.honda,
            name="Honda Amaze",
            model="Amaze",
            price=Decimal("700000.00"),
            status=CarStatus.SOLD,
        )
        self.hidden = make_car(
            self.hyundai,
            name="Hyundai Verna Draft",
            model="Verna",
            is_published=False,
        )

    def names(self, response):
        return [car["name"] for car in response.data["results"]]

    # --- Listing and visibility ---------------------------------------------

    def test_list_returns_only_available_published_cars(self):
        response = self.client.get(reverse("car-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        self.assertCountEqual(self.names(response), ["Honda City ZX", "Hyundai Creta SX"])

    def test_list_is_public(self):
        response = self.client.get(reverse("car-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # --- Search and filters -------------------------------------------------------

    def test_search_matches_brand_name(self):
        response = self.client.get(reverse("car-list"), {"search": "honda"})
        self.assertEqual(self.names(response), ["Honda City ZX"])

    def test_search_matches_model_name(self):
        response = self.client.get(reverse("car-list"), {"search": "creta"})
        self.assertEqual(self.names(response), ["Hyundai Creta SX"])

    def test_filter_by_brand_slug(self):
        response = self.client.get(reverse("car-list"), {"brand": "hyundai"})
        self.assertEqual(self.names(response), ["Hyundai Creta SX"])

    def test_filter_by_fuel_body_and_condition(self):
        response = self.client.get(
            reverse("car-list"),
            {"fuel_type": "diesel", "body_type": "suv", "condition": "new"},
        )
        self.assertEqual(self.names(response), ["Hyundai Creta SX"])

    def test_filter_by_price_range(self):
        high = self.client.get(reverse("car-list"), {"min_price": "1500000"})
        self.assertEqual(self.names(high), ["Hyundai Creta SX"])

        low = self.client.get(reverse("car-list"), {"max_price": "1300000"})
        self.assertEqual(self.names(low), ["Honda City ZX"])

    def test_sort_by_price_ascending(self):
        response = self.client.get(reverse("car-list"), {"sort": "price_asc"})
        self.assertEqual(self.names(response), ["Honda City ZX", "Hyundai Creta SX"])

    def test_invalid_price_returns_400(self):
        response = self.client.get(reverse("car-list"), {"min_price": "abc"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("min_price", response.data)

    def test_invalid_fuel_type_returns_400(self):
        response = self.client.get(reverse("car-list"), {"fuel_type": "rocket"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("fuel_type", response.data)

    def test_price_range_with_min_above_max_returns_400(self):
        response = self.client.get(
            reverse("car-list"), {"min_price": "2000000", "max_price": "1000000"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # --- Detail page ---------------------------------------------------------------

    def test_detail_returns_placeholder_when_car_has_no_images(self):
        response = self.client.get(reverse("car-detail", args=[self.city.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("placeholder-car.svg", response.data["primary_image"])
        self.assertTrue(response.data["images"][0]["is_placeholder"])

    def test_detail_puts_primary_image_first(self):
        CarImage.objects.create(car=self.city, image="cars/2026/12/front.jpg", sort_order=0)
        CarImage.objects.create(
            car=self.city, image="cars/2026/12/side.jpg", is_primary=True, sort_order=1
        )

        response = self.client.get(reverse("car-detail", args=[self.city.pk]))

        self.assertIn("side.jpg", response.data["primary_image"])
        self.assertIn("side.jpg", response.data["images"][0]["image_url"])
        self.assertEqual(len(response.data["images"]), 2)

    def test_unpublished_car_returns_404(self):
        response = self.client.get(reverse("car-detail", args=[self.hidden.pk]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_sold_car_is_viewable_with_its_status(self):
        response = self.client.get(reverse("car-detail", args=[self.sold.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], CarStatus.SOLD)

    # --- Home page sections --------------------------------------------------------

    def test_featured_returns_only_featured_available_cars(self):
        response = self.client.get(reverse("car-featured"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertCountEqual(
            [car["name"] for car in response.data], ["Honda City ZX", "Hyundai Creta SX"]
        )

    # --- Compare -------------------------------------------------------------------

    def test_compare_returns_cars_in_requested_order(self):
        response = self.client.get(
            reverse("car-compare"),
            {"ids": f"{self.creta.pk},{self.city.pk}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [car["name"] for car in response.data["cars"]]
        self.assertEqual(names, ["Hyundai Creta SX", "Honda City ZX"])

    def test_compare_rejects_more_than_three_cars(self):
        ids = ",".join(str(car.pk) for car in [self.city, self.creta, self.sold, self.hidden])
        response = self.client.get(reverse("car-compare"), {"ids": ids})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ids", response.data)

    def test_compare_requires_at_least_two_cars(self):
        response = self.client.get(reverse("car-compare"), {"ids": str(self.city.pk)})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_compare_unknown_car_returns_404(self):
        response = self.client.get(
            reverse("car-compare"), {"ids": f"{self.city.pk},99999"}
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # --- Brands and filter options ------------------------------------------------

    def test_brands_count_only_available_cars(self):
        response = self.client.get(reverse("brand-list"))
        counts = {brand["name"]: brand["car_count"] for brand in response.data}

        self.assertEqual(counts["Honda"], 1)     # the sold Amaze is not counted
        self.assertEqual(counts["Hyundai"], 1)   # the unpublished Verna is not counted

    def test_filter_options_include_condition_and_sort_choices(self):
        response = self.client.get(reverse("car-filter-options"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        condition_values = [option["value"] for option in response.data["conditions"]]
        self.assertEqual(condition_values, ["new", "used"])
        self.assertIn("price_asc", [option["value"] for option in response.data["sort_options"]])