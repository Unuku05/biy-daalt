from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse

from carts.models import CartItem
from .forms import ReviewRatingForm
from .models import Category, Product, ReviewRating

_DEMO_GALLERY = {
    '1.jpg': (('polo shirt',), [('1-polo-a.jpg', 'Blue polo shirt, first view'), ('1-polo-b.jpg', 'Blue polo shirt, alternate view')]),
    '2.jpg': (('brown hooded jacket',), [('2-jacket-a.jpg', 'Brown hooded jacket, first view'), ('2-jacket-b.jpg', 'Brown hooded jacket, alternate view')]),
    '3.jpg': (('denim shorts',), [('3-shorts-a.jpg', 'Blue denim shorts, first view'), ('3-shorts-b.jpg', 'Blue denim shorts, alternate view')]),
    '4.jpg': (('backpack',), [('4-backpack-a.jpg', 'Blue backpack, first view'), ('4-backpack-b.jpg', 'Blue backpack, alternate view')]),
    '5.jpg': (('laptop sleeve',), [('5-sleeve-a.jpg', 'Brown laptop sleeve, first view'), ('5-sleeve-b.jpg', 'Brown laptop sleeve, alternate view')]),
    '6.jpg': (('armchair',), [('6-armchair-a.jpg', 'Grey armchair, first view'), ('6-armchair-b.jpg', 'Grey armchair, alternate view')]),
    '7.jpg': (('smartwatch', 'apple watch'), [('7-watch-a.jpg', 'Black smartwatch, first view'), ('7-watch-b.jpg', 'Black smartwatch, alternate view')]),
    '8.jpg': (('earbuds', 'airpods'), [('8-earbuds-a.jpg', 'White wireless earbuds, first view'), ('8-earbuds-b.jpg', 'White wireless earbuds, alternate view')]),
    '9.jpg': (('headphones',), [('9-headphones-a.jpg', 'Black over-ear headphones, first view'), ('9-headphones-b.jpg', 'Black over-ear headphones, alternate view')]),
    '10.jpg': (('thermostat',), [('10-thermostat-a.jpg', 'Digital thermostat, first view'), ('10-thermostat-b.jpg', 'Digital thermostat, alternate view')]),
    '11.jpg': (('action camera', 'gopro'), [('11-action-camera-a.jpg', 'Action camera, first view'), ('11-action-camera-b.jpg', 'Action camera, alternate view')]),
    '12.jpg': (('high-top', 'sneakers'), [('12-sneakers-a.jpg', 'Blue high-top sneakers, first view'), ('12-sneakers-b.jpg', 'Blue high-top sneakers, alternate view')]),
}

def _render_store(request, category_slug=None, is_search=False):
    categories = Category.objects.all().order_by('name')
    products = Product.objects.filter(is_available=True).annotate(
        average_rating=Avg('reviews__rating'), review_count=Count('reviews', distinct=True),
    ).order_by('id')
    category = None
    if category_slug is not None:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)

    keyword = request.GET.get('keyword', request.GET.get('q', '')).strip()
    if keyword:
        products = products.filter(
            Q(name__icontains=keyword) | Q(description__icontains=keyword)
            | Q(category__name__icontains=keyword)
        )

    price_errors = []
    prices = {}
    for field, label in [('min_price', 'Minimum'), ('max_price', 'Maximum')]:
        value = request.GET.get(field, '').strip()
        if not value:
            continue
        try:
            price = Decimal(value)
            if not price.is_finite() or price < 0 or price > Decimal('99999999.99'):
                raise ValueError
            prices[field] = price
        except (InvalidOperation, ValueError):
            price_errors.append(f'{label} price must be a number between 0 and 99999999.99.')

    if prices.get('min_price', Decimal('0')) > prices.get('max_price', Decimal('99999999.99')):
        price_errors.append('Minimum price cannot be greater than maximum price.')
    if price_errors:
        products = products.none()
    else:
        if 'min_price' in prices:
            products = products.filter(price__gte=prices['min_price'])
        if 'max_price' in prices:
            products = products.filter(price__lte=prices['max_price'])

    count = products.count()
    per_page = request.session.get('products_per_page', 3)
    if 'per_page' in request.GET:
        try:
            per_page = max(1, min(int(request.GET['per_page']), 12))
        except (ValueError, TypeError):
            pass
        if request.session.get('products_per_page') != per_page:
            request.session['products_per_page'] = per_page
    paginator = Paginator(products, per_page)
    page = request.GET.get('page')
    paged_products = paginator.get_page(page) 

    page_products = list(paged_products)
    cart_quantities = {}
    if request.session.session_key:
        cart_quantities = dict(CartItem.objects.filter(
            cart__cart_id=request.session.session_key, is_active=True,
            product_id__in=[product.pk for product in page_products],
        ).values_list('product_id', 'quantity'))
    for product in page_products:
        product.cart_quantity = cart_quantities.get(product.pk, 0)
        product.remaining_stock = max(product.stock - product.cart_quantity, 0)
    paged_products.object_list = page_products

    query_params = request.GET.copy()
    query_params.pop('page', None)
    if 'per_page' in query_params:
        query_params['per_page'] = per_page
    category_params = query_params.copy()
    category_params.pop('keyword', None)
    category_params.pop('q', None)
    category_params.pop('min_price', None)
    category_params.pop('max_price', None)
    context = {
        'products': paged_products, 'count': count, 'categories': categories,
        'keyword': keyword, 'is_search': is_search or bool(keyword),
        'selected_category': category,
        'category_query': category_params.urlencode(),
        'min_price': request.GET.get('min_price', ''),
        'max_price': request.GET.get('max_price', ''),
        'price_errors': price_errors, 'pagination_query': query_params.urlencode(),
        'per_page': per_page, 'per_page_options': range(1, 10),
        'page_size_filters': [(key, value) for key, value in query_params.items()
                              if key != 'per_page'],
    }
    return render(request, 'store/store.html', context)


