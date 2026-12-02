
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.db import transaction
from django.utils import timezone
from .models import (
    Category,
    Vendor,
    Product,
    Order,
    OrderItem,
    Feedback,
    ProductReview,
    Coupon,
)

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        'product',
        'quantity',
        'price',
    )

    fields = (
        'product',
        'quantity',
        'price',
    )

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_at')
    search_fields = ('name',)


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email', 'phone')
    search_fields = ('name', 'email')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'category',
        'vendor',
        'price',
        'quantity',
        'edit_button',
    )

    list_display_links = ('name',)

    def edit_button(self, obj):
        url = reverse(
            'admin:inventory_product_change',
            args=[obj.pk]
        )

        return format_html(
            '<a class="button" href="{}">Edit</a>',
            url
        )

    edit_button.short_description = 'Edit'


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    actions = [
    'approve_cancellations',
    'reject_cancellations',
    'mark_refunds_processed',
    'mark_refunds_failed',
    ]

    list_display = (
        'id',
        'user',
        'total_amount',
        'status',
        'payment_method',
        'payment_status',
        'cancellation_status',
        'refund_status',
        'created_at',
    )

    list_filter = (
        'status',
        'payment_method',
        'payment_status',
        'cancellation_status',
        'refund_status',
        'created_at',
    )

    search_fields = (
        'user__username',
        'delivery_name',
        'delivery_phone',
    )

    readonly_fields = (
        'user',
        'total_amount',
        'payment_method',
        'payment_status',
        'demo_payment_reference',
        'created_at',
    )

    ordering = ('-created_at',)
     
    @admin.action(description="Approve selected cancellation requests")
    def approve_cancellations(self, request, queryset):
        approved_count = 0

        for order_id in queryset.values_list('id', flat=True):
            with transaction.atomic():
                order = Order.objects.select_for_update().filter(
                    id=order_id
                ).first()

                if not order or order.cancellation_status != 'Requested':
                    continue

                if order.status not in ['Pending', 'Confirmed']:
                    continue

                # Lock and restore stock only when approval is valid.
                items = list(order.items.select_related('product').all())

                for item in items:
                    product = Product.objects.select_for_update().get(
                        pk=item.product_id
                    )
                    product.quantity += item.quantity
                    product.save(update_fields=['quantity'])

                order.status = 'Cancelled'
                order.cancellation_status = 'Approved'

                if order.payment_method == 'ONLINE' and order.payment_status == 'Paid':
                    # Demo refund tracking only; no real money is refunded.
                    order.refund_status = 'Pending'
                else:
                    order.refund_status = 'Not Applicable'

                order.save(update_fields=[
                    'status',
                    'cancellation_status',
                    'refund_status',
                ])

                approved_count += 1

        self.message_user(
            request,
            f'{approved_count} cancellation request(s) approved.'
        )

    @admin.action(description="Reject selected cancellation requests")
    def reject_cancellations(self, request, queryset):
        rejected_count = 0

        for order in queryset:
            with transaction.atomic():
                locked_order = Order.objects.select_for_update().filter(
                    id=order.id
                ).first()

                if (
                    not locked_order
                    or locked_order.cancellation_status != 'Requested'
                    or locked_order.status not in ['Pending', 'Confirmed']
                ):
                    continue

                locked_order.cancellation_status = 'Rejected'
                locked_order.save(update_fields=['cancellation_status'])
                rejected_count += 1

        self.message_user(
            request,
            f'{rejected_count} cancellation request(s) rejected.'
        )
    
    
    @admin.action(description="Mark eligible demo refunds as processed")
    def mark_refunds_processed(self, request, queryset):
        from django.utils import timezone

        processed_count = 0

        for order_id in queryset.values_list('id', flat=True):
            with transaction.atomic():
                order = Order.objects.select_for_update().filter(
                    id=order_id
                ).first()

                if not order:
                    continue

                # Only paid online demo orders with a pending refund.
                if (
                    order.payment_method != 'ONLINE'
                    or order.payment_status != 'Paid'
                    or order.refund_status != 'Pending'
                    or order.cancellation_status != 'Approved'
                    or order.status != 'Cancelled'
                ):
                    continue

                order.refund_status = 'Processed'
                order.refund_processed_at = timezone.now()
                order.save(update_fields=[
                    'refund_status',
                    'refund_processed_at',
                ])

                processed_count += 1

        self.message_user(
            request,
            f'{processed_count} demo refund(s) marked as processed.'
        )

    @admin.action(description="Mark eligible demo refunds as failed")
    def mark_refunds_failed(self, request, queryset):
        failed_count = 0

        for order_id in queryset.values_list('id', flat=True):
            with transaction.atomic():
                order = Order.objects.select_for_update().filter(
                    id=order_id
                ).first()

                if not order:
                    continue

                if (
                    order.payment_method != 'ONLINE'
                    or order.payment_status != 'Paid'
                    or order.refund_status != 'Pending'
                    or order.cancellation_status != 'Approved'
                    or order.status != 'Cancelled'
                ):
                    continue

                order.refund_status = 'Failed'
                order.refund_processed_at = None
                order.save(update_fields=[
                    'refund_status',
                    'refund_processed_at',
                ])

                failed_count += 1

        self.message_user(
            request,
            f'{failed_count} demo refund(s) marked as failed.'
        )
    
@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'user',
        'rating',
        'message',
        'created_at',
    )

    list_filter = (
        'rating',
        'created_at',
    )

    search_fields = (
        'user__username',
        'message',
    )

    ordering = (
        '-created_at',
    )
    
@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'product', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('user__username', 'product__name', 'review')
    readonly_fields = ('created_at', 'updated_at')
    
@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        'code',
        'description',
        'bank_name',
        'discount_type',
        'discount_value',
        'is_active',
        'valid_until',
    )

    list_filter = ('is_active', 'discount_type', 'bank_name')

    search_fields = ('code', 'description', 'bank_name')