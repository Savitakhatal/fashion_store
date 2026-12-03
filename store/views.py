
from functools import wraps
from urllib.parse import urlencode

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.conf import settings
from django.views.decorators.http import require_POST
from django.http import HttpResponse, JsonResponse
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.urls import reverse
from uuid import uuid4

from .models import (
    Address, Cart, Category, ContactMessage, NewsletterSubscriber, Order,
    OrderItem, Product, Profile, Review, Wishlist,
)
from .forms import (
    AccountUserForm, AddressForm, ContactForm, NewsletterSignupForm, ProfileForm,
    ReviewForm,
)
from .invoice import build_order_invoice_pdf


def shopper_required(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            return view_func(request, *args, **kwargs)

        messages.info(request, 'Please log in or create an account to continue shopping.')
        if request.method == 'GET':
            next_url = request.get_full_path()
        else:
            next_url = request.POST.get('next') or request.META.get('HTTP_REFERER', '')

        if not next_url or not url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            next_url = reverse('home')

        login_url = f'{reverse("login_view")}?{urlencode({"next": next_url})}'
        if (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or 'application/json' in request.headers.get('Accept', '')
        ):
            return JsonResponse({
                'success': False,
                'login_required': True,
                'login_url': login_url,
                'message': 'Please log in or create an account to continue shopping.',
            }, status=401)
        return redirect(login_url)

    return wrapped_view


# =========================
# HOME PAGE
# =========================

def home(request):
    search_query = request.GET.get('q', '').strip()
    products = Product.objects.order_by('-id')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(category__icontains=search_query)
            | Q(category_item__name__icontains=search_query)
        )
    products = products.select_related('category_item')[:8]
    categories = Category.objects.filter(is_active=True).annotate(
        product_count=Count('products')
    ).order_by('display_order', 'name')
    trending_products = Product.objects.annotate(
        review_count=Count('reviews')
    ).filter(
        review_count__gt=0
    ).order_by('-review_count', '-id')[:4]
    if not trending_products:
        trending_products = Product.objects.order_by('-id')[:4]
    best_sellers = Product.objects.annotate(
        units_sold=Sum('orderitem__quantity')
    ).filter(
        units_sold__gt=0
    ).order_by('-units_sold', '-id')[:4]
    testimonials = Review.objects.exclude(
        comment=''
    ).select_related('user', 'product').order_by('-created_at')[:3]

    cart_count = 0

    if request.user.is_authenticated:
        cart_count = sum(
            item.quantity
            for item in Cart.objects.filter(user=request.user)
        )

    return render(request, 'store/home.html', {
        'products': products,
        'categories': categories,
        'trending_products': trending_products,
        'best_sellers': best_sellers,
        'testimonials': testimonials,
        'cart_count': cart_count,
        'search_query': search_query,
    })


@require_POST
def newsletter_signup(request):
    form = NewsletterSignupForm(request.POST)
    if form.is_valid():
        NewsletterSubscriber.objects.get_or_create(
            email=form.cleaned_data['email']
        )
        messages.success(
            request,
            'You are on the SAVIRA updates list. Thank you for joining us.',
        )
    else:
        messages.error(
            request,
            'Please enter a valid email address and confirm your interest.',
        )
    return redirect(f'{reverse("home")}#newsletter')


def about_view(request):
    return render(request, 'store/about.html')


def contact_view(request):
    contact_submitted = request.session.pop('contact_submitted', False)
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_message = form.save(commit=False)
            if request.user.is_authenticated:
                contact_message.user = request.user
            contact_message.save()
            request.session['contact_submitted'] = True
            messages.success(
                request,
                'Thank you for contacting SAVIRA! Your message has been sent successfully.',
            )
            return redirect(f'{reverse("contact")}#contact-form-section')
        messages.error(
            request,
            'Please check the highlighted fields and enter valid contact details.',
        )
    else:
        initial = {}
        if request.user.is_authenticated and not contact_submitted:
            profile = Profile.objects.filter(user=request.user).first()
            full_name = request.user.get_full_name().strip()
            if full_name:
                initial['full_name'] = full_name
            if request.user.email:
                initial['email'] = request.user.email
            if profile and profile.phone:
                initial['phone'] = profile.phone
        form = ContactForm(initial=initial)

    return render(request, 'store/contact.html', {
        'form': form,
        'contact_submitted': contact_submitted,
    })


