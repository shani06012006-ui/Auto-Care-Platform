from decimal import Decimal, InvalidOperation

from django.db.models import Q
from rest_framework.exceptions import ValidationError

from .models import BodyType, CarCondition, FuelType, Transmission

# value -> (database ordering, label shown to the customer)
SORT_OPTIONS = {
    "newest": ("-created_at", "Newest first"),
    "price_asc": ("price", "Price: low to high"),
    "price_desc": ("-price", "Price: high to low"),
    "year_desc": ("-manufacturing_year", "Newest model year"),
    "mileage_asc": ("mileage_km", "Lowest mileage"),
}


def _validate_choice(value, choices_class, field):
    """Rejects filter values that aren't valid choices, instead of silently ignoring them."""
    if value and value not in choices_class.values:
        allowed = ", ".join(choices_class.values)
        raise ValidationError({field: f"Choose one of: {allowed}."})
    return value


def _parse_price(value, field):
    if value in (None, ""):
        return None
    try:
        price = Decimal(value)
    except InvalidOperation:
        raise ValidationError({field: "Enter a valid amount."})
    if not price.is_finite() or price < 0:
        raise ValidationError({field: "Enter a positive amount."})
    return price


def apply_car_filters(queryset, params):
    """
    Applies search, filters, and sorting from URL query parameters.

    Supported parameters:
    search, brand (brand slug), condition, fuel_type, transmission,
    body_type, min_price, max_price, sort
    """
    search = params.get("search", "").strip()
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(model__icontains=search)
            | Q(brand__name__icontains=search)
        )

    brand = params.get("brand", "").strip()
    if brand:
        queryset = queryset.filter(brand__slug=brand)

    condition = _validate_choice(params.get("condition", ""), CarCondition, "condition")
    if condition:
        queryset = queryset.filter(condition=condition)

    fuel_type = _validate_choice(params.get("fuel_type", ""), FuelType, "fuel_type")
    if fuel_type:
        queryset = queryset.filter(fuel_type=fuel_type)

    transmission = _validate_choice(
        params.get("transmission", ""), Transmission, "transmission"
    )
    if transmission:
        queryset = queryset.filter(transmission=transmission)

    body_type = _validate_choice(params.get("body_type", ""), BodyType, "body_type")
    if body_type:
        queryset = queryset.filter(body_type=body_type)

    min_price = _parse_price(params.get("min_price"), "min_price")
    max_price = _parse_price(params.get("max_price"), "max_price")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValidationError({"max_price": "Maximum price must be higher than minimum price."})
    if min_price is not None:
        queryset = queryset.filter(price__gte=min_price)
    if max_price is not None:
        queryset = queryset.filter(price__lte=max_price)

    sort = params.get("sort", "") or "newest"
    if sort not in SORT_OPTIONS:
        allowed = ", ".join(SORT_OPTIONS)
        raise ValidationError({"sort": f"Choose one of: {allowed}."})
    ordering, _label = SORT_OPTIONS[sort]

    # "-id" is a tiebreaker so pagination stays stable when prices match
    return queryset.order_by(ordering, "-id")