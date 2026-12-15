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