def search_suggestions(request):
    query = request.GET.get('q', '').strip()[:80]
    if len(query) < 2:
        return JsonResponse({'results': []})

    products = Product.objects.filter(
        Q(name__icontains=query)
        | Q(description__icontains=query)
        | Q(category__icontains=query)
        | Q(category_item__name__icontains=query)
    ).select_related('category_item').order_by('-id')[:6]

    return JsonResponse({
        'results': [
            {
                'name': product.name,
                'category': product.get_category_display(),
                'price': f'{product.price:.2f}',
                'url': reverse('product_detail', args=[product.pk]),
            }
            for product in products
        ],
    })


# =========================
# PRODUCT DETAILS
# =========================

@shopper_required
def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    reviews = Review.objects.filter(product=product).select_related('user').order_by('-created_at')
    review_summary = reviews.aggregate(
        average_rating=Avg('rating'),
        review_count=Count('id'),
    )
    if product.category_item_id:
        related_products = Product.objects.filter(
            Q(category_item=product.category_item)
            | Q(category__iexact=product.category)
        ).exclude(pk=product.pk).select_related('category_item').order_by('-id')[:4]
    else:
        related_products = Product.objects.filter(
            category__iexact=product.category
        ).exclude(pk=product.pk).select_related('category_item').order_by('-id')[:4]

    cart_count = 0

    if request.user.is_authenticated:
        cart_count = sum(
            item.quantity
            for item in Cart.objects.filter(user=request.user)
        )

    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'average_rating': review_summary['average_rating'],
        'review_count': review_summary['review_count'],
        'related_products': related_products,
        'cart_count': cart_count,
    })


# =========================
# CATEGORIES & CATEGORY PAGE
# =========================

def categories_view(request):
    categories = Category.objects.filter(is_active=True).annotate(
        product_count=Count('products')
    ).order_by('display_order', 'name')
    total_products = Product.objects.count()
    return render(request, 'store/categories.html', {
        'categories': categories,
        'total_products': total_products,
    })


@shopper_required
def category_view(request, category_name):
    all_categories = Category.objects.filter(is_active=True).annotate(
        product_count=Count('products')
    ).order_by('display_order', 'name')
    is_all = category_name.lower() == 'all'
    active_category = None if is_all else Category.objects.filter(
        slug__iexact=category_name,
        is_active=True,
    ).first()

    products = Product.objects.select_related('category_item')
    if not is_all:
        if active_category:
            products = products.filter(
                Q(category_item=active_category)
                | Q(category_item__isnull=True, category__iexact=category_name)
            )
        else:
            products = products.filter(category__iexact=category_name)

    search_query = request.GET.get('q', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
        )

    if min_price:
        try:
            products = products.filter(
                price__gte=max(0.0, float(min_price))
            )
        except (ValueError, TypeError):
            pass

    if max_price:
        try:
            products = products.filter(
                price__lte=max(0.0, float(max_price))
            )
        except (ValueError, TypeError):
            pass

    sort = request.GET.get('sort', 'newest')
    sort_ordering = {
        'newest': '-id',
        'name-asc': 'name',
        'name-desc': '-name',
        'price-asc': 'price',
        'price-desc': '-price',
    }
    products = products.order_by(sort_ordering.get(sort, '-id'))

    cart_count = sum(
        item.quantity
        for item in Cart.objects.filter(user=request.user)
    )

    display_title = (
        'The Collection' if is_all
        else (active_category.name if active_category else category_name.replace('-', ' ').title())
    )
    category_description = (
        active_category.description
        if active_category and active_category.description
        else 'Considered pieces for everyday wear, thoughtfully selected for your wardrobe.'
    )

    return render(request, 'store/category.html', {
        'products': products,
        'category_name': category_name,
        'active_category': active_category,
        'all_categories': all_categories,
        'is_all_category': is_all,
        'display_title': display_title,
        'category_description': category_description,
        'cart_count': cart_count,
        'search_query': search_query,
        'min_price': min_price,
        'max_price': max_price,
        'sort': sort if sort in sort_ordering else 'newest',
    })


