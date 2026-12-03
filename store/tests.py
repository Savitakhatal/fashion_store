from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import (
	Address, Cart, Category, ContactMessage, NewsletterSubscriber, Order,
	OrderItem, Product, Profile, Review, Wishlist,
)


class AccountFeatureTests(TestCase):
	def setUp(self):
		self.password = 'Savira-Original-Password!9284'
		self.user = User.objects.create_user(
			username='account-owner',
			email='owner@example.com',
			password=self.password,
			first_name='Asha',
			last_name='Rao',
		)
		self.client.force_login(self.user)

	def test_profile_page_uses_authenticated_user_data(self):
		response = self.client.get(reverse('account_profile'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Asha Rao')
		self.assertContains(response, 'owner@example.com')
		self.assertTrue(Profile.objects.filter(user=self.user).exists())

	def test_profile_update_persists_user_and_profile_fields(self):
		response = self.client.post(reverse('edit_profile'), {
			'first_name': 'Mira',
			'last_name': 'Shah',
			'email': 'mira@example.com',
			'phone': '+91 98765 43210',
		})
		self.assertRedirects(response, reverse('account_profile'))
		self.user.refresh_from_db()
		self.assertEqual(self.user.get_full_name(), 'Mira Shah')
		self.assertEqual(self.user.email, 'mira@example.com')
		self.assertEqual(self.user.profile.phone, '+91 98765 43210')

	def test_duplicate_email_is_rejected(self):
		User.objects.create_user('another-user', email='taken@example.com', password='Password-987!')
		response = self.client.post(reverse('edit_profile'), {
			'first_name': 'Asha',
			'last_name': 'Rao',
			'email': 'TAKEN@example.com',
			'phone': '',
		})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'already exists')
		self.user.refresh_from_db()
		self.assertEqual(self.user.email, 'owner@example.com')

	def test_invalid_profile_image_is_rejected(self):
		response = self.client.post(reverse('edit_profile'), {
			'first_name': 'Asha',
			'last_name': 'Rao',
			'email': 'owner@example.com',
			'phone': '',
			'photo': SimpleUploadedFile(
				'not-an-image.png', b'not an image', content_type='image/png',
			),
		})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Upload a valid image')
		self.assertFalse(self.user.profile.photo)

	def test_password_change_preserves_authenticated_session(self):
		new_password = 'Savira-New-Unique-Password!4829'
		response = self.client.post(reverse('change_password'), {
			'old_password': self.password,
			'new_password1': new_password,
			'new_password2': new_password,
		})
		self.assertRedirects(response, reverse('account_profile'))
		self.user.refresh_from_db()
		self.assertTrue(self.user.check_password(new_password))
		self.assertEqual(self.client.get(reverse('account_profile')).status_code, 200)

	def test_user_cannot_view_another_users_order(self):
		other = User.objects.create_user('other-user', password='Other-Password-987!')
		product = Product.objects.create(
			name='Test garment', description='Test product', price=100,
			category='women', image='products/test.jpg',
		)
		order = Order.objects.create(
			user=other, total_price=100, payment_method='Card',
		)
		order.products.add(product)
		response = self.client.get(reverse('account_order_detail', args=[order.pk]))
		self.assertEqual(response.status_code, 404)
		self.assertNotContains(self.client.get(reverse('account_orders')), 'Test garment')

	def test_incorrect_password_does_not_deactivate_account(self):
		response = self.client.post(reverse('delete_account'), {
			'password': 'incorrect-password',
			'confirm_deletion': 'on',
		})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'password is incorrect')
		self.user.refresh_from_db()
		self.assertTrue(self.user.is_active)

	def test_confirmed_deactivation_anonymizes_user_and_retains_orders(self):
		address = Address.objects.create(
			user=self.user,
			full_name='Asha Rao',
			address_line1='12 Market Road',
			city='Mumbai',
			state='Maharashtra',
			zip_code='400001',
			phone='9876543210',
		)
		order = Order.objects.create(
			user=self.user,
			address=address,
			total_price=450,
			payment_method='Card',
		)
		response = self.client.post(reverse('delete_account'), {
			'password': self.password,
			'confirm_deletion': 'on',
		})
		self.assertRedirects(response, reverse('home'))
		self.user.refresh_from_db()
		order.refresh_from_db()
		self.assertFalse(self.user.is_active)
		self.assertFalse(self.user.has_usable_password())
		self.assertEqual(self.user.email, f'deactivated-{self.user.pk}@invalid.local')
		self.assertEqual(order.user_id, self.user.pk)
		self.assertIsNone(order.address_id)
		self.assertFalse(Address.objects.filter(user=self.user).exists())
		self.assertNotIn('_auth_user_id', self.client.session)

	def test_account_pages_require_login(self):
		self.client.logout()
		response = self.client.get(reverse('account_profile'))
		self.assertRedirects(
			response,
			f'{reverse("login_view")}?next={reverse("account_profile")}',
		)

	def test_shopping_routes_require_login_but_home_stays_public(self):
		product = Product.objects.create(
			name='Protected garment', description='Test product', price=100,
			category='women', image='products/protected-test.jpg',
		)
		self.client.logout()
		self.assertEqual(self.client.get(reverse('home')).status_code, 200)
		protected_routes = [
			('category', ['women']),
			('product_detail', [product.pk]),
			('cart_view', []),
			('checkout', []),
			('buy_now', [product.pk]),
			('account_profile', []),
			('account_orders', []),
			('account_addresses', []),
			('change_password', []),
			('delete_account', []),
		]
		for route_name, args in protected_routes:
			with self.subTest(route=route_name):
				response = self.client.get(reverse(route_name, args=args))
				self.assertRedirects(
					response,
					f'{reverse("login_view")}?next={reverse(route_name, args=args)}',
					fetch_redirect_response=False,
				)

	def test_ajax_cart_add_updates_quantity_and_count(self):
		product = Product.objects.create(
			name='Cart garment', description='Test product', price=100,
			category='women', image='products/cart-test.jpg',
		)
		first = self.client.post(
			reverse('add_to_cart', args=[product.pk]),
			{'quantity': '3'},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(first.status_code, 200)
		self.assertTrue(first.json()['success'])
		self.assertEqual(first.json()['cart_count'], 3)
		self.assertIn('added to your cart successfully', first.json()['message'])

		second = self.client.post(
			reverse('add_to_cart', args=[product.pk]),
			{'quantity': '2'},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(second.status_code, 200)
		self.assertEqual(second.json()['cart_count'], 5)
		self.assertEqual(second.json()['message'], 'Cart quantity updated successfully.')
		self.assertEqual(Cart.objects.get(user=self.user, product=product).quantity, 5)

	def test_signup_template_field_names_create_validated_user_and_profile(self):
		self.client.logout()
		response = self.client.post(reverse('signup_view'), {
			'username': 'template-customer',
			'email': 'template@example.com',
			'full_name': 'Riya Mehta',
			'password1': 'Template-Signup!9284',
			'password2': 'Template-Signup!9284',
		})
		self.assertRedirects(response, reverse('home'))
		user = User.objects.get(username='template-customer')
		self.assertEqual(user.get_full_name(), 'Riya Mehta')
		self.assertTrue(user.check_password('Template-Signup!9284'))
		self.assertTrue(Profile.objects.filter(user=user).exists())

	def test_login_returns_user_to_requested_account_page(self):
		self.client.logout()
		response = self.client.post(reverse('login_view'), {
			'username': self.user.username,
			'password': self.password,
			'next': reverse('account_orders'),
		})
		self.assertRedirects(response, reverse('account_orders'))

	def test_checkout_creates_order_for_account_order_history(self):
		product = Product.objects.create(
			name='Checkout garment', description='Test product', price=125,
			category='women', image='products/checkout-test.jpg',
		)
		Cart.objects.create(user=self.user, product=product, quantity=2)
		response = self.client.post(reverse('checkout'), {
			'name': 'Asha Rao',
			'phone': '9876543210',
			'pincode': '400001',
			'address': '12 Market Road',
			'city': 'Mumbai',
			'state': 'Maharashtra',
			'payment_method': 'cod',
		})
		self.assertRedirects(response, reverse('order_success'))
		order = Order.objects.get(user=self.user)
		self.assertEqual(order.total_price, 250)
		self.assertEqual(order.payment_method, 'Cash on Delivery')
		self.assertEqual(OrderItem.objects.get(order=order).quantity, 2)
		self.assertEqual(order.address.city, 'Mumbai')
		self.assertFalse(Cart.objects.filter(user=self.user).exists())

	def test_buy_now_preserves_selected_quantity(self):
		product = Product.objects.create(
			name='Quick purchase garment', description='Test product', price=75,
			category='women', image='products/quick-purchase-test.jpg',
		)
		response = self.client.post(
			reverse('buy_now', args=[product.pk]),
			{'quantity': '4'},
		)
		self.assertRedirects(response, reverse('checkout'))
		self.assertEqual(
			Cart.objects.get(user=self.user, product=product).quantity,
			4,
		)

	def test_account_sections_render(self):
		self.client.get(reverse('account_profile'))
		for route_name in (
			'edit_profile', 'account_orders', 'account_addresses',
			'change_password', 'delete_account',
		):
			with self.subTest(route=route_name):
				self.assertEqual(self.client.get(reverse(route_name)).status_code, 200)

	def test_storefront_product_category_and_cart_pages_still_render(self):
		product = Product.objects.create(
			name='Storefront garment', description='A test item', price=80,
			category='women', image='products/storefront-test.jpg',
		)
		Cart.objects.create(user=self.user, product=product, quantity=1)
		self.assertEqual(self.client.get(reverse('home')).status_code, 200)
		category_response = self.client.get(reverse('category', args=['women']))
		self.assertEqual(category_response.status_code, 200)
		self.assertContains(category_response, 'data-ajax-cart')
		self.assertContains(category_response, 'data-savira-feedback')
		self.assertEqual(self.client.get(reverse('product_detail', args=[product.pk])).status_code, 200)
		self.assertEqual(self.client.get(reverse('cart_view')).status_code, 200)

	def test_category_filters_and_sorting_use_the_displayed_fields(self):
		first = Product.objects.create(
			name='Linen shirt', description='Lightweight', price=150,
			category='women', image='products/linen-shirt.jpg',
		)
		second = Product.objects.create(
			name='Cotton shirt', description='Soft weave', price=90,
			category='women', image='products/cotton-shirt.jpg',
		)
		response = self.client.get(reverse('category', args=['women']), {
			'q': 'shirt',
			'min_price': '100',
			'max_price': '200',
			'sort': 'price-asc',
		})
		self.assertEqual(response.status_code, 200)
		self.assertEqual(list(response.context['products']), [first])
		self.assertContains(response, 'name="min_price"')
		self.assertContains(response, 'name="max_price"')
		self.assertContains(response, 'name="sort"')
		self.assertNotContains(response, second.name)

	def test_cart_quantity_can_be_updated_and_totals_are_rendered(self):
		product = Product.objects.create(
			name='Cart quantity garment', description='A test item', price=80,
			category='women', image='products/cart-quantity.jpg',
		)
		item = Cart.objects.create(user=self.user, product=product, quantity=2)
		response = self.client.get(reverse('cart_view'))
		self.assertContains(response, '₹160.00')
		update_response = self.client.post(
			reverse('update_cart_quantity', args=[item.pk]),
			{'quantity': '4'},
		)
		self.assertRedirects(update_response, reverse('cart_view'))
		item.refresh_from_db()
		self.assertEqual(item.quantity, 4)
		self.assertContains(self.client.get(reverse('cart_view')), '₹320.00')

	def test_newsletter_signup_saves_normalized_email_and_is_idempotent(self):
		for _ in range(2):
			response = self.client.post(reverse('newsletter_signup'), {
				'email': '  STYLE@example.com ',
				'consent': 'on',
			})
			self.assertRedirects(response, f'{reverse("home")}#newsletter')
		self.assertEqual(NewsletterSubscriber.objects.count(), 1)
		self.assertEqual(NewsletterSubscriber.objects.get().email, 'style@example.com')

	def test_newsletter_signup_requires_valid_email_and_consent(self):
		response = self.client.post(reverse('newsletter_signup'), {
			'email': 'not-an-email',
		})
		self.assertRedirects(response, f'{reverse("home")}#newsletter')
		self.assertFalse(NewsletterSubscriber.objects.exists())

	def test_homepage_shows_categories_and_keeps_catalog_search(self):
		matching_product = Product.objects.create(
			name='Linen everyday shirt', description='A light layer', price=1250,
			category='men', image='products/linen-shirt.jpg',
		)
		other_product = Product.objects.create(
			name='Cotton day dress', description='A soft staple', price=1750,
			category='women', image='products/cotton-dress.jpg',
		)

		response = self.client.get(reverse('home'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Shop by Category')
		self.assertContains(response, 'data-carousel')
		self.assertNotContains(response, 'TRENDING PICKS')
		self.assertNotContains(response, 'id="trending"')
		self.assertNotContains(response, 'Add to bag')
		self.assertNotContains(response, '₹1250.00')

		search_response = self.client.get(reverse('home'), {'q': 'linen'})
		self.assertContains(search_response, matching_product.name)
		self.assertContains(search_response, '₹1250.00')
		self.assertContains(search_response, '/media/products/linen-shirt.jpg')
		self.assertNotContains(search_response, other_product.name)

	def test_homepage_header_shows_auth_links_and_accurate_cart_quantity(self):
		product = Product.objects.create(
			name='Cart badge garment', description='Test product', price=90,
			category='kids', image='products/cart-badge.jpg',
		)
		Cart.objects.create(user=self.user, product=product, quantity=4)
		response = self.client.get(reverse('home'))
		self.assertContains(response, '<span class="savira-cart-count" data-cart-count>4</span>', html=True)
		self.assertContains(response, 'My profile')

		self.client.logout()
		logged_out_response = self.client.get(reverse('home'))
		self.assertContains(logged_out_response, 'Log in')
		self.assertContains(logged_out_response, 'Sign up')
		self.assertContains(logged_out_response, '<span class="savira-cart-count" data-cart-count hidden>0</span>', html=True)

	def test_search_suggestions_and_all_products_category_use_catalog(self):
		matching_product = Product.objects.create(
			name='Everyday linen shirt', description='A light layer', price=1250,
			category='men', image='products/suggestion-shirt.jpg',
		)
		other_product = Product.objects.create(
			name='Cotton day dress', description='A soft staple', price=1750,
			category='women', image='products/suggestion-dress.jpg',
		)

		suggestions = self.client.get(reverse('search_suggestions'), {'q': 'linen'})
		self.assertEqual(suggestions.status_code, 200)
		self.assertEqual(suggestions.json()['results'], [{
			'name': matching_product.name,
			'category': 'Men',
			'price': '1250.00',
			'url': reverse('product_detail', args=[matching_product.pk]),
		}])
		self.assertNotContains(suggestions, other_product.name)
		self.assertEqual(self.client.get(reverse('search_suggestions'), {'q': 'x'}).json()['results'], [])

		all_products = self.client.get(reverse('category', args=['all']))
		self.assertContains(all_products, matching_product.name)
		self.assertContains(all_products, other_product.name)

	def test_logged_out_ajax_add_to_cart_preserves_homepage_destination(self):
		product = Product.objects.create(
			name='Protected homepage garment', description='A test item', price=120,
			category='women', image='products/protected-homepage.jpg',
		)
		self.client.logout()
		response = self.client.post(
			reverse('add_to_cart', args=[product.pk]),
			{'next': '/?q=linen'},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(response.status_code, 401)
		self.assertTrue(response.json()['login_required'])
		self.assertEqual(
			response.json()['login_url'],
			f'{reverse("login_view")}?next=%2F%3Fq%3Dlinen',
		)
		self.assertFalse(Cart.objects.filter(user=self.user, product=product).exists())

	def test_remove_cart_shows_success_message_once(self):
		product = Product.objects.create(
			name='Removed garment', description='Test product', price=80,
			category='women', image='products/removed-test.jpg',
		)
		cart_item = Cart.objects.create(user=self.user, product=product, quantity=1)
		response = self.client.post(
			reverse('remove_from_cart', args=[cart_item.pk]),
			follow=True,
		)
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.redirect_chain[-1][0], reverse('cart_view'))
		self.assertContains(response, 'Removed garment removed from your cart successfully!')
		self.assertFalse(Cart.objects.filter(pk=cart_item.pk).exists())
		self.assertNotContains(self.client.get(reverse('cart_view')), 'Removed garment removed from your cart successfully!')

	def test_login_logout_and_signup_flows_still_work(self):
		self.client.logout()
		login_response = self.client.post(reverse('login_view'), {
			'username': self.user.username,
			'password': self.password,
		})
		self.assertRedirects(login_response, reverse('home'))
		logout_response = self.client.post(reverse('logout_view'))
		self.assertRedirects(logout_response, reverse('home'))

		signup_response = self.client.post(reverse('signup_view'), {
			'username': 'new-customer',
			'email': 'new-customer@example.com',
			'password': 'Signup-Password!9284',
			'confirm_password': 'Signup-Password!9284',
		})
		self.assertRedirects(signup_response, reverse('home'))
		self.assertTrue(User.objects.filter(username='new-customer').exists())


class WishlistFeatureTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(
			username='wishlist-owner',
			password='Wishlist-Password!9284',
		)
		self.product = Product.objects.create(
			name='Wishlist garment',
			description='A saved SAVIRA piece',
			price=1250,
			category='women',
			image='products/wishlist-test.jpg',
		)

	def test_guest_wishlist_action_redirects_to_login_and_returns_to_page(self):
		response = self.client.post(
			reverse('toggle_wishlist', args=[self.product.pk]),
			{'next': reverse('home')},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(response.status_code, 401)
		self.assertTrue(response.json()['login_required'])
		self.assertIn('next=%2F', response.json()['login_url'])
		self.assertFalse(Wishlist.objects.exists())

	def test_guest_wishlist_page_redirects_to_login_then_back_to_wishlist(self):
		response = self.client.get(reverse('wishlist_view'))
		self.assertEqual(response.status_code, 302)
		self.assertIn(reverse('login_view'), response.url)
		self.assertIn('next=%2Fwishlist%2F', response.url)

	def test_ajax_toggle_adds_then_removes_wishlist_item_and_updates_count(self):
		self.client.force_login(self.user)
		toggle_url = reverse('toggle_wishlist', args=[self.product.pk])
		add_response = self.client.post(
			toggle_url,
			{'next': reverse('home')},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(add_response.status_code, 200)
		self.assertTrue(add_response.json()['is_wishlisted'])
		self.assertEqual(add_response.json()['message'], 'Product added to wishlist successfully!')
		self.assertEqual(add_response.json()['wishlist_count'], 1)
		self.assertEqual(Wishlist.objects.filter(user=self.user, product=self.product).count(), 1)

		remove_response = self.client.post(
			toggle_url,
			{'next': reverse('home')},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(remove_response.status_code, 200)
		self.assertFalse(remove_response.json()['is_wishlisted'])
		self.assertEqual(remove_response.json()['message'], 'Product removed from wishlist!')
		self.assertEqual(remove_response.json()['wishlist_count'], 0)
		self.assertFalse(Wishlist.objects.filter(user=self.user, product=self.product).exists())

	def test_wishlist_is_private_persistent_and_available_in_navigation(self):
		Wishlist.objects.create(user=self.user, product=self.product)
		self.client.force_login(self.user)
		response = self.client.get(reverse('wishlist_view'))
		self.assertContains(response, self.product.name)
		self.assertContains(response, '₹1250.00')
		self.assertContains(response, 'Add to bag')
		self.assertContains(response, 'data-wishlist-count>1')

		self.client.logout()
		self.assertTrue(self.client.login(
			username='wishlist-owner',
			password='Wishlist-Password!9284',
		))
		persisted_response = self.client.get(reverse('wishlist_view'))
		self.assertContains(persisted_response, self.product.name)

		other_user = User.objects.create_user(
			username='another-wishlist-owner',
			password='Wishlist-Password!9284',
		)
		self.client.force_login(other_user)
		other_response = self.client.get(reverse('wishlist_view'))
		self.assertNotContains(other_response, self.product.name)
		self.assertContains(other_response, 'Your Wishlist is Empty')

	def test_wishlist_page_shows_count_discount_and_dedicated_card_actions(self):
		self.product.original_price = 1500
		self.product.save(update_fields=['original_price'])
		Wishlist.objects.create(user=self.user, product=self.product)
		self.client.force_login(self.user)

		response = self.client.get(reverse('wishlist_view'))

		self.assertContains(response, 'data-wishlist-page-count>1</span>')
		self.assertContains(response, '17% off')
		self.assertContains(response, '₹1500.00')
		self.assertContains(response, 'Remove Wishlist garment from wishlist')
		self.assertContains(response, 'Add to bag')
		self.assertContains(response, 'data-wishlist-remove')
		self.assertContains(response, 'css/wishlist.css')

	def test_remove_only_endpoint_is_idempotent(self):
		self.client.force_login(self.user)
		response = self.client.post(
			reverse('toggle_wishlist', args=[self.product.pk]),
			{'mode': 'remove'},
			HTTP_X_REQUESTED_WITH='XMLHttpRequest',
			HTTP_ACCEPT='application/json',
		)
		self.assertEqual(response.status_code, 200)
		self.assertFalse(response.json()['is_wishlisted'])
		self.assertFalse(Wishlist.objects.exists())

	def test_product_cards_and_detail_render_saved_heart_state(self):
		self.client.force_login(self.user)
		self.product.original_price = 1500
		self.product.save(update_fields=['original_price'])
		Wishlist.objects.create(user=self.user, product=self.product)
		category_response = self.client.get(reverse('category', args=['women']))
		self.assertContains(category_response, 'data-product-name="Wishlist garment"')
		self.assertContains(category_response, 'aria-pressed="true"')
		self.assertContains(category_response, 'data-wishlist-count>1')

		detail_response = self.client.get(
			reverse('product_detail', args=[self.product.pk]),
		)
		self.assertContains(detail_response, 'Saved to wishlist')
		self.assertContains(detail_response, 'aria-pressed="true"')

	def test_add_to_cart_from_wishlist_keeps_saved_product(self):
		self.client.force_login(self.user)
		Wishlist.objects.create(user=self.user, product=self.product)
		response = self.client.post(
			reverse('add_to_cart', args=[self.product.pk]),
			{'next': reverse('wishlist_view')},
		)
		self.assertRedirects(response, reverse('wishlist_view'))
		self.assertTrue(Wishlist.objects.filter(user=self.user, product=self.product).exists())
		self.assertTrue(Cart.objects.filter(user=self.user, product=self.product).exists())

	def test_product_discounts_use_original_price_and_never_invent_savings(self):
		self.product.original_price = 1500
		self.product.save(update_fields=['original_price'])
		self.assertEqual(self.product.discount_percentage, 17)
		self.product.original_price = 1250
		self.product.save(update_fields=['original_price'])
		self.assertEqual(self.product.discount_percentage, 0)
		self.product.original_price = None
		self.product.save(update_fields=['original_price'])
		self.assertEqual(self.product.discount_percentage, 0)


class ContactPageTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(
			username='contact-shopper',
			email='shopper@example.com',
			password='Contact-Password!9284',
			first_name='Kavya',
			last_name='Desai',
		)
		Profile.objects.create(user=self.user, phone='+91 98765 43210')

	def test_contact_page_is_public_and_renders_all_required_sections(self):
		response = self.client.get(reverse('contact'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Get in Touch With Savira')
		self.assertContains(response, "We're here to help! Have a question, suggestion, or need assistance with your order?")
		self.assertContains(response, 'savitakhatl96@gmail.com')
		self.assertContains(response, 'mailto:savitakhatl96@gmail.com')
		self.assertContains(response, '+91 9175018820')
		self.assertContains(response, 'tel:+919175018820')
		self.assertContains(response, 'Maharashtra, India')
		self.assertContains(response, 'Quick Customer Support')
		self.assertContains(response, 'Secure Shopping Experience')
		self.assertContains(response, 'Easy Order Assistance')
		self.assertContains(response, 'How can I track my order?')
		self.assertContains(response, 'How can I return a product?')
		self.assertContains(response, 'How long does delivery take?')
		self.assertContains(response, 'How can I contact customer support?')
		self.assertContains(response, 'Submit Message')
		self.assertContains(response, 'css/contact.css')
		self.assertContains(response, 'js/contact.js')

	def test_authenticated_user_prefills_contact_details(self):
		self.client.force_login(self.user)
		response = self.client.get(reverse('contact'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'value="Kavya Desai"')
		self.assertContains(response, 'value="shopper@example.com"')
		self.assertContains(response, 'value="+91 98765 43210"')

	def test_valid_contact_submission_saves_to_database_clears_form_and_shows_success(self):
		response = self.client.post(
			reverse('contact'),
			{
				'full_name': 'Rohan Patil',
				'email': '  ROHAN@Example.com ',
				'phone': '+91 98765 43210',
				'subject': 'order_inquiry',
				'order_id': 'SAV-1042',
				'message': 'Please share an update on the dispatch status of my order.',
			},
			follow=True,
		)
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.redirect_chain[-1][0], f'{reverse("contact")}#contact-form-section')
		self.assertContains(response, 'Message Sent Successfully')
		self.assertNotContains(response, 'value="Rohan Patil"')

		saved = ContactMessage.objects.get()
		self.assertEqual(saved.full_name, 'Rohan Patil')
		self.assertEqual(saved.email, 'rohan@example.com')
		self.assertEqual(saved.phone, '+91 98765 43210')
		self.assertEqual(saved.subject, 'order_inquiry')
		self.assertEqual(saved.order_id, 'SAV-1042')
		self.assertIsNone(saved.user)

		next_get = self.client.get(reverse('contact'))
		self.assertNotContains(next_get, 'Message Sent Successfully')

	def test_authenticated_contact_submission_links_user_and_allows_optional_order_id(self):
		self.client.force_login(self.user)
		response = self.client.post(
			reverse('contact'),
			{
				'full_name': 'Kavya Desai',
				'email': 'shopper@example.com',
				'phone': '9876543210',
				'subject': 'product_sizing',
				'order_id': '',
				'message': 'Could you help me choose between size S and M for the linen dress?',
			},
			follow=True,
		)
		self.assertEqual(response.status_code, 200)
		saved = ContactMessage.objects.get()
		self.assertEqual(saved.user, self.user)
		self.assertEqual(saved.order_id, '')

	def test_invalid_contact_submission_shows_errors_and_does_not_save(self):
		response = self.client.post(
			reverse('contact'),
			{
				'full_name': 'A',
				'email': 'invalid-email',
				'phone': '12345',
				'subject': '',
				'order_id': '',
				'message': 'Hi',
			},
		)
		self.assertEqual(response.status_code, 200)
		self.assertFalse(ContactMessage.objects.exists())
		self.assertContains(response, 'Please check your details')
		self.assertContains(response, 'Please enter at least 2 characters for your name.')
		self.assertContains(response, 'Please enter a valid email address.')
		self.assertContains(response, 'Please enter a valid phone number (10 to 15 digits).')
		self.assertContains(response, 'Please select a subject for your inquiry.')
		self.assertContains(response, 'Please enter a message of at least 10 characters.')


class SiteAuditRegressionTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(
			username='audit-shopper',
			email='audit@example.com',
			password='Audit-Password!9284',
			first_name='Meera',
			last_name='Nair',
		)
		self.product = Product.objects.create(
			name='Tailored Wool Blazer',
			description='Structured everyday blazer',
			price=2400,
			original_price=3000,
			category='women',
			image='products/blazer.jpg',
		)

	def test_about_page_and_footer_contact_details_render(self):
		response = self.client.get(reverse('about'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Style That Speaks.')
		self.assertContains(response, 'mailto:savitakhatl96@gmail.com')
		self.assertContains(response, 'tel:+919175018820')
		self.assertContains(response, 'Quick Links')
		self.assertContains(response, 'Customer Support')

	def test_product_card_and_detail_show_discount_and_accept_reviews(self):
		self.client.force_login(self.user)
		category_res = self.client.get(reverse('category', args=['women']))
		self.assertContains(category_res, '20% off')
		self.assertContains(category_res, '₹3000.00')

		review_res = self.client.post(
			reverse('add_review', args=[self.product.pk]),
			{'rating': '5', 'comment': 'Beautiful drape and true-to-size tailoring.'},
			follow=True,
		)
		self.assertEqual(review_res.status_code, 200)
		self.assertTrue(Review.objects.filter(product=self.product, user=self.user, rating=5).exists())
		self.assertContains(review_res, 'Beautiful drape and true-to-size tailoring.')

	def test_invalid_checkout_preserves_inputs_and_shows_errors(self):
		self.client.force_login(self.user)
		Cart.objects.create(user=self.user, product=self.product, quantity=1)
		response = self.client.post(reverse('checkout'), {
			'name': 'Meera Nair',
			'phone': '123',
			'pincode': '400001',
			'address': '21 Marine Drive',
			'city': 'Mumbai',
			'state': 'Maharashtra',
			'payment_method': 'cod',
		})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, '21 Marine Drive')
		self.assertContains(response, 'Please enter a valid 10 to 15 digit phone number.')
		self.assertFalse(Order.objects.exists())

	def test_failed_login_preserves_username_and_next_destination(self):
		response = self.client.post(reverse('login_view'), {
			'username': 'audit-shopper',
			'password': 'wrong-password',
			'next': reverse('checkout'),
		})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'value="audit-shopper"')
		self.assertContains(response, f'value="{reverse("checkout")}"')
		self.assertContains(response, 'Invalid username or password.')


class MyOrdersFeatureTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(
			username='orders-owner',
			email='orders@example.com',
			password='Orders-Password!9284',
			first_name='Neha',
			last_name='Kulkarni',
		)
		self.other_user = User.objects.create_user(
			username='orders-other',
			email='other-orders@example.com',
			password='Orders-Password!9284',
		)
		self.product = Product.objects.create(
			name='Silk Wrap Dress',
			description='Fluid wrap dress',
			price=1850,
			category='women',
			image='products/silk-wrap.jpg',
		)
		self.shipping = Address.objects.create(
			user=self.user,
			full_name='Neha Kulkarni',
			address_line1='42 FC Road',
			city='Pune',
			state='Maharashtra',
			zip_code='411004',
			phone='9876543210',
		)
		self.billing = Address.objects.create(
			user=self.user,
			full_name='Neha Kulkarni',
			address_line1='101 MG Road',
			city='Mumbai',
			state='Maharashtra',
			zip_code='400001',
			phone='9175018820',
		)
		self.order = Order.objects.create(
			user=self.user,
			address=self.shipping,
			billing_address=self.billing,
			shipping_details='Neha Kulkarni\n42 FC Road\nPune, Maharashtra 411004\nPhone: 9876543210',
			billing_details='Neha Kulkarni\n101 MG Road\nMumbai, Maharashtra 400001\nPhone: 9175018820',
			total_price=3700,
			status=Order.STATUS_ORDER_CONFIRMED,
			payment_method='Online',
			payment_status='Paid',
			tracking_number='SAV-TEST1234',
		)
		OrderItem.objects.create(
			order=self.order,
			product=self.product,
			quantity=2,
			unit_price=1850,
		)
		self.client.force_login(self.user)

	def test_my_orders_page_displays_all_order_fields_and_actions(self):
		response = self.client.get(reverse('account_orders'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, f'Order #{self.order.pk}')
		self.assertContains(response, 'Silk Wrap Dress')
		self.assertContains(response, '/media/products/silk-wrap.jpg')
		self.assertContains(response, 'Price: ₹1850.00')
		self.assertContains(response, 'Qty: 2')
		self.assertContains(response, '₹3700.00')
		self.assertContains(response, 'Online')
		self.assertContains(response, 'Paid')
		self.assertContains(response, 'Order Confirmed')
		self.assertContains(response, 'View Order Details')
		self.assertContains(response, 'Track Order')
		self.assertContains(response, 'Download Invoice')
		self.assertContains(response, 'Cancel Order')
		self.assertContains(response, 'Continue Shopping')

	def test_order_detail_and_tracking_pages_show_addresses_payment_and_timeline(self):
		detail = self.client.get(reverse('account_order_detail', args=[self.order.pk]))
		self.assertEqual(detail.status_code, 200)
		self.assertContains(detail, '42 FC Road')
		self.assertContains(detail, '101 MG Road')
		self.assertContains(detail, 'Shipping Address')
		self.assertContains(detail, 'Billing Address')
		self.assertContains(detail, 'Payment Details')
		self.assertContains(detail, 'SAV-TEST1234')
		self.assertContains(detail, 'Out for Delivery')

		track = self.client.get(reverse('account_order_track', args=[self.order.pk]))
		self.assertEqual(track.status_code, 200)
		self.assertContains(track, 'Order Placed')
		self.assertContains(track, 'Order Confirmed')
		self.assertContains(track, 'Processing')
		self.assertContains(track, 'Shipped')
		self.assertContains(track, 'Out for Delivery')
		self.assertContains(track, 'Delivered')

	def test_eligible_order_can_be_cancelled_and_shipped_cannot(self):
		cancel_res = self.client.post(
			reverse('cancel_order', args=[self.order.pk]),
			{'next': reverse('account_orders')},
			follow=True,
		)
		self.assertEqual(cancel_res.status_code, 200)
		self.order.refresh_from_db()
		self.assertEqual(self.order.status, Order.STATUS_CANCELLED)
		self.assertEqual(self.order.payment_status, 'Refunded')
		self.assertContains(cancel_res, 'Cancelled')

		shipped_order = Order.objects.create(
			user=self.user,
			address=self.shipping,
			total_price=1850,
			status=Order.STATUS_SHIPPED,
			payment_method='Cash on Delivery',
			payment_status='Pending',
		)
		blocked_res = self.client.post(
			reverse('cancel_order', args=[shipped_order.pk]),
			follow=True,
		)
		shipped_order.refresh_from_db()
		self.assertEqual(shipped_order.status, Order.STATUS_SHIPPED)
		self.assertContains(blocked_res, 'cannot be cancelled')

	def test_pdf_invoice_download_and_privacy_isolation(self):
		pdf_res = self.client.get(reverse('download_order_invoice', args=[self.order.pk]))
		self.assertEqual(pdf_res.status_code, 200)
		self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
		self.assertIn(f'SAVIRA-Invoice-Order-{self.order.pk}.pdf', pdf_res['Content-Disposition'])
		self.assertTrue(pdf_res.content.startswith(b'%PDF-1.4'))
		self.assertTrue(pdf_res.content.rstrip().endswith(b'%%EOF'))
		self.assertIn(b'Silk Wrap Dress', pdf_res.content)

		self.client.force_login(self.other_user)
		self.assertEqual(self.client.get(reverse('account_order_track', args=[self.order.pk])).status_code, 404)
		self.assertEqual(self.client.get(reverse('download_order_invoice', args=[self.order.pk])).status_code, 404)
		self.assertEqual(self.client.post(reverse('cancel_order', args=[self.order.pk])).status_code, 404)

	def test_checkout_saves_separate_billing_and_shipping_addresses(self):
		Cart.objects.create(user=self.user, product=self.product, quantity=1)
		res = self.client.post(reverse('checkout'), {
			'name': 'Neha Kulkarni',
			'phone': '9876543210',
			'pincode': '411004',
			'address': '42 FC Road',
			'city': 'Pune',
			'state': 'Maharashtra',
			'separate_billing': 'on',
			'billing_name': 'Neha Studio',
			'billing_phone': '9175018820',
			'billing_pincode': '400001',
			'billing_address': '88 Nariman Point',
			'billing_city': 'Mumbai',
			'billing_state': 'Maharashtra',
			'payment_method': 'online',
		})
		self.assertRedirects(res, reverse('order_success'))
		new_order = Order.objects.exclude(pk=self.order.pk).get(user=self.user)
		self.assertEqual(new_order.status, Order.STATUS_ORDER_PLACED)
		self.assertEqual(new_order.payment_status, 'Paid')
		self.assertTrue(new_order.tracking_number.startswith('SAV-'))
		self.assertIn('42 FC Road', new_order.shipping_details)
		self.assertIn('88 Nariman Point', new_order.billing_details)
		self.assertEqual(OrderItem.objects.get(order=new_order).unit_price, 1850)


class CategoriesPageTests(TestCase):
	def setUp(self):
		self.user = User.objects.create_user(
			username='category-shopper',
			email='category-shopper@example.com',
			password='Category-Password!9284',
		)
		self.ethnic = Category.objects.create(
			name='Ethnic Wear',
			slug='ethnic-wear',
			description='Handcrafted festive kurtas and silhouettes.',
			display_order=10,
		)
		self.accessories = Category.objects.create(
			name='Accessories',
			slug='accessories',
			description='Minimal leather goods and scarves.',
			display_order=11,
		)
		self.ethnic_product = Product.objects.create(
			name='Chanderi Silk Kurta',
			description='Lightweight festive kurta',
			price=2950,
			category_item=self.ethnic,
			image='products/kurta.jpg',
		)

	def test_categories_page_fetches_categories_from_database_with_counts_and_fallback(self):
		response = self.client.get(reverse('categories'))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Shop by Category')
		self.assertContains(response, 'Ethnic Wear')
		self.assertContains(response, 'Handcrafted festive kurtas and silhouettes.')
		self.assertContains(response, '1 Piece')
		self.assertContains(response, 'Explore Category')
		self.assertContains(response, reverse('category', args=['ethnic-wear']))
		self.assertContains(response, 'Accessories')
		self.assertContains(response, '0 Pieces')
		self.assertContains(response, 'category-card-fallback')
		self.assertContains(response, 'css/categories.css')

	def test_category_detail_displays_only_category_products_and_empty_message(self):
		self.client.force_login(self.user)
		women_product = Product.objects.create(
			name='Linen Midi Dress',
			description='Everyday dress',
			price=2100,
			category='women',
			image='products/midi.jpg',
		)

		ethnic_res = self.client.get(reverse('category', args=['ethnic-wear']))
		self.assertEqual(ethnic_res.status_code, 200)
		self.assertContains(ethnic_res, 'Chanderi Silk Kurta')
		self.assertContains(ethnic_res, '₹2950.00')
		self.assertContains(ethnic_res, reverse('categories'))
		self.assertNotContains(ethnic_res, women_product.name)

		empty_res = self.client.get(reverse('category', args=['accessories']))
		self.assertEqual(empty_res.status_code, 200)
		self.assertContains(empty_res, 'There are currently no products in this category')

	def test_deleting_category_removes_it_from_directory_and_unlinks_products(self):
		self.ethnic.delete()
		response = self.client.get(reverse('categories'))
		self.assertNotContains(response, 'Ethnic Wear')
		self.ethnic_product.refresh_from_db()
		self.assertIsNone(self.ethnic_product.category_item)
		self.assertEqual(self.ethnic_product.category, '')
