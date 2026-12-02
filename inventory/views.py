from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import (
    authenticate,
    login,
    logout,
    update_session_auth_hash
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.views.decorators.http import require_POST
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone
from django.db.models import Q, Avg, Count
import uuid
from .models import (
    Category, Product, Vendor, Cart, CartItem,
    Order, OrderItem, Feedback, ProductReview,
    WishlistItem, Coupon, CustomerProfile, SavedAddress
)
import razorpay
import logging
import json
import hmac
from django.conf import settings
from django.http import JsonResponse, request
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.csrf import csrf_protect
from django.utils.http import url_has_allowed_host_and_scheme
from inventory.models import CustomerProfile

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not username or not email or not password or not confirm_password:
            messages.error(request, 'Please fill in all required fields.')

        elif password != confirm_password:
            messages.error(request, 'Passwords do not match.')

        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')

        elif User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')

        else:
            User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            messages.success(
                request,
                'Registration successful! Please log in.'
            )

            return redirect('login')

    return render(request, 'register.html')

def login_view(request):

    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user_obj = User.objects.filter(
            username__iexact=username
        ).first()

        if user_obj:
            user = authenticate(
                request,
                username=user_obj.username,
                password=password
            )
        else:
            user = None

        if user is not None:

            login(request, user)

            # Merge guest cart into the user's account cart
            guest_cart = request.session.get('guest_cart', {})
            had_guest_cart = bool(guest_cart)

            if guest_cart:

                cart, created = Cart.objects.get_or_create(
                    user=user
                )

                for product_id, quantity in guest_cart.items():

                    product = Product.objects.filter(
                        id=product_id
                    ).first()

                    if not product or product.quantity <= 0:
                        continue

                    try:
                        quantity = int(quantity)
                    except (ValueError, TypeError):
                        continue

                    if quantity <= 0:
                        continue

                    cart_item = CartItem.objects.filter(
                        cart=cart,
                        product=product
                    ).first()

                    existing_quantity = (
                        cart_item.quantity if cart_item else 0
                    )

                    new_quantity = min(
                        existing_quantity + quantity,
                        product.quantity
                    )

                    if cart_item:
                        cart_item.quantity = new_quantity
                        cart_item.save(update_fields=['quantity'])
                    else:
                        CartItem.objects.create(
                            cart=cart,
                            product=product,
                            quantity=new_quantity
                        )

                # Clear guest cart after merging
                request.session.pop('guest_cart', None)
                request.session.modified = True

                messages.success(
                    request,
                    "Your shopping cart has been transferred to your account."
                )

            # messages.success(
            #     request,
            #     f'Welcome, {user.username}!'
            # )

            # Return to the originally requested page when safe
            next_url = (
                request.POST.get('next')
                or request.GET.get('next')
            )

            if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure()
            ):
                return redirect(next_url)

            if had_guest_cart:
                return redirect('cart')

            return redirect('dashboard')

        else:
            messages.error(
                request,
                'Invalid username or password. Please try again.'
            )

    return render(request, 'login.html')

@login_required
@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, 'You have logged out successfully.')
    return redirect('login')

@login_required
def dashboard(request):

    categories = Category.objects.all()
    products = Product.objects.select_related(
        'category', 'vendor'
    ).all()

    vendors = Vendor.objects.all()

    # Inventory statistics
    total_products = products.count()
    total_categories = categories.count()
    total_vendors = vendors.count()

    in_stock_products = Product.objects.filter(
        quantity__gt=10
    ).count()

    low_stock_products = Product.objects.filter(
        quantity__gt=0,
        quantity__lte=10
    ).count()

    out_of_stock_products = Product.objects.filter(
        quantity=0
    ).count()

    # Order statistics
    total_orders = Order.objects.count()

    pending_orders = Order.objects.filter(
        status='Pending'
    ).count()

    confirmed_orders = Order.objects.filter(
        status='Confirmed'
    ).count()

    shipped_orders = Order.objects.filter(
        status='Shipped'
    ).count()

    delivered_orders = Order.objects.filter(
        status='Delivered'
    ).count()

    cancelled_orders = Order.objects.filter(
        status='Cancelled'
    ).count()


    # Recent orders
    recent_orders = Order.objects.select_related(
        'user'
    ).order_by('-created_at')[:5]

    context = {

        # Main statistics
        'total_products': total_products,
        'total_categories': total_categories,
        'total_vendors': total_vendors,
        'total_orders': total_orders,

        # Inventory
        'in_stock_products': in_stock_products,
        'low_stock_products': low_stock_products,
        'out_of_stock_products': out_of_stock_products,

        # Orders
        'pending_orders': pending_orders,
        'confirmed_orders': confirmed_orders,
        'shipped_orders': shipped_orders,
        'delivered_orders': delivered_orders,
        'cancelled_orders': cancelled_orders,

        # Recent activity
        'recent_orders': recent_orders,
    }

    return render(
        request,
        'dashboard.html',
        context
    )
    
# PRODUCTS OF A PARTICULAR CATEGORY
@login_required
def category_products(request, category_id):

    category = get_object_or_404(
        Category,
        id=category_id
    )

    products = Product.objects.filter(
        category=category
    ).select_related('vendor')

    context = {
        'category': category,
        'products': products,
    }

    return render(request, 'products.html', context)

# ADD PRODUCT
@login_required
def add_product(request):

    categories = Category.objects.all()
    vendors = Vendor.objects.all()

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        category_id = request.POST.get('category')
        vendor_id = request.POST.get('vendor')
        description = request.POST.get('description', '')
        price = request.POST.get('price')
        quantity = request.POST.get('quantity')
        image = request.FILES.get('image')

        if not name or not category_id or not price or not quantity:
            messages.error(request, 'Please fill all required fields.')
            return redirect('add_product')

        try:
            category = get_object_or_404(
                Category,
                id=category_id
            )

            vendor = None

            if vendor_id:
                vendor = get_object_or_404(
                    Vendor,
                    id=vendor_id
                )

            try:
                price_value = Decimal(price)
                quantity_value = int(quantity)

                if not price_value.is_finite() or price_value < 0:
                    raise ValueError

                if quantity_value < 0:
                    raise ValueError

            except (ValueError, TypeError, InvalidOperation):
                messages.error(
                    request,
                    'Enter a valid non-negative price and whole-number quantity.'
                )
                return redirect('add_product')

            Product.objects.create(
                name=name,
                category=category,
                vendor=vendor,
                description=description,
                price=price_value,
                quantity=quantity_value,
                image=image
            )

            messages.success(
                request,
                'Product added successfully.'
            )

            return redirect(
                'category_products',
                category_id=category.id
            )

        except (ValueError, TypeError):
            messages.error(
                request,
                'Enter a valid price and quantity.'
            )

    return render(
        request,
        'add_product.html',
        {
            'categories': categories,
            'vendors': vendors
        }
    )
    