# =========================
# ADD TO CART - AJAX SUPPORT
# =========================

@shopper_required
@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id
    )

    try:
        quantity = int(request.POST.get('quantity', '1'))
    except (TypeError, ValueError):
        quantity = 0

    if not 1 <= quantity <= 99:
        message = 'Choose a quantity between 1 and 99.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'message': message}, status=400)
        messages.error(request, message)
        return redirect('product_detail', product_id=product.id)

    cart_item, created = Cart.objects.get_or_create(
        user=request.user,
        product=product,
        defaults={'quantity': quantity}
    )

    if not created:
        new_quantity = min(99, cart_item.quantity + quantity)
        Cart.objects.filter(pk=cart_item.pk).update(quantity=new_quantity)
        cart_item.refresh_from_db(fields=['quantity'])

    cart_count = Cart.objects.filter(user=request.user).aggregate(
        total=Sum('quantity')
    )['total'] or 0
    message = (
        f'{product.name} added to your cart successfully!'
        if created else 'Cart quantity updated successfully.'
    )

    # AJAX request: return JSON without redirect
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )

    if is_ajax:
        return JsonResponse({
            'success': True,
            'message': message,
            'cart_count': cart_count,
            'product_name': product.name,
        })

    # Normal form submission fallback
    messages.success(
        request,
        message
    )

    next_url = request.POST.get('next', '')

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return redirect(next_url)

    return redirect(
        'category',
        category_name=product.category
    )


# =========================
# WISHLIST
# =========================

@shopper_required
def wishlist_view(request):
    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related('product')
    return render(request, 'store/wishlist.html', {
        'wishlist_items': wishlist_items,
    })


@shopper_required
@require_POST
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    remove_only = request.POST.get('mode') == 'remove'
    if remove_only:
        Wishlist.objects.filter(user=request.user, product=product).delete()
        is_wishlisted = False
    else:
        wishlist_item, created = Wishlist.objects.get_or_create(
            user=request.user,
            product=product,
        )
        if created:
            is_wishlisted = True
        else:
            wishlist_item.delete()
            is_wishlisted = False

    message = (
        'Product added to wishlist successfully!'
        if is_wishlisted else 'Product removed from wishlist!'
    )
    wishlist_count = Wishlist.objects.filter(user=request.user).count()
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )
    if is_ajax:
        return JsonResponse({
            'success': True,
            'message': message,
            'product_id': product.pk,
            'is_wishlisted': is_wishlisted,
            'wishlist_count': wishlist_count,
        })

    messages.success(request, message)
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('product_detail', product_id=product.pk)


# =========================
# CART PAGE
# =========================

@shopper_required
def cart_view(request):
    cart_items = list(Cart.objects.filter(
        user=request.user
    ).select_related('product'))

    for item in cart_items:
        item.subtotal = item.product.price * item.quantity

    total = sum(
        item.subtotal
        for item in cart_items
    )

    cart_count = sum(
        item.quantity
        for item in cart_items
    )

    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total,
        'cart_count': cart_count,
    })


# =========================
# REMOVE FROM CART
# =========================

@require_POST
@shopper_required
def remove_from_cart(request, item_id):
    cart_item = get_object_or_404(
        Cart,
        id=item_id,
        user=request.user
    )

    product_name = cart_item.product.name
    cart_item.delete()

    messages.success(
        request,
        f'{product_name} removed from your cart successfully!'
    )

    return redirect('cart_view')


