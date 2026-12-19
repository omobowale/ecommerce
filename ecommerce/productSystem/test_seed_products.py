from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from .models import Product


class SeedPhotoTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Wireless Mouse", description="Edited by the owner",
            price=Decimal("123.45"), quantity=3, color="purple",
            image="products/original.png",
        )

    @patch("productSystem.management.commands.seed_products.Command.create_image")
    def test_image_refresh_preserves_product_details_and_does_not_create_products(self, fetch):
        fetch.return_value = "products/new.jpg"
        before = Product.objects.values().get(pk=self.product.pk)
        call_command("seed_products", images_only=True, stdout=StringIO())
        after = Product.objects.values().get(pk=self.product.pk)
        self.assertEqual(after.pop("image"), "products/new.jpg")
        before.pop("image")
        self.assertEqual(before, after)
        self.assertEqual(Product.objects.count(), 1)
        fetch.assert_called_once()

    @patch("productSystem.management.commands.seed_products.Command.create_image")
    def test_failed_download_preserves_existing_image(self, fetch):
        fetch.side_effect = OSError("Network unavailable")
        with self.assertRaises(CommandError):
            call_command("seed_products", images_only=True,
                         stdout=StringIO(), stderr=StringIO())
        self.product.refresh_from_db()
        self.assertEqual(self.product.image.name, "products/original.png")