@login_required
def edit_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    categories = Category.objects.all()
    vendors = Vendor.objects.all()

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        category_id = request.POST.get('category')
        vendor_id = request.POST.get('vendor') or None
        description = request.POST.get('description', '').strip()
        price = request.POST.get('price', '')
        quantity = request.POST.get('quantity', '')

        try:
            price_value = Decimal(price)
            quantity_value = int(quantity)

            if not name or not category_id:
                raise ValueError

            if not price_value.is_finite() or price_value < 0:
                raise ValueError

            if quantity_value < 0:
                raise ValueError

            category = get_object_or_404(Category, id=category_id)

            vendor = None
            if vendor_id:
                vendor = get_object_or_404(Vendor, id=vendor_id)

        except (ValueError, TypeError, InvalidOperation):
            messages.error(
                request,
                'Enter a valid name, category, non-negative price, '
                'and whole-number quantity.'
            )
            return render(request, 'edit_product.html', {
                'product': product,
                'categories': categories,
                'vendors': vendors,
            })

        product.name = name
        product.category = category
        product.vendor = vendor
        product.description = description
        product.price = price_value
        product.quantity = quantity_value

        if request.FILES.get('image'):
            product.image = request.FILES['image']

        static_image = request.POST.get('static_image')
        if static_image is not None:
            product.static_image = static_image.strip()

        product.save()

        messages.success(request, 'Product updated successfully!')
        return redirect('dashboard')

    return render(request, 'edit_product.html', {
        'product': product,
        'categories': categories,
        'vendors': vendors,
    })

@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    if product.quantity <= 0:
        messages.error(request, f"{product.name} is currently out of stock.")
        return redirect('product_detail', product_id=product.id)

    try:
        requested_quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        requested_quantity = 1

    if requested_quantity < 1:
        messages.error(request, "Please select a valid quantity.")
        return redirect('product_detail', product_id=product.id)

    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)

        cart_item = CartItem.objects.filter(
            cart=cart,
            product=product
        ).first()

        current_quantity = cart_item.quantity if cart_item else 0
        new_quantity = current_quantity + requested_quantity

        if new_quantity > product.quantity:
            messages.warning(
                request,
                f"Only {product.quantity} units of {product.name} are available."
            )
            return redirect('product_detail', product_id=product.id)

        if cart_item:
            cart_item.quantity = new_quantity
            cart_item.save(update_fields=['quantity'])
        else:
            CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=requested_quantity
            )

    else:
        guest_cart = request.session.get('guest_cart', {})

        current_quantity = int(
            guest_cart.get(str(product.id), 0)
        )

        new_quantity = current_quantity + requested_quantity

        if new_quantity > product.quantity:
            messages.warning(
                request,
                f"Only {product.quantity} units of {product.name} are available."
            )
            return redirect('product_detail', product_id=product.id)

        guest_cart[str(product.id)] = new_quantity

        request.session['guest_cart'] = guest_cart
        request.session.modified = True

    messages.success(
        request,
        f"{requested_quantity} unit(s) of {product.name} added to your cart."
    )

    return redirect('product_detail', product_id=product.id)

def cart_view(request):

    if request.user.is_authenticated:

        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        cart_items = list(
            cart.items.select_related(
                'product',
                'product__category'
            )
        )

    else:

        guest_cart = request.session.get('guest_cart', {})
        cart_items = []

        for product_id, quantity in guest_cart.items():

            product = Product.objects.filter(
                id=product_id
            ).select_related('category').first()

            if product and product.quantity > 0:

                quantity = min(
                    int(quantity),
                    product.quantity
                )

                # Create a dictionary with template-compatible fields
                cart_items.append({
                    'id': product.id,
                    'product': product,
                    'quantity': quantity,
                    'subtotal': product.price * quantity,
                })

    total = sum(
        item['subtotal'] if isinstance(item, dict) else item.subtotal
        for item in cart_items
    )

    total_items = sum(
        item['quantity'] if isinstance(item, dict) else item.quantity
        for item in cart_items
    )
    
    # Get product IDs already present in the cart
    cart_product_ids = [
        item['product'].id if isinstance(item, dict) else item.product.id
        for item in cart_items
    ]

    # Get recommended products
    recommended_products = Product.objects.filter(
        quantity__gt=0
    ).exclude(
        id__in=cart_product_ids
    ).order_by('-id')[:4]

    context = {
        'cart_items': cart_items,
        'total': total,
        'total_items': total_items,
        'is_guest_cart': not request.user.is_authenticated,
        'recommended_products': recommended_products,
    }

    # Select layout based on authentication status
    if request.user.is_authenticated:
        template_name = 'cart_dashboard.html'
    else:
        template_name = 'cart_storefront.html'

    return render(request, template_name, context)