@shopper_required
@require_POST
def update_cart_quantity(request, item_id):
    cart_item = get_object_or_404(
        Cart,
        id=item_id,
        user=request.user,
    )
    try:
        quantity = int(request.POST.get('quantity', ''))
    except (TypeError, ValueError):
        quantity = 0

    if not 1 <= quantity <= 99:
        messages.error(request, 'Choose a quantity between 1 and 99.')
    else:
        Cart.objects.filter(pk=cart_item.pk).update(quantity=quantity)
        messages.success(request, 'Your bag has been updated.')
    return redirect('cart_view')


# =========================
# SIGNUP
# =========================

def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    signup_errors = {}
    signup_data = request.POST if request.method == 'POST' else {}
    if request.method == 'POST':
        username = request.POST.get(
            'username', ''
        ).strip()

        email = request.POST.get(
            'email', ''
        ).strip()

        password = request.POST.get('password1') or request.POST.get('password', '')

        confirm_password = (
            request.POST.get('password2')
            or request.POST.get('confirm_password', '')
        )
        try:
            validate_email(email)
        except ValidationError:
            email_is_valid = False
        else:
            email_is_valid = True

        if not username or not email or not password:
            signup_errors['username'] = 'Username, email and password are required.'
            messages.error(
                request,
                'Please fill in all required fields.'
            )

        elif password != confirm_password:
            signup_errors['password2'] = 'Passwords do not match.'
            messages.error(
                request,
                'Passwords do not match.'
            )

        elif User.objects.filter(username__iexact=username).exists():
            signup_errors['username'] = 'This username is already registered.'
            messages.error(
                request,
                'This username is already registered.'
            )

        elif not email_is_valid:
            signup_errors['email'] = 'Enter a valid email address.'
            messages.error(request, 'Enter a valid email address.')

        elif User.objects.filter(email__iexact=email).exists():
            signup_errors['email'] = 'This email is already registered.'
            messages.error(
                request,
                'This email is already registered.'
            )

        else:
            full_name = request.POST.get('full_name', '').strip()
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            if full_name and not first_name and not last_name:
                name_parts = full_name.split(maxsplit=1)
                first_name = name_parts[0]
                last_name = name_parts[1] if len(name_parts) > 1 else ''
            candidate = User(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
            )
            try:
                validate_password(password, user=candidate)
            except ValidationError as error:
                signup_errors['password1'] = ' '.join(error.messages)
                messages.error(request, ' '.join(error.messages))
            else:
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                )
                Profile.objects.get_or_create(user=user)
                login(request, user)
                messages.success(request, 'Your account was created successfully!')
                next_url = request.POST.get('next') or request.GET.get('next', '')
                if next_url and url_has_allowed_host_and_scheme(
                    next_url,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                ):
                    return redirect(next_url)
                return redirect('home')

    signup_next = request.POST.get('next') or request.GET.get('next', '')
    return render(request, 'store/signup_page.html', {
        'signup_errors': signup_errors,
        'signup_data': signup_data,
        'signup_next': signup_next,
    })


# =========================
# LOGIN
# =========================

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    login_next = request.POST.get('next') or request.GET.get('next', '')
    login_username = ''
    login_error = ''

    if request.method == 'POST':
        username = request.POST.get(
            'username', ''
        ).strip()
        login_username = username

        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)

            messages.success(
                request,
                'You have logged in successfully!'
            )

            if login_next and url_has_allowed_host_and_scheme(
                login_next,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure()
            ):
                return redirect(login_next)

            return redirect('home')

        login_error = 'Invalid username or password.'
        messages.error(request, login_error)

    return render(request, 'store/login_page.html', {
        'login_next': login_next,
        'login_username': login_username,
        'login_error': login_error,
    })


# =========================
# ACCOUNT PROFILE
# =========================

@shopper_required
def account_profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    return render(request, 'store/account_profile.html', {
        'profile': profile,
        'active_section': 'profile',
        'order_count': Order.objects.filter(user=request.user).count(),
        'address_count': Address.objects.filter(user=request.user).count(),
    })


