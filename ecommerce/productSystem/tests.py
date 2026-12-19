import io
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Product
from .templatetags.product_extras import initials, money, plain_text, rich_text, swatch

TEMP_MEDIA = tempfile.mkdtemp()
User = get_user_model()


def make_image(name="photo.png", fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "orange").save(buffer, fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


def product_data(**overrides):
    data = {
        "name": "Desk lamp",
        "description": "A **bright** lamp.\n- Warm light\n- USB powered",
        "price": "45.50",
        "quantity": "7",
        "color": "black",
    }
    data.update(overrides)
    return data


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ProductPagesTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.lamp = Product.objects.create(name="Lamp", description="Bright", price=Decimal("20"), quantity=10, color="red")
        self.fan = Product.objects.create(name="Fan", description="Cool breeze", price=Decimal("5"), quantity=3, color="blue")
        self.mug = Product.objects.create(name="Mug", description="Holds tea", price=Decimal("8"), quantity=0, color="white")
        # Creating, editing and deleting products is for admins only (see PermissionTests)
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "x-Strong-pass-1"))

    # ----- list -----

    def test_list_shows_products(self):
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, "Lamp")
        self.assertContains(response, "Only 3 left")
        self.assertContains(response, "Sold out")

    def test_search_sort_and_stock_filter(self):
        response = self.client.get(reverse("products_list"), {"q": "breeze"})
        self.assertEqual([p.name for p in response.context["products"]], ["Fan"])

        response = self.client.get(reverse("products_list"), {"sort": "price_desc"})
        self.assertEqual([p.name for p in response.context["products"]], ["Lamp", "Mug", "Fan"])

        response = self.client.get(reverse("products_list"), {"stock": "low"})
        self.assertEqual([p.name for p in response.context["products"]], ["Fan"])

        response = self.client.get(reverse("products_list"), {"stock": "out"})
        self.assertEqual([p.name for p in response.context["products"]], ["Mug"])

    def test_unknown_filter_values_fall_back(self):
        response = self.client.get(reverse("products_list"), {"sort": "'; DROP TABLE", "stock": "<script>"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["sort"], "featured")
        self.assertEqual(response.context["stock"], "all")

    def test_root_redirects_to_products(self):
        self.assertRedirects(self.client.get("/"), reverse("products_list"))

    # ----- detail -----

    def test_detail_page(self):
        response = self.client.get(reverse("product_detail", args=[self.lamp.pk]))
        self.assertContains(response, "<h1 class=\"product-info__title\">Lamp</h1>", html=False)
        self.assertEqual(self.client.get(reverse("product_detail", args=[9999])).status_code, 404)

    # ----- create -----

    def test_create_product_with_image(self):
        data = product_data(image=make_image("../../evil.php.png"))
        response = self.client.post(reverse("product_create"), data)
        product = Product.objects.get(name="Desk lamp")
        self.assertRedirects(response, reverse("product_detail", args=[product.pk]))
        self.assertEqual(product.price, Decimal("45.50"))
        # saved under a random name, never the uploaded one
        self.assertRegex(product.image.name, r"^products/[0-9a-f]{32}\.png$")
        self.assertTrue(Path(TEMP_MEDIA, product.image.name).exists())

    def test_create_cleans_text(self):
        data = product_data(name="<b>Lamp</b>​ Pro", description="<script>alert(1)</script>Nice")
        self.client.post(reverse("product_create"), data)
        product = Product.objects.latest("id")
        self.assertEqual(product.name, "Lamp Pro")
        self.assertEqual(product.description, "alert(1)Nice")

    def test_create_rejects_bad_values(self):
        response = self.client.post(reverse("product_create"), product_data(name="", price="-1", quantity="-5", color="red; background:url(x)"))
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("name", form.errors)
        self.assertIn("price", form.errors)
        self.assertIn("quantity", form.errors)
        self.assertIn("color", form.errors)
        self.assertFalse(Product.objects.filter(name="").exists())

    def test_create_accepts_custom_hex_colour(self):
        self.client.post(reverse("product_create"), product_data(color="#1E90FF"))
        self.assertEqual(Product.objects.latest("id").color, "#1e90ff")

    def test_create_rejects_fake_and_svg_images(self):
        fake = SimpleUploadedFile("photo.png", b"<?php echo 'hi'; ?>", content_type="image/png")
        svg = SimpleUploadedFile("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml")
        for upload in (fake, svg):
            response = self.client.post(reverse("product_create"), product_data(image=upload))
            self.assertIn("image", response.context["form"].errors)
        self.assertFalse(Product.objects.filter(name="Desk lamp").exists())

    def test_create_rejects_large_images(self):
        with mock.patch("productSystem.forms.MAX_IMAGE_SIZE", 10):
            response = self.client.post(reverse("product_create"), product_data(image=make_image()))
        self.assertIn("image", response.context["form"].errors)

    # ----- edit -----

    def test_edit_replaces_and_removes_image(self):
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Lamp", image=make_image()))
        self.lamp.refresh_from_db()
        first = Path(TEMP_MEDIA, self.lamp.image.name)
        self.assertTrue(first.exists())

        # Replacing the image deletes the old file
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Lamp", image=make_image("b.jpg", "JPEG")))
        self.lamp.refresh_from_db()
        second = Path(TEMP_MEDIA, self.lamp.image.name)
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        self.assertTrue(self.lamp.image.name.endswith(".jpg"))

        # Editing without a new upload keeps it
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Lamp v2"))
        self.lamp.refresh_from_db()
        self.assertEqual(self.lamp.name, "Lamp v2")
        self.assertTrue(second.exists())

        # "Remove image" clears it
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Lamp", remove_image="on"))
        self.lamp.refresh_from_db()
        self.assertFalse(self.lamp.image)
        self.assertFalse(second.exists())

    def test_edit_keeps_non_preset_colour(self):
        self.lamp.color = "maroon"
        self.lamp.save()
        response = self.client.get(reverse("product_update", args=[self.lamp.pk]))
        self.assertContains(response, 'value="maroon"')
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(color="maroon"))
        self.lamp.refresh_from_db()
        self.assertEqual(self.lamp.color, "maroon")

    # ----- delete -----

    def test_delete_needs_post_and_removes_image_and_cart_line(self):
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Lamp", image=make_image()))
        self.lamp.refresh_from_db()
        image_path = Path(TEMP_MEDIA, self.lamp.image.name)
        self.client.post(reverse("cart_add", args=[self.lamp.pk]), {"quantity": 2})

        response = self.client.get(reverse("product_delete", args=[self.lamp.pk]))
        self.assertContains(response, "Delete this product?")
        self.assertTrue(Product.objects.filter(pk=self.lamp.pk).exists())

        response = self.client.post(reverse("product_delete", args=[self.lamp.pk]))
        self.assertRedirects(response, reverse("products_list"))
        self.assertFalse(Product.objects.filter(pk=self.lamp.pk).exists())
        self.assertFalse(image_path.exists())
        self.assertEqual(self.client.session["cart"], {})


