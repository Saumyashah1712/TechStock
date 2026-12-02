from django.db import models
from django.contrib.auth.models import User
import uuid

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Vendor(models.Model):
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products'
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products'
    )

    # Image uploaded through the product form
    image = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True
    )
    
    static_image = models.CharField(
    max_length=255,
    blank=True,
    null=True,
    help_text="Path to the product image inside the static folder"
    )

    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    @property
    def is_low_stock(self):
    
        return self.quantity <= 10

class Cart(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='cart'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username}'s Cart"

class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )

    quantity = models.PositiveIntegerField(default=1)

    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} - {self.quantity}"

    @property
    def subtotal(self):
        return self.product.price * self.quantity
    
class Order(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Confirmed', 'Confirmed'),
        ('Shipped', 'Shipped'),
        ('Delivered', 'Delivered'),
        ('Cancelled', 'Cancelled'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('COD', 'Cash on Delivery'),
        ('ONLINE', 'Online Payment'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Paid', 'Paid'),
        ('Failed', 'Failed'),
        ('Cancelled', 'Cancelled'),
    ]
    
    CANCELLATION_STATUS_CHOICES = [
        ('None', 'Not Requested'),
        ('Requested', 'Cancellation Requested'),
        ('Approved', 'Cancellation Approved'),
        ('Rejected', 'Cancellation Rejected'),
    ]

    REFUND_STATUS_CHOICES = [
        ('Not Applicable', 'Not Applicable'),
        ('Pending', 'Refund Pending'),
        ('Processed', 'Refund Processed'),
        ('Failed', 'Refund Failed'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='orders'
    )

    # Order amount
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    
    discount_amount = models.DecimalField(
    max_digits=10,
    decimal_places=2,
    default=0
    )

    coupon_code = models.CharField(
        max_length=50,
        blank=True,
        default=''
    )

    # Order and payment information
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHOD_CHOICES,
        default='COD'
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='Pending'
    )
    
    cancellation_status = models.CharField(
        max_length=20,
        choices=CANCELLATION_STATUS_CHOICES,
        default='None'
    )

    cancellation_reason = models.TextField(
        blank=True,
        default=''
    )

    cancellation_requested_at = models.DateTimeField(
        null=True,
        blank=True
    )

    refund_status = models.CharField(
        max_length=20,
        choices=REFUND_STATUS_CHOICES,
        default='Not Applicable'
    )

    refund_processed_at = models.DateTimeField(
        null=True,
        blank=True
    )
    
    DEMO_PAYMENT_METHOD_CHOICES = [
        ('UPI', 'UPI Apps'),
        ('QR', 'QR Code'),
        ('CARD', 'Debit / Credit Card'),
        ('NETBANKING', 'Net Banking'),
    ]

    demo_payment_method = models.CharField(
        max_length=20,
        choices=DEMO_PAYMENT_METHOD_CHOICES,
        blank=True,
        default=''
    )
    
    demo_payment_reference = models.UUIDField(
    default=uuid.uuid4,
    unique=True,
    editable=False
    )

    # Delivery information
    delivery_name = models.CharField(
        max_length=150,
        blank=True
    )

    delivery_phone = models.CharField(
        max_length=20,
        blank=True
    )

    delivery_address = models.TextField(
        blank=True
    )

    delivery_city = models.CharField(
        max_length=100,
        blank=True
    )

    delivery_state = models.CharField(
        max_length=100,
        blank=True
    )

    delivery_postal_code = models.CharField(
        max_length=15,
        blank=True
    )

    # Razorpay references; populated when online payment is integrated
    razorpay_order_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True
    )

    razorpay_payment_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"Order #{self.id} - {self.user.username}"

class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )

    quantity = models.PositiveIntegerField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.product.name} - {self.quantity}"

    @property
    def subtotal(self):
        return self.price * self.quantity

class RazorpayWebhookEvent(models.Model):

    event_id = models.CharField(
        max_length=255,
        unique=True
    )

    event_type = models.CharField(
        max_length=100
    )

    payload = models.JSONField(
        default=dict
    )

    processed = models.BooleanField(
        default=False
    )

    received_at = models.DateTimeField(
        auto_now_add=True
    )

    processed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.event_type} - {self.event_id}"

class Feedback(models.Model):

    RATING_CHOICES = [
        (1, '1 Star'),
        (2, '2 Stars'),
        (3, '3 Stars'),
        (4, '4 Stars'),
        (5, '5 Stars'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='feedbacks'
    )

    rating = models.PositiveIntegerField(
        choices=RATING_CHOICES
    )

    message = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.rating} Stars"
    

class ProductReview(models.Model):

    RATING_CHOICES = [
        (1, '1 Star'),
        (2, '2 Stars'),
        (3, '3 Stars'),
        (4, '4 Stars'),
        (5, '5 Stars'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='product_reviews'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews'
    )

    rating = models.PositiveIntegerField(
        choices=RATING_CHOICES
    )

    review = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_user_product_review'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.product.name} ({self.rating}/5)"


class WishlistItem(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='wishlist_items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='wishlist_items'
    )

    added_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_user_wishlist_product'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"

class Coupon(models.Model):

    DISCOUNT_TYPE_CHOICES = [
        ('PERCENTAGE', 'Percentage'),
        ('FIXED', 'Fixed Amount'),
    ]

    code = models.CharField(
        max_length=50,
        unique=True
    )
    
    description = models.CharField(
    max_length=255,
    blank=True
    )

    bank_name = models.CharField(
        max_length=100,
        blank=True
    )

    discount_type = models.CharField(
        max_length=20,
        choices=DISCOUNT_TYPE_CHOICES
    )

    discount_value = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    minimum_order_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    maximum_discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    valid_from = models.DateTimeField()

    valid_until = models.DateTimeField()

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.code
    

# ==========================================
# CUSTOMER PROFILE
# ==========================================

class CustomerProfile(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='customer_profile'
    )

    phone_number = models.CharField(
        max_length=20,
        blank=True,
        default=''
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.user.username} - Profile"


# ==========================================
# CUSTOMER SAVED ADDRESSES
# ==========================================

class SavedAddress(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='saved_addresses'
    )

    full_name = models.CharField(
        max_length=150
    )

    phone_number = models.CharField(
        max_length=20
    )

    address = models.TextField()

    city = models.CharField(
        max_length=100
    )

    state = models.CharField(
        max_length=100
    )

    postal_code = models.CharField(
        max_length=15
    )

    country = models.CharField(
        max_length=100,
        default='India'
    )

    is_default = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.full_name} - {self.city}"
