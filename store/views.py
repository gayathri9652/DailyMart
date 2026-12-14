from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.db import transaction

from .models import Product, CartItem, Order, OrderItem
from django.contrib.auth.models import User
from django.contrib.auth import login
from django.contrib import messages
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, logout
from django.contrib.auth.decorators import login_required
from .models import CustomerProfile
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from .models import DeliveryAddress
from .models import Wishlist
from .models import Review
from decimal import Decimal
from .models import Coupon



def home(request):

    products = Product.objects.all()

    # Product Search
    search_query = request.GET.get('search', '')

    if search_query:
        products = products.filter(
            name__icontains=search_query
        )

    # Category Filter
    selected_category = request.GET.get('category', '')

    if selected_category:
        products = products.filter(
            category=selected_category
        )

    # Product Sorting
    sort_by = request.GET.get('sort', '')

    if sort_by == 'price_low':
        products = products.order_by('price')

    elif sort_by == 'price_high':
        products = products.order_by('-price')

    elif sort_by == 'name':
        products = products.order_by('name')

    categories = Product.objects.values_list(
        'category', flat=True
    ).distinct()

    return render(request, 'store/home.html', {
        'products': products,
        'categories': categories,
        'search_query': search_query,
        'selected_category': selected_category,
        'sort_by': sort_by
    })

def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    reviews = Review.objects.filter(
        product=product
    ).select_related('user').order_by('-created_at')

    user_review = None

    if request.user.is_authenticated:
        user_review = Review.objects.filter(
            product=product,
            user=request.user
        ).first()

    # Related product recommendations
    related_products = Product.objects.filter(
        category=product.category
    ).exclude(
        id=product.id
    )[:4]

    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'user_review': user_review,
        'related_products': related_products
    })

@login_required(login_url='login')
def add_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '').strip()

        if not rating or not rating.isdigit() or int(rating) not in [1, 2, 3, 4, 5] or not comment:
            messages.error(request, 'Please provide a valid rating and review.')
            return redirect('product_detail', product_id=product.id)

        review, created = Review.objects.get_or_create(
            user=request.user,
            product=product,
            defaults={
                'rating': int(rating),
                'comment': comment
            }
        )

        if created:
            messages.success(request, 'Your review has been added!')
        else:
            messages.error(request, 'You have already reviewed this product.')

    return redirect('product_detail', product_id=product.id)

def cart_add(request, product_id):

    if request.method == 'POST':

        if not request.session.session_key:
            request.session.create()

        product = get_object_or_404(Product, id=product_id)

        quantity = int(request.POST.get('quantity', 1))

        if quantity < 1 or quantity > product.stock:
            return redirect('product_detail', product_id=product.id)

        cart_item, created = CartItem.objects.get_or_create(
            session_key=request.session.session_key,
            product=product,
            defaults={'quantity': quantity}
        )

        if not created:
            if cart_item.quantity + quantity <= product.stock:
                cart_item.quantity += quantity
                cart_item.save()

    return redirect('product_detail', product_id=product_id)
def view_cart(request):
    session_key = request.session.session_key

    cart_items = []

    if session_key:
        cart_items = CartItem.objects.filter(
            session_key=session_key
        ).select_related('product')

    total = sum(
        item.product.price * item.quantity
        for item in cart_items
    )

    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total
    })

@require_POST
def increase_quantity(request, item_id):
    item = get_object_or_404(
        CartItem,
        id=item_id,
        session_key=request.session.session_key
    )

    if item.quantity < item.product.stock:
        item.quantity += 1
        item.save()

    return redirect('view_cart')
def decrease_quantity(request, item_id):
    item = get_object_or_404(
        CartItem,
        id=item_id,
        session_key=request.session.session_key
    )

    if item.quantity > 1:
        item.quantity -= 1
        item.save()

    return redirect('view_cart')


@require_POST
def remove_from_cart(request, item_id):
    item = get_object_or_404(
        CartItem,
        id=item_id,
        session_key=request.session.session_key
    )

    item.delete()

    return redirect('view_cart')

