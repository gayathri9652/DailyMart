
from django.contrib import admin
from .models import (
    Product,
    Order,
    OrderItem,
    CustomerProfile,
    DeliveryAddress,
    Wishlist,
    Review,
    Coupon
)
from django.urls import path
from django.shortcuts import render
from django.db.models import Sum, Count

admin.site.register(Product)
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'full_name',
        'phone',
        'total_amount',
        'status',
        'payment_method',
        'created_at'
    )

    list_filter = ('status', 'payment_method', 'created_at')

    search_fields = ('full_name', 'phone', 'id')

    ordering = ('-created_at',)
    change_list_template = 'admin/order_change_list.html'
    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                'sales-report/',
                self.admin_site.admin_view(self.sales_report),
                name='sales_report'
            ),
        ]

        return custom_urls + urls
    def sales_report(self, request):
        total_orders = Order.objects.count()

        delivered_orders = Order.objects.filter(
            status='Delivered'
        ).count()

        cancelled_orders = Order.objects.filter(
            status='Cancelled'
        ).count()

        total_sales = Order.objects.exclude(
            status='Cancelled'
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0

        return render(request, 'admin/sales_report.html', {
            'total_orders': total_orders,
            'delivered_orders': delivered_orders,
            'cancelled_orders': cancelled_orders,
            'total_sales': total_sales,
        })
admin.site.register(OrderItem)
admin.site.register(CustomerProfile)
admin.site.register(DeliveryAddress)
admin.site.register(Wishlist)
admin.site.register(Review)
admin.site.register(Coupon)
