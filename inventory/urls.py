from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # path('', views.login_view, name='home'),
    path('', views.product_list, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    path('dashboard/', views.dashboard, name='dashboard'),

    path(
        'category/<int:category_id>/',
        views.category_products,
        name='category_products'
    ),

    path('add-product/', views.add_product, name='add_product'),
    path(
    'edit-product/<int:product_id>/',
    views.edit_product,
    name='edit_product'
    ),
    
    path(
    'cart/add/<int:product_id>/',
    views.add_to_cart,
    name='add_to_cart'
    ),
    
    path(
    'cart/',
    views.cart_view,
    name='cart'
    ),
    
    path(
    'cart/update/<int:item_id>/',
    views.update_cart_quantity,
    name='update_cart_quantity'
    ),

    path(
        'cart/remove/<int:item_id>/',
        views.remove_from_cart,
        name='remove_from_cart'
    ),
    
    path(
    'checkout/',
    views.checkout,
    name='checkout'
    ),
    
    path('apply-coupon/', views.apply_coupon, name='apply_coupon'),
    
    path(
    'checkout/confirm/',
    views.confirm_order,
    name='confirm_order'
    ),

    path(
        'order/success/<int:order_id>/',
        views.order_success,
        name='order_success'
    ),
    
    path('my-orders/', views.my_orders, name='my_orders'),
    
    path(
    'order/<int:order_id>/',
    views.order_detail,
    name='order_detail'
    ),
    
    path('vendors/', views.vendor_list, name='vendor_list'),
    path('vendors/add/', views.add_vendor, name='add_vendor'),
    
    path(
    'vendors/edit/<int:vendor_id>/',
    views.edit_vendor,
    name='edit_vendor'
    ),
    
    path(
    'vendors/delete/<int:vendor_id>/',
    views.delete_vendor,
    name='delete_vendor'
    ),
    
    # Forgot Password / Password Reset
    path(
        'forgot-password/',
        auth_views.PasswordResetView.as_view(
            template_name='password_reset.html'
        ),
        name='password_reset'
    ),

    path(
        'forgot-password/sent/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='password_reset_done.html'
        ),
        name='password_reset_done'
    ),

    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='password_reset_confirm.html'
        ),
        name='password_reset_confirm'
    ),

    path(
        'reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='password_reset_complete.html'
        ),
        name='password_reset_complete'
    ),
    
    path(
    'categories/',
    views.category_list,
    name='category_list'
    ),

    path(
        'products/',
        views.product_list,
        name='product_list'
    ),
    
    path(
    'products/<int:product_id>/',
    views.product_detail,
    name='product_detail'
    ),
    
    path(
    'products/<int:product_id>/review/',
    views.add_product_review,
    name='add_product_review'
    ),
    
    path(
    'reviews/<int:review_id>/edit/',
    views.edit_product_review,
    name='edit_product_review'
    ),
    
    path(
        'reviews/<int:review_id>/delete/',
        views.delete_product_review,
        name='delete_product_review'
    ),
    
    path(
    'feedback/',
    views.feedback_view,
    name='feedback'
    ),
    
    path(
    'demo-payment/',
    views.demo_payment,
    name='demo_payment'
    ),
    
    path(
    'payment-method/',
    views.demo_payment_method,
    name='demo_payment_method'
    ),
    
    path(
    'orders/<int:order_id>/cancel/',
    views.cancel_order,
    name='cancel_order'
    ),
    
    # Razorpay Test Mode Payment
    path(
        'razorpay/verify/',
        views.razorpay_verify,
        name='razorpay_verify'
    ),

    path(
        'razorpay/failed/',
        views.razorpay_failed,
        name='razorpay_failed'
    ),
    
    path(
        'razorpay/create-order/',
        views.razorpay_create_order,
        name='razorpay_create_order'
    ),
    
    path(
    'razorpay/webhook/',
    views.razorpay_webhook,
    name='razorpay_webhook'
    ),
    
    path('wishlist/', views.wishlist, name='wishlist'),
    path(
        'wishlist/add/<int:product_id>/',
        views.add_to_wishlist,
        name='add_to_wishlist'
    ),
    
    path(
    'wishlist/remove/<int:product_id>/',
    views.remove_from_wishlist,
    name='remove_from_wishlist'
    ),
    
    
    path(
        'cart/guest/update/<int:product_id>/',
        views.update_guest_cart_quantity,
        name='update_guest_cart_quantity'
    ),

    path(
        'cart/guest/remove/<int:product_id>/',
        views.remove_guest_from_cart,
        name='remove_guest_from_cart'
    ),
        
    path(
        'account/',
        views.customer_account,
        name='customer_account'
    ),
    
    path(
    'saved-addresses/',
    views.saved_addresses,
    name='saved_addresses'
    ),

    path(
    'saved-addresses/edit/<int:address_id>/',
    views.edit_saved_address,
    name='edit_saved_address'
    ),

    path(
        'saved-addresses/delete/<int:address_id>/',
        views.delete_saved_address,
        name='delete_saved_address'
    ),

    path(
        'saved-addresses/default/<int:address_id>/',
        views.set_default_address,
        name='set_default_address'
    ),
    
    path(
    'change-password/',
    views.change_password,
    name='change_password'
    ),
    
    path(
    'account/dashboard/',
    views.account_dashboard,
    name='account_dashboard'
    ),
]