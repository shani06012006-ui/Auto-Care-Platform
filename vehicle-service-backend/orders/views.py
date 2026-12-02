from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomerRole

from .models import Order
from .serializers import CheckoutSerializer, OrderDetailSerializer, OrderListSerializer
from .services import OrderError, cancel_order_by_customer, place_order


class OrderListCreateView(generics.ListCreateAPIView):
    """
    GET /api/orders/  : the customer's own orders.
    POST /api/orders/ : checkout. Turns the cart into a Pending purchase request.
    """

    permission_classes = [IsCustomerRole]
    serializer_class = OrderListSerializer
    pagination_class = None

    def get_queryset(self):
        return (
            Order.objects.filter(customer=self.request.user)
            .prefetch_related("items")
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        checkout = CheckoutSerializer(data=request.data)
        checkout.is_valid(raise_exception=True)

        try:
            order = place_order(customer=request.user, **checkout.validated_data)
        except OrderError as exc:
            raise ValidationError(exc.detail)

        return Response(
            OrderDetailSerializer(order, context={"request": request}).data,
            status=201,
        )


class OrderDetailView(generics.RetrieveAPIView):
    """GET /api/orders/{id}/ : one order with its items and status history."""

    permission_classes = [IsCustomerRole]
    serializer_class = OrderDetailSerializer

    def get_queryset(self):
        return (
            Order.objects.filter(customer=self.request.user)
            .prefetch_related("items", "status_history__changed_by")
        )


class OrderCancelView(APIView):
    """POST /api/orders/{id}/cancel/ : cancels a Pending order and releases its cars."""

    permission_classes = [IsCustomerRole]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, customer=request.user)
        try:
            order = cancel_order_by_customer(order, request.user)
        except OrderError as exc:
            raise ValidationError(exc.detail)
        return Response(OrderDetailSerializer(order, context={"request": request}).data)