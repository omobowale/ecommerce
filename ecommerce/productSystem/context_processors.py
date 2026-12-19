from django.conf import settings

from .cart import Cart

# Users with any of these may manage the catalogue (superusers have them all;
# give other staff accounts these permissions in the admin panel).
MANAGE_PERMISSIONS = (
    "productSystem.add_product",
    "productSystem.change_product",
    "productSystem.delete_product",
)


def store(request):
    """Values every template needs: the shop's name, the cart badge count, the currency symbol and whether the user is an admin."""
    user = getattr(request, "user", None)
    return {
        "store_name": getattr(settings, "STORE_NAME", "Shop"),
        "cart_count": len(Cart(request)),
        "currency_symbol": getattr(settings, "CURRENCY_SYMBOL", ""),
        "can_manage_products": bool(user and user.is_authenticated and any(user.has_perm(p) for p in MANAGE_PERMISSIONS)),
    }
