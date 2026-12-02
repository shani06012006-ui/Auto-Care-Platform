from django.conf import settings
from django.db import models

from cars.models import Car


class WishlistItem(models.Model):
    """A car a customer has saved. Each car can be saved once per customer."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_items"
    )
    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="wishlisted_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "car"], name="unique_wishlist_per_user_car")
        ]

    def __str__(self):
        return f"{self.user} wishlists {self.car}"


class Cart(models.Model):
    """One shopping cart per customer."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart of {self.user}"


class CartItem(models.Model):
    """A car in the cart. Each car is a single vehicle, so there is no quantity."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="cart_items")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "car"], name="unique_car_per_cart")
        ]

    def __str__(self):
        return f"{self.car} in {self.cart}"