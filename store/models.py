from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from django.utils.text import slugify


def validate_profile_image_size(image):
    if image.size > 5 * 1024 * 1024:
        raise ValidationError('Profile images must be 5 MB or smaller.')


class Profile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    phone = models.CharField(max_length=20, blank=True)
    photo = models.ImageField(
        upload_to='profiles/',
        blank=True,
        validators=[validate_profile_image_size],
    )

    def __str__(self):
        return f'{self.user.username} profile'

class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ('display_order', 'name')

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
        Product.objects.filter(category_item=self).exclude(category=self.slug).update(category=self.slug)

    def __str__(self):
        return self.name


@receiver(pre_delete, sender=Category)
def clear_deleted_category_slug(sender, instance, **kwargs):
    Product.objects.filter(category_item=instance).update(category='')


# Product model
class Product(models.Model):
    CATEGORY_CHOICES = (
        ('men', 'Men'),
        ('women', 'Women'),
        ('kids', 'Kids'),
    )
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.FloatField()
    original_price = models.FloatField(null=True, blank=True)
    category_item = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        verbose_name='Category',
    )
    category = models.CharField(max_length=80, blank=True, default='')
    image = models.ImageField(upload_to='products/')

    def save(self, *args, **kwargs):
        if self.category_item_id and self.category_item:
            self.category = self.category_item.slug
        elif self.category:
            slug_value = slugify(self.category) or self.category.lower()
            default_name = dict(self.CATEGORY_CHOICES).get(
                self.category.lower(),
                self.category.replace('-', ' ').title(),
            )
            cat_obj, _ = Category.objects.get_or_create(
                slug=slug_value,
                defaults={'name': default_name},
            )
            self.category_item = cat_obj
            self.category = cat_obj.slug
        super().save(*args, **kwargs)

    def get_category_display(self):
        if self.category_item_id and self.category_item:
            return self.category_item.name
        if self.category:
            return dict(self.CATEGORY_CHOICES).get(
                self.category.lower(),
                self.category.replace('-', ' ').title(),
            )
        return 'Uncategorized'

    @property
    def discount_percentage(self):
        if self.original_price and self.original_price > self.price:
            return round((self.original_price - self.price) * 100 / self.original_price)
        return 0

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='products/')

    def __str__(self):
        return f"{self.product.name} Image"

# Address model
class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=100)
    address_line1 = models.CharField(max_length=200)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=50)
    state = models.CharField(max_length=50)
    zip_code = models.CharField(max_length=20)
    phone = models.CharField(max_length=15)

    def __str__(self):
        return f"{self.full_name}, {self.address_line1}"

# Cart model
class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)

    class Meta:
        unique_together = ('user', 'product')


class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('user', 'product'),
                name='unique_wishlist_product_per_user',
            ),
        ]
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.user.username} wishes for {self.product.name}'


# Order model
class Order(models.Model):
    STATUS_ORDER_PLACED = 'Order Placed'
    STATUS_ORDER_CONFIRMED = 'Order Confirmed'
    STATUS_PROCESSING = 'Processing'
    STATUS_SHIPPED = 'Shipped'
    STATUS_OUT_FOR_DELIVERY = 'Out for Delivery'
    STATUS_DELIVERED = 'Delivered'
    STATUS_CANCELLED = 'Cancelled'

    STATUS_CHOICES = (
        (STATUS_ORDER_PLACED, 'Order Placed'),
        (STATUS_ORDER_CONFIRMED, 'Order Confirmed'),
        (STATUS_PROCESSING, 'Processing'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_OUT_FOR_DELIVERY, 'Out for Delivery'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    )

    TRACKING_STEPS = (
        STATUS_ORDER_PLACED,
        STATUS_ORDER_CONFIRMED,
        STATUS_PROCESSING,
        STATUS_SHIPPED,
        STATUS_OUT_FOR_DELIVERY,
        STATUS_DELIVERED,
    )

    CANCELLABLE_STATUSES = {
        'Pending',
        STATUS_ORDER_PLACED,
        STATUS_ORDER_CONFIRMED,
        STATUS_PROCESSING,
    }

    PAYMENT_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Paid', 'Paid'),
        ('Refunded', 'Refunded'),
        ('Cancelled', 'Cancelled'),
        ('Failed', 'Failed'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    products = models.ManyToManyField(Product, through='OrderItem')
    address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True)
    billing_address = models.ForeignKey(
        Address,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_orders',
    )
    shipping_details = models.TextField(blank=True)
    billing_details = models.TextField(blank=True)
    ordered_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default=STATUS_ORDER_PLACED,
    )
    payment_method = models.CharField(max_length=25)
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='Pending',
    )
    total_price = models.FloatField()
    tracking_number = models.CharField(max_length=40, blank=True)

    @property
    def display_status(self):
        if self.status == 'Pending':
            return self.STATUS_ORDER_PLACED
        return self.status

    @property
    def is_cancelled(self):
        return self.display_status == self.STATUS_CANCELLED

    @property
    def can_cancel(self):
        return self.status in self.CANCELLABLE_STATUSES

    @property
    def tracking_step_index(self):
        current = self.display_status
        if current in self.TRACKING_STEPS:
            return self.TRACKING_STEPS.index(current)
        return -1

    @property
    def status_slug(self):
        return self.display_status.lower().replace(' ', '-')

    @property
    def payment_status_slug(self):
        return (self.payment_status or 'Pending').lower().replace(' ', '-')

    def get_shipping_lines(self):
        if self.shipping_details:
            return [line for line in self.shipping_details.splitlines() if line.strip()]
        if self.address:
            lines = [self.address.full_name, self.address.address_line1]
            if self.address.address_line2:
                lines.append(self.address.address_line2)
            lines.append(f'{self.address.city}, {self.address.state} {self.address.zip_code}')
            if self.address.phone:
                lines.append(f'Phone: {self.address.phone}')
            return lines
        return []

    def get_billing_lines(self):
        if self.billing_details:
            return [line for line in self.billing_details.splitlines() if line.strip()]
        if self.billing_address:
            lines = [self.billing_address.full_name, self.billing_address.address_line1]
            if self.billing_address.address_line2:
                lines.append(self.billing_address.address_line2)
            lines.append(f'{self.billing_address.city}, {self.billing_address.state} {self.billing_address.zip_code}')
            if self.billing_address.phone:
                lines.append(f'Phone: {self.billing_address.phone}')
            return lines
        return self.get_shipping_lines()

    def __str__(self):
        return f"Order {self.id} by {self.user.username}"


# OrderItem model
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)
    unit_price = models.FloatField(null=True, blank=True)

    @property
    def price_each(self):
        if self.unit_price is not None:
            return self.unit_price
        return self.product.price

    @property
    def line_total(self):
        return self.price_each * self.quantity

    def __str__(self):
        return f"{self.quantity} x {self.product.name}"

# Review model
class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email


class ContactMessage(models.Model):
    SUBJECT_CHOICES = (
        ('order_inquiry', 'Order Inquiry'),
        ('returns_exchanges', 'Returns & Exchanges'),
        ('product_sizing', 'Product & Sizing'),
        ('payment_billing', 'Payment & Billing'),
        ('feedback', 'Feedback & Suggestions'),
        ('other', 'Other'),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contact_messages',
    )
    full_name = models.CharField(max_length=120)
    email = models.EmailField(max_length=254)
    phone = models.CharField(max_length=20)
    subject = models.CharField(max_length=40, choices=SUBJECT_CHOICES)
    order_id = models.CharField(max_length=40, blank=True)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.full_name} - {self.get_subject_display()}'