import re
import uuid
from pathlib import Path

from django import forms
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.utils.html import strip_tags

from .models import Product

# Colours offered as swatches on the product form: (value saved in the DB, label)
PRESET_COLORS = [
    ("black", "Black"),
    ("white", "White"),
    ("silver", "Silver"),
    ("gray", "Gray"),
    ("red", "Red"),
    ("orange", "Orange"),
    ("gold", "Gold"),
    ("green", "Green"),
    ("teal", "Teal"),
    ("blue", "Blue"),
    ("navy", "Navy"),
    ("purple", "Purple"),
    ("pink", "Pink"),
    ("brown", "Brown"),
]
HEX_COLOR = re.compile(r"^#[0-9a-f]{6}$")
COLOR_NAME = re.compile(r"^[a-z]{3,20}$")

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
# Pillow-detected type -> extension the file is saved with
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

# Control characters (except tab and newline), zero-width and text-direction characters
HIDDEN_CHARS = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏‪-‮⁠-⁤⁦-⁩﻿]"
)


def clean_text(value):
    """Remove HTML tags and invisible characters from user-typed text."""
    return HIDDEN_CHARS.sub("", strip_tags(value or "")).strip()


class ProductForm(forms.ModelForm):
    name = forms.CharField(
        max_length=120,
        widget=forms.TextInput(attrs={
            "class": "input",
            "placeholder": "e.g. Wireless headphones",
            "autocomplete": "off",
        }),
    )
    description = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(attrs={
            "class": "editor__input",
            "rows": 9,
            "placeholder": "Tell shoppers what makes this product great…",
        }),
    )
    price = forms.DecimalField(
        min_value=0,
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "input", "placeholder": "0.00", "inputmode": "decimal"}),
    )
    quantity = forms.IntegerField(
        min_value=0,
        max_value=1_000_000,
        widget=forms.NumberInput(attrs={"class": "input input--center", "inputmode": "numeric"}),
    )
    color = forms.CharField(max_length=20)
    image = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={
            "class": "dropzone__input",
            "accept": ",".join(ALLOWED_IMAGE_TYPES),
        }),
    )
    remove_image = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "visually-hidden", "data-remove-image": ""}),
    )

    class Meta:
        model = Product
        fields = ["name", "description", "price", "quantity", "color", "image"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remember the image the product had before this edit, so a replaced one can be deleted
        self._original_image = self.instance.image.name if self.instance.pk and self.instance.image else ""
        if self.instance.pk is None and self.initial.get("quantity") is None:
            self.initial["quantity"] = 1

        # Swatches to show. A colour name saved earlier (e.g. from the admin) that isn't a preset
        # gets its own swatch, so editing the product doesn't lose it.
        self.color_choices = list(PRESET_COLORS)
        saved = (self.initial.get("color") or "").strip().lower()
        if COLOR_NAME.match(saved) and saved not in dict(self.color_choices):
            self.color_choices.append((saved, saved.title()))

    # ----- values the template needs for the colour picker -----

    @property
    def selected_color(self):
        return (self["color"].value() or "").strip().lower()

    @property
    def custom_color(self):
        return self.selected_color if HEX_COLOR.match(self.selected_color) else ""

    # ----- validation -----

    def clean_name(self):
        name = clean_text(self.cleaned_data["name"])
        if not name:
            raise forms.ValidationError("Give the product a name.")
        return name

    def clean_description(self):
        description = clean_text(self.cleaned_data["description"])
        if not description:
            raise forms.ValidationError("Add a short description.")
        return description

    def clean_color(self):
        color = self.cleaned_data["color"].strip().lower()
        if color in dict(self.color_choices) or HEX_COLOR.match(color):
            return color
        raise forms.ValidationError("Pick one of the colours, or choose a custom one.")

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if not isinstance(image, UploadedFile):
            return image  # nothing new uploaded: keep the current image

        if Path(image.name).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            raise forms.ValidationError("Upload a JPG, PNG, WebP or GIF image.")
        if image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError("Images must be 5 MB or smaller.")

        # forms.ImageField has already opened the file with Pillow and set content_type
        # from what the file really is, not from what the browser claimed.
        extension = ALLOWED_IMAGE_TYPES.get(getattr(image, "content_type", None))
        if extension is None:
            raise forms.ValidationError("Upload a JPG, PNG, WebP or GIF image.")

        # Save under a random name so uploads never clash or carry odd file names
        image.name = f"{uuid.uuid4().hex}{extension}"
        return image

    # ----- saving -----

    def save(self, commit=True):
        product = super().save(commit=False)
        uploaded_new = isinstance(self.cleaned_data.get("image"), UploadedFile)
        if self.cleaned_data.get("remove_image") and not uploaded_new:
            product.image = None

        if commit:
            product.save()
            self.delete_replaced_image()
        return product

    def delete_replaced_image(self):
        """After saving: delete the old image file if it was replaced or removed."""
        current = self.instance.image.name if self.instance.image else ""
        if self._original_image and self._original_image != current:
            default_storage.delete(self._original_image)