@require_POST
def update_guest_cart_quantity(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    guest_cart = request.session.get('guest_cart', {})
    product_key = str(product_id)

    if product_key not in guest_cart:
        messages.error(request, "This product is not in your cart.")
        return redirect('cart')

    action = request.POST.get('action')

    try:
        current_quantity = int(guest_cart[product_key])
    except (ValueError, TypeError):
        current_quantity = 1

    if action == 'increase':
        if current_quantity < product.quantity:
            guest_cart[product_key] = current_quantity + 1
        else:
            messages.warning(
                request,
                f"Only {product.quantity} units of {product.name} are available."
            )

    elif action == 'decrease':
        if current_quantity > 1:
            guest_cart[product_key] = current_quantity - 1

    request.session['guest_cart'] = guest_cart
    request.session.modified = True

    return redirect('cart')

@require_POST
def remove_guest_from_cart(request, product_id):
    guest_cart = request.session.get('guest_cart', {})
    product_key = str(product_id)

    if product_key in guest_cart:
        del guest_cart[product_key]

        request.session['guest_cart'] = guest_cart
        request.session.modified = True

        messages.success(request, "Product removed from your cart.")

    return redirect('cart')

@login_required
@require_POST
def update_cart_quantity(request, item_id):
    cart_item = get_object_or_404(
        CartItem,
        id=item_id,
        cart__user=request.user
    )

    action = request.POST.get('action')

    if action == 'increase':
        if cart_item.quantity < cart_item.product.quantity:
            cart_item.quantity += 1
            cart_item.save(update_fields=['quantity'])
        else:
            messages.warning(
                request,
                f"Only {cart_item.product.quantity} units are available."
            )

    elif action == 'decrease':
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save(update_fields=['quantity'])

    elif action == 'update':
        try:
            quantity = int(request.POST.get('quantity', '1'))
        except (ValueError, TypeError):
            messages.error(request, "Please enter a valid quantity.")
            return redirect('cart')

        if quantity <= 0:
            cart_item.delete()

        elif quantity <= cart_item.product.quantity:
            cart_item.quantity = quantity
            cart_item.save(update_fields=['quantity'])

        else:
            messages.error(
                request,
                f"Only {cart_item.product.quantity} units are available."
            )

    else:
        messages.error(request, "Invalid cart action.")

    return redirect('cart')

@login_required
def remove_from_cart(request, item_id):

    cart_item = get_object_or_404(
        CartItem,
        id=item_id,
        cart__user=request.user
    )

    cart_item.delete()

    return redirect('cart')

@login_required
def checkout(request):

    checkout_form_data = request.session.get(
        'checkout_form_data', {}
    )

    cart, created = Cart.objects.get_or_create(
        user=request.user
    )

    cart_items = cart.items.select_related('product')

    if not cart_items.exists():
        return redirect('cart')

    total = sum(
        item.subtotal
        for item in cart_items
    )

    total_quantity = sum(
        item.quantity
        for item in cart_items
    )

    discount_amount = Decimal('0.00')
    coupon_code = ''
    final_total = total

    applied_coupon_code = request.session.get('applied_coupon')

    if applied_coupon_code:
        try:
            coupon = Coupon.objects.get(
                code__iexact=applied_coupon_code,
                is_active=True
            )

            now = timezone.now()

            if (
                coupon.valid_from <= now <= coupon.valid_until
                and total >= coupon.minimum_order_amount
            ):
                if coupon.discount_type == 'PERCENTAGE':
                    discount_amount = (
                        total * coupon.discount_value / Decimal('100')
                    )
                else:
                    discount_amount = coupon.discount_value

                if coupon.maximum_discount is not None:
                    discount_amount = min(
                        discount_amount,
                        coupon.maximum_discount
                    )

                discount_amount = min(discount_amount, total)
                discount_amount = discount_amount.quantize(
                    Decimal('0.01')
                )

                coupon_code = coupon.code
                final_total = total - discount_amount

            else:
                request.session.pop('applied_coupon', None)
                messages.warning(
                    request,
                    "Your applied coupon is no longer valid."
                )

        except Coupon.DoesNotExist:
            request.session.pop('applied_coupon', None)
            messages.warning(
                request,
                "Your applied coupon is no longer available."
            )

    available_coupons = Coupon.objects.filter(
        is_active=True,
        valid_from__lte=timezone.now(),
        valid_until__gte=timezone.now()
    ).order_by('bank_name', 'code')

    print("CHECKOUT USER:", request.user.username)
    # Retrieve only this customer's saved addresses.
    saved_addresses = SavedAddress.objects.filter(
        user=request.user
    ).order_by('-is_default', '-created_at')

    default_address = saved_addresses.filter(
        is_default=True
    ).first()

    context = {
        'cart': cart,
        'cart_items': cart_items,
        'total': total,
        'total_quantity': total_quantity,
        'discount_amount': discount_amount,
        'coupon_code': coupon_code,
        'final_total': final_total,
        'available_coupons': available_coupons,
        'checkout_form_data': checkout_form_data,
        'saved_addresses': saved_addresses,
        'default_address': default_address,
    }

    return render(
        request,
        'checkout.html',
        context
    )
    
@login_required
@require_POST
def apply_coupon(request):

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    def coupon_response(success, message, status=200, **extra):
        if is_ajax:
            return JsonResponse({
                'success': success,
                'message': message,
                **extra
            }, status=status)

        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)

        return redirect('checkout')

    code = request.POST.get('coupon_code', '').strip().upper()

    # Preserve checkout details
    request.session['checkout_form_data'] = {
        'delivery_name': request.POST.get('delivery_name', ''),
        'delivery_phone': request.POST.get('delivery_phone', ''),
        'delivery_address': request.POST.get('delivery_address', ''),
        'delivery_city': request.POST.get('delivery_city', ''),
        'delivery_state': request.POST.get('delivery_state', ''),
        'delivery_postal_code': request.POST.get('delivery_postal_code', ''),
        'payment_method': request.POST.get('payment_method', 'COD'),
    }

    if not code:
        return coupon_response(
            False,
            "Please enter a coupon code.",
            400
        )

    try:
        coupon = Coupon.objects.get(
            code__iexact=code,
            is_active=True
        )
    except Coupon.DoesNotExist:
        return coupon_response(
            False,
            "Invalid or inactive coupon code.",
            400
        )

    now = timezone.now()

    if now < coupon.valid_from or now > coupon.valid_until:
        return coupon_response(
            False,
            "This coupon is expired or not yet valid.",
            400
        )

    cart, created = Cart.objects.get_or_create(
        user=request.user
    )

    cart_items = cart.items.select_related('product')

    if not cart_items.exists():
        return coupon_response(
            False,
            "Your cart is empty.",
            400
        )

    total = sum(
        item.subtotal
        for item in cart_items
    )

    if total < coupon.minimum_order_amount:
        return coupon_response(
            False,
            f"Minimum order amount for this coupon is ₹{coupon.minimum_order_amount}.",
            400
        )

    if coupon.discount_type == 'PERCENTAGE':
        discount = total * coupon.discount_value / Decimal('100')
    else:
        discount = coupon.discount_value

    if coupon.maximum_discount is not None:
        discount = min(discount, coupon.maximum_discount)

    discount = min(discount, total)
    discount = discount.quantize(Decimal('0.01'))

    final_total = (total - discount).quantize(Decimal('0.01'))

    request.session['applied_coupon'] = coupon.code

    return coupon_response(
        True,
        f"Coupon {coupon.code} applied successfully. You saved ₹{discount}.",
        coupon_code=coupon.code,
        discount_amount=str(discount),
        final_total=str(final_total)
    )

@login_required
def confirm_order(request):

    if request.method != 'POST':
        return redirect('checkout')

    # Get the user's cart
    cart, created = Cart.objects.get_or_create(
        user=request.user
    )

    cart_items = list(
        cart.items.select_related('product').all()
    )

    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    # Read submitted form data
    delivery_name = request.POST.get('delivery_name', '').strip()
    delivery_phone = request.POST.get('delivery_phone', '').strip()
    delivery_address = request.POST.get('delivery_address', '').strip()
    delivery_city = request.POST.get('delivery_city', '').strip()
    delivery_state = request.POST.get('delivery_state', '').strip()
    delivery_postal_code = request.POST.get(
        'delivery_postal_code', ''
    ).strip()

    payment_method = request.POST.get('payment_method', '')
    save_address = request.POST.get('save_address') == 'yes'

    # Validate delivery information
    if not all([
        delivery_name,
        delivery_phone,
        delivery_address,
        delivery_city,
        delivery_state,
        delivery_postal_code
    ]):
        messages.error(
            request,
            "Please fill in all delivery details."
        )
        return redirect('checkout')

    # Validate payment method
    if payment_method not in ['COD', 'ONLINE']:
        messages.error(
            request,
            "Please select a valid payment method."
        )
        return redirect('checkout')
    
        # Calculate the cart subtotal on the server
    total = sum(
        item.subtotal for item in cart_items
    )

    # Calculate the applied coupon discount
    discount_amount = Decimal('0.00')
    coupon_code = ''

    applied_coupon_code = request.session.get('applied_coupon')

    if applied_coupon_code:
        try:
            coupon = Coupon.objects.get(
                code__iexact=applied_coupon_code,
                is_active=True
            )

            now = timezone.now()

            if (
                coupon.valid_from <= now <= coupon.valid_until
                and total >= coupon.minimum_order_amount
            ):
                if coupon.discount_type == 'PERCENTAGE':
                    discount_amount = (
                        total * coupon.discount_value / Decimal('100')
                    )
                else:
                    discount_amount = coupon.discount_value

                if coupon.maximum_discount is not None:
                    discount_amount = min(
                        discount_amount,
                        coupon.maximum_discount
                    )

                discount_amount = min(discount_amount, total)
                discount_amount = discount_amount.quantize(
                    Decimal('0.01')
                )

                coupon_code = coupon.code

            else:
                request.session.pop('applied_coupon', None)
                        # Save address only when the customer selects the checkbox
                if save_address:

                    address_exists = SavedAddress.objects.filter(
                        user=request.user,
                        full_name=delivery_name,
                        phone_number=delivery_phone,
                        address=delivery_address,
                        city=delivery_city,
                        state=delivery_state,
                        postal_code=delivery_postal_code,
                        country='India'
                    ).exists()

                    if not address_exists:
                        SavedAddress.objects.create(
                            user=request.user,
                            full_name=delivery_name,
                            phone_number=delivery_phone,
                            address=delivery_address,
                            city=delivery_city,
                            state=delivery_state,
                            postal_code=delivery_postal_code,
                            country='India',
                            is_default=False
                        )

        except Coupon.DoesNotExist:
            request.session.pop('applied_coupon', None)
            messages.warning(
                request,
                "Your applied coupon is no longer available."
            )

    final_total = total - discount_amount

       # Route online payments to Razorpay Test Mode

    if payment_method == 'ONLINE':

        request.session['pending_razorpay_payment'] = {
            'delivery_name': delivery_name,
            'delivery_phone': delivery_phone,
            'delivery_address': delivery_address,
            'delivery_city': delivery_city,
            'delivery_state': delivery_state,
            'delivery_postal_code': delivery_postal_code,
            'save_address': save_address,
        }

        # Clear previous demo payment information.
        request.session.pop('pending_demo_payment', None)
        request.session.pop('pending_demo_payment_option', None)
        request.session.pop('pending_demo_upi_app', None)

        # Start a new Razorpay payment attempt.
        request.session.pop('razorpay_order_id', None)
        request.session.pop('razorpay_payment_data', None)

        request.session.modified = True

        return redirect('razorpay_create_order')

    # Calculate the total on the server
    total = sum(
        item.subtotal for item in cart_items
    )

    # Create the COD order safely
    with transaction.atomic():

        # Lock product rows and recheck stock
        product_ids = sorted({
            item.product_id for item in cart_items
        })

        locked_products = {
            product.pk: product
            for product in Product.objects.select_for_update().filter(
                pk__in=product_ids
            ).order_by('pk')
        }

        for item in cart_items:
            product = locked_products.get(item.product_id)

            if product is None or item.quantity > product.quantity:
                messages.error(
                    request,
                    f"Insufficient stock for {item.product.name}. "
                    "Please update your cart."
                )
                return redirect('cart')

        # Save the order and delivery information
        order = Order.objects.create(
        user=request.user,
        total_amount=final_total,
        discount_amount=discount_amount,
        coupon_code=coupon_code,
        status='Confirmed',
        payment_method='COD',
        payment_status='Pending',
        delivery_name=delivery_name,
        delivery_phone=delivery_phone,
        delivery_address=delivery_address,
        delivery_city=delivery_city,
        delivery_state=delivery_state,
        delivery_postal_code=delivery_postal_code
    )

        # Save order items and update stock
        for item in cart_items:
            product = locked_products[item.product_id]

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=item.quantity,
                price=product.price
            )

            product.quantity -= item.quantity
            product.save(update_fields=['quantity'])

        # Clear the cart after successful order creation
        cart.items.all().delete()
        
        request.session.pop('applied_coupon', None)
        
        if save_address:

            address_exists = SavedAddress.objects.filter(
                user=request.user,
                full_name=delivery_name,
                phone_number=delivery_phone,
                address=delivery_address,
                city=delivery_city,
                state=delivery_state,
                postal_code=delivery_postal_code,
                country='India'
            ).exists()

            if not address_exists:
                SavedAddress.objects.create(
                    user=request.user,
                    full_name=delivery_name,
                    phone_number=delivery_phone,
                    address=delivery_address,
                    city=delivery_city,
                    state=delivery_state,
                    postal_code=delivery_postal_code,
                    country='India',
                    is_default=False
                )

    messages.success(
        request,
        f"Order #{order.id} placed successfully!"
    )

    return redirect('order_success', order_id=order.id)

