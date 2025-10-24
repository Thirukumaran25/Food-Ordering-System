# food_order/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db import transaction
from decimal import Decimal
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import logout, login # Added 'login' for better registration flow
from .models import Cart, CartItem, Restaurant, MenuItem, Order, OrderItem
from .forms import AddToCartForm, CheckoutForm, MenuItemForm, RestaurantRegisterForm


# -------------------------
# Helper Functions
# -------------------------

def get_or_create_user_cart(user):
    """Retrieves or creates a Cart object for an authenticated user."""
    # Ensures every logged-in user has an associated Cart instance
    cart, created = Cart.objects.get_or_create(user=user)
    return cart

def is_restaurant_owner(user):
    """Helper to check if a user has a restaurant profile."""
    return hasattr(user, 'restaurant_profile')

def calculate_cart_summary(user):
    """Calculates summary data for the authenticated user's database cart."""
    cart_data = {
        'restaurant': None,
        'items': [],
        'subtotal': Decimal('0.00'),
        'delivery_fee': Decimal('5.00'), # Hardcoded fee for simulation
        'total': Decimal('5.00'),
        'db_cart_exists': False,
    }
    
    try:
        cart = Cart.objects.get(user=user)
        # Fetch items efficiently, including related restaurant info
        cart_items = CartItem.objects.filter(cart=cart).select_related('menu_item', 'menu_item__restaurant')
    except Cart.DoesNotExist:
        return cart_data

    if cart_items.exists():
        cart_data['db_cart_exists'] = True
        
        # Enforce single restaurant rule by picking the first one
        restaurant = cart_items.first().menu_item.restaurant
        cart_data['restaurant'] = restaurant.name

        subtotal = Decimal('0.00')
        for item in cart_items:
            item_total = item.menu_item.price * item.quantity
            subtotal += item_total
            cart_data['items'].append({
                'id': item.menu_item.id,
                'name': item.menu_item.name,
                'price': item.menu_item.price,
                'quantity': item.quantity,
                'total': item_total,
            })

        cart_data['subtotal'] = subtotal
        cart_data['total'] = subtotal + cart_data['delivery_fee']

    return cart_data


# -------------------------
# Registration Views
# -------------------------

def register_customer(request):
    """Handles basic customer registration using Django's built-in form."""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Log the user in immediately after registration
            login(request, user) 
            messages.success(request, "Account created successfully! You can now start ordering.")
            return redirect('food_order:menu_list')
    else:
        form = UserCreationForm()
        
    return render(request, 'food_order/register_customer.html', {'form': form})


def register_restaurant_owner(request):
    if request.method == 'POST':
        form = RestaurantRegisterForm(request.POST) 
        
        if form.is_valid():
            form.save() 
            
            messages.success(request, "Restaurant owner account created! Please log in to set up your menu.")
            return redirect('login')
    else:
        form = RestaurantRegisterForm()

    return render(request, 'food_order/register_restaurant.html', {'form': form})


# -------------------------
# User Views (Browse, Cart, Checkout)
# -------------------------

def menu_list(request):
    """Displays all active restaurants and their items."""
    restaurants = Restaurant.objects.filter(is_active=True).prefetch_related('menu_items')
    
    # Simple selection: display items of the first active restaurant
    if restaurants.exists():
        selected_restaurant = restaurants.first()
        menu_items = selected_restaurant.menu_items.filter(is_available=True)
    else:
        selected_restaurant = None
        menu_items = MenuItem.objects.none()

    context = {
        'restaurants': restaurants,
        'selected_restaurant': selected_restaurant,
        'menu_items': menu_items,
        'add_form': AddToCartForm(),
    }
    return render(request, 'food_order/menu_list.html', context)


@login_required # Enforcing DB cart usage for all cart modifications
def add_to_cart(request):
    """Adds an item and quantity to the user's DB-backed cart."""
    if request.method == 'POST':
        form = AddToCartForm(request.POST)
        if form.is_valid():
            item_id = form.cleaned_data['menu_item_id']
            quantity = form.cleaned_data['quantity']
            menu_item = get_object_or_404(MenuItem, id=item_id)
            
            cart = get_or_create_user_cart(request.user)
            
            # Single-restaurant order check (Basic implementation)
            existing_items = cart.items.select_related('menu_item').first()
            if existing_items and existing_items.menu_item.restaurant != menu_item.restaurant:
                messages.error(request, f"You can only order from {existing_items.menu_item.restaurant.name} at a time. Please clear your cart first.")
                return redirect('food_order:view_cart')

            # Get or update the CartItem
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart, 
                menu_item=menu_item,
                defaults={'quantity': quantity}
            )

            if not created:
                # Item already exists, update quantity
                cart_item.quantity += quantity
                cart_item.save()

            messages.success(request, f"{quantity} x {menu_item.name} added to cart!")
    
    # Redirect to the previous page or view_cart
    return redirect(request.META.get('HTTP_REFERER', 'food_order:view_cart'))


