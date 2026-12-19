from django.db import models
from django.urls import reverse

# A product with this many units or fewer is shown as "low stock"
LOW_STOCK_THRESHOLD = 5


# Create your models here.

class Product(models.Model):
    name = models.CharField()
    description = models.TextField()
    price = models.DecimalField()
    quantity = models.IntegerField()
    color = models.CharField(default="red")
    image = models.ImageField(upload_to="products/", blank=True, null=True)

    def __str__(self):
        # How the product is named in the admin ("Recent actions", delete pages, ...)
        return self.name

    def get_absolute_url(self):
        return reverse("product_detail", args=[self.pk])

    @property
    def is_sold_out(self):
        return self.quantity <= 0

    @property
    def is_low_stock(self):
        return 0 < self.quantity <= LOW_STOCK_THRESHOLD
