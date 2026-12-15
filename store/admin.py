from django.contrib import admin
from .models import Category, Product, ProductImage
admin.site.register(Category)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ('image', 'caption', 'position')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'stock', 'is_available')
    list_filter = ('category', 'is_available')
    search_fields = ('name', 'description')
    fields = ('name', 'category', 'description', 'price', 'main_image', 'stock', 'is_available')
    inlines = (ProductImageInline,)
