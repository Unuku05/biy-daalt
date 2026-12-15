from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from carts.models import CartItem
from .models import Category, Product


def _render_store(request, category_slug=None, is_search=False):
    categories = Category.objects.all().order_by('name')
    products = Product.objects.filter(is_available=True).order_by('id')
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


def product_detail(request, product_id):
    product = get_object_or_404(Product.objects.select_related('category'),
                                pk=product_id, is_available=True)
    quantity = 0
    if request.session.session_key:
        quantity = CartItem.objects.filter(
            cart__cart_id=request.session.session_key, product=product, is_active=True,
        ).values_list('quantity', flat=True).first() or 0
    product.cart_quantity = quantity
    product.remaining_stock = max(product.stock - quantity, 0)
    gallery_images = [{'url': product.image_url, 'alt': product.name}]
    gallery_images.extend(
        {'url': photo.image.url, 'alt': photo.caption or product.name}
        for photo in product.additional_images.all()
    )
    return render(request, 'store/product_detail.html', {'product': product, 'gallery_images': gallery_images})
