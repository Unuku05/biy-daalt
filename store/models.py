from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.templatetags.static import static

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    def __str__(self): return self.name

class Product(models.Model):
    category = models.ForeignKey(Category,on_delete=models.CASCADE,related_name='products')
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10,decimal_places=2)
    image = models.CharField(max_length=60,default='1.jpg')
    main_image = models.ImageField(upload_to='photos/products', blank=True)
    is_available = models.BooleanField(default=True)
    stock = models.PositiveIntegerField(default=10)

    @property
    def image_url(self):
        return self.main_image.url if self.main_image else static(f'images/items/{self.image}')

    def __str__(self): return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='additional_images')
    image = models.ImageField(upload_to='photos/products/gallery')
    caption = models.CharField(max_length=160, blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ('position', 'pk')

    def __str__(self):
        return self.caption or f'{self.product.name} photo'


class ReviewRating(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='product_reviews')
    title = models.CharField(max_length=100)
    review = models.TextField(max_length=500)
    rating = models.FloatField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_date = models.DateTimeField(auto_now_add=True)
    ip = models.CharField(max_length=100)

    class Meta:
        ordering = ('-created_date', '-pk')
        constraints = [
            models.UniqueConstraint(fields=('product', 'user'), name='unique_product_review_per_user'),
        ]

    def __str__(self):
        return f'{self.product.name}: {self.rating:g}/5 by {self.user.username}'
