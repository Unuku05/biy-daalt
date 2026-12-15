from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from carts.models import CartItem
from .models import Category, Product, ProductImage, ReviewRating


class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.electronics = Category.objects.create(name='Electronics', slug='electronics')
        cls.clothes = Category.objects.create(name='Clothes', slug='clothes')
        for name, price in [('Headphones', '50.00'), ('Earphones', '100.00'),
                            ('Smartphone', '150.00'), ('Phone charger', '200.00')]:
            Product.objects.create(name=name, price=price, category=cls.electronics)
        Product.objects.create(name='Shirt', price='100.00', category=cls.clothes)
        Product.objects.create(name='Unavailable phone', price='75.00',
                               category=cls.electronics, is_available=False)

    def test_keyword_search_is_case_insensitive(self):
        response = self.client.get(reverse('search'), {'keyword': '  HEADPHONES  '})
        self.assertEqual(response.context['count'], 1)
        self.assertEqual(response.context['products'][0].name, 'Headphones')
        self.assertContains(response, "Search Result: 'HEADPHONES'", html=False)

    def test_keyword_matches_category(self):
        response = self.client.get(reverse('search'), {'keyword': 'clothes'})
        self.assertEqual(response.context['products'][0].name, 'Shirt')

    def test_name_description_and_category_search_combine_with_price_range(self):
        Product.objects.filter(category=self.electronics).update(description='Wireless audio equipment')
        for keyword in ['PHONE', 'wireless', 'electronics']:
            with self.subTest(keyword=keyword):
                response = self.client.get(reverse('search'), {
                    'keyword': keyword, 'min_price': '50', 'max_price': '100',
                })
                self.assertEqual(response.context['count'], 2)
                self.assertEqual([p.name for p in response.context['products']],
                                 ['Headphones', 'Earphones'])

    def test_category_links_clear_keyword_and_prices_but_keep_page_size(self):
        response = self.client.get(reverse('search'), {
            'keyword': 'phone', 'min_price': '50', 'max_price': '100',
            'per_page': '6', 'page': '2',
        })
        query = '?per_page=6'
        self.assertContains(response, f'href="{reverse("store_by_category", args=["electronics"])}{query}"')
        self.assertContains(response, f'href="{reverse("store")}{query}"')
        category_response = self.client.get(reverse('store_by_category', args=['electronics']), {
            'per_page': '6',
        })
        self.assertEqual(category_response.context['keyword'], '')
        self.assertEqual(category_response.context['min_price'], '')
        self.assertEqual(category_response.context['max_price'], '')
        self.assertEqual(category_response.context['count'], 4)

    def test_search_form_keeps_current_category_and_price_range(self):
        category_url = reverse('store_by_category', args=['electronics'])
        response = self.client.get(category_url, {'min_price': '0', 'max_price': '100'})
        self.assertContains(response, f'<form action="{category_url}" method="get" class="search">')
        self.assertContains(response, '<input type="hidden" name="min_price" value="0">', html=True)
        self.assertContains(response, '<input type="hidden" name="max_price" value="100">', html=True)

    def test_category_selection_resets_legacy_search_and_can_be_searched_again(self):
        from html import unescape
        import re

        response = self.client.get(reverse('store'), {'q': 'shirt', 'page': '2'})
        category_url = reverse('store_by_category', args=['electronics'])
        link = re.search(r'href="(' + re.escape(category_url) + r'[^\"]*)"', response.content.decode()).group(1)
        selected = self.client.get(unescape(link))
        self.assertEqual(selected.context['keyword'], '')
        self.assertEqual(selected.context['count'], 4)
        self.assertEqual(selected.context['products'].number, 1)
        searched = self.client.get(category_url, {'keyword': 'headphones'})
        self.assertEqual(searched.context['count'], 1)
        self.assertEqual(searched.context['products'][0].name, 'Headphones')

    def test_no_results_message(self):
        response = self.client.get(reverse('search'), {'keyword': 'missing'})
        self.assertEqual(response.context['count'], 0)
        self.assertContains(response, 'No Result')
        self.assertContains(response, 'missing')

    def test_empty_keyword_lists_available_products(self):
        response = self.client.get(reverse('search'), {'keyword': '  '})
        self.assertEqual(response.context['count'], 5)
        self.assertContains(response, 'Search Result')

    def test_price_range_is_inclusive(self):
        response = self.client.get(reverse('search'), {
            'keyword': 'phone', 'min_price': '100', 'max_price': '150',
        })
        self.assertEqual(response.context['count'], 2)
        self.assertEqual([p.price for p in response.context['products']],
                         [Decimal('100.00'), Decimal('150.00')])

    def test_one_sided_and_exact_price_ranges(self):
        for params, count in [({'min_price': '150'}, 2), ({'max_price': '50'}, 1),
                              ({'min_price': '100', 'max_price': '100'}, 2),
                              ({'max_price': '0'}, 0)]:
            with self.subTest(params=params):
                response = self.client.get(reverse('search'), params)
                self.assertEqual(response.context['count'], count)

    def test_invalid_prices_show_errors(self):
        for value in ['abc', '-1', 'NaN', 'Infinity', '1e10000']:
            with self.subTest(value=value):
                response = self.client.get(reverse('search'), {'min_price': value})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['price_errors'])
                self.assertEqual(response.context['count'], 0)

    def test_reversed_range_shows_error(self):
        response = self.client.get(reverse('search'), {'min_price': '200', 'max_price': '50'})
        self.assertContains(response, 'Minimum price cannot be greater than maximum price.')

    def test_category_price_filter(self):
        response = self.client.get(reverse('store_by_category', args=['clothes']),
                                   {'min_price': '100', 'max_price': '100'})
        self.assertEqual(response.context['count'], 1)
        self.assertEqual(response.context['products'][0].name, 'Shirt')
        self.assertContains(response, 'Our Store')

    def test_pagination_preserves_search_and_prices(self):
        for number in range(3):
            Product.objects.create(name=f'Phone accessory {number}', price='100.00',
                                   category=self.electronics)
        response = self.client.get(reverse('search'), {
            'keyword': 'phone', 'min_price': '50', 'max_price': '200', 'page': '2',
        })
        self.assertEqual(response.context['count'], 7)
        self.assertEqual(response.context['products'].number, 2)
        self.assertContains(response, '?keyword=phone&amp;min_price=50&amp;max_price=200&amp;page=1')

    def test_legacy_search_links_still_work(self):
        response = self.client.get(reverse('store'), {'q': 'Shirt'})
        self.assertEqual(response.context['count'], 1)

    def test_search_form_uses_keyword_and_search_url(self):
        response = self.client.get(reverse('store'))
        self.assertContains(response, f'action="{reverse("search")}"')
        self.assertContains(response, 'name="keyword"')

    def test_add_to_cart_returns_to_filtered_results(self):
        product = Product.objects.get(name='Headphones')
        next_url = reverse('search') + '?keyword=phone&min_price=50&page=2'
        response = self.client.post(reverse('add_cart', args=[product.pk]),
                                    {'next': next_url}, follow=True)
        self.assertRedirects(response, next_url)
        self.assertContains(response, 'Product added to cart.')
        self.assertEqual(CartItem.objects.get(product=product).quantity, 1)

    def test_add_to_cart_rejects_external_redirect(self):
        product = Product.objects.get(name='Headphones')
        response = self.client.post(reverse('add_cart', args=[product.pk]),
                                    {'next': 'https://example.com/'})
        self.assertRedirects(response, reverse('cart'))


class ProductsPerPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name='Electronics', slug='electronics')
        Product.objects.bulk_create([
            Product(name=f'Headphones {number}', price='50.00', category=category)
            for number in range(25)
        ])

    def test_page_size_defaults_to_three_and_is_limited_to_twelve(self):
        for value, expected in [(None, 3), ('1', 1), ('6', 6), ('12', 12),
                                ('99', 12), ('0', 1), ('-5', 1), ('abc', 3), ('', 3)]:
            with self.subTest(value=value):
                params = {} if value is None else {'per_page': value}
                response = Client().get(reverse('store'), params)
                self.assertEqual(len(response.context['products']), expected)
                self.assertEqual(response.context['per_page'], expected)
                self.assertEqual(response.context['count'], 25)

    def test_selection_is_remembered_across_store_search_and_category(self):
        self.client.get(reverse('store'), {'per_page': '6'})
        for url in [reverse('store'), reverse('search'),
                    reverse('store_by_category', args=['electronics'])]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(len(response.context['products']), 6)
                self.assertContains(response, 'value="6" selected')

    def test_pagination_preserves_page_size_and_filters(self):
        params = {'keyword': 'headphones', 'min_price': '50', 'max_price': '50',
                  'per_page': '12', 'page': '2'}
        response = self.client.get(reverse('search'), params)
        self.assertEqual(len(response.context['products']), 12)
        self.assertEqual(response.context['products'].number, 2)
        self.assertContains(response, 'per_page=12&amp;page=3')
        self.assertEqual(dict(response.context['page_size_filters']), {
            'keyword': 'headphones', 'min_price': '50', 'max_price': '50',
        })
        params['page'] = '3'
        last = self.client.get(reverse('search'), params)
        self.assertEqual(len(last.context['products']), 1)

    def test_changing_page_size_without_page_starts_at_first_page(self):
        self.client.get(reverse('store'), {'per_page': '3', 'page': '5'})
        response = self.client.get(reverse('store'), {'per_page': '12'})
        self.assertEqual(response.context['products'].number, 1)
        self.assertEqual(len(response.context['products']), 12)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ProductGalleryTests(TestCase):
    def setUp(self):
        temporary_media = TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        settings = override_settings(MEDIA_ROOT=temporary_media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.category = Category.objects.create(name='Clothes', slug='clothes')
        self.product = Product.objects.create(name='Jacket', description='Warm jacket.',
                                              category=self.category, price='50.00', image='2.jpg')

    def photo(self, name):
        buffer = BytesIO()
        Image.new('RGB', (20, 20), 'blue').save(buffer, format='PNG')
        return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')

    def admin_data(self):
        return {
            'name': 'New jacket', 'category': str(self.category.pk), 'description': 'Detailed jacket description.',
            'price': '75.00', 'stock': '5', 'is_available': 'on',
            'additional_images-TOTAL_FORMS': '1', 'additional_images-INITIAL_FORMS': '0',
            'additional_images-MIN_NUM_FORMS': '0', 'additional_images-MAX_NUM_FORMS': '1000',
            'additional_images-0-image': self.photo('back.png'),
            'additional_images-0-caption': 'Back view', 'additional_images-0-position': '1',
            'main_image': self.photo('front.png'), '_save': 'Save',
        }

    def login_admin(self):
        admin = get_user_model().objects.create_superuser(username='admin', password='Strong-password-482!')
        self.client.force_login(admin)

    def test_existing_static_product_photos_still_work(self):
        self.assertEqual(self.product.image_url, '/static/images/items/2.jpg')
        response = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertContains(response, self.product.image_url)
        self.assertEqual(len(response.context['gallery_images']), 1)
        self.assertNotContains(response, 'aria-label="Product photos"')

    def test_admin_can_upload_main_and_additional_product_images(self):
        self.login_admin()
        response = self.client.post(reverse('admin:store_product_add'), self.admin_data())
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(name='New jacket')
        self.assertEqual(product.description, 'Detailed jacket description.')
        self.assertTrue(product.main_image.storage.exists(product.main_image.name))
        extra = product.additional_images.get()
        self.assertEqual(extra.caption, 'Back view')
        self.assertTrue(extra.image.storage.exists(extra.image.name))
        response = self.client.get(reverse('product_detail', args=[product.pk]))
        self.assertContains(response, product.main_image.url)
        self.assertContains(response, extra.image.url)
        self.assertContains(response, 'Back view')
        self.assertEqual(len(response.context['gallery_images']), 2)
        self.assertContains(response, 'product-gallery.js')

    def test_uploads_are_used_in_store_and_cart(self):
        self.product.main_image = self.photo('main.png')
        self.product.save()
        response = self.client.get(reverse('store'))
        self.assertContains(response, self.product.main_image.url)
        self.client.post(reverse('add_cart', args=[self.product.pk]))
        response = self.client.get(reverse('cart'))
        self.assertContains(response, self.product.main_image.url)

    def test_gallery_photos_follow_admin_order_and_caption_fallback(self):
        later = ProductImage.objects.create(product=self.product, image=self.photo('later.png'), position=2)
        first = ProductImage.objects.create(product=self.product, image=self.photo('first.png'),
                                            caption='Side view', position=1)
        response = self.client.get(reverse('product_detail', args=[self.product.pk]))
        photos = response.context['gallery_images']
        self.assertEqual([photo['url'] for photo in photos],
                         [self.product.image_url, first.image.url, later.image.url])
        self.assertEqual(photos[1]['alt'], 'Side view')
        self.assertEqual(photos[2]['alt'], 'Jacket')

    def test_admin_rejects_invalid_main_and_gallery_uploads(self):
        self.login_admin()
        data = self.admin_data()
        data['main_image'] = SimpleUploadedFile('fake.png', b'not an image', content_type='image/png')
        data['additional_images-0-image'] = SimpleUploadedFile('bad.png', b'not an image', content_type='image/png')
        response = self.client.post(reverse('admin:store_product_add'), data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['adminform'].form.errors.get('main_image'))
        self.assertTrue(response.context['inline_admin_formsets'][0].formset.forms[0].errors.get('image'))
        self.assertFalse(Product.objects.filter(name='New jacket').exists())


class ProductDescriptionAndStockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name='Electronics', slug='electronics')
        cls.product = Product.objects.create(
            name='Headphones', description='Comfortable over-ear design.',
            price='50.00', category=category, stock=2,
        )

    def add_product(self):
        return self.client.post(reverse('add_cart', args=[self.product.pk]),
                                {'next': reverse('store')}, follow=True)

    def test_description_has_separate_page_linked_from_store_and_cart(self):
        detail_url = reverse('product_detail', args=[self.product.pk])
        response = self.client.get(reverse('store'))
        self.assertNotContains(response, self.product.description)
        self.assertContains(response, f'href="{detail_url}"')
        self.assertContains(response, 'View details')
        response = self.client.get(detail_url)
        self.assertContains(response, self.product.description)
        self.assertContains(response, self.product.name)
        self.assertContains(response, '$50.00')
        self.add_product()
        response = self.client.get(reverse('cart'))
        self.assertNotContains(response, self.product.description)
        self.assertContains(response, f'href="{detail_url}"')

    def test_detail_add_to_cart_stays_on_page_and_updates_stock(self):
        detail_url = reverse('product_detail', args=[self.product.pk])
        for stock in [1, 0]:
            response = self.client.post(reverse('add_cart', args=[self.product.pk]),
                                        {'next': detail_url}, follow=True)
            self.assertRedirects(response, detail_url)
            self.assertContains(response, f'Stock: {stock} available to add')
            self.assertContains(response, 'Product added to cart.')
        self.assertContains(response, 'Stock limit reached')
        self.assertContains(response, 'class="btn btn-primary" disabled')

    def test_missing_or_unavailable_product_returns_404(self):
        self.assertEqual(self.client.get(reverse('product_detail', args=[999999])).status_code, 404)
        self.product.is_available = False
        self.product.save(update_fields=['is_available'])
        self.assertEqual(self.client.get(reverse('product_detail', args=[self.product.pk])).status_code, 404)

    def test_detail_without_description(self):
        self.product.description = ''
        self.product.save(update_fields=['description'])
        response = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertContains(response, 'No description available yet.')

    def test_description_is_searchable(self):
        response = self.client.get(reverse('search'), {'keyword': 'OVER-EAR'})
        self.assertEqual(response.context['count'], 1)

    def test_stock_decreases_after_each_add_and_stops_at_zero(self):
        first = self.add_product()
        self.assertContains(first, 'Stock: 1 available to add')
        self.assertContains(first, 'In your cart: 1')
        second = self.add_product()
        self.assertContains(second, 'Stock: 0 available to add')
        self.assertContains(second, 'Stock limit reached')
        self.assertContains(second, 'class="btn btn-block btn-primary" disabled')
        third = self.add_product()
        self.assertContains(third, 'Not enough stock available')
        self.assertEqual(CartItem.objects.get(product=self.product).quantity, 2)
        cart = self.client.get(reverse('cart'))
        self.assertContains(cart, 'Stock: 0 available to add')

    def test_stock_increases_on_decrease_and_remove(self):
        self.add_product()
        self.add_product()
        response = self.client.post(reverse('remove_cart', args=[self.product.pk]), follow=True)
        self.assertContains(response, 'Stock: 1 available to add')
        self.client.post(reverse('remove_cart_item', args=[self.product.pk]))
        response = self.client.get(reverse('store'))
        self.assertContains(response, 'Stock: 2 available to add')
        self.assertNotContains(response, 'In your cart:')

    def test_remaining_stock_is_specific_to_current_cart(self):
        self.add_product()
        response = Client().get(reverse('store'))
        self.assertContains(response, 'Stock: 2 available to add')
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 2)

    def test_out_of_stock_cannot_be_added(self):
        self.product.stock = 0
        self.product.save(update_fields=['stock'])
        response = self.add_product()
        self.assertContains(response, 'Out of stock')
        self.assertFalse(CartItem.objects.filter(product=self.product).exists())


class ProductReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name='Test category', slug='test-category')
        cls.product = Product.objects.create(
            name='Review test product', price='25.00', category=cls.category,
        )
        cls.user = get_user_model().objects.create_user(username='reviewer', password='test-password-123')
        cls.other_user = get_user_model().objects.create_user(username='other-reviewer', password='test-password-123')

    def review_url(self):
        return reverse('submit_review', args=[self.product.pk])

    def test_product_page_shows_guest_message_and_no_reviews_state(self):
        response = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertContains(response, 'You must login first to submit a review.')
        self.assertContains(response, reverse('signin'))
        self.assertContains(response, 'No reviews for this product yet.')
        self.assertContains(response, 'No ratings yet')
        self.assertEqual(response.context['product'].average_rating, None)
        self.assertEqual(response.context['product'].review_count, 0)

    def test_authenticated_user_can_submit_review_and_ip_is_saved(self):
        self.client.force_login(self.user)
        response = self.client.post(self.review_url(), {
            'rating': '5', 'title': 'Excellent', 'review': 'Works exactly as described.',
        }, REMOTE_ADDR='203.0.113.9')
        self.assertRedirects(response, reverse('product_detail', args=[self.product.pk]))
        review = ReviewRating.objects.get(product=self.product)
        self.assertEqual(review.user, self.user)
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.ip, '203.0.113.9')
        self.assertEqual(review.title, 'Excellent')

    def test_repeat_submission_updates_the_existing_review(self):
        self.client.force_login(self.user)
        payload = {'rating': '3', 'title': 'First title', 'review': 'First review.'}
        self.client.post(self.review_url(), payload)
        payload.update({'rating': '4', 'title': 'Updated title', 'review': 'Updated review.'})
        response = self.client.post(self.review_url(), payload)
        self.assertRedirects(response, reverse('product_detail', args=[self.product.pk]))
        self.assertEqual(ReviewRating.objects.filter(product=self.product, user=self.user).count(), 1)
        review = ReviewRating.objects.get(product=self.product, user=self.user)
        self.assertEqual(review.title, 'Updated title')
        self.assertEqual(review.rating, 4)

    def test_invalid_rating_and_missing_required_fields_are_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(self.review_url(), {
            'rating': '6', 'title': '', 'review': 'x' * 501,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ReviewRating.objects.count(), 0)
        self.assertContains(response, 'Select a valid choice', status_code=400)
        self.assertContains(response, 'This field is required', status_code=400)
        self.assertContains(response, 'Ensure this value has at most 500 characters', status_code=400)

    def test_average_rating_and_review_count_appear_on_cards_and_detail(self):
        ReviewRating.objects.create(product=self.product, user=self.user, title='Good', review='Good.', rating=5, ip='127.0.0.1')
        ReviewRating.objects.create(product=self.product, user=self.other_user, title='Okay', review='Okay.', rating=4, ip='127.0.0.2')
        listing = self.client.get(reverse('store'))
        listed_product = next(product for product in listing.context['products'] if product.pk == self.product.pk)
        self.assertEqual(listed_product.average_rating, 4.5)
        self.assertEqual(listed_product.review_count, 2)
        self.assertContains(listing, '4.5/5')
        detail = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertEqual(detail.context['product'].average_rating, 4.5)
        self.assertContains(detail, '4.5/5')
        self.assertContains(detail, 'Good')
        self.assertContains(detail, 'other-reviewer')

    def test_guest_post_redirects_to_login_and_get_is_not_allowed(self):
        response = self.client.post(self.review_url(), {'rating': '5', 'title': 'Good', 'review': 'Good.'})
        self.assertRedirects(response, f"{reverse('signin')}?next={reverse('product_detail', args=[self.product.pk])}")
        self.assertEqual(ReviewRating.objects.count(), 0)
        self.assertEqual(self.client.get(self.review_url()).status_code, 405)

    def test_review_submission_requires_csrf(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        response = csrf_client.post(self.review_url(), {'rating': '5', 'title': 'Good', 'review': 'Good.'})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(ReviewRating.objects.count(), 0)

    def test_invalid_rating_cannot_pass_model_validation(self):
        review = ReviewRating(product=self.product, user=self.user, title='Bad', review='Bad.', rating=5.5, ip='127.0.0.1')
        with self.assertRaises(ValidationError):
            review.full_clean()

    def test_review_submission_keeps_existing_gallery_images(self):
        product = Product.objects.create(
            name='Apple watch', description='Black smartwatch with a digital display.',
            category=self.category, price='59.00', image='7.jpg',
        )
        detail_url = reverse('product_detail', args=[product.pk])
        before = self.client.get(detail_url)
        self.assertEqual(len(before.context['gallery_images']), 3)

        self.client.force_login(self.user)
        self.client.post(reverse('submit_review', args=[product.pk]), {
            'rating': '5', 'title': 'Looks good', 'review': 'The gallery should remain available.',
        })
        after = self.client.get(detail_url)
        self.assertEqual(len(after.context['gallery_images']), 3)