class CartTests(TestCase):
    def setUp(self):
        self.lamp = Product.objects.create(name="Lamp", description="Bright", price=Decimal("20.50"), quantity=4, color="red")
        self.mug = Product.objects.create(name="Mug", description="Tea", price=Decimal("8"), quantity=0, color="white")

    def add(self, product, quantity=1, **extra):
        return self.client.post(reverse("cart_add", args=[product.pk]), {"quantity": quantity}, **extra)

    def test_add_and_view_cart(self):
        self.add(self.lamp, 2)
        response = self.client.get(reverse("cart_detail"))
        self.assertEqual(response.context["item_count"], 2)
        self.assertEqual(response.context["subtotal"], Decimal("41.00"))
        self.assertContains(response, "41.00")

    def test_add_never_exceeds_stock(self):
        self.add(self.lamp, 3)
        self.add(self.lamp, 3)
        self.assertEqual(self.client.session["cart"], {str(self.lamp.pk): 4})

    def test_sold_out_cannot_be_added(self):
        self.add(self.mug)
        self.assertNotIn(str(self.mug.pk), self.client.session.get("cart", {}))

    def test_add_returns_json_for_fetch(self):
        response = self.add(self.lamp, 1, HTTP_ACCEPT="application/json")
        self.assertEqual(response.json()["level"], "success")
        self.assertEqual(response.json()["cart_count"], 1)
        self.assertEqual(response.json()["can_add"], 3)

    def test_add_needs_post(self):
        self.assertEqual(self.client.get(reverse("cart_add", args=[self.lamp.pk])).status_code, 405)

    def test_next_only_redirects_to_this_site(self):
        response = self.client.post(reverse("cart_add", args=[self.lamp.pk]), {"next": "https://evil.example/"})
        self.assertRedirects(response, reverse("product_detail", args=[self.lamp.pk]))
        response = self.client.post(reverse("cart_add", args=[self.lamp.pk]), {"next": "/products/?q=x"})
        self.assertRedirects(response, "/products/?q=x")

    def test_update_remove_and_clear(self):
        self.add(self.lamp, 2)
        self.client.post(reverse("cart_update", args=[self.lamp.pk]), {"quantity": 3})
        self.assertEqual(self.client.session["cart"], {str(self.lamp.pk): 3})
        self.client.post(reverse("cart_update", args=[self.lamp.pk]), {"quantity": 0})
        self.assertEqual(self.client.session["cart"], {})

        self.add(self.lamp, 1)
        self.client.post(reverse("cart_remove", args=[self.lamp.pk]))
        self.assertEqual(self.client.session["cart"], {})

        self.add(self.lamp, 1)
        self.client.post(reverse("cart_clear"))
        self.assertEqual(self.client.session["cart"], {})

    def test_cart_drops_deleted_products_and_lowers_quantities(self):
        self.add(self.lamp, 4)
        Product.objects.filter(pk=self.lamp.pk).update(quantity=2)
        response = self.client.get(reverse("cart_detail"))
        self.assertEqual(response.context["item_count"], 2)

        Product.objects.filter(pk=self.lamp.pk).delete()
        response = self.client.get(reverse("cart_detail"))
        self.assertEqual(response.context["lines"], [])

    def test_header_shows_cart_count(self):
        self.add(self.lamp, 3)
        response = self.client.get(reverse("products_list"))
        self.assertContains(response, ">3</span>")


