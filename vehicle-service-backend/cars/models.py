from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify


class Brand(models.Model):
    """A car manufacturer, such as Honda or Hyundai."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        # Build the URL-friendly slug (for example "Maruti Suzuki" -> "maruti-suzuki")
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CarCondition(models.TextChoices):
    NEW = "new", "New"
    USED = "used", "Used"


class FuelType(models.TextChoices):
    PETROL = "petrol", "Petrol"
    DIESEL = "diesel", "Diesel"
    CNG = "cng", "CNG"
    ELECTRIC = "electric", "Electric"
    HYBRID = "hybrid", "Hybrid"


class Transmission(models.TextChoices):
    MANUAL = "manual", "Manual"
    AUTOMATIC = "automatic", "Automatic"


class BodyType(models.TextChoices):
    HATCHBACK = "hatchback", "Hatchback"
    SEDAN = "sedan", "Sedan"
    SUV = "suv", "SUV"
    MUV = "muv", "MUV"
    COUPE = "coupe", "Coupe"


class CarStatus(models.TextChoices):
    """Each car is one physical vehicle, so its status controls whether it can be bought."""

    AVAILABLE = "available", "Available"
    RESERVED = "reserved", "Reserved"  # set when a pending order holds the car
    SOLD = "sold", "Sold"


class Car(models.Model):
    """One vehicle listing. Prices are stored in rupees (INR)."""

    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="cars")
    name = models.CharField(max_length=150)
    model = models.CharField(max_length=100)
    condition = models.CharField(
        max_length=10, choices=CarCondition.choices, default=CarCondition.USED, db_index=True
    )
    price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    manufacturing_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1950), MaxValueValidator(2100)]
    )
    mileage_km = models.PositiveIntegerField(default=0)
    fuel_type = models.CharField(max_length=10, choices=FuelType.choices)
    transmission = models.CharField(max_length=10, choices=Transmission.choices)
    body_type = models.CharField(max_length=10, choices=BodyType.choices)
    engine_capacity_cc = models.PositiveIntegerField()
    colour = models.CharField(max_length=50)
    seating_capacity = models.PositiveSmallIntegerField(default=5)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=CarStatus.choices, default=CarStatus.AVAILABLE, db_index=True
    )
    is_featured = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["price"]),
            models.Index(fields=["status", "is_published"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.manufacturing_year})"


class CarImage(models.Model):
    """
    Several photos per car, uploaded in Django Admin.
    Cars without images show a placeholder (handled by the serializers).
    """

    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="cars/%Y/%m/")
    alt_text = models.CharField(max_length=150, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "sort_order", "id"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Only one primary image per car: unset the others
        if self.is_primary:
            CarImage.objects.filter(car=self.car, is_primary=True).exclude(
                pk=self.pk
            ).update(is_primary=False)

    def __str__(self):
        return f"Image for {self.car}"