def checkout(request):

    session_key = request.session.session_key

    cart_items = CartItem.objects.filter(
        session_key=session_key
    ).select_related('product')

    total = sum(
        item.product.price * item.quantity
        for item in cart_items
    )

    addresses = (
        DeliveryAddress.objects.filter(user=request.user)
        if request.user.is_authenticated
        else DeliveryAddress.objects.none()
    )

    # Apply coupon
    if request.method == 'POST' and request.POST.get('action') == 'apply_coupon':

        code = request.POST.get('coupon_code', '').strip()

        coupon = Coupon.objects.filter(
            code__iexact=code,
            active=True
        ).first()

        if not coupon:
            request.session.pop('applied_coupon', None)

            return render(request, 'store/checkout.html', {
                'error': 'Invalid or inactive coupon code.',
                'total': total,
                'addresses': addresses
            })

        if total < coupon.minimum_order_amount:
            return render(request, 'store/checkout.html', {
                'error': f'Minimum order amount is ₹{coupon.minimum_order_amount}.',
                'total': total,
                'addresses': addresses
            })

        request.session['applied_coupon'] = coupon.code

        return redirect('checkout')

    # Calculate discount
    coupon_code = request.session.get('applied_coupon', '')
    coupon = Coupon.objects.filter(
        code__iexact=coupon_code,
        active=True
    ).first() if coupon_code else None

    discount_amount = Decimal('0.00')

    if coupon and total >= coupon.minimum_order_amount:

        if coupon.discount_type == 'Percentage':
            discount_amount = (
                total * coupon.discount_value / Decimal('100')
            )
        else:
            discount_amount = coupon.discount_value

        discount_amount = min(
            max(discount_amount, Decimal('0.00')),
            total
        )

    final_total = total - discount_amount

    if request.method == 'POST':

        if not cart_items.exists():
            return redirect('view_cart')

        selected_address_id = request.POST.get('address_id')

        if selected_address_id and request.user.is_authenticated:

            saved_address = get_object_or_404(
                DeliveryAddress,
                id=selected_address_id,
                user=request.user
            )

            full_name = saved_address.full_name
            phone = saved_address.phone

            address = (
                f"{saved_address.address}, "
                f"{saved_address.city}, "
                f"{saved_address.state} - "
                f"{saved_address.pincode}"
            )

        else:
            full_name = request.POST.get('full_name')
            phone = request.POST.get('phone')
            address = request.POST.get('address')

        payment_method = request.POST.get('payment_method')

        if not full_name or not phone or not address:
            return render(request, 'store/checkout.html', {
                'error': 'Please select or fill delivery details.',
                'total': total,
                'addresses': addresses,
                'coupon_code': coupon_code,
                'discount_amount': discount_amount,
                'final_total': final_total
            })

        if payment_method != 'COD':
            return render(request, 'store/checkout.html', {
                'error': 'Invalid payment method.',
                'total': total,
                'addresses': addresses,
                'coupon_code': coupon_code,
                'discount_amount': discount_amount,
                'final_total': final_total
            })

        with transaction.atomic():

            locked_products = {}

            for item in cart_items:

                product = Product.objects.select_for_update().get(
                    id=item.product_id
                )

                locked_products[product.id] = product

                if product.stock < item.quantity:
                    return render(request, 'store/checkout.html', {
                        'error': f'Insufficient stock for {product.name}. Available stock: {product.stock}',
                        'total': total,
                        'addresses': addresses,
                        'coupon_code': coupon_code,
                        'discount_amount': discount_amount,
                        'final_total': final_total
                    })

            order = Order.objects.create(
                user=request.user if request.user.is_authenticated else None,
                full_name=full_name,
                phone=phone,
                address=address,
                payment_method='COD',
                total_amount=final_total,
                discount_amount=discount_amount,
                coupon_code=coupon.code if coupon else ''
            )

            for item in cart_items:

                product = locked_products[item.product_id]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=item.quantity,
                    price=product.price
                )

                product.stock -= item.quantity
                product.save(update_fields=['stock'])

            cart_items.delete()

        request.session.pop('applied_coupon', None)

        return redirect('order_success')

    return render(request, 'store/checkout.html', {
        'total': total,
        'addresses': addresses,
        'coupon_code': coupon_code,
        'discount_amount': discount_amount,
        'final_total': final_total
    })
def order_success(request):
    return render(request, 'store/order_success.html')
@login_required(login_url='login')
def my_orders(request):
    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(request, 'store/my_orders.html', {
        'orders': orders
    }) 
@login_required(login_url='login')
def order_details(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    order_items = OrderItem.objects.filter(order=order)

    status_steps = [
        'Order Placed',
        'Processing',
        'Shipped',
        'Out for Delivery',
        'Delivered'
    ]

    current_step = -1

    if order.status in status_steps:
        current_step = status_steps.index(order.status)

    tracking_steps = []

    for index, step in enumerate(status_steps):
        tracking_steps.append({
            'name': step,
            'completed': index <= current_step,
            'current': index == current_step
        })

    return render(request, 'store/order_details.html', {
        'order': order,
        'order_items': order_items,
        'tracking_steps': tracking_steps
    })
def signup(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            messages.error(request, "Passwords do not match!")
            return redirect('signup')

        if User.objects.filter(username=email).exists():
            messages.error(request, "Email already registered!")
            return redirect('signup')

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=full_name
        )

        login(request, user)
        return redirect('home')

    return render(request, 'store/signup.html')
def user_login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=email,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, "Invalid email or password!")
            return redirect('login')

    return render(request, 'store/login.html')
def user_logout(request):
    logout(request)
    return redirect('home')