@login_required
def razorpay_create_order(request):

    delivery = request.session.get('pending_razorpay_payment')

    if not delivery:
        messages.error(request, "Please enter your delivery details first.")
        return redirect('checkout')

    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = list(cart.items.select_related('product').all())

    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    for item in cart_items:
        if item.quantity > item.product.quantity:
            messages.error(
                request,
                f"Insufficient stock for {item.product.name}. Please update your cart."
            )
            return redirect('cart')

    # Calculate the original cart subtotal
    total = sum(
        item.product.price * item.quantity
        for item in cart_items
    )

    total = Decimal(total).quantize(Decimal('0.01'))

    # Calculate the coupon discount
    discount_amount = Decimal('0.00')
    coupon_code = ''

    applied_coupon_code = request.session.get('applied_coupon')

    if applied_coupon_code:
        try:
            coupon = Coupon.objects.get(
                code__iexact=applied_coupon_code,
                is_active=True
            )

            now = timezone.now()

            if (
                coupon.valid_from <= now <= coupon.valid_until
                and total >= coupon.minimum_order_amount
            ):
                if coupon.discount_type == 'PERCENTAGE':
                    discount_amount = (
                        total * coupon.discount_value / Decimal('100')
                    )
                else:
                    discount_amount = coupon.discount_value

                if coupon.maximum_discount is not None:
                    discount_amount = min(
                        discount_amount,
                        coupon.maximum_discount
                    )

                discount_amount = min(discount_amount, total)
                discount_amount = discount_amount.quantize(
                    Decimal('0.01')
                )

                coupon_code = coupon.code

            else:
                request.session.pop('applied_coupon', None)
                messages.warning(
                    request,
                    "Your coupon is no longer valid."
                )

        except Coupon.DoesNotExist:
            request.session.pop('applied_coupon', None)
            messages.warning(
                request,
                "Your applied coupon is no longer available."
            )

    # Final amount payable to Razorpay
    final_total = total - discount_amount

    amount_paise = int(final_total * 100)

    if amount_paise <= 0:
        messages.error(request, "Invalid payment amount.")
        return redirect('cart')

    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        messages.error(
            request,
            "Razorpay configuration is missing. Please contact the administrator."
        )
        return redirect('checkout')

    try:
        client = razorpay.Client(
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET
            )
        )

        razorpay_order = client.order.create({
            'amount': amount_paise,
            'currency': settings.RAZORPAY_CURRENCY,
            'receipt': uuid.uuid4().hex[:40],
            'notes': {
                'user_id': str(request.user.id)
            }
        })

        # Save the pending order and its items in the database.
        with transaction.atomic():

            pending_order = Order.objects.create(
                user=request.user,
                total_amount=final_total,
                discount_amount=discount_amount,
                coupon_code=coupon_code,
                status='Pending',
                payment_method='ONLINE',
                payment_status='Pending',
                delivery_name=delivery['delivery_name'],
                delivery_phone=delivery['delivery_phone'],
                delivery_address=delivery['delivery_address'],
                delivery_city=delivery['delivery_city'],
                delivery_state=delivery['delivery_state'],
                delivery_postal_code=delivery['delivery_postal_code'],
                razorpay_order_id=razorpay_order['id']
            )

            for item in cart_items:
                OrderItem.objects.create(
                    order=pending_order,
                    product=item.product,
                    quantity=item.quantity,
                    price=item.product.price
                )

        # Keep the Razorpay order ID in the session for checkout verification.
        request.session['razorpay_order_id'] = razorpay_order['id']

        # Keep the original checkout snapshot for verification.
        request.session['razorpay_payment_snapshot'] = {
            'order_id': razorpay_order['id'],
            'amount_paise': amount_paise,
            'total': str(final_total),
            'discount_amount': str(discount_amount),
            'coupon_code': coupon_code,
            'items': [
                {
                    'product_id': item.product_id,
                    'quantity': item.quantity,
                    'price': str(item.product.price),
                }
                for item in cart_items
            ]
        }

        request.session.modified = True

    except Exception:
        messages.error(
            request,
            "Unable to start Razorpay payment. Please try again."
        )
        return redirect('checkout')

    return render(request, 'razorpay_checkout.html', {
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'razorpay_order_id': razorpay_order['id'],
        'amount': amount_paise,
        'currency': settings.RAZORPAY_CURRENCY,
        'total': final_total,
        'user_name': request.user.get_full_name() or request.user.username,
        'user_email': request.user.email,
        'delivery_phone': delivery['delivery_phone'],
    })
    
@login_required
def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(
        request,
        'order_success.html',
        {
            'order': order
        }
    )

