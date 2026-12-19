import io
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from productSystem.models import Product

from .sites import StoreAdminSite
from .stats import build_dashboard, compact, compact_money, nice_ticks

TEMP_MEDIA = tempfile.mkdtemp()
User = get_user_model()


def make_image(name="photo.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "teal").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def admin_product_data(**overrides):
    data = {
        "name": "Desk lamp",
        "description": "A bright lamp.",
        "price": "45.50",
        "quantity": "7",
        "color": "black",
    }
    data.update(overrides)
    return data


class HelperTests(TestCase):
    def test_compact(self):
        self.assertEqual(compact(950), "950")
        self.assertEqual(compact(1299.99), "1.3K")
        self.assertEqual(compact(10_000_000), "10M")
        self.assertEqual(compact(999_999), "1M")
        self.assertEqual(compact(2_500_000_000), "2.5B")

    @override_settings(CURRENCY_SYMBOL="₦")
    def test_compact_money(self):
        self.assertEqual(compact_money(Decimal("1500")), "₦1.5K")

    def test_nice_ticks(self):
        self.assertEqual(nice_ticks(0), [0, 1])
        self.assertEqual(nice_ticks(3), [0, 1, 2, 3])
        self.assertEqual(nice_ticks(7), [0, 2, 4, 6, 8])
        self.assertEqual(nice_ticks(37), [0, 10, 20, 30, 40])


class SiteTests(TestCase):
    def test_admin_uses_the_store_site(self):
        self.assertIsInstance(admin.site, StoreAdminSite)

    @override_settings(STORE_NAME="Haul")
    def test_branding_follows_the_store_name(self):
        self.assertEqual(admin.site.site_header, "Haul")
        self.assertEqual(admin.site.site_title, "Haul admin")

    def test_login_page(self):
        response = self.client.get(reverse("admin:login"))
        self.assertContains(response, "Sign in to the admin")
        self.assertContains(response, 'class="admin-login__submit"')
        self.assertContains(response, "dashboard/admin.css")

    def test_login_page_explains_when_account_is_not_staff(self):
        shopper = User.objects.create_user("shopper", "s@example.com", "x-Strong-pass-1")
        self.client.force_login(shopper)
        response = self.client.get(reverse("admin:login"))
        self.assertContains(response, "this account can't use the admin")

    def test_staff_can_sign_in(self):
        User.objects.create_user("clerk", "c@example.com", "x-Strong-pass-1", is_staff=True)
        response = self.client.post(reverse("admin:login"), {"username": "clerk", "password": "x-Strong-pass-1", "next": "/admin/"})
        self.assertRedirects(response, "/admin/")

    def test_wrong_password_shows_an_error(self):
        User.objects.create_user("clerk", "c@example.com", "x-Strong-pass-1", is_staff=True)
        response = self.client.post(reverse("admin:login"), {"username": "clerk", "password": "nope"})
        self.assertContains(response, 'class="errornote"')

    def test_visitors_are_sent_to_the_admin_login(self):
        response = self.client.get(reverse("admin:index"))
        self.assertRedirects(response, reverse("admin:login") + "?next=/admin/")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DashboardTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        Product.objects.create(name="Lamp", description="Bright", price=Decimal("20"), quantity=10, color="red")
        Product.objects.create(name="Fan", description="Cool", price=Decimal("5"), quantity=3, color="blue")
        Product.objects.create(name="Mug", description="Tea", price=Decimal("8"), quantity=0, color="white")
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "x-Strong-pass-1", first_name="Ada")

    def test_numbers(self):
        data = build_dashboard(self.boss)
        products = data["products"]
        self.assertEqual(products["count"], 3)
        self.assertEqual(products["units"], 13)
        self.assertEqual(products["low"], 1)
        self.assertEqual(products["out"], 1)
        self.assertEqual(products["value_full"], "₦215.00")  # 20 × 10 + 5 × 3
        # Lowest stock first, sold out at width 0
        self.assertEqual([row["name"] for row in products["lowest"]], ["Mug", "Fan", "Lamp"])
        self.assertEqual(products["lowest"][0]["width"], 0)
        # Worth the most first; sold-out products are worth nothing and left out
        self.assertEqual([row["name"] for row in products["by_value"]], ["Lamp", "Fan"])
        self.assertEqual(products["by_value"][0]["width"], 100)
        self.assertEqual(products["by_value"][0]["share"], 93.0)

    def test_tiny_values_still_get_a_visible_bar(self):
        Product.objects.create(name="Yacht", description="Big", price=Decimal("1000000"), quantity=1, color="white")
        rows = {row["name"]: row["width"] for row in build_dashboard(self.boss)["products"]["by_value"]}
        self.assertEqual(rows["Yacht"], 100)
        self.assertEqual(rows["Fan"], 0.6)  # 15 of 1,000,000 would be 0.0015%

    def test_long_tail_is_added_up_as_other(self):
        for number in range(8):
            Product.objects.create(name=f"Pen {number}", description="Ink", price=Decimal("1"), quantity=1, color="red")
        rows = build_dashboard(self.boss)["products"]["by_value"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[-1]["name"], "Other (4 products)")
        self.assertEqual(rows[-1]["url"], "")

    def test_signups_per_week(self):
        User.objects.create_user("old", "old@example.com", "x-Strong-pass-1", date_joined=timezone.now() - timedelta(days=200))
        User.objects.create_user("new", "new@example.com", "x-Strong-pass-1")
        people = build_dashboard(self.boss)["people"]
        self.assertEqual(len(people["weeks"]), 12)
        self.assertEqual(people["weeks"][-1]["count"], 2)  # boss and "new"; "old" is outside the 12 weeks
        self.assertEqual(people["joined_total"], 2)
        self.assertEqual(people["shoppers"], 2)
        self.assertEqual(people["new_this_week"], 1)  # "new" only: boss is an admin, "old" joined long ago
        self.assertTrue(people["weeks"][-1]["is_peak"])

    def test_dashboard_page(self):
        self.client.force_login(self.boss)
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Welcome back, Ada")
        self.assertContains(response, "Stock value")
        self.assertContains(response, "₦215")
        self.assertContains(response, "Lowest stock")
        self.assertContains(response, "Stock value by product")
        self.assertContains(response, "New accounts")
        self.assertContains(response, "Show as a table", count=3)
        self.assertContains(response, "dashboard/dashboard.js")
        self.assertContains(response, reverse("admin:productSystem_product_changelist") + "?stock=low")

    def test_style_numbers_are_not_localised(self):
        """Inline sizes must be "12.5", never "12,5", whatever the language."""
        self.client.force_login(self.boss)
        with self.settings(USE_THOUSAND_SEPARATOR=True, LANGUAGE_CODE="de"):
            response = self.client.get(reverse("admin:index"), headers={"accept-language": "de"})
        self.assertNotRegex(response.content.decode(), r"--size: \d+,\d")

    def test_hostile_product_names_are_escaped(self):
        Product.objects.create(name='<img src=x onerror="alert(1)">', description="x", price=Decimal("1"), quantity=1, color="red")
        self.client.force_login(self.boss)
        response = self.client.get(reverse("admin:index"))
        self.assertNotContains(response, '<img src=x onerror="alert(1)">')
        self.assertContains(response, "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;")

    def test_staff_without_permissions_see_no_figures(self):
        clerk = User.objects.create_user("clerk", "c@example.com", "x-Strong-pass-1", is_staff=True)
        self.assertEqual(build_dashboard(clerk), {"products": None, "people": None})
        self.client.force_login(clerk)
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Welcome back, clerk")
        self.assertNotContains(response, "Stock value")
        self.assertNotContains(response, "New accounts")
        self.assertContains(response, "can't manage anything here yet")

    def test_product_viewers_see_product_figures_only(self):
        clerk = User.objects.create_user("clerk", "c@example.com", "x-Strong-pass-1", is_staff=True)
        clerk.user_permissions.add(Permission.objects.get(codename="view_product"))
        self.client.force_login(clerk)
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Stock value")
        self.assertNotContains(response, "New accounts")
        self.assertNotContains(response, "Add product")  # can only view

    def test_shoppers_cannot_open_the_admin(self):
        self.client.force_login(User.objects.create_user("shopper", "s@example.com", "x-Strong-pass-1"))
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 302)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ProductAdminTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "x-Strong-pass-1"))
        self.lamp = Product.objects.create(name="Lamp", description="Bright", price=Decimal("20"), quantity=2, color="red")

    def test_changelist(self):
        response = self.client.get(reverse("admin:productSystem_product_changelist"))
        self.assertContains(response, "Lamp")
        self.assertContains(response, "admin-pill--low")
        self.assertContains(response, "₦20.00")

    def test_changelist_with_sold_out_product_without_image(self):
        Product.objects.create(name="Mug", description="Tea", price=Decimal("8"), quantity=0, color="white")
        response = self.client.get(reverse("admin:productSystem_product_changelist"))
        self.assertContains(response, "admin-pill--out")
        self.assertContains(response, "admin-thumb--empty")

    def test_stock_filter(self):
        Product.objects.create(name="Mug", description="Tea", price=Decimal("8"), quantity=0, color="white")
        url = reverse("admin:productSystem_product_changelist")
        self.assertNotContains(self.client.get(url + "?stock=out"), ">Lamp<")
        self.assertContains(self.client.get(url + "?stock=out"), "Mug")
        self.assertContains(self.client.get(url + "?stock=low"), "Lamp")

    def test_add_with_image_and_clean_text(self):
        response = self.client.post(
            reverse("admin:productSystem_product_add"),
            admin_product_data(name="<b>Desk</b> lamp", image=make_image()),
        )
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(name="Desk lamp")
        self.assertTrue(Path(product.image.path).exists())

    def test_add_rejects_svg(self):
        svg = SimpleUploadedFile("evil.svg", b"<svg onload='alert(1)'></svg>", content_type="image/svg+xml")
        response = self.client.post(reverse("admin:productSystem_product_add"), admin_product_data(image=svg))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(name="Desk lamp").exists())

    def test_replacing_and_removing_the_image_deletes_old_files(self):
        url = reverse("admin:productSystem_product_change", args=[self.lamp.pk])
        self.client.post(url, admin_product_data(image=make_image("one.png")))
        first = Path(Product.objects.get(pk=self.lamp.pk).image.path)
        self.client.post(url, admin_product_data(image=make_image("two.png")))
        second = Path(Product.objects.get(pk=self.lamp.pk).image.path)
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        self.client.post(url, admin_product_data(remove_image="on"))
        self.assertFalse(second.exists())
        self.assertFalse(Product.objects.get(pk=self.lamp.pk).image)

    def test_delete_removes_the_image_file(self):
        url = reverse("admin:productSystem_product_change", args=[self.lamp.pk])
        self.client.post(url, admin_product_data(image=make_image()))
        image = Path(Product.objects.get(pk=self.lamp.pk).image.path)
        self.client.post(reverse("admin:productSystem_product_delete", args=[self.lamp.pk]), {"post": "yes"})
        self.assertFalse(Product.objects.filter(pk=self.lamp.pk).exists())
        self.assertFalse(image.exists())
