from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db.models import Case, Count, IntegerField, Q, Sum, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_GET, require_POST

from .cart import MAX_PER_ITEM, Cart
from .forms import ProductForm
from .models import LOW_STOCK_THRESHOLD, Product
from .templatetags.product_extras import money, plain_text

# key in the URL (?sort=...) -> (label shown in the dropdown, field to order by)
SORT_OPTIONS = {
    "featured": ("Featured", "id"),
    "newest": ("Newest", "-id"),
    "price_asc": ("Price: low to high", "price"),
    "price_desc": ("Price: high to low", "-price"),
    "name": ("Name: A to Z", "name"),
}

# key in the URL (?stock=...) -> label of the filter chip
STOCK_FILTERS = {
    "all": "All",
    "in": "In stock",
    "low": "Low stock",
    "out": "Sold out",
}

MESSAGE_LEVELS = {"success": messages.SUCCESS, "warning": messages.WARNING, "error": messages.ERROR}

MAX_QUERY_LENGTH = 100
SEARCH_SUGGESTIONS = 6  # how many matches the dropdown under the search box shows


# ---------- helpers ----------

def _safe_next(request, fallback):
    """The ?next= URL from a form, if it points back to this site."""
    url = request.POST.get("next") or request.GET.get("next")
    if url and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return url
    return fallback


def _parse_quantity(value, default, minimum):
    try:
        quantity = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(quantity, MAX_PER_ITEM))


def _wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


def _search(queryset, query):
    return queryset.filter(Q(name__icontains=query) | Q(description__icontains=query))


def _snippet(text, query, width=90):
    """A short piece of the description around the first match, for the search dropdown."""
    text = plain_text(text)
    found = text.lower().find(query.lower())
    if found == -1:
        return ""
    start = max(0, found - 30)
    end = min(len(text), start + width)
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def admin_required(permission):
    """
    Only users with this Django permission (e.g. "productSystem.add_product") may use the view.
    Superusers have every permission; other staff need it granted in the admin panel.
    Visitors who aren't logged in are sent to the login page first.
    """
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.info(request, "Log in with an admin account to manage products.")
                return redirect_to_login(request.get_full_path())
            if not request.user.has_perm(permission):
                raise PermissionDenied("Only admins can add, edit or delete products.")
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


# ---------- products ----------

def products_list(request):
    products = Product.objects.all()

    # Search by name or description
    query = request.GET.get("q", "").strip()[:MAX_QUERY_LENGTH]
    if query:
        products = _search(products, query)

    # Stock filter chips; unknown values fall back to "all"
    stock = request.GET.get("stock", "all")
    if stock not in STOCK_FILTERS:
        stock = "all"
    if stock == "in":
        products = products.filter(quantity__gt=0)
    elif stock == "low":
        products = products.filter(quantity__gt=0, quantity__lte=LOW_STOCK_THRESHOLD)
    elif stock == "out":
        products = products.filter(quantity__lte=0)

    # Only accept known sort values; anything else falls back to "featured"
    sort = request.GET.get("sort", "featured")
    if sort not in SORT_OPTIONS:
        sort = "featured"
    products = products.order_by(SORT_OPTIONS[sort][1])

    stats = Product.objects.aggregate(
        total=Count("id"),
        units=Sum("quantity"),
        low=Count("id", filter=Q(quantity__gt=0, quantity__lte=LOW_STOCK_THRESHOLD)),
    )

    return render(request, "products.html", {
        "products": products,
        "query": query,
        "sort": sort,
        "stock": stock,
        "sort_options": [(key, label) for key, (label, _) in SORT_OPTIONS.items()],
        "stock_filters": list(STOCK_FILTERS.items()),
        "stats": stats,
    })