@shopper_required
def edit_profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        user_form = AccountUserForm(request.POST, instance=request.user)
        profile_form = ProfileForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            old_photo = profile.photo
            user_form.save()
            updated_profile = profile_form.save()
            if old_photo and old_photo.name != updated_profile.photo.name:
                old_photo.delete(save=False)
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('account_profile')
        messages.error(request, 'Please correct the highlighted profile information.')
    else:
        user_form = AccountUserForm(instance=request.user)
        profile_form = ProfileForm(instance=profile)

    return render(request, 'store/account_edit_profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
        'profile': profile,
        'active_section': 'edit',
    })


def _format_address_snapshot(address):
    lines = [address.full_name, address.address_line1]
    if address.address_line2:
        lines.append(address.address_line2)
    lines.append(f'{address.city}, {address.state} {address.zip_code}')
    if address.phone:
        lines.append(f'Phone: {address.phone}')
    return '\n'.join(lines)


@shopper_required
def account_orders(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    status_filter = request.GET.get('status', 'all').strip().lower()
    all_orders = Order.objects.filter(user=request.user).select_related(
        'address', 'billing_address'
    ).prefetch_related(
        'orderitem_set__product'
    ).order_by('-ordered_date')

    if status_filter == 'active':
        orders = all_orders.exclude(status__in=[Order.STATUS_DELIVERED, Order.STATUS_CANCELLED])
    elif status_filter == 'delivered':
        orders = all_orders.filter(status=Order.STATUS_DELIVERED)
    elif status_filter == 'cancelled':
        orders = all_orders.filter(status=Order.STATUS_CANCELLED)
    else:
        status_filter = 'all'
        orders = all_orders

    order_stats = {
        'total': all_orders.count(),
        'active': all_orders.exclude(status__in=[Order.STATUS_DELIVERED, Order.STATUS_CANCELLED]).count(),
        'delivered': all_orders.filter(status=Order.STATUS_DELIVERED).count(),
        'cancelled': all_orders.filter(status=Order.STATUS_CANCELLED).count(),
    }

    return render(request, 'store/account_orders.html', {
        'orders': orders,
        'profile': profile,
        'active_section': 'orders',
        'status_filter': status_filter,
        'order_stats': order_stats,
        'tracking_steps': Order.TRACKING_STEPS,
    })


@shopper_required
def account_order_detail(request, order_id):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    order = get_object_or_404(
        Order.objects.filter(user=request.user)
        .select_related('address', 'billing_address')
        .prefetch_related('orderitem_set__product'),
        pk=order_id,
    )
    return render(request, 'store/account_order_detail.html', {
        'order': order,
        'profile': profile,
        'active_section': 'orders',
        'tracking_steps': Order.TRACKING_STEPS,
    })


@shopper_required
def account_order_track(request, order_id):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    order = get_object_or_404(
        Order.objects.filter(user=request.user)
        .select_related('address', 'billing_address')
        .prefetch_related('orderitem_set__product'),
        pk=order_id,
    )
    return render(request, 'store/account_order_track.html', {
        'order': order,
        'profile': profile,
        'active_section': 'orders',
        'tracking_steps': Order.TRACKING_STEPS,
    })


@shopper_required
@require_POST
def cancel_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    if not order.can_cancel:
        messages.error(
            request,
            f'Order #{order.pk} cannot be cancelled because its status is "{order.display_status}".',
        )
    else:
        order.status = Order.STATUS_CANCELLED
        order.payment_status = 'Refunded' if order.payment_status == 'Paid' else 'Cancelled'
        order.save(update_fields=['status', 'payment_status', 'updated_at'])
        messages.success(
            request,
            f'Order #{order.pk} has been cancelled.',
        )

    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('account_orders')


@shopper_required
def download_order_invoice(request, order_id):
    order = get_object_or_404(
        Order.objects.filter(user=request.user)
        .select_related('address', 'billing_address', 'user')
        .prefetch_related('orderitem_set__product'),
        pk=order_id,
    )
    pdf_bytes = build_order_invoice_pdf(
        order,
        contact_email=settings.SAVIRA_CONTACT_EMAIL,
        contact_phone=settings.SAVIRA_CONTACT_PHONE,
    )
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="SAVIRA-Invoice-Order-{order.pk}.pdf"'
    return response


@shopper_required
def account_addresses(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    addresses = Address.objects.filter(user=request.user).order_by('id')
    return render(request, 'store/account_addresses.html', {
        'addresses': addresses,
        'profile': profile,
        'active_section': 'addresses',
    })


@shopper_required
def change_password(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your password has been changed successfully.')
            return redirect('account_profile')
        messages.error(request, 'Please review the password requirements and try again.')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'store/account_change_password.html', {
        'form': form,
        'profile': profile,
        'active_section': 'password',
    })


@shopper_required
def delete_account(request):
    if request.method == 'POST':
        password = request.POST.get('password', '')
        confirmed = request.POST.get('confirm_deletion') == 'on'
        authenticated_user = authenticate(
            request,
            username=request.user.get_username(),
            password=password,
        )
        if authenticated_user is None or authenticated_user.pk != request.user.pk:
            messages.error(request, 'The current password is incorrect. Your account was not changed.')
        elif not confirmed:
            messages.error(request, 'Please confirm that you understand this action before continuing.')
        else:
            user = request.user
            with transaction.atomic():
                profile, _ = Profile.objects.get_or_create(user=user)
                photo_name = profile.photo.name
                photo_storage = profile.photo.storage
                profile.phone = ''
                profile.photo = ''
                profile.save(update_fields=['phone', 'photo'])
                Address.objects.filter(user=user).delete()
                Cart.objects.filter(user=user).delete()
                user.username = f'deactivated-{user.pk}-{uuid4().hex[:8]}'
                user.email = f'deactivated-{user.pk}@invalid.local'
                user.first_name = ''
                user.last_name = ''
                user.is_active = False
                user.set_unusable_password()
                user.save(update_fields=[
                    'username', 'email', 'first_name', 'last_name',
                    'is_active', 'password',
                ])
                if photo_name:
                    transaction.on_commit(
                        lambda: photo_storage.delete(photo_name)
                    )
            logout(request)
            messages.success(request, 'Your account has been deactivated. Existing order records have been retained.')
            return redirect('home')

    return render(request, 'store/account_delete.html', {
        'profile': Profile.objects.get_or_create(user=request.user)[0],
        'active_section': 'delete',
    })


# =========================
# LOGOUT
# =========================

@shopper_required
@require_POST
def logout_view(request):
    logout(request)

    messages.success(
        request,
        'You have logged out successfully!'
    )

    return redirect('home')


# =========================
# ADD ADDRESS
# =========================

@shopper_required
def add_address(request):
    if request.method == 'POST':
        form = AddressForm(request.POST)

        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()

            messages.success(
                request,
                'Address saved successfully!'
            )

            return redirect('checkout')

    else:
        form = AddressForm()

    return render(request, 'store/add_address.html', {
        'form': form,
    })


# =========================
# BUY NOW
# =========================

@shopper_required
def buy_now(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id
    )

    if request.method == 'POST':
        try:
            quantity = int(request.POST.get('quantity', '1'))
        except (TypeError, ValueError):
            quantity = 0
        if not 1 <= quantity <= 99:
            messages.error(request, 'Choose a quantity between 1 and 99.')
            return redirect('product_detail', product_id=product.id)

        cart_item, created = Cart.objects.get_or_create(
            user=request.user,
            product=product,
            defaults={'quantity': quantity}
        )

        if not created:
            new_quantity = min(99, cart_item.quantity + quantity)
            Cart.objects.filter(pk=cart_item.pk).update(quantity=new_quantity)

        return redirect('checkout')

    return render(request, 'store/buy_now.html', {
        'product': product,
    })


# =========================
# CHECKOUT
# =========================

@shopper_required
def checkout(request):
    cart_items = list(Cart.objects.filter(
        user=request.user
    ).select_related('product'))

    if not cart_items:
        messages.warning(
            request,
            'Your cart is empty.'
        )

        return redirect('cart_view')

    total = sum(
        item.product.price * item.quantity
        for item in cart_items
    )
    for item in cart_items:
        item.subtotal = item.product.price * item.quantity

    default_address = Address.objects.filter(user=request.user).order_by('-id').first()
    address_form = None
    billing_form = None
    separate_billing = False
    selected_payment_method = ''
    payment_error = ''

    if request.method == 'POST':
        address_form = AddressForm({
            'full_name': request.POST.get('name', '').strip(),
            'phone': request.POST.get('phone', '').strip(),
            'zip_code': request.POST.get('pincode', '').strip(),
            'address_line1': request.POST.get('address', '').strip(),
            'address_line2': request.POST.get('address_line2', '').strip(),
            'city': request.POST.get('city', '').strip(),
            'state': request.POST.get('state', '').strip(),
        })
        separate_billing = request.POST.get('separate_billing') == 'on'
        if separate_billing:
            billing_form = AddressForm({
                'full_name': request.POST.get('billing_name', '').strip(),
                'phone': request.POST.get('billing_phone', '').strip(),
                'zip_code': request.POST.get('billing_pincode', '').strip(),
                'address_line1': request.POST.get('billing_address', '').strip(),
                'address_line2': request.POST.get('billing_address_line2', '').strip(),
                'city': request.POST.get('billing_city', '').strip(),
                'state': request.POST.get('billing_state', '').strip(),
            })

        payment_method = request.POST.get('payment_method', '')
        selected_payment_method = payment_method
        if payment_method not in {'cod', 'online'}:
            payment_error = 'Please choose a payment method.'

        billing_valid = billing_form.is_valid() if separate_billing else True
        if address_form.is_valid() and billing_valid and not payment_error:
            with transaction.atomic():
                address = address_form.save(commit=False)
                address.user = request.user
                address.save()
                shipping_snapshot = _format_address_snapshot(address)

                if separate_billing:
                    billing_address = billing_form.save(commit=False)
                    billing_address.user = request.user
                    billing_address.save()
                    billing_snapshot = _format_address_snapshot(billing_address)
                else:
                    billing_address = address
                    billing_snapshot = shipping_snapshot

                order = Order.objects.create(
                    user=request.user,
                    address=address,
                    billing_address=billing_address,
                    shipping_details=shipping_snapshot,
                    billing_details=billing_snapshot,
                    total_price=total,
                    status=Order.STATUS_ORDER_PLACED,
                    payment_method={
                        'cod': 'Cash on Delivery',
                        'online': 'Online',
                    }[payment_method],
                    payment_status='Paid' if payment_method == 'online' else 'Pending',
                    tracking_number=f'SAV-{uuid4().hex[:8].upper()}',
                )

                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        unit_price=item.product.price,
                    )

                Cart.objects.filter(user=request.user).delete()

            messages.success(
                request,
                f'Order #{order.pk} placed successfully!'
            )

            return redirect('order_success')

        messages.error(
            request,
            'Please enter valid delivery details and choose a payment method.'
        )

    return render(request, 'store/checkout.html', {
        'cart_items': cart_items,
        'total': total,
        'default_address': default_address,
        'address_form': address_form,
        'billing_form': billing_form,
        'separate_billing': separate_billing,
        'selected_payment_method': selected_payment_method,
        'payment_error': payment_error,
    })


# =========================
# ORDER SUCCESS
# =========================

@shopper_required
def order_success(request):
    return render(request, 'order_success.html')


# =========================
# ADD REVIEW
# =========================

@shopper_required
@require_POST
def add_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.user = request.user
        review.save()
        messages.success(request, 'Thank you for sharing your review!')
    else:
        messages.error(request, 'Please select a star rating and write at least 5 characters.')
    return redirect('product_detail', product_id=product.id)