class PermissionTests(TestCase):
    """Shoppers can browse and buy; only admins can add, edit or delete products."""

    def setUp(self):
        self.lamp = Product.objects.create(name="Lamp", description="Bright", price=Decimal("20"), quantity=10, color="red")
        self.shopper = User.objects.create_user("shopper", "shopper@example.com", "x-Strong-pass-1")
        self.manage_urls = [
            reverse("product_create"),
            reverse("product_update", args=[self.lamp.pk]),
            reverse("product_delete", args=[self.lamp.pk]),
        ]

    def test_visitors_are_sent_to_login(self):
        for url in self.manage_urls:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('login')}?next={url}", fetch_redirect_response=False)
        response = self.client.post(reverse("product_delete", args=[self.lamp.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(pk=self.lamp.pk).exists())

    def test_shoppers_get_403(self):
        self.client.force_login(self.shopper)
        for url in self.manage_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 403)
            self.assertContains(response, "Admins only", status_code=403)

        self.client.post(reverse("product_create"), product_data(name="Sneaky"))
        self.client.post(reverse("product_update", args=[self.lamp.pk]), product_data(name="Hacked"))
        self.client.post(reverse("product_delete", args=[self.lamp.pk]))
        self.lamp.refresh_from_db()
        self.assertEqual(self.lamp.name, "Lamp")
        self.assertFalse(Product.objects.filter(name="Sneaky").exists())

    def test_staff_without_product_permissions_get_403(self):
        staff = User.objects.create_user("clerk", "clerk@example.com", "x-Strong-pass-1", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("product_create")).status_code, 403)

    def test_each_permission_is_checked_separately(self):
        editor = User.objects.create_user("editor", "editor@example.com", "x-Strong-pass-1")
        editor.user_permissions.add(Permission.objects.get(codename="change_product"))
        self.client.force_login(editor)
        self.assertEqual(self.client.get(reverse("product_update", args=[self.lamp.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("product_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("product_delete", args=[self.lamp.pk])).status_code, 403)

    def test_admin_buttons_hidden_from_shoppers(self):
        edit_url = reverse("product_update", args=[self.lamp.pk])
        for user in (None, self.shopper):
            if user:
                self.client.force_login(user)
            for page in (reverse("products_list"), reverse("product_detail", args=[self.lamp.pk])):
                response = self.client.get(page)
                self.assertNotContains(response, edit_url)
                self.assertNotContains(response, reverse("product_create"))
                self.assertNotContains(response, 'id="delete-dialog"')

    def test_admin_sees_admin_buttons(self):
        self.client.force_login(User.objects.create_superuser("boss", "boss@example.com", "x-Strong-pass-1"))
        response = self.client.get(reverse("product_detail", args=[self.lamp.pk]))
        self.assertContains(response, reverse("product_update", args=[self.lamp.pk]))
        self.assertContains(response, 'id="delete-dialog"')
        self.assertContains(response, reverse("product_create"))


class SearchSuggestionTests(TestCase):
    def setUp(self):
        Product.objects.create(name="Desk lamp", description="Bright", price=Decimal("20"), quantity=10, color="red")
        Product.objects.create(name="Lamp shade", description="Linen", price=Decimal("1500"), quantity=2, color="#aabbcc")
        Product.objects.create(name="Torch", description="A tiny lamp for camping trips", price=Decimal("8"), quantity=0, color="black")
        Product.objects.create(name="Mug", description="Holds tea", price=Decimal("3"), quantity=5, color="white")

    def search(self, query):
        return self.client.get(reverse("product_search"), {"q": query})

    def test_results_are_ranked_and_described(self):
        data = self.search("lamp").json()
        self.assertEqual(data["total"], 3)
        self.assertEqual([r["name"] for r in data["results"]], ["Lamp shade", "Desk lamp", "Torch"])
        shade, desk, torch = data["results"]
        self.assertEqual(shade["stock"], "low")
        self.assertEqual(shade["stock_label"], "Only 2 left")
        self.assertTrue(shade["price"].endswith("1,500.00"))
        self.assertEqual(desk["snippet"], "")
        self.assertIn("lamp", torch["snippet"])
        self.assertEqual(torch["stock"], "out")
        self.assertEqual(data["see_all"], f"{reverse('products_list')}?q=lamp")

    def test_empty_long_and_hostile_queries(self):
        self.assertEqual(self.search("   ").json()["results"], [])
        self.assertEqual(len(self.search("x" * 500).json()["query"]), 100)
        response = self.search('<img src=x onerror=alert(1)>')
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["results"], [])

    def test_at_most_six_suggestions(self):
        for number in range(10):
            Product.objects.create(name=f"Lamp {number}", description="", price=1, quantity=1)
        data = self.search("lamp").json()
        self.assertEqual(len(data["results"]), 6)
        self.assertEqual(data["total"], 13)

    def test_only_get(self):
        self.assertEqual(self.client.post(reverse("product_search"), {"q": "lamp"}).status_code, 405)


class FilterTests(TestCase):
    def test_rich_text_escapes_html(self):
        output = rich_text('<img src=x onerror=alert(1)> **bold** "q"')
        self.assertNotIn("<img", output)
        self.assertIn("&lt;img", output)
        self.assertIn("<strong>bold</strong>", output)

    def test_rich_text_blocks(self):
        output = rich_text("## Title\n- one\n- two\n\n1. first\n> quoted *text*")
        self.assertEqual(
            output,
            "<h3>Title</h3><ul><li>one</li><li>two</li></ul><ol><li>first</li></ol>"
            "<blockquote>quoted <em>text</em></blockquote>",
        )

    def test_plain_text_strips_markup(self):
        self.assertEqual(plain_text("## Hi\n- **big** fan\n> *cool*"), "Hi big fan cool")

    def test_swatch_only_allows_plain_colours(self):
        self.assertEqual(swatch("red"), "red")
        self.assertEqual(swatch("#a1b2c3"), "#a1b2c3")
        self.assertEqual(swatch("red; background:url(x)"), "transparent")

    def test_money_shows_the_currency(self):
        with override_settings(CURRENCY_SYMBOL="₦"):
            self.assertEqual(money(Decimal("1299.5")), "₦1,299.50")
        with override_settings(CURRENCY_SYMBOL="$"):
            self.assertEqual(money(10000000), "$10,000,000.00")

    def test_initials(self):
        self.assertEqual(initials(User(username="ada", first_name="Ada", last_name="Lovelace")), "AL")
        self.assertEqual(initials(User(username="ada", first_name="Ada")), "A")
        self.assertEqual(initials(User(username="grace")), "G")
