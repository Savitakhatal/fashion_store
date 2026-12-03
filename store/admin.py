from django.contrib import admin
from django.db.models import Count
from .models import (
    Cart, Category, ContactMessage, NewsletterSubscriber, Order, OrderItem,
    Product, ProductImage,
)

# Inline for ProductImage
class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1  # Number of empty image slots


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'product_count', 'display_order', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    list_editable = ('display_order', 'is_active')
    search_fields = ('name', 'slug', 'description')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('display_order', 'name')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_product_count=Count('products'))

    @admin.display(description='Products', ordering='_product_count')
    def product_count(self, obj):
        return obj._product_count


# Product admin with images inline
class ProductAdmin(admin.ModelAdmin):
    inlines = [ProductImageInline]
    list_display = ('name', 'category_item', 'price', 'original_price')
    list_filter = ('category_item',)
    search_fields = ('name', 'description', 'category_item__name')
    fields = ('name', 'description', 'category_item', 'price', 'original_price', 'image')

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'unit_price')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    list_display = (
        'id', 'user', 'ordered_date', 'total_price',
        'payment_method', 'payment_status', 'status',
    )
    list_filter = ('status', 'payment_status', 'payment_method', 'ordered_date')
    list_editable = ('status', 'payment_status')
    search_fields = ('id', 'user__username', 'user__email', 'tracking_number')
    ordering = ('-ordered_date',)
    readonly_fields = ('ordered_date', 'updated_at')


# Register models
admin.site.register(Product, ProductAdmin)
admin.site.register(Cart)
admin.site.register(OrderItem)


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ('email', 'subscribed_at')
    search_fields = ('email',)
    ordering = ('-subscribed_at',)
    readonly_fields = ('email', 'subscribed_at')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'phone', 'subject', 'order_id', 'created_at')
    list_filter = ('subject', 'created_at')
    search_fields = ('full_name', 'email', 'phone', 'order_id', 'message')
    ordering = ('-created_at',)
    readonly_fields = (
        'user', 'full_name', 'email', 'phone', 'subject', 'order_id',
        'message', 'created_at',
    )