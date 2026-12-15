from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from store.models import Product
from .models import Cart, CartItem


def _cart_id(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _get_cart(request):
    cart, _ = Cart.objects.get_or_create(cart_id=_cart_id(request))
    return cart


@require_POST
def add_cart(request, product_id):
    with transaction.atomic():
        product = get_object_or_404(Product.objects.select_for_update(), id=product_id, is_available=True)
        cart = _get_cart(request)
        item, _ = CartItem.objects.select_for_update().get_or_create(
            cart=cart, product=product, defaults={'quantity': 0}
        )
        if item.quantity >= product.stock:
            messages.warning(request, 'Not enough stock available for this product.')
            if item.quantity == 0:
                item.delete()
        else:
            item.quantity += 1
            item.save(update_fields=['quantity'])
            messages.success(request, 'Product added to cart.')
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect('cart')


@require_POST
def remove_cart(request, product_id):
    cart = Cart.objects.filter(cart_id=_cart_id(request)).first()
    if cart:
        with transaction.atomic():
            item = CartItem.objects.select_for_update().filter(cart=cart, product_id=product_id).first()
            if item:
                if item.quantity > 1:
                    item.quantity -= 1
                    item.save(update_fields=['quantity'])
                else:
                    item.delete()
    return redirect('cart')


@require_POST
def remove_cart_item(request, product_id):
    CartItem.objects.filter(cart__cart_id=_cart_id(request), product_id=product_id).delete()
    return redirect('cart')


def cart(request, total=0, quantity=0, cart_items=None):
    active_cart = Cart.objects.filter(cart_id=_cart_id(request)).first()
    cart_items = list(CartItem.objects.select_related('product').filter(cart=active_cart, is_active=True)) if active_cart else []
    for item in cart_items:
        total += item.sub_total
        quantity += item.quantity
    return render(request, 'carts/cart.html', {'cart_items': cart_items, 'total': total, 'quantity': quantity})