@require_GET
def product_search(request):
    """The matches shown in the dropdown under the header search box, as JSON."""
    query = request.GET.get("q", "").strip()[:MAX_QUERY_LENGTH]
    if not query:
        return JsonResponse({"query": "", "total": 0, "results": [], "see_all": reverse("products_list")})

    matches = _search(Product.objects.all(), query)
    # Names that start with the words come first, then other name matches, then description matches
    ranked = matches.annotate(
        rank=Case(
            When(name__istartswith=query, then=Value(0)),
            When(name__icontains=query, then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        )
    ).order_by("rank", "name")[:SEARCH_SUGGESTIONS]

    results = []
    for product in ranked:
        if product.is_sold_out:
            stock, stock_label = "out", "Sold out"
        elif product.is_low_stock:
            stock, stock_label = "low", f"Only {product.quantity} left"
        else:
            stock, stock_label = "in", "In stock"
        results.append({
            "name": product.name,
            "url": product.get_absolute_url(),
            "price": money(product.price),
            "image": product.image.url if product.image else "",
            "stock": stock,
            "stock_label": stock_label,
            # When only the description matched, show the part that did
            "snippet": "" if query.lower() in product.name.lower() else _snippet(product.description, query),
        })

    return JsonResponse({
        "query": query,
        "total": matches.count(),
        "results": results,
        "see_all": f"{reverse('products_list')}?{urlencode({'q': query})}",
    })


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    in_cart = Cart(request).quantity_of(product)
    return render(request, "product_detail.html", {
        "product": product,
        "in_cart": in_cart,
        "can_add": max(min(product.quantity, MAX_PER_ITEM) - in_cart, 0),
        "related": Product.objects.exclude(pk=pk).order_by("-id")[:4],
    })


@admin_required("productSystem.add_product")
def product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"“{product.name}” was created.")
            return redirect(product)
    else:
        form = ProductForm()
    return render(request, "product_form.html", {"form": form})


@admin_required("productSystem.change_product")
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"Changes to “{product.name}” were saved.")
            return redirect(product)
    else:
        form = ProductForm(instance=product)
    return render(request, "product_form.html", {"form": form, "product": product})


@admin_required("productSystem.delete_product")
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        name = product.name
        image_name = product.image.name if product.image else ""
        product.delete()
        if image_name:
            default_storage.delete(image_name)
        Cart(request).remove(pk)
        messages.success(request, f"“{name}” was deleted.")
        return redirect("products_list")
    return render(request, "product_confirm_delete.html", {"product": product})


# ---------- cart ----------

def cart_detail(request):
    cart = Cart(request)
    lines, changed = cart.lines()
    if changed:
        messages.warning(request, "Your cart was updated because some stock changed or a product was removed.")
    return render(request, "cart.html", {
        "lines": lines,
        "item_count": len(cart),
        "subtotal": sum((line["total"] for line in lines), Decimal("0")),
    })


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    cart = Cart(request)
    wanted = _parse_quantity(request.POST.get("quantity"), default=1, minimum=1)

    if product.is_sold_out:
        level, text = "error", f"Sorry, {product.name} is sold out."
    else:
        added = cart.add(product, wanted)
        if added == 0:
            level, text = "warning", f"All the {product.name} stock is already in your cart."
        elif added < wanted:
            level, text = "warning", f"Only {added} more {product.name} could be added. That's all the stock left."
        else:
            level, text = "success", f"Added {added} × {product.name} to your cart."

    in_cart = cart.quantity_of(product)

    # The add-to-cart buttons send this request with fetch() so the page doesn't reload
    if _wants_json(request):
        return JsonResponse({
            "level": level,
            "message": text,
            "cart_count": len(cart),
            "in_cart": in_cart,
            "can_add": max(min(product.quantity, MAX_PER_ITEM) - in_cart, 0),
        })

    messages.add_message(request, MESSAGE_LEVELS[level], text, extra_tags="cart" if level == "success" else "")
    return redirect(_safe_next(request, product.get_absolute_url()))


@require_POST
def cart_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    cart = Cart(request)
    wanted = _parse_quantity(request.POST.get("quantity"), default=cart.quantity_of(product), minimum=0)
    new = cart.update(product, wanted)
    if new == 0:
        messages.success(request, f"Removed {product.name} from your cart.")
    elif new < wanted:
        messages.warning(request, f"Only {product.quantity} {product.name} in stock.")
    return redirect("cart_detail")


@require_POST
def cart_remove(request, pk):
    product = Product.objects.filter(pk=pk).first()
    Cart(request).remove(pk)
    if product:
        messages.success(request, f"Removed {product.name} from your cart.")
    return redirect("cart_detail")


@require_POST
def cart_clear(request):
    Cart(request).clear()
    messages.success(request, "Your cart is now empty.")
    return redirect("cart_detail")
