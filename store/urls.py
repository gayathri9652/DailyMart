
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),

    path('cart/add/<int:product_id>/', views.cart_add, name='cart_add'),

    path('cart/', views.view_cart, name='view_cart'),

    path('cart/increase/<int:item_id>/', views.increase_quantity, name='increase_quantity'),

    path('cart/decrease/<int:item_id>/', views.decrease_quantity, name='decrease_quantity'),

    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('order-success/', views.order_success, name='order_success'),
    path('my-orders/', views.my_orders, name='my_orders'),
    path('order-details/<int:order_id>/', views.order_details, name='order_details'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('edit-profile/', views.edit_profile, name='edit_profile'),
    path('change-password/', views.change_password, name='change_password'),
    path('add-address/', views.add_address, name='add_address'),
    path(
    'edit-address/<int:address_id>/',
    views.edit_address,
    name='edit_address'
),
path(
    'delete-address/<int:address_id>/',
    views.delete_address,
    name='delete_address'
),
path(
    'cancel-order/<int:order_id>/',
    views.cancel_order,
    name='cancel_order'
),
path('product/<int:product_id>/', views.product_detail, name='product_detail'),
path(
    'add-to-wishlist/<int:product_id>/',
    views.add_to_wishlist,
    name='add_to_wishlist'
),

path(
    'my-wishlist/',
    views.my_wishlist,
    name='my_wishlist'
),
path(
    'remove-from-wishlist/<int:item_id>/',
    views.remove_from_wishlist,
    name='remove_from_wishlist'
),
path(
    'add-review/<int:product_id>/',
    views.add_review,
    name='add_review'
),
path(
    'delete-review/<int:review_id>/',
    views.delete_review,
    name='delete_review'
),
path(
    'edit-review/<int:review_id>/',
    views.edit_review,
    name='edit_review'
),]