@login_required # Enforcing DB cart for viewing as well
def view_cart(request):
    """Displays the current DB-backed cart contents and totals."""
    # Use the helper function to calculate all cart data
    cart_data = calculate_cart_summary(request.user)
    
    return render(request, 'food_order/cart.html', {'cart_data': cart_data})


@login_required
@transaction.atomic 
def checkout(request):
    """Processes the final order from the user's database cart."""
    
    # 1. Get Cart Data and Perform Checks
    cart_data = calculate_cart_summary(request.user)
    
    if not cart_data['items']:
        messages.warning(request, "Your cart is empty.")
        return redirect('food_order:menu_list')
        
    # Get the actual objects needed for Order creation
    cart = get_object_or_404(Cart, user=request.user)
    cart_items = CartItem.objects.filter(cart=cart).select_related('menu_item')
    
    # Determine the restaurant and total price
    restaurant = cart_items.first().menu_item.restaurant
    total_price_with_fee = cart_data['total']
    
    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            
            # 2. Create Order
            order = Order.objects.create(
                user=request.user,
                restaurant=restaurant,
                total_price=total_price_with_fee,
                address=form.cleaned_data['address'],
                phone=form.cleaned_data['phone'],
                payment_method=form.cleaned_data['payment_method'],
                status='pending'
            )

            # 3. Move items from Cart to OrderItem (using bulk create for efficiency)
            order_items_to_create = []
            for item in cart_items:
                order_items_to_create.append(OrderItem(
                    order=order,
                    menu_item=item.menu_item,
                    quantity=item.quantity,
                    price=item.menu_item.price # Capture price at time of order
                ))
            
            OrderItem.objects.bulk_create(order_items_to_create)

            # 4. Clear the cart (delete the Cart object, which cascades to CartItems)
            cart.delete() 

            messages.success(request, f"Order #{order.id} placed successfully! It is now pending.")
            # Redirect to order history or a success page
            return redirect('food_order:menu_list') 
    else:
        # 5. Handle GET Request: Pre-populate form if user is a restaurant owner
        initial_data = {}
        if hasattr(request.user, 'restaurant_profile'):
            initial_data['address'] = request.user.restaurant_profile.address
            initial_data['phone'] = request.user.restaurant_profile.phone
            
        form = CheckoutForm(initial=initial_data)

    context = {
        'form': form,
        'cart_data': cart_data,
        'total_price': total_price_with_fee,
        'restaurant_name': restaurant.name,
    }
    return render(request, 'food_order/checkout.html', context)


@login_required
def clear_cart(request):
    """Deletes all items in the user's current DB-backed cart."""
    try:
        cart = Cart.objects.get(user=request.user)
        
        # Delete only the items via the related manager
        deleted_count, _ = cart.items.all().delete()
        
        if deleted_count > 0:
            messages.success(request, f"Your cart has been cleared ({deleted_count} items removed).")
        else:
            messages.info(request, "Your cart was already empty.")
            
    except Cart.DoesNotExist:
        messages.info(request, "Your cart was already empty.")
        
    return redirect('food_order:view_cart')

# -------------------------
# Admin Views (Restaurant Dashboard)
# -------------------------

@login_required
@user_passes_test(is_restaurant_owner)
def restaurant_dashboard(request):
    restaurant = request.user.restaurant_profile
    # Orders filtered by the restaurant and sorted by date
    orders = Order.objects.filter(restaurant=restaurant).order_by('-order_date') 
    menu_items = MenuItem.objects.filter(restaurant=restaurant)
    
    context = {
        'restaurant': restaurant,
        'orders': orders,
        'menu_items': menu_items,
    }
    return render(request, 'food_order/restaurant_dashboard.html', context)

@login_required
@user_passes_test(is_restaurant_owner)
def edit_menu_item(request, item_id=None):
    restaurant = request.user.restaurant_profile
    
    if item_id:
        item = get_object_or_404(MenuItem, id=item_id, restaurant=restaurant)
    else:
        item = None # For adding new item

    if request.method == 'POST':
        form = MenuItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            menu_item = form.save(commit=False)
            menu_item.restaurant = restaurant
            menu_item.save()
            messages.success(request, f"Menu item '{menu_item.name}' saved successfully.")
            return redirect('food_order:restaurant_dashboard')
    else:
        form = MenuItemForm(instance=item)

    return render(request, 'food_order/item_form.html', {'form': form, 'item': item})


def simple_logout_view(request):
    """Allows logout via GET request (less secure)."""
    if request.user.is_authenticated:
        logout(request)
        messages.success(request, "You've been successfully logged out.")
    return redirect('food_order:menu_list')