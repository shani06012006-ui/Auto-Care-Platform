from django.contrib import admin, messages

from .models import Order, OrderItem, OrderStatus, OrderStatusHistory
from .services import OrderError, change_order_status


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ("car", "car_name", "unit_price")

    def has_add_permission(self, request, obj=None):
        return False


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("previous_status", "new_status", "changed_by", "remarks", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "status", "total_amount", "created_at")
    list_filter = ("status", "created_at")
    search_fields = (
        "order_number",
        "customer__email",
        "customer__full_name",
        "delivery_phone",
    )
    readonly_fields = (
        "order_number",
        "customer",
        "total_amount",
        "status",
        "delivery_name",
        "delivery_phone",
        "delivery_address",
        "customer_note",
        "cancelled_at",
        "created_at",
        "updated_at",
    )
    inlines = [OrderItemInline, OrderStatusHistoryInline]
    actions = ["mark_confirmed", "mark_processing", "mark_completed", "mark_cancelled"]

    def has_add_permission(self, request):
        # Orders come from checkout only
        return False

    def has_delete_permission(self, request, obj=None):
        # Orders are financial records and are never deleted
        return False

    def _bulk_change(self, request, queryset, new_status):
        updated = 0
        for order in queryset:
            try:
                change_order_status(
                    order,
                    new_status,
                    changed_by=request.user,
                    remarks="Updated from Django Admin.",
                )
                updated += 1
            except OrderError as exc:
                self.message_user(request, f"{order.order_number}: {exc}", level=messages.ERROR)
        if updated:
            self.message_user(
                request,
                f"{updated} order(s) moved to {new_status.label}.",
                level=messages.SUCCESS,
            )

    @admin.action(description="Confirm selected orders")
    def mark_confirmed(self, request, queryset):
        self._bulk_change(request, queryset, OrderStatus.CONFIRMED)

    @admin.action(description="Mark selected orders as Processing")
    def mark_processing(self, request, queryset):
        self._bulk_change(request, queryset, OrderStatus.PROCESSING)

    @admin.action(description="Mark selected orders as Completed (cars become Sold)")
    def mark_completed(self, request, queryset):
        self._bulk_change(request, queryset, OrderStatus.COMPLETED)

    @admin.action(description="Cancel selected orders (cars become Available)")
    def mark_cancelled(self, request, queryset):
        self._bulk_change(request, queryset, OrderStatus.CANCELLED)