def store(request, category_slug=None):
    return _render_store(request, category_slug=category_slug)


def search(request):
    return _render_store(request, is_search=True)


def _product_detail_response(request, product, review_form=None, status=200):
    reviews = list(ReviewRating.objects.filter(product=product).select_related('user'))
    if review_form is None:
        existing_review = next(
            (review for review in reviews if request.user.is_authenticated and review.user_id == request.user.pk),
            None,
        )
        review_form = ReviewRatingForm(instance=existing_review)
        if existing_review:
            review_form.initial['rating'] = str(int(existing_review.rating))

    gallery_images = [{'url': product.image_url, 'alt': product.name}]
    demo_gallery = _DEMO_GALLERY.get(product.image)
    product_text = f'{product.name} {product.description}'.casefold()
    if demo_gallery and any(term in product_text for term in demo_gallery[0]):
        gallery_images.extend(
            {'url': static(f'images/items/gallery/{filename}'), 'alt': alt}
            for filename, alt in demo_gallery[1]
        )
    gallery_images.extend(
        {'url': photo.image.url, 'alt': photo.caption or product.name}
        for photo in product.additional_images.all()
    )
    return render(request, 'store/product_detail.html', {
        'product': product,
        'gallery_images': gallery_images,
        'reviews': reviews,
        'review_form': review_form,
    }, status=status)


def product_detail(request, product_id):
    product = get_object_or_404(
        Product.objects.select_related('category').annotate(
            average_rating=Avg('reviews__rating'),
            review_count=Count('reviews', distinct=True),
        ),
        pk=product_id,
        is_available=True,
    )
    quantity = 0
    if request.session.session_key:
        quantity = CartItem.objects.filter(
            cart__cart_id=request.session.session_key, product=product, is_active=True,
        ).values_list('quantity', flat=True).first() or 0
    product.cart_quantity = quantity
    product.remaining_stock = max(product.stock - quantity, 0)
    return _product_detail_response(request, product)


def submit_review(request, product_id):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    if not request.user.is_authenticated:
        messages.error(request, 'You must login first to submit a review.')
        next_url = reverse('product_detail', args=[product_id])
        return redirect(f"{reverse('signin')}?{urlencode({'next': next_url})}")

    product = get_object_or_404(
        Product.objects.select_related('category').annotate(
            average_rating=Avg('reviews__rating'),
            review_count=Count('reviews', distinct=True),
        ),
        pk=product_id,
        is_available=True,
    )
    existing_review = ReviewRating.objects.filter(product=product, user=request.user).first()
    form = ReviewRatingForm(request.POST, instance=existing_review)
    if not form.is_valid():
        messages.error(request, 'Please correct the review form and try again.')
        return _product_detail_response(request, product, review_form=form, status=400)

    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
    ip = forwarded_for.split(',', 1)[0].strip() if forwarded_for else request.META.get('REMOTE_ADDR', '')
    review, created = ReviewRating.objects.update_or_create(
        product=product,
        user=request.user,
        defaults={
            'title': form.cleaned_data['title'],
            'review': form.cleaned_data['review'],
            'rating': form.cleaned_data['rating'],
            'ip': ip[:100],
        },
    )
    messages.success(request, 'Your review has been submitted.' if created else 'Your review has been updated.')
    return redirect('product_detail', product_id=product.pk)