@login_required
@require_POST
def razorpay_verify(request):

    payment_id = request.POST.get('razorpay_payment_id', '').strip()
    order_id = request.POST.get('razorpay_order_id', '').strip()
    signature = request.POST.get('razorpay_signature', '').strip()

    expected_order_id = request.session.get('razorpay_order_id')
    payment_snapshot = request.session.get('razorpay_payment_snapshot')
    pending_payment_data = request.session.get(
    'pending_razorpay_payment',
    {}
    )

    save_address = pending_payment_data.get('save_address', False)

    if not payment_id or not order_id or not signature:
        messages.error(request, "Payment verification details are incomplete.")
        return redirect('cart')

    if order_id != expected_order_id or not payment_snapshot:
        messages.error(request, "Payment session is invalid. Please contact support.")
        return redirect('cart')

    if payment_snapshot.get('order_id') != order_id:
        messages.error(request, "Payment order does not match.")
        return redirect('cart')

    try:
        client = razorpay.Client(
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET
            )
        )

        # Verify Razorpay payment signature.
        client.utility.verify_payment_signature({
            'razorpay_order_id': order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        })

        # Fetch payment details directly from Razorpay.
        payment = client.payment.fetch(payment_id)

        if payment.get('order_id') != order_id:
            raise ValueError("Payment order ID mismatch.")

        # If the account is not set to auto-capture, capture it now.
        if payment.get('status') == 'authorized':
            payment = client.payment.capture(
                payment_id,
                int(payment_snapshot['amount_paise']),
                {'currency': settings.RAZORPAY_CURRENCY}
            )

        if payment.get('status') != 'captured':
            raise ValueError(
                f"Payment has not been captured (status: {payment.get('status')})."
            )

        if payment.get('currency') != settings.RAZORPAY_CURRENCY:
            raise ValueError("Payment currency mismatch.")

        expected_amount = int(payment_snapshot['amount_paise'])

        if int(payment.get('amount', 0)) != expected_amount:
            raise ValueError("Payment amount mismatch.")

        with transaction.atomic():

            order = Order.objects.select_for_update().get(
                user=request.user,
                razorpay_order_id=order_id
            )
            
            # Verify the database order amount against the payment snapshot.
            expected_total = Decimal(payment_snapshot['total'])

            if order.total_amount != expected_total:
                raise ValueError("Order total does not match payment snapshot.")

            if order.discount_amount != Decimal(
                payment_snapshot.get('discount_amount', '0.00')
            ):
                raise ValueError("Order discount does not match payment snapshot.")

            if order.coupon_code != payment_snapshot.get('coupon_code', ''):
                raise ValueError("Order coupon does not match payment snapshot.")

            # Avoid deducting stock again if a webhook already processed it.
            if order.payment_status == 'Paid':

                if order.razorpay_payment_id != payment_id:
                    raise ValueError("A different payment is already linked to this order.")

            else:

                if order.payment_status != 'Pending':
                    raise ValueError("This order is no longer awaiting payment.")

                order_items = list(
                    OrderItem.objects.filter(order=order).select_related('product')
                )

                if not order_items:
                    raise ValueError("No order items were found.")

                products = {
                    product.id: product
                    for product in Product.objects.select_for_update()
                    .filter(
                        id__in=[item.product_id for item in order_items]
                    )
                    .order_by('id')
                }

                stock_available = all(
                    item.product_id in products
                    and products[item.product_id].quantity >= item.quantity
                    for item in order_items
                )

                # Payment was captured, so record it even if stock needs attention.
                order.payment_status = 'Paid'
                order.razorpay_payment_id = payment_id

                if stock_available:
                    for item in order_items:
                        product = products[item.product_id]
                        product.quantity -= item.quantity
                        product.save(update_fields=['quantity'])

                    order.status = 'Confirmed'

                order.save(
                    update_fields=[
                        'payment_status',
                        'razorpay_payment_id',
                        'status'
                    ]
                )

                            # Save the delivery address only after verified payment
            if save_address and order.payment_status == 'Paid':

                address_exists = SavedAddress.objects.filter(
                    user=request.user,
                    full_name=order.delivery_name,
                    phone_number=order.delivery_phone,
                    address=order.delivery_address,
                    city=order.delivery_city,
                    state=order.delivery_state,
                    postal_code=order.delivery_postal_code,
                    country='India'
                ).exists()

                if not address_exists:
                    SavedAddress.objects.create(
                        user=request.user,
                        full_name=order.delivery_name,
                        phone_number=order.delivery_phone,
                        address=order.delivery_address,
                        city=order.delivery_city,
                        state=order.delivery_state,
                        postal_code=order.delivery_postal_code,
                        country='India',
                        is_default=False
                    )
            # Clear the cart only if it still contains the original order items.
            cart = Cart.objects.filter(user=request.user).first()

            if cart:
                current_cart_items = list(cart.items.all())

                current_cart = {
                    item.product_id: item.quantity
                    for item in current_cart_items
                }

                ordered_cart = {
                    item.product_id: item.quantity
                    for item in OrderItem.objects.filter(order=order)
                }

                if current_cart == ordered_cart:
                    cart.items.all().delete()

        request.session.pop('pending_razorpay_payment', None)
        request.session.pop('razorpay_order_id', None)
        request.session.pop('razorpay_payment_snapshot', None)
        request.session.pop('razorpay_payment_data', None)
        request.session.pop('applied_coupon', None)
        request.session.modified = True
        
        if order.status == 'Confirmed':
            messages.success(request, "Payment successful! Your order has been confirmed.")
        else:
            messages.warning(
                request,
                "Payment was received, but stock availability needs attention. Please contact support."
            )

        return redirect('order_success', order_id=order.id)

    except Exception:
        logging.getLogger(__name__).exception(
            "Razorpay verification failed for payment %s / order %s",
            payment_id, order_id
        )
        messages.error(
            request,
            "Payment verification could not be completed. If money was deducted, please contact support."
        )
        return redirect('cart')

@login_required
@require_POST

def razorpay_failed(request):

    error_description = request.POST.get(
        'error_description',
        'Payment failed.'
    ).strip()

    if not error_description:
        error_description = 'Payment failed.'

    # Clear the failed payment attempt.
    request.session.pop('razorpay_order_id', None)
    request.session.pop('razorpay_payment_data', None)

    request.session.modified = True

    messages.error(
        request,
        f"Payment failed: {error_description}"
    )

    return redirect('cart')

@login_required
def my_orders(request):

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(
        request,
        'my_orders.html',
        {
            'orders': orders
        }
    )
    
@login_required
def order_detail(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    order_items = order.items.select_related('product')

    return render(
        request,
        'order_detail.html',
        {
            'order': order,
            'order_items': order_items,
        }
    )

@login_required
def cancel_order(request, order_id):
    if request.method != 'POST':
        return redirect('my_orders')

    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id,
            user=request.user
        )

        if order.status not in ['Pending', 'Confirmed']:
            messages.error(
                request,
                'This order is no longer eligible for cancellation.'
            )
            return redirect('order_detail', order_id=order.id)

        if order.cancellation_status in ['Requested', 'Approved']:
            messages.warning(
                request,
                'A cancellation request already exists for this order.'
            )
            return redirect('order_detail', order_id=order.id)

        # Record the request without cancelling or restoring stock.
        order.cancellation_status = 'Requested'
        order.cancellation_requested_at = timezone.now()
        order.save(update_fields=[
            'cancellation_status',
            'cancellation_requested_at',
        ])

    messages.success(
        request,
        'Your cancellation request has been submitted for admin review.'
    )
    return redirect('order_detail', order_id=order.id)

@login_required
def vendor_list(request):

    search = request.GET.get('search', '')

    vendors = Vendor.objects.all().order_by('name')

    if search:
        vendors = vendors.filter(
            Q(name__icontains=search) |
            Q(email__icontains=search) |
            Q(phone__icontains=search)
        )

    return render(
        request,
        'vendor_list.html',
        {
            'vendors': vendors,
            'search': search,
        }
    )
    
