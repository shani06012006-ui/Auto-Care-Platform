from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from cars.models import BodyType, Brand, Car, CarCondition, CarStatus, FuelType, Transmission
from shop.models import Cart, CartItem

from .models import Order, OrderStatus
from .services import OrderError, change_order_status, place_order

CHECKOUT_DATA = {
    "delivery_name": "Shopper One",
    "delivery_phone": "+91 98765 43210",
    "delivery_address": "Main Road, Payyanur, Kerala",
    "customer_note": "Please call before delivery.",
}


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


class OrderTests(APITestCase):

    def setUp(self):
        brand = Brand.objects.create(name="Honda")
        self.car_a = make_car(brand, name="Honda City", price=Decimal("850000.00"))
        self.car_b = make_car(brand, name="Honda Amaze", price=Decimal("700000.00"))

        self.alice = User.objects.create_user(
            email="alice@example.com", password="StrongPass123", full_name="Alice Buyer"
        )
        self.bob = User.objects.create_user(
            email="bob@example.com", password="StrongPass123", full_name="Bob Buyer"
        )
        self.admin = User.objects.create_superuser(
            email="admin@example.com", password="StrongPass123", full_name="Site Admin"
        )

    # --- Helpers -------------------------------------------------------------

    def add_to_cart(self, user, car):
        cart, _ = Cart.objects.get_or_create(user=user)
        CartItem.objects.create(cart=cart, car=car)

    def checkout(self, user):
        self.client.force_authenticate(user=user)
        return self.client.post(reverse("order-list"), CHECKOUT_DATA, format="json")

    # --- Checkout ----------------------------------------------------------------

    def test_checkout_creates_pending_order_reserves_cars_and_clears_cart(self):
        self.add_to_cart(self.alice, self.car_a)
        self.add_to_cart(self.alice, self.car_b)

        response = self.checkout(self.alice)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], OrderStatus.PENDING)
        self.assertEqual(response.data["total_amount"], "1550000.00")
        self.assertTrue(response.data["order_number"].startswith("AC-"))
        self.assertEqual(len(response.data["items"]), 2)
        self.assertEqual(len(response.data["status_history"]), 1)

        self.car_a.refresh_from_db()
        self.car_b.refresh_from_db()
        self.assertEqual(self.car_a.status, CarStatus.RESERVED)
        self.assertEqual(self.car_b.status, CarStatus.RESERVED)
        self.assertEqual(CartItem.objects.filter(cart__user=self.alice).count(), 0)

    def test_checkout_with_empty_cart_fails(self):
        response = self.checkout(self.alice)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cart", response.data)

    def test_checkout_rejects_invalid_phone(self):
        self.add_to_cart(self.alice, self.car_a)
        self.client.force_authenticate(user=self.alice)

        response = self.client.post(
            reverse("order-list"),
            {**CHECKOUT_DATA, "delivery_phone": "abc"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("delivery_phone", response.data)

    def test_second_customer_cannot_buy_car_reserved_by_first(self):
        # Both customers have the same car in their carts
        self.add_to_cart(self.alice, self.car_a)
        self.add_to_cart(self.bob, self.car_a)

        first = self.checkout(self.alice)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.checkout(self.bob)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cart", second.data)

        # Bob's cart is kept so he can remove the car and continue shopping
        self.assertEqual(CartItem.objects.filter(cart__user=self.bob).count(), 1)
        self.assertEqual(Order.objects.count(), 1)

    # --- Cancellation and stock release ------------------------------------------

    def test_customer_can_cancel_pending_order_and_car_is_released(self):
        self.add_to_cart(self.alice, self.car_a)
        order_id = self.checkout(self.alice).data["id"]

        self.client.force_authenticate(user=self.alice)
        response = self.client.post(reverse("order-cancel", args=[order_id]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], OrderStatus.CANCELLED)
        self.car_a.refresh_from_db()
        self.assertEqual(self.car_a.status, CarStatus.AVAILABLE)

    def test_released_car_can_be_bought_by_another_customer(self):
        self.add_to_cart(self.alice, self.car_a)
        order_id = self.checkout(self.alice).data["id"]
        self.client.force_authenticate(user=self.alice)
        self.client.post(reverse("order-cancel", args=[order_id]))

        self.add_to_cart(self.bob, self.car_a)
        response = self.checkout(self.bob)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_customer_cannot_cancel_confirmed_order(self):
        self.add_to_cart(self.alice, self.car_a)
        order = Order.objects.get(pk=self.checkout(self.alice).data["id"])
        change_order_status(order, OrderStatus.CONFIRMED, changed_by=self.admin)

        self.client.force_authenticate(user=self.alice)
        response = self.client.post(reverse("order-cancel", args=[order.pk]))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.car_a.refresh_from_db()
        self.assertEqual(self.car_a.status, CarStatus.RESERVED)

    # --- Admin status flow ---------------------------------------------------------

    def test_full_status_flow_marks_car_sold_and_records_history(self):
        self.add_to_cart(self.alice, self.car_a)
        order = Order.objects.get(pk=self.checkout(self.alice).data["id"])

        change_order_status(order, OrderStatus.CONFIRMED, changed_by=self.admin)
        change_order_status(order, OrderStatus.PROCESSING, changed_by=self.admin)
        change_order_status(order, OrderStatus.COMPLETED, changed_by=self.admin)

        self.car_a.refresh_from_db()
        self.assertEqual(self.car_a.status, CarStatus.SOLD)
        # One entry for "placed" plus three status changes
        self.assertEqual(order.status_history.count(), 4)

    def test_invalid_status_jump_is_rejected(self):
        self.add_to_cart(self.alice, self.car_a)
        order = Order.objects.get(pk=self.checkout(self.alice).data["id"])

        with self.assertRaises(OrderError):
            change_order_status(order, OrderStatus.COMPLETED, changed_by=self.admin)

        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PENDING)

    def test_completed_order_cannot_be_cancelled(self):
        self.add_to_cart(self.alice, self.car_a)
        order = Order.objects.get(pk=self.checkout(self.alice).data["id"])
        for step in (OrderStatus.CONFIRMED, OrderStatus.PROCESSING, OrderStatus.COMPLETED):
            change_order_status(order, step, changed_by=self.admin)

        with self.assertRaises(OrderError):
            change_order_status(order, OrderStatus.CANCELLED, changed_by=self.admin)

    # --- Privacy ---------------------------------------------------------------------

    def test_customer_sees_only_own_orders(self):
        self.add_to_cart(self.alice, self.car_a)
        order_id = self.checkout(self.alice).data["id"]

        self.client.force_authenticate(user=self.bob)
        listing = self.client.get(reverse("order-list"))
        detail = self.client.get(reverse("order-detail", args=[order_id]))

        self.assertEqual(listing.data, [])
        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_cannot_cancel_another_customers_order(self):
        self.add_to_cart(self.alice, self.car_a)
        order_id = self.checkout(self.alice).data["id"]

        self.client.force_authenticate(user=self.bob)
        response = self.client.post(reverse("order-cancel", args=[order_id]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.car_a.refresh_from_db()
        self.assertEqual(self.car_a.status, CarStatus.RESERVED)