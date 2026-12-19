from django.contrib import admin
from django.core.files.storage import default_storage
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .forms import ProductForm
from .models import LOW_STOCK_THRESHOLD, Product
from .templatetags.product_extras import color_label, money, swatch


class StockFilter(admin.SimpleListFilter):
    title = "stock"
    parameter_name = "stock"

    def lookups(self, request, model_admin):
        return [("ok", "Well stocked"), ("low", "Running low"), ("out", "Sold out")]

    def queryset(self, request, queryset):
        if self.value() == "ok":
            return queryset.filter(quantity__gt=LOW_STOCK_THRESHOLD)
        if self.value() == "low":
            return queryset.filter(quantity__gt=0, quantity__lte=LOW_STOCK_THRESHOLD)
        if self.value() == "out":
            return queryset.filter(quantity__lte=0)
        return queryset


class ProductAdminForm(ProductForm):
    """The shop's own product form, so the admin gets the same checks on text, colours and image uploads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The shop page hides this box behind its own button; the admin shows it as a normal checkbox
        self.fields["remove_image"].widget.attrs.pop("class", None)
        self.fields["remove_image"].label = "Remove the current image"
        self.fields["color"].help_text = "A colour name such as red or navy, or a hex code such as #1e90ff."
        self.fields["image"].help_text = "JPG, PNG, WebP or GIF, up to 5 MB."


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ("thumbnail", "name", "price_display", "stock_display", "colour_display")
    list_display_links = ("thumbnail", "name")
    list_filter = (StockFilter,)
    search_fields = ("name", "description")
    ordering = ("-id",)
    list_per_page = 25
    readonly_fields = ("image_preview",)
    fieldsets = (
        ("Product", {"fields": ("name", "description")}),
        ("Price and stock", {"fields": ("price", "quantity", "color")}),
        ("Photo", {"fields": ("image_preview", "image", "remove_image")}),
    )

    # ----- columns -----

    @admin.display(description="")
    def thumbnail(self, product):
        if product.image:
            return format_html('<img class="admin-thumb" src="{}" alt="">', product.image.url)
        return mark_safe('<span class="admin-thumb admin-thumb--empty" aria-hidden="true"><i class="fa-solid fa-image"></i></span>')

    @admin.display(description="Price", ordering="price")
    def price_display(self, product):
        return money(product.price)

    @admin.display(description="Stock", ordering="quantity")
    def stock_display(self, product):
        if product.is_sold_out:
            return mark_safe('<span class="admin-pill admin-pill--out"><i class="fa-solid fa-ban" aria-hidden="true"></i> Sold out</span>')
        if product.is_low_stock:
            return format_html('<span class="admin-pill admin-pill--low"><i class="fa-solid fa-fire" aria-hidden="true"></i> {} left</span>', product.quantity)
        return format_html('<span class="admin-pill admin-pill--ok"><i class="fa-solid fa-circle-check" aria-hidden="true"></i> {} in stock</span>', product.quantity)

    @admin.display(description="Colour", ordering="color")
    def colour_display(self, product):
        return format_html('<span class="admin-swatch" style="--swatch: {}"></span> {}', swatch(product.color), color_label(product.color))

    @admin.display(description="Current image")
    def image_preview(self, product):
        if product.image:
            return format_html('<img class="admin-preview" src="{}" alt="{}">', product.image.url, product.name)
        return "No image yet."

    # ----- keep image files tidy, like the shop pages do -----

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        form.delete_replaced_image()

    def delete_model(self, request, obj):
        image = obj.image.name if obj.image else ""
        super().delete_model(request, obj)
        if image:
            default_storage.delete(image)

    def delete_queryset(self, request, queryset):
        images = [p.image.name for p in queryset if p.image]
        super().delete_queryset(request, queryset)
        for image in images:
            default_storage.delete(image)
