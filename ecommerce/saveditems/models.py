from django.db import models
from django.conf import settings
from productSystem.models import Product

# Create your models here.

class SavedItem(models.Model):
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="unique_saved_item")]
        ordering = ["-created_at"]
    
