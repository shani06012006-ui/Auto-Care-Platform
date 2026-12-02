from rest_framework import serializers

from accounts.serializers import PHONE_PATTERN

from .models import Order, OrderItem, OrderStatusHistory


class CheckoutSerializer(serializers.Serializer):
    """Delivery details the customer enters at checkout."""

    delivery_name = serializers.CharField(max_length=150)
    delivery_phone = serializers.CharField(max_length=20)
    delivery_address = serializers.CharField()
    customer_note = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )

    def validate_delivery_phone(self, value):
        if not PHONE_PATTERN.match(value):
            raise serializers.ValidationError("Enter a valid phone number (10 to 15 digits).")
        return value


class OrderItemSerializer(serializers.ModelSerializer):
    car_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "car_id", "car_name", "unit_price"]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderStatusHistory
        fields = ["previous_status", "new_status", "changed_by_name", "remarks", "created_at"]

    def get_changed_by_name(self, obj):
        return obj.changed_by.full_name if obj.changed_by else "System"


class OrderListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "status_display",
            "total_amount",
            "item_count",
            "created_at",
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + [
            "delivery_name",
            "delivery_phone",
            "delivery_address",
            "customer_note",
            "cancelled_at",
            "updated_at",
            "items",
            "status_history",
        ]