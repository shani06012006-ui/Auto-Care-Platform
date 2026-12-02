from django.templatetags.static import static
from rest_framework import serializers

from .models import Brand, Car, CarImage

PLACEHOLDER_IMAGE_PATH = "cars/placeholder-car.svg"


def absolute_url(request, url):
    """Turns /media/... into http://127.0.0.1:8000/media/... so the frontend can use it directly."""
    return request.build_absolute_uri(url) if request else url


class BrandSerializer(serializers.ModelSerializer):
    car_count = serializers.SerializerMethodField()

    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "car_count"]

    def get_car_count(self, obj):
        # The view annotates car_count; default to 0 if it isn't present
        return getattr(obj, "car_count", 0)


class BrandMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug"]


class CarImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = CarImage
        fields = ["id", "image_url", "alt_text", "is_primary", "sort_order"]

    def get_image_url(self, obj):
        return absolute_url(self.context.get("request"), obj.image.url)


class CarListSerializer(serializers.ModelSerializer):
    brand = BrandMiniSerializer(read_only=True)
    condition_display = serializers.CharField(source="get_condition_display", read_only=True)
    fuel_type_display = serializers.CharField(source="get_fuel_type_display", read_only=True)
    transmission_display = serializers.CharField(
        source="get_transmission_display", read_only=True
    )
    body_type_display = serializers.CharField(source="get_body_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    primary_image = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = [
            "id",
            "name",
            "brand",
            "model",
            "condition",
            "condition_display",
            "price",
            "manufacturing_year",
            "mileage_km",
            "fuel_type",
            "fuel_type_display",
            "transmission",
            "transmission_display",
            "body_type",
            "body_type_display",
            "status",
            "status_display",
            "is_featured",
            "primary_image",
            "created_at",
        ]

    def get_primary_image(self, obj):
        request = self.context.get("request")
        images = list(obj.images.all())  # uses the prefetched images, no extra query
        if not images:
            return absolute_url(request, static(PLACEHOLDER_IMAGE_PATH))
        primary = next((img for img in images if img.is_primary), images[0])
        return absolute_url(request, primary.image.url)


class CarDetailSerializer(CarListSerializer):
    images = serializers.SerializerMethodField()

    class Meta(CarListSerializer.Meta):
        fields = CarListSerializer.Meta.fields + [
            "colour",
            "engine_capacity_cc",
            "seating_capacity",
            "description",
            "images",
            "updated_at",
        ]

    def get_images(self, obj):
        request = self.context.get("request")
        images = list(obj.images.all())
        if not images:
            # Frontend can show the same gallery layout with one placeholder image
            return [
                {
                    "id": None,
                    "image_url": absolute_url(request, static(PLACEHOLDER_IMAGE_PATH)),
                    "alt_text": "Image coming soon",
                    "is_primary": True,
                    "sort_order": 0,
                    "is_placeholder": True,
                }
            ]
        return CarImageSerializer(images, many=True, context={"request": request}).data