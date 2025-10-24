# food_order/urls.py

from django.urls import path
from . import views

app_name = 'food_order'

urlpatterns = [
    # ... existing User Paths
    path('', views.menu_list, name='menu_list'),
    path('cart/add/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.view_cart, name='view_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('cart/clear/', views.clear_cart, name='clear_cart'),
    # --- New Registration Paths ---
    path('register/customer/', views.register_customer, name='register_customer'),
    path('register/restaurant/', views.register_restaurant_owner, name='register_restaurant_owner'),
    
    # ... existing Admin Paths
    path('restaurant/dashboard/', views.restaurant_dashboard, name='restaurant_dashboard'),
    path('restaurant/menu/add/', views.edit_menu_item, name='add_menu_item'),
    path('restaurant/menu/edit/<int:item_id>/', views.edit_menu_item, name='edit_menu_item'),
]