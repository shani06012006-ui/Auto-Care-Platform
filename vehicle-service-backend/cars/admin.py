from django.contrib import admin

from .models import Brand, Car, CarImage


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_editable = ("is_active",)
    search_fields = ("name",)


class CarImageInline(admin.TabularInline):
    """
    Upload several photos per car. Django Admin adds one upload row at a time,
    so use 'Add another Car image' to upload more.
    Mark one image as primary; it becomes the card thumbnail.
    """

    model = CarImage
    extra = 3
    fields = ("image", "alt_text", "is_primary", "sort_order")


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "brand",
        "condition",
        "price",
        "manufacturing_year",
        "status",
        "is_published",
        "is_featured",
    )
    list_filter = (
        "condition",
        "status",
        "fuel_type",
        "transmission",
        "body_type",
        "is_published",
        "is_featured",
        "brand",
    )
    list_editable = ("status", "is_published", "is_featured")
    search_fields = ("name", "model", "brand__name", "colour")
    readonly_fields = ("created_at", "updated_at")
    inlines = [CarImageInline]

    fieldsets = (
        (
            "Listing",
            {
                "fields": (
                    "name",
                    "brand",
                    "model",
                    "condition",
                    "price",
                    "status",
                    "is_published",
                    "is_featured",
                )
            },
        ),
        (
            "Specifications",
            {
                "fields": (
                    "manufacturing_year",
                    "mileage_km",
                    "fuel_type",
                    "transmission",
                    "body_type",
                    "engine_capacity_cc",
                    "colour",
                    "seating_capacity",
                )
            },
        ),
        ("Description", {"fields": ("description",)}),
        ("Dates", {"fields": ("created_at", "updated_at")}),
    )