from django.urls import path

from .views import CartItemDeleteView, CartView, WishlistItemDeleteView, WishlistView

urlpatterns = [
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/<int:car_id>/", CartItemDeleteView.as_view(), name="cart-item-delete"),
    path("wishlist/", WishlistView.as_view(), name="wishlist"),
    path(
        "wishlist/<int:car_id>/",
        WishlistItemDeleteView.as_view(),
        name="wishlist-item-delete",
    ),
]