@login_required
def add_vendor(request):

    if request.method == 'POST':

        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        address = request.POST.get('address')

        Vendor.objects.create(
            name=name,
            email=email,
            phone=phone,
            address=address
        )

        return redirect('vendor_list')

    return render(
        request,
        'add_vendor.html'
    )
    
@login_required
def edit_vendor(request, vendor_id):

    vendor = get_object_or_404(
        Vendor,
        id=vendor_id
    )

    if request.method == 'POST':

        vendor.name = request.POST.get('name')
        vendor.email = request.POST.get('email')
        vendor.phone = request.POST.get('phone')
        vendor.address = request.POST.get('address')

        vendor.save()

        return redirect('vendor_list')

    return render(
        request,
        'edit_vendor.html',
        {
            'vendor': vendor
        }
    )
    
@login_required
def delete_vendor(request, vendor_id):

    vendor = get_object_or_404(
        Vendor,
        id=vendor_id
    )

    if request.method == 'POST':
        vendor.delete()
        return redirect('vendor_list')

    return render(
        request,
        'delete_vendor.html',
        {
            'vendor': vendor
        }
    )
    
@login_required
def category_list(request):

    categories = Category.objects.all().order_by('name')

    return render(
        request,
        'categories.html',
        {
            'categories': categories
        }
    )

def product_list(request):
    products = Product.objects.select_related(
        'category', 'vendor'
    ).all().order_by('-id')

    # Product search
    search_query = request.GET.get('q', '').strip()

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(category__name__icontains=search_query)
        )

    # Category filter
    category_id = request.GET.get('category', '').strip()

    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))

    categories = Category.objects.all().order_by('name')

    context = {
        'products': products,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_id,
    }

    # Select layout based on authentication status
    if request.user.is_authenticated:
        template_name = 'products_dashboard.html'
    else:
        template_name = 'products_storefront.html'

    return render(request, template_name, context)

@login_required
def feedback_view(request):

    if request.method == 'POST':

        rating = request.POST.get('rating')
        message = request.POST.get('message', '').strip()

        if not rating or not message:

            messages.error(
                request,
                'Please provide a rating and feedback.'
            )

            return redirect('feedback')

        Feedback.objects.create(
            user=request.user,
            rating=int(rating),
            message=message
        )

        messages.success(
            request,
            'Thank you! Your feedback has been submitted successfully.'
        )

        return redirect('feedback')

    return render(
        request,
        'feedback.html'
    )

@login_required
def add_product_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # A user must have purchased this product in an order.
    has_purchased = OrderItem.objects.filter(
        order__user=request.user,
        order__status__in=[
            'Pending', 'Confirmed', 'Shipped', 'Delivered'
        ],
        product=product
    ).exists()

    if not has_purchased:
        messages.error(
            request,
            'You must purchase this product before reviewing it.'
        )
        return redirect('product_detail', product_id=product.id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        review_text = request.POST.get('review', '').strip()

        if rating not in ['1', '2', '3', '4', '5']:
            messages.error(request, 'Please select a valid rating.')
        elif not review_text:
            messages.error(request, 'Please write your review.')
        else:
            ProductReview.objects.update_or_create(
                user=request.user,
                product=product,
                defaults={
                    'rating': int(rating),
                    'review': review_text,
                }
            )

            messages.success(
                request,
                'Your product review has been saved.'
            )

            return redirect('product_detail', product_id=product.id)

    return redirect('product_detail', product_id=product.id)

def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Fetch customer reviews
    reviews = ProductReview.objects.filter(
        product=product
    ).select_related('user')

    # Calculate review statistics
    review_stats = reviews.aggregate(
        total_reviews=Count('id'),
        average_rating=Avg('rating')
    )

    total_reviews = review_stats['total_reviews']
    average_rating = review_stats['average_rating'] or 0

    # Default values for visitors who are not logged in
    has_purchased = False
    existing_review = None

    # Check purchase and existing review for logged-in users
    if request.user.is_authenticated:

        has_purchased = OrderItem.objects.filter(
            order__user=request.user,
            order__status__in=[
                'Pending', 'Confirmed', 'Shipped', 'Delivered'
            ],
            product=product
        ).exists()

        existing_review = ProductReview.objects.filter(
            product=product,
            user=request.user
        ).first()

    # Find related products from the same category
    related_products = Product.objects.filter(
        category=product.category,
        quantity__gt=0
    ).exclude(
        id=product.id
    ).order_by('-id')[:4]

    context = {
        'product': product,
        'reviews': reviews,
        'total_reviews': total_reviews,
        'average_rating': average_rating,
        'has_purchased': has_purchased,
        'existing_review': existing_review,
        'product_review_rating_choices': ProductReview.RATING_CHOICES,
        'related_products': related_products,
    }

    return render(request, 'product_detail.html', context)

@login_required
def edit_product_review(request, review_id):
    product_review = get_object_or_404(
        ProductReview,
        id=review_id,
        user=request.user
    )

    if request.method == 'POST':
        rating = request.POST.get('rating', '')
        review_text = request.POST.get('review', '').strip()

        if rating not in ['1', '2', '3', '4', '5']:
            messages.error(request, 'Please select a valid rating.')
        elif not review_text:
            messages.error(request, 'Please write your review.')
        else:
            product_review.rating = int(rating)
            product_review.review = review_text
            product_review.save()

            messages.success(request, 'Your review has been updated.')
            return redirect(
                'product_detail',
                product_id=product_review.product.id
            )

    return render(
        request,
        'edit_product_review.html',
        {
            'product_review': product_review,
            'product_review_rating_choices': ProductReview.RATING_CHOICES,
        }
    )

@login_required
def delete_product_review(request, review_id):
    if request.method != 'POST':
        return redirect('product_list')

    product_review = get_object_or_404(
        ProductReview,
        id=review_id,
        user=request.user
    )

    product_id = product_review.product.id
    product_review.delete()

    messages.success(request, 'Your review has been deleted.')

    return redirect('product_detail', product_id=product_id)

@login_required
def add_product_review(request, product_id):
    if request.method != 'POST':
        return redirect('product_detail', product_id=product_id)

    product = get_object_or_404(Product, id=product_id)

    # Only customers with an eligible purchase can review.
    has_purchased = OrderItem.objects.filter(
        order__user=request.user,
        order__status__in=[
            'Pending', 'Confirmed', 'Shipped', 'Delivered'
        ],
        product=product
    ).exists()

    if not has_purchased:
        messages.error(
            request,
            'You must purchase this product before reviewing it.'
        )
        return redirect('product_detail', product_id=product.id)

    rating = request.POST.get('rating', '')
    review_text = request.POST.get('review', '').strip()

    if rating not in ['1', '2', '3', '4', '5']:
        messages.error(request, 'Please select a valid rating.')
        return redirect('product_detail', product_id=product.id)

    if not review_text:
        messages.error(request, 'Please write your review.')
        return redirect('product_detail', product_id=product.id)

    ProductReview.objects.update_or_create(
        user=request.user,
        product=product,
        defaults={
            'rating': int(rating),
            'review': review_text,
        }
    )

    messages.success(request, 'Your review has been saved.')
    return redirect('product_detail', product_id=product.id)

@login_required
def demo_payment(request):
    # Delivery details must exist before payment can begin.
    delivery = request.session.get('pending_demo_payment')

    if not delivery:
        messages.error(request, "Please enter your delivery details first.")
        return redirect('checkout')

    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = list(cart.items.select_related('product').all())

    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    payment_options = ['UPI', 'QR', 'CARD', 'NETBANKING']

    # Step 1: Handle the payment-method selection form.
    if request.method == 'POST' and request.POST.get('payment_option'):
        payment_option = request.POST.get('payment_option')

        if payment_option not in payment_options:
            messages.error(request, "Please select a valid payment method.")
            return redirect('demo_payment')

        request.session['pending_demo_payment_option'] = payment_option
        request.session.modified = True

        return redirect('demo_payment_method')

    # Step 2: Handle payment outcome.
    if request.method == 'POST':
        outcome = request.POST.get('outcome')
        payment_option = request.session.get('pending_demo_payment_option')

        if outcome == 'cancelled':
            request.session.pop('pending_demo_payment', None)
            request.session.pop('pending_demo_payment_option', None)
            request.session.pop('pending_demo_upi_app', None)

            messages.info(
                request,
                "Demo payment cancelled. Your cart is unchanged."
            )
            return redirect('cart')

        if outcome == 'failed':
            return render(request, 'demo_payment.html', {
                'cart_items': cart_items,
                'total': sum(item.subtotal for item in cart_items),
                'payment_result': 'failed',
            })

        # Require a selected payment option before simulated success.
        if outcome != 'success' or payment_option not in payment_options:
            messages.error(
                request,
                "Please select a payment method before continuing."
            )
            return redirect('demo_payment')
        
        payment_reference = delivery.get('payment_reference')

        if not payment_reference:
            messages.error(
                request,
                "Payment session expired. Please start checkout again."
            )
            request.session.pop('pending_demo_payment', None)
            request.session.pop('pending_demo_payment_option', None)
            request.session.pop('pending_demo_upi_app', None)
            return redirect('checkout')

        try:
            payment_reference = uuid.UUID(payment_reference)
        except (ValueError, TypeError, AttributeError):
            messages.error(request, "Invalid payment reference. Please try again.")
            return redirect('checkout')

        # If this payment attempt already created an order, reuse that order.
        existing_order = Order.objects.filter(
            user=request.user,
            demo_payment_reference=payment_reference
        ).first()

        if existing_order:
            request.session.pop('pending_demo_payment', None)
            request.session.pop('pending_demo_payment_option', None)
            request.session.pop('pending_demo_upi_app', None)
            messages.info(request, "This payment attempt has already been processed.")
            return redirect('order_success', order_id=existing_order.id)

        # Step 3: Create an order only for the simulated success path.
        with transaction.atomic():
            product_ids = sorted({item.product_id for item in cart_items})

            locked_products = {
                product.pk: product
                for product in Product.objects.select_for_update()
                .filter(pk__in=product_ids)
                .order_by('pk')
            }

            # Check current stock.
            for item in cart_items:
                product = locked_products.get(item.product_id)

                if product is None or item.quantity > product.quantity:
                    messages.error(
                        request,
                        f"Insufficient stock for {item.product.name}. "
                        "Please review your cart."
                    )
                    return redirect('cart')

            # Recalculate total from current database prices.
            total = sum(
                locked_products[item.product_id].price * item.quantity
                for item in cart_items
            )

            order = Order.objects.create(
                user=request.user,
                total_amount=total,
                status='Confirmed',
                payment_method='ONLINE',
                payment_status='Paid',
                demo_payment_method=payment_option,
                demo_payment_reference=payment_reference,
                delivery_name=delivery['delivery_name'],
                delivery_phone=delivery['delivery_phone'],
                delivery_address=delivery['delivery_address'],
                delivery_city=delivery['delivery_city'],
                delivery_state=delivery['delivery_state'],
                delivery_postal_code=delivery['delivery_postal_code'],
            )

            for item in cart_items:
                product = locked_products[item.product_id]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=item.quantity,
                    price=product.price,
                )

                product.quantity -= item.quantity
                product.save(update_fields=['quantity'])

            cart.items.all().delete()

        # Clear temporary payment information after order creation.
        request.session.pop('pending_demo_payment', None)
        request.session.pop('pending_demo_payment_option', None)

        messages.success(
            request,
            "Demo payment successful! Your order has been placed."
        )

        return redirect('order_success', order_id=order.id)

    # Step 4: Display the payment selection page.
    # total = sum(item.subtotal for item in cart_items)

    return render(request, 'demo_payment.html', {
        'cart_items': cart_items,
        'total': total,
        'payment_result': None,
    })

