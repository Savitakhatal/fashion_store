
from django.urls import path
from . import views

urlpatterns = [
    # Home & Static Editorial Pages
    path('', views.home, name='home'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
    path('search/suggestions/', views.search_suggestions, name='search_suggestions'),
    path('newsletter/subscribe/', views.newsletter_signup, name='newsletter_signup'),

    # Products & Categories
    path('categories/', views.categories_view, name='categories'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('product/<int:product_id>/review/', views.add_review, name='add_review'),
    path('category/<str:category_name>/', views.category_view, name='category'),

    # Shopping Cart
    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart_view, name='cart_view'),
    path('remove-cart/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/<int:item_id>/update/', views.update_cart_quantity, name='update_cart_quantity'),

    # Wishlist
    path('wishlist/', views.wishlist_view, name='wishlist_view'),
    path('wishlist/<int:product_id>/toggle/', views.toggle_wishlist, name='toggle_wishlist'),

    # Authentication
    path('signup/', views.signup_view, name='signup_view'),
    path('login/', views.login_view, name='login_view'),
    path('logout/', views.logout_view, name='logout_view'),

    # Account
    path('account/', views.account_profile, name='account_profile'),
    path('account/edit/', views.edit_profile, name='edit_profile'),
    path('account/orders/', views.account_orders, name='account_orders'),
    path('account/orders/<int:order_id>/', views.account_order_detail, name='account_order_detail'),
    path('account/orders/<int:order_id>/track/', views.account_order_track, name='account_order_track'),
    path('account/orders/<int:order_id>/cancel/', views.cancel_order, name='cancel_order'),
    path('account/orders/<int:order_id>/invoice/', views.download_order_invoice, name='download_order_invoice'),
    path('account/addresses/', views.account_addresses, name='account_addresses'),
    path('account/password/', views.change_password, name='change_password'),
    path('account/delete/', views.delete_account, name='delete_account'),

    # Checkout and Orders
    path('buy-now/<int:product_id>/', views.buy_now, name='buy_now'),
    path('checkout/', views.checkout, name='checkout'),
    path('order-success/', views.order_success, name='order_success'),
]
