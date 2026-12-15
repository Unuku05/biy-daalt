from django.urls import path
from .views import product_detail, search, store, submit_review
urlpatterns = [
    path('', store, name='store'),
    path('store/', store, name='store'),
    path('store/search/', search, name='search'),
    path('store/product/<int:product_id>/review/', submit_review, name='submit_review'),
    path('store/product/<int:product_id>/', product_detail, name='product_detail'),
    path('store/category/<slug:category_slug>/', store, name='store_by_category'),
]
