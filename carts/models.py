from django.db import models
from store.models import Product

class Cart(models.Model):
    cart_id = models.CharField(max_length=255, unique=True, db_index=True)
    created_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.cart_id

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['cart', 'product'], name='unique_cart_product')]

    @property
    def remaining_stock(self):
        return max(self.product.stock - self.quantity, 0)

    @property
    def sub_total(self):
        return self.product.price * self.quantity

    def __str__(self):
        return f'{self.product} ({self.quantity})'
