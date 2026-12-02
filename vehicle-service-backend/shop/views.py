from decimal import Decimal

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomerRole
from cars.models import CarStatus

from .models import Cart, CartItem, WishlistItem
from .serializers import CarIdSerializer, CartItemSerializer, WishlistItemSerializer


def _cart_items_for(user):
    return (
        CartItem.objects.filter(cart__user=user)
        .select_related("car__brand")
        .prefetch_related("car__images")
    )


def _cart_payload(request, items):
    items = list(items)
    total = sum((item.car.price for item in items), Decimal("0.00"))
    return {
        "item_count": len(items),
        "total_amount": f"{total:.2f}",
        "items": CartItemSerializer(items, many=True, context={"request": request}).data,
    }


def _wishlist_payload(request, user):
    items = list(
        WishlistItem.objects.filter(user=user)
        .select_related("car__brand")
        .prefetch_related("car__images")
    )
    return {
        "item_count": len(items),
        "items": WishlistItemSerializer(items, many=True, context={"request": request}).data,
    }


class CartView(APIView):
    """GET /api/cart/ shows the cart. POST /api/cart/ adds a car."""

    permission_classes = [IsCustomerRole]

    def get(self, request):
        return Response(_cart_payload(request, _cart_items_for(request.user)))

    def post(self, request):
        serializer = CarIdSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        car = serializer.validated_data["car"]

        if car.status != CarStatus.AVAILABLE:
            raise ValidationError({"car_id": "This car is no longer available."})

        cart, _ = Cart.objects.get_or_create(user=request.user)
        _, created = CartItem.objects.get_or_create(cart=cart, car=car)

        return Response(
            _cart_payload(request, _cart_items_for(request.user)),
            status=201 if created else 200,
        )


class CartItemDeleteView(APIView):
    """DELETE /api/cart/items/{car_id}/ removes one car from the cart."""

    permission_classes = [IsCustomerRole]

    def delete(self, request, car_id):
        deleted, _ = CartItem.objects.filter(cart__user=request.user, car_id=car_id).delete()
        if deleted == 0:
            raise NotFound("This car is not in your cart.")
        return Response(status=204)


class WishlistView(APIView):
    """GET /api/wishlist/ lists saved cars. POST /api/wishlist/ saves a car."""

    permission_classes = [IsCustomerRole]

    def get(self, request):
        return Response(_wishlist_payload(request, request.user))

    def post(self, request):
        serializer = CarIdSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        car = serializer.validated_data["car"]

        _, created = WishlistItem.objects.get_or_create(user=request.user, car=car)
        return Response(
            _wishlist_payload(request, request.user),
            status=201 if created else 200,
        )


class WishlistItemDeleteView(APIView):
    """DELETE /api/wishlist/{car_id}/ removes a saved car."""

    permission_classes = [IsCustomerRole]

    def delete(self, request, car_id):
        deleted, _ = WishlistItem.objects.filter(user=request.user, car_id=car_id).delete()
        if deleted == 0:
            raise NotFound("This car is not in your wishlist.")
        return Response(status=204)