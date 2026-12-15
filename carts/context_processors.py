from .models import CartItem

def cart_count(request):
    session_id = request.session.session_key
    if not session_id:
        return {'cart_count': 0}
    items = CartItem.objects.filter(cart__cart_id=session_id, is_active=True)
    return {'cart_count': sum(item.quantity for item in items)}