@login_required(login_url='login')
def profile(request):
    addresses = DeliveryAddress.objects.filter(
        user=request.user
    )

    return render(request, 'store/profile.html', {
        'addresses': addresses
    })
@login_required(login_url='login')
def edit_profile(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        address = request.POST.get('address')

        request.user.first_name = full_name
        request.user.email = email
        request.user.username = email
        request.user.save()

        profile, created = CustomerProfile.objects.get_or_create(
            user=request.user
        )

        profile.phone = phone
        profile.address = address
        profile.save()

        messages.success(request, 'Profile updated successfully!')
        return redirect('profile')

    profile, created = CustomerProfile.objects.get_or_create(
        user=request.user
    )

    return render(request, 'store/edit_profile.html', {
        'profile': profile
    })
@login_required(login_url='login')
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)

        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(
                request,
                'Your password was updated successfully!'
            )
            return redirect('profile')
        else:
            messages.error(request, 'Please correct the errors below.')

    else:
        form = PasswordChangeForm(request.user)

    return render(
        request,
        'store/change_password.html',
        {'form': form}
    )
@login_required(login_url='login')
def add_address(request):
    if request.method == 'POST':
        DeliveryAddress.objects.create(
            user=request.user,
            address_type=request.POST.get('address_type'),
            full_name=request.POST.get('full_name'),
            phone=request.POST.get('phone'),
            address=request.POST.get('address'),
            city=request.POST.get('city'),
            state=request.POST.get('state'),
            pincode=request.POST.get('pincode')
        )

        messages.success(request, 'Address added successfully!')
        return redirect('profile')

    return render(request, 'store/add_address.html')
@login_required(login_url='login')
def edit_address(request, address_id):
    address = get_object_or_404(
        DeliveryAddress,
        id=address_id,
        user=request.user
    )

    if request.method == 'POST':
        address.address_type = request.POST.get('address_type')
        address.full_name = request.POST.get('full_name')
        address.phone = request.POST.get('phone')
        address.address = request.POST.get('address')
        address.city = request.POST.get('city')
        address.state = request.POST.get('state')
        address.pincode = request.POST.get('pincode')

        address.save()

        messages.success(request, 'Address updated successfully!')
        return redirect('profile')

    return render(request, 'store/edit_address.html', {
        'address': address
    })
@login_required(login_url='login')
def delete_address(request, address_id):
    if request.method == 'POST':
        address = get_object_or_404(
            DeliveryAddress,
            id=address_id,
            user=request.user
        )

        address.delete()
        messages.success(request, 'Address deleted successfully!')

    return redirect('profile')

@login_required(login_url='login')
def cancel_order(request, order_id):

    if request.method == 'POST':

        with transaction.atomic():

            order = get_object_or_404(
                Order.objects.select_for_update(),
                id=order_id,
                user=request.user
            )

            if order.status in ['Order Placed', 'Processing']:

                order_items = OrderItem.objects.filter(
                    order=order
                ).select_related('product')

                for item in order_items:

                    product = Product.objects.select_for_update().get(
                        id=item.product_id
                    )

                    product.stock += item.quantity
                    product.save(update_fields=['stock'])

                order.status = 'Cancelled'
                order.save(update_fields=['status'])

                messages.success(
                    request,
                    'Your order has been cancelled and stock restored!'
                )

    return redirect('order_details', order_id=order_id)

@login_required(login_url='login')
def add_to_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    Wishlist.objects.get_or_create(
        user=request.user,
        product=product
    )

    return redirect('my_wishlist')
@login_required(login_url='login')
def my_wishlist(request):
    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related('product')

    return render(request, 'store/wishlist.html', {
        'wishlist_items': wishlist_items
    })
@login_required(login_url='login')
def remove_from_wishlist(request, item_id):
    if request.method == 'POST':
        item = get_object_or_404(
            Wishlist,
            id=item_id,
            user=request.user
        )
        item.delete()

    return redirect('my_wishlist')
@login_required(login_url='login')
def delete_review(request, review_id):
    if request.method == 'POST':
        review = get_object_or_404(
            Review,
            id=review_id,
            user=request.user
        )

        product_id = review.product.id
        review.delete()

        messages.success(request, 'Review deleted successfully!')

        return redirect('product_detail', product_id=product_id)

    return redirect('home')
@login_required(login_url='login')
def edit_review(request, review_id):
    review = get_object_or_404(
        Review,
        id=review_id,
        user=request.user
    )

    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '').strip()

        if (
            not rating
            or not rating.isdigit()
            or int(rating) not in [1, 2, 3, 4, 5]
            or not comment
        ):
            messages.error(request, 'Please provide a valid rating and review.')
        else:
            review.rating = int(rating)
            review.comment = comment
            review.save()

            messages.success(request, 'Review updated successfully!')

        return redirect(
            'product_detail',
            product_id=review.product.id
        )

    return redirect(
        'product_detail',
        product_id=review.product.id
    )
