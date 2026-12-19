"""
The numbers on the admin dashboard.

Each section is only built for users allowed to see that data: product figures need the
product "view" (or "change") permission, account figures need the user "view" (or "change")
permission. Superusers have every permission.
"""
import math
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.urls import reverse
from django.utils import timezone

from productSystem.context_processors import MANAGE_PERMISSIONS
from productSystem.models import LOW_STOCK_THRESHOLD, Product
from productSystem.templatetags.product_extras import money

LOWEST_STOCK_ROWS = 8  # bars in "Lowest stock"
VALUE_ROWS = 6  # bars in "Stock value by product"; the rest are added up as "Other"
SIGNUP_WEEKS = 12  # columns in "New accounts"
RECENT_ROWS = 5  # rows in the "recent" lists

MIN_BAR = 0.6  # % of the track: the thinnest bar for any non-zero value, so it never disappears

STOCK_VALUE = ExpressionWrapper(F("price") * F("quantity"), output_field=DecimalField(max_digits=20, decimal_places=2))


def compact(number):
    """1299.99 -> "1.3K", 10_000_000 -> "10M", 950 -> "950"."""
    number = float(number)
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(number) >= limit * 0.99995:  # so 999,999 shows as "1M", not "1000K"
            text = f"{number / limit:.1f}".rstrip("0").rstrip(".")
            return text + suffix
    return f"{number:,.0f}"


def compact_money(amount):
    return f"{settings.CURRENCY_SYMBOL}{compact(amount)}"


def nice_ticks(top_value, max_ticks=5):
    """Round axis ticks from 0 that reach at least top_value: 7 -> [0, 2, 4, 6, 8]."""
    if top_value <= 0:
        return [0, 1]
    step = 1
    for candidate in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        step = candidate
        if math.ceil(top_value / candidate) <= max_ticks - 1:
            break
    return list(range(0, step * math.ceil(top_value / step) + 1, step))


def stock_status(quantity):
    if quantity <= 0:
        return "out"
    if quantity <= LOW_STOCK_THRESHOLD:
        return "low"
    return "ok"


def _bar_width(value, top):
    """Bar length in % of the longest; zero stays zero, anything else is at least MIN_BAR."""
    if not value or not top:
        return 0
    return max(round(float(value) / float(top) * 100, 2), MIN_BAR)


def _admin_url(product):
    return reverse("admin:productSystem_product_change", args=[product.pk])


def _product_stats():
    totals = Product.objects.aggregate(
        count=Count("id"),
        units=Sum("quantity", filter=Q(quantity__gt=0)),
        value=Sum(STOCK_VALUE, filter=Q(quantity__gt=0)),
        low=Count("id", filter=Q(quantity__gt=0, quantity__lte=LOW_STOCK_THRESHOLD)),
        out=Count("id", filter=Q(quantity__lte=0)),
    )
    total_value = totals["value"] or Decimal("0")

    # Lowest stock first: what needs restocking
    lowest = list(Product.objects.order_by("quantity", "name")[:LOWEST_STOCK_ROWS])
    scale = max([max(p.quantity, 0) for p in lowest] + [LOW_STOCK_THRESHOLD * 2])
    lowest_rows = [
        {
            "name": p.name,
            "url": _admin_url(p),
            "quantity": max(p.quantity, 0),
            "status": stock_status(p.quantity),
            "width": _bar_width(max(p.quantity, 0), scale),
        }
        for p in lowest
    ]

    # What the stock is worth, biggest first; the long tail is added up as "Other"
    valued = list(
        Product.objects.filter(quantity__gt=0).annotate(value=STOCK_VALUE).order_by("-value", "name")
    )
    shown, rest = valued[:VALUE_ROWS], valued[VALUE_ROWS:]
    value_rows = [{"name": p.name, "url": _admin_url(p), "value": p.value} for p in shown]
    if rest:
        value_rows.append({"name": f"Other ({len(rest)} products)", "url": "", "value": sum(p.value for p in rest)})
    top_value = max([row["value"] for row in value_rows] + [Decimal("0")])
    for row in value_rows:
        row["width"] = _bar_width(row["value"], top_value)
        row["share"] = round(float(row["value"] / total_value * 100), 1) if total_value else 0
        row["label"] = compact_money(row["value"])
        row["full"] = money(row["value"])

    recent = [
        {
            "name": p.name,
            "url": _admin_url(p),
            "image": p.image.url if p.image else "",
            "price": money(p.price),
            "quantity": p.quantity,
            "status": stock_status(p.quantity),
        }
        for p in Product.objects.order_by("-id")[:RECENT_ROWS]
    ]

    return {
        "count": totals["count"],
        "units": totals["units"] or 0,
        "value": compact_money(total_value),
        "value_full": money(total_value),
        "low": totals["low"],
        "out": totals["out"],
        "threshold": LOW_STOCK_THRESHOLD,
        "threshold_at": round(LOW_STOCK_THRESHOLD / scale * 100, 2),
        "lowest": lowest_rows,
        "by_value": value_rows,
        "recent": recent,
    }


def _role(user):
    if user.is_superuser or any(user.has_perm(p) for p in MANAGE_PERMISSIONS):
        return "Admin"
    return "Staff" if user.is_staff else "Shopper"


def _people_stats():
    User = get_user_model()
    now = timezone.now()

    # Accounts created per week, oldest week first; the last column is the week ending today
    today = timezone.localdate()
    first_day = today - timedelta(days=7 * SIGNUP_WEEKS - 1)
    counts = [0] * SIGNUP_WEEKS
    for joined in User.objects.filter(date_joined__date__gte=first_day).values_list("date_joined", flat=True):
        week = (timezone.localdate(joined) - first_day).days // 7
        if 0 <= week < SIGNUP_WEEKS:
            counts[week] += 1
    ticks = nice_ticks(max(counts))
    peak = counts.index(max(counts)) if max(counts) else None  # the one column that gets a value label
    weeks = []
    for index, count in enumerate(counts):
        start = first_day + timedelta(days=7 * index)
        weeks.append({
            "start": start,
            "end": start + timedelta(days=6),
            "count": count,
            "height": round(count / ticks[-1] * 100, 2),
            "is_peak": index == peak,
        })

    newest = [
        {"user": user, "role": _role(user)}
        for user in User.objects.order_by("-date_joined")[:RECENT_ROWS]
    ]

    return {
        "shoppers": User.objects.filter(is_staff=False, is_superuser=False, is_active=True).count(),
        # Shoppers who joined in the last 7 days, to go with the "Shoppers" figure
        "new_this_week": User.objects.filter(
            is_staff=False, is_superuser=False, is_active=True, date_joined__gte=now - timedelta(days=7)
        ).count(),
        "joined_total": sum(counts),
        "weeks": weeks,
        "ticks": [{"value": tick, "at": round(tick / ticks[-1] * 100, 2)} for tick in ticks],
        "newest": newest,
    }


def build_dashboard(user):
    can = user.has_perm
    return {
        "products": _product_stats()
        if can("productSystem.view_product") or can("productSystem.change_product") else None,
        "people": _people_stats() if can("auth.view_user") or can("auth.change_user") else None,
    }
