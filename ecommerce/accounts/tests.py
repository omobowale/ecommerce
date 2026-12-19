from decimal import Decimal

from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import TestCase
from django.urls import reverse

from productSystem.models import Product

User = get_user_model()
PASSWORD = "Sunny-mango-42"


def signup_data(**overrides):
    data = {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "username": "ada",
        "email": "Ada@Example.com",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    data.update(overrides)
    return data


class SignUpTests(TestCase):
    def test_page_renders(self):
        response = self.client.get(reverse("signup"))
        self.assertContains(response, "Create your account")
        self.assertContains(response, "data-password-strength")

    def test_store_name_comes_from_settings(self):
        with self.settings(STORE_NAME="Haul"):
            response = self.client.get(reverse("signup"))
            self.assertContains(response, "<title>Create an account · Haul</title>", html=False)
            response = self.client.post(reverse("signup"), signup_data(), follow=True)
            self.assertContains(response, "Welcome to Haul, Ada!")

    def test_signup_creates_a_shopper_and_logs_in(self):
        response = self.client.post(reverse("signup"), signup_data())
        self.assertRedirects(response, reverse("products_list"))
        user = User.objects.get(username="ada")
        self.assertEqual(user.email, "ada@example.com")
        self.assertEqual(str(user.pk), self.client.session[SESSION_KEY])
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_perm("productSystem.add_product"))

    def test_text_is_cleaned(self):
        self.client.post(reverse("signup"), signup_data(first_name="<b>Ada</b>​", last_name="<script>x</script>"))
        user = User.objects.get(username="ada")
        self.assertEqual(user.first_name, "Ada")
        self.assertNotIn("<", user.last_name)

    def test_duplicate_email_and_username_rejected(self):
        User.objects.create_user("ada", "ada@example.com", PASSWORD)
        response = self.client.post(reverse("signup"), signup_data(username="ada2", email="ADA@example.com"))
        self.assertContains(response, "An account with this email already exists")
        response = self.client.post(reverse("signup"), signup_data(email="other@example.com"))
        self.assertContains(response, "A user with that username already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_weak_or_mismatched_passwords_rejected(self):
        for password1, password2 in [("12345678901", "12345678901"), ("short1", "short1"), ("password", "password"), (PASSWORD, PASSWORD + "x")]:
            response = self.client.post(reverse("signup"), signup_data(password1=password1, password2=password2))
            self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_next_must_be_on_this_site(self):
        response = self.client.post(reverse("signup") + "?next=/cart/", signup_data())
        self.assertRedirects(response, reverse("cart_detail"))
        self.client.logout()
        response = self.client.post(reverse("signup"), signup_data(username="bob", email="bob@example.com", next="https://evil.example/"))
        self.assertRedirects(response, reverse("products_list"))

    def test_logged_in_users_skip_the_page(self):
        self.client.force_login(User.objects.create_user("ada", "ada@example.com", PASSWORD))
        self.assertRedirects(self.client.get(reverse("signup")), reverse("products_list"))


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ada", "ada@example.com", PASSWORD, first_name="Ada")

    def login(self, username, password=PASSWORD, **extra):
        return self.client.post(reverse("login"), {"username": username, "password": password, **extra})

    def test_page_renders(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "Log in")
        self.assertContains(response, "Keep me logged in")

    def test_login_with_username_or_email(self):
        self.assertRedirects(self.login("ada", remember="on"), reverse("products_list"))
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))
        self.client.logout()
        self.assertRedirects(self.login("ADA@example.com", remember="on"), reverse("products_list"))

    def test_wrong_password(self):
        response = self.login("ada", "nope")
        self.assertContains(response, "don&#x27;t match")
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_shared_email_does_not_log_in(self):
        User.objects.create_user("ada2", "ada@example.com", PASSWORD)
        self.login("ada@example.com")
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_remember_me(self):
        self.login("ada", remember="on")
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        self.client.logout()
        self.login("ada")  # box unticked
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_next_must_be_on_this_site(self):
        response = self.login("ada", next="https://evil.example/")
        self.assertRedirects(response, reverse("products_list"))
        self.client.logout()
        response = self.login("ada", next="/cart/")
        self.assertRedirects(response, reverse("cart_detail"))

    def test_guest_cart_survives_login(self):
        lamp = Product.objects.create(name="Lamp", description="", price=Decimal("5"), quantity=5)
        self.client.post(reverse("cart_add", args=[lamp.pk]), {"quantity": 2})
        self.login("ada")
        self.assertEqual(self.client.session["cart"], {str(lamp.pk): 2})

    def test_logged_in_users_skip_the_page(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse("login")), reverse("products_list"))

    def test_header_changes_when_logged_in(self):
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, reverse("signup"))
        self.client.force_login(self.user)
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, 'action="/accounts/logout/"')
        self.assertContains(response, '<span class="avatar" aria-hidden="true">A</span>')
        self.assertNotContains(response, reverse("signup"))


class LogoutTests(TestCase):
    def test_logout_needs_post(self):
        user = User.objects.create_user("ada", "ada@example.com", PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"), follow=True)
        self.assertRedirects(response, reverse("products_list"))
        self.assertContains(response, "You&#x27;ve been logged out")
        self.assertNotIn(SESSION_KEY, self.client.session)
