import secrets
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from cars.models import Car, CarStatus
from shop.models import CartItem

from .models import Order, OrderItem, OrderStatus, OrderStatusHistory


class OrderError(Exception):
    """A business-rule error. The API turns it into a 400 response."""

    def __init__(self, message, field="status"):
        super().__init__(message)
        self.detail = {field: [message]}


# Which status changes are allowed
ALLOWED_TRANSITIONS = {
    OrderStatus.PENDING: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.PROCESSING, OrderStatus.CANCELLED},
    OrderStatus.PROCESSING: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}

# The car status that matches each order status
CAR_STATUS_FOR_ORDER = {
    OrderStatus.PENDING: CarStatus.RESERVED,
    OrderStatus.CONFIRMED: CarStatus.RESERVED,
    OrderStatus.PROCESSING: CarStatus.RESERVED,
    OrderStatus.COMPLETED: CarStatus.SOLD,
    OrderStatus.CANCELLED: CarStatus.AVAILABLE,
}


def generate_order_number():
    return f"AC-{timezone.now():%Y%m%d}-{secrets.token_hex(3).upper()}"


@transaction.atomic
def place_order(*, customer, delivery_name, delivery_phone, delivery_address, customer_note=""):
    """
    Turns the customer's cart into a Pending purchase request.

    The car rows are locked with select_for_update() so two customers
    can't reserve the same car at the same time.
    """
    cart_items = list(CartItem.objects.filter(cart__user=customer).select_related("car"))
    if not cart_items:
        raise OrderError("Your cart is empty.", field="cart")

    car_ids = [item.car_id for item in cart_items]

    # Lock the cars. Ordering by pk keeps the locks in a consistent order.
    locked_cars = {
        car.pk: car
        for car in Car.objects.select_for_update().filter(pk__in=car_ids).order_by("pk")
    }

    unavailable = []
    for item in cart_items:
        car = locked_cars.get(item.car_id)
        if car is None or car.status != CarStatus.AVAILABLE or not car.is_published:
            unavailable.append(item.car.name)
    if unavailable:
        raise OrderError(
            "These cars are no longer available: "
            f"{', '.join(unavailable)}. Remove them from your cart and try again.",
            field="cart",
        )

    total = sum((car.price for car in locked_cars.values()), Decimal("0.00"))

    order = Order.objects.create(
        order_number=generate_order_number(),
        customer=customer,
        total_amount=total,
        delivery_name=delivery_name,
        delivery_phone=delivery_phone,
        delivery_address=delivery_address,
        customer_note=customer_note,
    )

    for car in locked_cars.values():
        OrderItem.objects.create(
            order=order, car=car, car_name=car.name, unit_price=car.price
        )
        car.status = CarStatus.RESERVED
        car.save(update_fields=["status", "updated_at"])

    OrderStatusHistory.objects.create(
        order=order,
        previous_status="",
        new_status=OrderStatus.PENDING,
        changed_by=customer,
        remarks="Purchase request placed by customer.",
    )

    CartItem.objects.filter(cart__user=customer).delete()
    return order


@transaction.atomic
def change_order_status(order, new_status, *, changed_by=None, remarks="", only_from=None):
    """
    Moves an order to a new status, updates the cars, and writes a history entry.

    only_from: optional set of statuses the order must currently have.
    The check happens after the row is locked, so it can't be bypassed by a race.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    current = order.status

    if only_from is not None and current not in only_from:
        raise OrderError("This order can no longer be changed in that way.")

    if new_status not in ALLOWED_TRANSITIONS.get(current, set()):
        raise OrderError(f"An order cannot move from {current} to {new_status}.")

    order.status = new_status
    if new_status == OrderStatus.CANCELLED:
        order.cancelled_at = timezone.now()
    order.save(update_fields=["status", "cancelled_at", "updated_at"])

    car_ids = list(order.items.values_list("car_id", flat=True))
    target_car_status = CAR_STATUS_FOR_ORDER[new_status]
    for car in Car.objects.select_for_update().filter(pk__in=car_ids).order_by("pk"):
        if car.status != target_car_status:
            car.status = target_car_status
            car.save(update_fields=["status", "updated_at"])

    OrderStatusHistory.objects.create(
        order=order,
        previous_status=current,
        new_status=new_status,
        changed_by=changed_by,
        remarks=remarks,
    )
    return order


def cancel_order_by_customer(order, customer):
    """Customers may cancel only while the order is still Pending."""
    return change_order_status(
        order,
        OrderStatus.CANCELLED,
        changed_by=customer,
        remarks="Cancelled by customer.",
        only_from={OrderStatus.PENDING},
    )