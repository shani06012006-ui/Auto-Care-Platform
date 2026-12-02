from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from cars.models import BodyType, Brand, Car, CarCondition, CarStatus, FuelType, Transmission

from .models import Cart, CartItem, WishlistItem


def make_car(brand, **overrides):
    data = {
        "name": "Honda City",
        "brand": brand,
        "model": "City",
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
    }
    data.update(overrides)
    return Car.objects.create(**data)


class ShopTests(APITestCase):

    def setUp(self):
        self.brand = Brand.objects.create(name="Honda")
        self.car = make_car(self.brand, name="Honda City")
        self.other_car = make_car(
            self.brand, name="Honda Amaze", price=Decimal("700000.00")
        )
        self.customer = User.objects.create_user(
            email="shopper@example.com", password="StrongPass123", full_name="Shopper One"
        )
        self.other_customer = User.objects.create_user(
            email="other@example.com", password="StrongPass123", full_name="Shopper Two"
        )
        self.client.force_authenticate(user=self.customer)

    # --- Cart ------------------------------------------------------------------

    def test_cart_requires_login(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(reverse("cart"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_add_car_to_cart_returns_total(self):
        response = self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["item_count"], 1)
        self.assertEqual(response.data["total_amount"], "850000.00")

    def test_adding_same_car_twice_does_not_duplicate(self):
        self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")
        response = self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["item_count"], 1)

    def test_cannot_add_reserved_car(self):
        self.car.status = CarStatus.RESERVED
        self.car.save()

        response = self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("car_id", response.data)

    def test_cannot_add_unpublished_car(self):
        self.car.is_published = False
        self.car.save()

        response = self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_remove_car_from_cart(self):
        self.client.post(reverse("cart"), {"car_id": self.car.pk}, format="json")

        response = self.client.delete(reverse("cart-item-delete", args=[self.car.pk]))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_cannot_remove_another_customers_cart_item(self):
        other_cart = Cart.objects.create(user=self.other_customer)
        CartItem.objects.create(cart=other_cart, car=self.car)

        response = self.client.delete(reverse("cart-item-delete", args=[self.car.pk]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(CartItem.objects.filter(cart=other_cart).count(), 1)

    # --- Wishlist --------------------------------------------------------------

    def test_wishlist_requires_login(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(reverse("wishlist"), {"car_id": self.car.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_add_and_remove_wishlist_item(self):
        first = self.client.post(reverse("wishlist"), {"car_id": self.car.pk}, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["item_count"], 1)

        again = self.client.post(reverse("wishlist"), {"car_id": self.car.pk}, format="json")
        self.assertEqual(again.status_code, status.HTTP_200_OK)
        self.assertEqual(WishlistItem.objects.count(), 1)

        removed = self.client.delete(reverse("wishlist-item-delete", args=[self.car.pk]))
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(WishlistItem.objects.count(), 0)

    def test_wishlist_shows_only_own_items(self):
        WishlistItem.objects.create(user=self.other_customer, car=self.other_car)
        self.client.post(reverse("wishlist"), {"car_id": self.car.pk}, format="json")

        response = self.client.get(reverse("wishlist"))

        self.assertEqual(response.data["item_count"], 1)
        self.assertEqual(response.data["items"][0]["car"]["id"], self.car.pk)