@login_required
def demo_payment_method(request):
    delivery = request.session.get('pending_demo_payment')
    payment_option = request.session.get('pending_demo_payment_option')

    if not delivery or payment_option not in [
        'UPI', 'QR', 'CARD', 'NETBANKING'
    ]:
        messages.error(request, "Please select a payment method first.")
        return redirect('demo_payment')

    # Save the selected UPI app and open its demo screen.
    if request.method == 'POST' and request.POST.get('demo_upi_app'):
        upi_app = request.POST.get('demo_upi_app')

        allowed_apps = ['PhonePe', 'Paytm', 'BHIM', 'Other UPI']

        if payment_option != 'UPI' or upi_app not in allowed_apps:
            messages.error(request, "Please select a valid payment option.")
            return redirect('demo_payment_method')

        request.session['pending_demo_upi_app'] = upi_app
        return redirect('demo_payment_method')

    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = list(cart.items.select_related('product').all())

    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    total = sum(item.subtotal for item in cart_items)

    return render(request, 'payment_method.html', {
        'cart_items': cart_items,
        'total': total,
        'payment_option': payment_option,
        'selected_upi_app': request.session.get('pending_demo_upi_app', ''),
    })

@csrf_exempt
@require_POST
def razorpay_webhook(request):

    webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET

    if not webhook_secret:
        return JsonResponse(
            {'error': 'Webhook secret is not configured'},
            status=500
        )

    webhook_body = request.body

    received_signature = request.headers.get(
        'X-Razorpay-Signature', ''
    )

    event_id = request.headers.get(
        'X-Razorpay-Event-Id', ''
    )

    if not received_signature or not event_id:
        return JsonResponse(
            {'error': 'Missing webhook headers'},
            status=400
        )

    expected_signature = hmac.new(
        webhook_secret.encode('utf-8'),
        webhook_body,
        digestmod='sha256'
    ).hexdigest()

    if not hmac.compare_digest(
        expected_signature,
        received_signature
    ):
        return JsonResponse(
            {'error': 'Invalid webhook signature'},
            status=400
        )

    try:
        payload = json.loads(webhook_body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {'error': 'Invalid webhook payload'},
            status=400
        )

    event_type = payload.get('event')

    if not event_type:
        return JsonResponse(
            {'error': 'Missing event type'},
            status=400
        )

    try:
        with transaction.atomic():

            webhook_event, created = RazorpayWebhookEvent.objects.get_or_create(
                event_id=event_id,
                defaults={
                    'event_type': event_type,
                    'payload': payload
                }
            )

            webhook_event = RazorpayWebhookEvent.objects.select_for_update().get(
                event_id=event_id
            )

            if webhook_event.processed:
                return JsonResponse({
                    'status': 'duplicate_event'
                }, status=200)

            # We are subscribing to payment.captured.
            if event_type == 'payment.captured':

                payment_data = (
                    payload.get('payload', {})
                    .get('payment', {})
                    .get('entity', {})
                )

                process_razorpay_captured_payment(payment_data)

            # Mark the event processed only after successful handling.
            webhook_event.processed = True
            webhook_event.processed_at = timezone.now()

            webhook_event.save(
                update_fields=['processed', 'processed_at']
            )

        return JsonResponse({
            'status': 'processed',
            'event': event_type
        }, status=200)

    except Order.DoesNotExist:
        return JsonResponse(
            {'error': 'Matching order not found'},
            status=500
        )

    except Exception:
        return JsonResponse(
            {'error': 'Webhook processing failed'},
            status=500
        )

