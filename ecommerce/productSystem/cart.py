from .models import Product

CART_SESSION_KEY = "cart"
MAX_PER_ITEM = 99


class Cart:
    """Shopping cart stored in the session as {"<product id>": quantity}."""

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(CART_SESSION_KEY) or {}

    def __len__(self):
        """Total number of units in the cart."""
        return sum(self.data.values())

    def quantity_of(self, product):
        return self.data.get(str(product.pk), 0)

    def add(self, product, quantity=1):
        """Add units without going past the stock. Returns how many were actually added."""
        current = self.quantity_of(product)
        new = min(current + quantity, product.quantity, MAX_PER_ITEM)
        self._set(product.pk, new)
        return max(new - current, 0)

    def update(self, product, quantity):
        """Set the quantity (0 removes the item). Returns the quantity that was set."""
        new = max(0, min(quantity, product.quantity, MAX_PER_ITEM))
        self._set(product.pk, new)
        return new

    def remove(self, product_id):
        self._set(product_id, 0)

    def clear(self):
        self.data = {}
        self._save()

    def lines(self):
        """
        Cart contents as a list of {"product", "quantity", "total"} dicts.
        Products that were deleted are dropped, and quantities above the current
        stock are lowered. Also returns True if anything had to change.
        """
        ids = [int(key) for key in self.data if key.isdigit()]
        products = Product.objects.in_bulk(ids)
        lines, changed = [], False

        for key, quantity in list(self.data.items()):
            product = products.get(int(key)) if key.isdigit() else None
            if product is None:
                self._set(key, 0)
                changed = True
                continue
            if quantity > product.quantity:
                quantity = self.update(product, quantity)
                changed = True
                if quantity == 0:
                    continue
            lines.append({"product": product, "quantity": quantity, "total": product.price * quantity})

        return lines, changed

    def _set(self, product_id, quantity):
        key = str(product_id)
        if quantity > 0:
            self.data[key] = quantity
        else:
            self.data.pop(key, None)
        self._save()

    def _save(self):
        self.session[CART_SESSION_KEY] = self.data
        self.session.modified = True
