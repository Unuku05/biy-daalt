from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from carts.models import CartItem
from store.models import Category, Product
from .models import Account

User = get_user_model()


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AccountTests(TestCase):
    def setUp(self):
        self.data = {
            'identifier': 'shopper@example.com',
            'password': 'Blue-forest-482!', 'repeat_password': 'Blue-forest-482!',
        }
        temporary_media = TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        settings = override_settings(MEDIA_ROOT=temporary_media.name)
        settings.enable()
        self.addCleanup(settings.disable)

    def create_user(self):
        return User.objects.create_user(username=self.data['identifier'], email=self.data['identifier'],
                                        password=self.data['password'], first_name='Test')

    def test_registration_creates_user_and_profile_with_hashed_password(self):
        response = self.client.post(reverse('register'), self.data, follow=True)
        self.assertRedirects(response, reverse('signin'))
        self.assertContains(response, 'Registration successful')
        user = User.objects.get(email=self.data['identifier'])
        self.assertNotEqual(user.password, self.data['password'])
        self.assertTrue(user.check_password(self.data['password']))
        self.assertIsNone(user.account.phone_number)
        self.assertEqual(user.first_name, '')
        self.assertFalse(user.account.pro_image)

    def test_profile_photo_upload_and_header(self):
        self.client.force_login(self.create_user())
        buffer = BytesIO()
        Image.new('RGB', (10, 10), 'blue').save(buffer, format='PNG')
        response = self.client.post(reverse('profile'), {
            'first_name': 'Test', 'last_name': 'Shopper', 'email': self.data['identifier'],
            'phone_number': '9911 2233',
            'pro_image': SimpleUploadedFile('avatar.png', buffer.getvalue(), content_type='image/png'),
        }, follow=True)
        self.assertRedirects(response, reverse('profile'))
        account = Account.objects.get()
        self.assertEqual(account.phone_number, '99112233')
        self.assertTrue(account.pro_image.storage.exists(account.pro_image.name))
        response = self.client.get(reverse('store'))
        self.assertContains(response, account.pro_image.url)
        self.assertContains(response, 'Welcome Test!')
        self.assertContains(response, 'Logout')

    def test_password_mismatch_creates_no_user(self):
        self.data['repeat_password'] = 'Different-password-482!'
        response = self.client.post(reverse('register'), self.data)
        self.assertContains(response, 'Passwords do not match.')
        self.assertFalse(User.objects.exists())
        self.assertFalse(Account.objects.exists())

    def test_weak_password_is_rejected(self):
        self.data['password'] = self.data['repeat_password'] = '123'
        response = self.client.post(reverse('register'), self.data)
        self.assertTrue(response.context['form'].errors.get('password'))
        self.assertFalse(User.objects.exists())

    def test_email_is_normalized_and_duplicates_rejected(self):
        self.data['identifier'] = 'Shopper@Example.COM'
        self.client.post(reverse('register'), self.data)
        self.assertEqual(User.objects.get().email, 'shopper@example.com')
        response = self.client.post(reverse('register'), self.data)
        self.assertContains(response, 'An account with this email already exists.')
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_phone_does_not_create_partial_user(self):
        for phone in ['', '-1', '0', 'abc', '123', '1' * 16]:
            with self.subTest(phone=phone):
                self.data['identifier'] = phone
                response = self.client.post(reverse('register'), self.data)
                self.assertTrue(response.context['form'].errors.get('identifier'))
                self.assertFalse(User.objects.exists())

    def test_invalid_photo_rejected(self):
        self.client.force_login(self.create_user())
        response = self.client.post(reverse('profile'), {
            'email': self.data['identifier'],
            'pro_image': SimpleUploadedFile('fake.png', b'not an image', content_type='image/png'),
        })
        self.assertTrue(response.context['account_form'].errors.get('pro_image'))
        self.assertFalse(Account.objects.get().pro_image)

    def test_signin_accepts_email_without_case_sensitivity(self):
        self.create_user()
        response = self.client.post(reverse('signin'), {
            'username': 'SHOPPER@EXAMPLE.COM', 'password': self.data['password'],
        }, follow=True)
        self.assertRedirects(response, reverse('profile'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertContains(response, 'Welcome Test!')

    def test_signin_accepts_existing_username_without_account_profile(self):
        User.objects.create_user(username='legacyadmin', password=self.data['password'])
        response = self.client.post(reverse('signin'), {
            'username': 'legacyadmin', 'password': self.data['password'],
        }, follow=True)
        self.assertContains(response, 'Welcome legacyadmin!')

    def test_incorrect_password_and_inactive_user_cannot_signin(self):
        user = self.create_user()
        response = self.client.post(reverse('signin'), {'username': user.email, 'password': 'wrong'})
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)
        user.is_active = False
        user.save(update_fields=['is_active'])
        response = self.client.post(reverse('signin'), {
            'username': user.email, 'password': self.data['password'],
        })
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_signin_preserves_guest_cart_and_stock_counter(self):
        self.create_user()
        category = Category.objects.create(name='Clothes', slug='clothes')
        product = Product.objects.create(name='Shirt', price='10', stock=2, category=category)
        self.client.post(reverse('add_cart', args=[product.pk]))
        old_session = self.client.session.session_key
        response = self.client.post(reverse('signin'), {
            'username': self.data['identifier'], 'password': self.data['password'], 'next': reverse('store'),
        }, follow=True)
        self.assertContains(response, 'Stock: 1 available to add')
        item = CartItem.objects.get(product=product)
        self.assertNotEqual(old_session, self.client.session.session_key)
        self.assertEqual(item.cart.cart_id, self.client.session.session_key)

    def test_signin_allows_local_next_and_rejects_external_redirect(self):
        self.create_user()
        for next_url, expected in [('/cart/', '/cart/'), ('https://example.com/', reverse('profile')),
                                   ('//example.com/', reverse('profile'))]:
            with self.subTest(next_url=next_url):
                client = Client()
                response = client.post(reverse('signin'), {
                    'username': self.data['identifier'], 'password': self.data['password'], 'next': next_url,
                })
                self.assertRedirects(response, expected)

    def test_logout_requires_post_and_clears_authentication(self):
        self.client.force_login(self.create_user())
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        response = self.client.post(reverse('logout'), follow=True)
        self.assertRedirects(response, reverse('store'))
        self.assertContains(response, 'Welcome guest!')
        self.assertContains(response, 'You have been signed out.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_forms_and_logout_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        for name in ['signin', 'register', 'logout', 'profile']:
            self.assertEqual(client.post(reverse(name), {}).status_code, 403)

    def test_signed_in_users_redirect_from_signin_and_registration(self):
        self.client.force_login(self.create_user())
        for name in ['signin', 'register']:
            self.assertRedirects(self.client.get(reverse(name)), reverse('store'))

    def test_guest_header_has_working_auth_links(self):
        response = self.client.get(reverse('store'))
        self.assertContains(response, f'href="{reverse("signin")}"')
        self.assertContains(response, f'href="{reverse("register")}"')

    def test_registration_supports_formatted_phone_login(self):
        self.data['identifier'] = '+976 9911-2233'
        response = self.client.post(reverse('register'), self.data, follow=True)
        self.assertRedirects(response, reverse('signin'))
        user = User.objects.get()
        self.assertEqual(user.email, '')
        self.assertEqual(user.account.phone_number, '97699112233')
        self.assertTrue(user.check_password(self.data['password']))
        response = self.client.post(reverse('signin'), {
            'username': '+976 (9911) 2233', 'password': self.data['password'],
        }, follow=True)
        self.assertRedirects(response, reverse('profile'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertContains(response, 'My profile')

    def test_duplicate_phone_registration_is_rejected(self):
        self.data['identifier'] = '9911 2233'
        self.client.post(reverse('register'), self.data)
        self.data['identifier'] = '9911-2233'
        response = self.client.post(reverse('register'), self.data)
        self.assertContains(response, 'An account with this phone number already exists.')
        self.assertEqual(User.objects.count(), 1)

    def test_existing_account_can_signin_by_phone(self):
        user = self.create_user()
        Account.objects.create(user=user, phone_number='99112233')
        response = self.client.post(reverse('signin'), {
            'username': '9911-2233', 'password': self.data['password'],
        }, follow=True)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertEqual(response.wsgi_request.user.pk, user.pk)

    def test_phone_login_still_requires_correct_password(self):
        Account.objects.create(user=self.create_user(), phone_number='99112233')
        response = self.client.post(reverse('signin'), {'username': '99112233', 'password': 'wrong'})
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_registration_uses_one_contact_field_and_password_confirmation(self):
        response = self.client.get(reverse('register'))
        for field in ['identifier', 'password', 'repeat_password']:
            self.assertContains(response, f'name="{field}"')
        for field in ['register_method', 'first_name', 'last_name', 'email', 'phone_number', 'pro_image']:
            self.assertNotContains(response, f'name="{field}"')
        self.assertContains(response, 'Confirm password')

    def test_registration_requires_contact_and_password_confirmation(self):
        for field in ['identifier', 'password', 'repeat_password']:
            with self.subTest(field=field):
                response = self.client.post(reverse('register'), {**self.data, field: ''})
                self.assertTrue(response.context['form'].errors.get(field))
                self.assertFalse(User.objects.exists())

    def test_email_signup_can_signin_and_complete_profile(self):
        self.client.post(reverse('register'), self.data)
        response = self.client.post(reverse('signin'), {
            'username': self.data['identifier'], 'password': self.data['password'],
        }, follow=True)
        self.assertRedirects(response, reverse('profile'))
        response = self.client.post(reverse('profile'), {
            'first_name': 'Alice', 'last_name': 'Shopper',
            'email': self.data['identifier'], 'phone_number': '99112233',
        }, follow=True)
        self.assertContains(response, 'Your profile has been updated.')
        user = User.objects.get()
        self.assertEqual(user.first_name, 'Alice')
        self.assertEqual(user.account.phone_number, '99112233')

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse('profile'))
        self.assertRedirects(response, reverse('signin') + '?next=' + reverse('profile'))

    def test_profile_adds_second_contact_and_both_can_signin(self):
        user = User.objects.create_user(username='phone-user', password=self.data['password'])
        Account.objects.create(user=user, phone_number='0011223344')
        self.client.force_login(user)
        response = self.client.post(reverse('profile'), {
            'first_name': 'Alice', 'last_name': 'Shopper',
            'email': 'alice@example.com', 'phone_number': '0011 223344',
        }, follow=True)
        self.assertContains(response, 'Your profile has been updated.')
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Alice')
        self.assertEqual(user.account.phone_number, '0011223344')
        for contact in ['ALICE@example.com', '0011223344']:
            client = Client()
            response = client.post(reverse('signin'), {
                'username': contact, 'password': self.data['password'],
            }, follow=True)
            self.assertEqual(response.wsgi_request.user.pk, user.pk)

    def test_profile_cannot_remove_last_contact(self):
        user = self.create_user()
        self.client.force_login(user)
        response = self.client.post(reverse('profile'), {
            'first_name': 'Should not save', 'email': '', 'phone_number': '',
        })
        self.assertContains(response, 'Keep at least one email address or phone number')
        user.refresh_from_db()
        self.assertEqual(user.email, self.data['identifier'])
        self.assertEqual(user.first_name, 'Test')

    def test_profile_rejects_other_users_email_and_phone(self):
        user = self.create_user()
        other = User.objects.create_user(username='other', email='other@example.com', password='Another-strong-928!')
        Account.objects.create(user=other, phone_number='88112233')
        self.client.force_login(user)
        response = self.client.post(reverse('profile'), {
            'email': 'OTHER@example.com', 'phone_number': '8811 2233',
        })
        self.assertTrue(response.context['form'].errors.get('email'))
        self.assertTrue(response.context['account_form'].errors.get('phone_number'))
        user.refresh_from_db()
        self.assertEqual(user.email, self.data['identifier'])
        self.assertIsNone(user.account.phone_number)

    def test_changing_email_disables_old_email_and_keeps_session(self):
        user = self.create_user()
        self.client.force_login(user)
        response = self.client.post(reverse('profile'), {
            'email': 'new@example.com', 'phone_number': '',
        }, follow=True)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        for contact, succeeds in [('new@example.com', True), (self.data['identifier'], False)]:
            client = Client()
            response = client.post(reverse('signin'), {
                'username': contact, 'password': self.data['password'],
            }, follow=True)
            self.assertEqual(response.wsgi_request.user.is_authenticated, succeeds)