def process_razorpay_captured_payment(payment_data):

    payment_id = payment_data.get('id')
    razorpay_order_id = payment_data.get('order_id')

    if not payment_id or not razorpay_order_id:
        raise ValueError("Payment ID or order ID is missing.")

    if payment_data.get('status') != 'captured':
        raise ValueError("Payment is not captured.")

    if payment_data.get('captured') is not True:
        raise ValueError("Payment capture confirmation is missing.")

    with transaction.atomic():

        order = Order.objects.select_for_update().get(
            razorpay_order_id=razorpay_order_id,
            payment_method='ONLINE'
        )

        expected_amount = int(order.total_amount * 100)

        if int(payment_data.get('amount', 0)) != expected_amount:
            raise ValueError("Payment amount does not match the order.")

        if payment_data.get('currency') != settings.RAZORPAY_CURRENCY:
            raise ValueError("Payment currency does not match.")

        # Already processed by browser verification or another webhook.
        if order.payment_status == 'Paid':

            if order.razorpay_payment_id != payment_id:
                raise ValueError("A different payment is already linked.")

            return order

        if order.payment_status != 'Pending':
            raise ValueError("Order is not awaiting payment.")

        order_items = list(
            OrderItem.objects.filter(order=order).select_related('product')
        )

        if not order_items:
            raise ValueError("Order has no items.")

        products = {
            product.id: product
            for product in Product.objects.select_for_update()
            .filter(
                id__in=[item.product_id for item in order_items]
            )
            .order_by('id')
        }

        stock_available = all(
            item.product_id in products
            and products[item.product_id].quantity >= item.quantity
            for item in order_items
        )

        # Payment is confirmed even if stock needs manual attention.
        order.payment_status = 'Paid'
        order.razorpay_payment_id = payment_id

        if stock_available:

            for item in order_items:
                product = products[item.product_id]
                product.quantity -= item.quantity
                product.save(update_fields=['quantity'])

            order.status = 'Confirmed'

        order.save(
            update_fields=[
                'payment_status',
                'razorpay_payment_id',
                'status'
            ]
        )

        return order

@login_required
def add_to_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    WishlistItem.objects.get_or_create(
        user=request.user,
        product=product
    )

    messages.success(request, "Product added to your wishlist.")
    return redirect(request.META.get('HTTP_REFERER', 'product_list'))

@login_required
def wishlist(request):
    wishlist_items = WishlistItem.objects.filter(
        user=request.user
    ).select_related('product', 'product__category')

    return render(
        request,
        'wishlist.html',
        {
            'wishlist_items': wishlist_items
        }
    )
    
@login_required
@require_POST
def remove_from_wishlist(request, product_id):
    
    wishlist_item = get_object_or_404(
        WishlistItem,
        user=request.user,
        product_id=product_id
    )

    wishlist_item.delete()

    messages.success(request, "Product removed from your wishlist.")

    return redirect('wishlist')

@login_required
def customer_account(request):

    profile, created = CustomerProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()

        User = request.user.__class__

        if not all([username, first_name, last_name, email]):

            messages.error(
                request,
                "Please complete all required fields."
            )

        elif User.objects.filter(
            username__iexact=username
        ).exclude(pk=request.user.pk).exists():

            messages.error(
                request,
                "This username is already taken. Please choose another."
            )

        else:

            User.objects.filter(pk=request.user.pk).update(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email
            )

            profile.phone_number = phone_number
            profile.save()

            request.user.refresh_from_db()

            messages.success(
                request,
                "Your account information has been updated successfully."
            )

            return redirect('customer_account')

    request.user.refresh_from_db()

    return render(
        request,
        'customer_account.html',
        {
            'customer': request.user,
            'profile': profile,
        }
    )

@login_required
def saved_addresses(request):

    addresses = SavedAddress.objects.filter(
        user=request.user
    ).order_by('-is_default', '-created_at')

    if request.method == 'POST':

        full_name = request.POST.get('full_name', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        address = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        postal_code = request.POST.get('postal_code', '').strip()
        country = request.POST.get('country', 'India').strip()
        is_default = request.POST.get('is_default') == 'on'

        if not all([
            full_name,
            phone_number,
            address,
            city,
            state,
            postal_code,
            country
        ]):
            messages.error(request, "Please complete all required fields.")

        else:

            if is_default:
                SavedAddress.objects.filter(
                    user=request.user
                ).update(is_default=False)

            SavedAddress.objects.create(
                user=request.user,
                full_name=full_name,
                phone_number=phone_number,
                address=address,
                city=city,
                state=state,
                postal_code=postal_code,
                country=country,
                is_default=is_default
            )

            messages.success(
                request,
                "Your delivery address has been saved successfully."
            )

            return redirect('saved_addresses')

    return render(
        request,
        'saved_addresses.html',
        {
            'addresses': addresses,
        }
    )
    
@login_required
def edit_saved_address(request, address_id):

    address = get_object_or_404(
        SavedAddress,
        id=address_id,
        user=request.user
    )

    if request.method == 'POST':

        address.full_name = request.POST.get('full_name', '').strip()
        address.phone_number = request.POST.get('phone_number', '').strip()
        address.address = request.POST.get('address', '').strip()
        address.city = request.POST.get('city', '').strip()
        address.state = request.POST.get('state', '').strip()
        address.postal_code = request.POST.get('postal_code', '').strip()
        address.country = request.POST.get('country', 'India').strip()

        if not all([
            address.full_name,
            address.phone_number,
            address.address,
            address.city,
            address.state,
            address.postal_code,
            address.country
        ]):
            messages.error(request, "Please complete all required fields.")

        else:
            address.save()

            messages.success(
                request,
                "Address updated successfully."
            )

            return redirect('saved_addresses')

    return render(
        request,
        'edit_saved_address.html',
        {'address': address}
    )

@login_required
@require_POST
def delete_saved_address(request, address_id):

    address = get_object_or_404(
        SavedAddress,
        id=address_id,
        user=request.user
    )

    address.delete()

    messages.success(request, "Address deleted successfully.")

    return redirect('saved_addresses')

@login_required
@require_POST
def set_default_address(request, address_id):

    address = get_object_or_404(
        SavedAddress,
        id=address_id,
        user=request.user
    )

    SavedAddress.objects.filter(
        user=request.user
    ).update(is_default=False)

    address.is_default = True
    address.save(update_fields=['is_default'])

    messages.success(request, "Default address updated successfully.")

    return redirect('saved_addresses')

@login_required
def change_password(request):

    if request.method == 'POST':

        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not current_password or not new_password or not confirm_password:
            messages.error(request, "Please fill in all password fields.")

        elif not request.user.check_password(current_password):
            messages.error(request, "Your current password is incorrect.")

        elif new_password != confirm_password:
            messages.error(request, "New passwords do not match.")

        elif current_password == new_password:
            messages.error(
                request,
                "Your new password must be different from your current password."
            )

        else:
            try:
                validate_password(new_password, request.user)

                request.user.set_password(new_password)
                request.user.save()

                update_session_auth_hash(request, request.user)

                messages.success(
                    request,
                    "Your password has been changed successfully."
                )

                return redirect('customer_account')

            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)

    return render(request, 'change_password.html')

@login_required
def account_dashboard(request):

    return render(
        request,
        'account_dashboard.html'
    )