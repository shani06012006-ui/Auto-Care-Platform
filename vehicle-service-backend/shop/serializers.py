from rest_framework import serializers

from cars.models import Car
from cars.serializers import CarListSerializer

from .models import CartItem, WishlistItem


class CarIdSerializer(serializers.Serializer):
    """Validates a car_id sent by the customer and loads the car."""

    car_id = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        car = Car.objects.filter(pk=attrs["car_id"], is_published=True).first()
        if car is None:
            raise serializers.ValidationError({"car_id": "This car does not exist."})
        attrs["car"] = car
        return attrs


class WishlistItemSerializer(serializers.ModelSerializer):
    car = CarListSerializer(read_only=True)

    class Meta:
        model = WishlistItem
        fields = ["id", "car", "created_at"]


class CartItemSerializer(serializers.ModelSerializer):
    car = CarListSerializer(read_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "car", "added_at"]