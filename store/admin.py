from django.contrib import admin
from .models import Category, Product, ProductImage, ReviewRating
admin.site.register(Category)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    max_num = 3
    fields = ('image', 'caption', 'position')
    verbose_name = 'Additional product image'
    verbose_name_plural = 'Additional product images (up to 3)'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'stock', 'is_available')
    list_filter = ('category', 'is_available')
    search_fields = ('name', 'description')
    fields = ('name', 'category', 'description', 'price', 'main_image', 'stock', 'is_available')
    inlines = (ProductImageInline,)


@admin.register(ReviewRating)
class ReviewRatingAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'title', 'created_date')
    list_filter = ('rating', 'created_date')
    search_fields = ('product__name', 'user__username', 'title', 'review')
    readonly_fields = ('created_date', 'ip')
