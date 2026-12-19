from decimal import Decimal
from io import BytesIO
from pathlib import Path
import re
from urllib.request import Request, urlopen

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from PIL import Image, ImageOps

from productSystem.models import Product


PRODUCTS = [
    ("Wireless Mouse", "Slim ergonomic mouse with quiet clicks and USB receiver.", "18.99", 24, "#1e90ff"),
    ("Mechanical Keyboard", "Compact keyboard with tactile switches and RGB backlight.", "64.50", 12, "#2f3542"),
    ("USB-C Hub", "Seven-port hub with HDMI, USB, SD, and Ethernet connections.", "39.95", 18, "#708090"),
    ("Noise-Canceling Headphones", "Over-ear headphones with wireless audio and long battery life.", "89.99", 9, "#111111"),
    ("Portable Speaker", "Water-resistant Bluetooth speaker for indoor and outdoor use.", "34.50", 16, "#ff6b6b"),
    ("Smart Watch", "Fitness and notification watch with a bright touch display.", "129.00", 7, "#20242a"),
    ("Phone Stand", "Adjustable desk stand for phones and small tablets.", "16.25", 30, "#c0c0c0"),
    ("Webcam HD", "1080p webcam with built-in microphone and privacy cover.", "49.99", 11, "#1c1c1c"),
    ("Desk Lamp", "Dimmable LED lamp with warm and cool light modes.", "27.75", 20, "#f4d03f"),
    ("Table Fan", "Quiet personal fan with three speed settings.", "22.40", 14, "#87ceeb"),
    ("Ceramic Coffee Mug", "Large glazed mug for coffee, tea, or hot chocolate.", "12.50", 32, "#e8dcc5"),
    ("Stainless Water Bottle", "Double-wall insulated bottle that keeps drinks cold.", "24.99", 25, "#4682b4"),
    ("Insulated Lunch Bag", "Leak-resistant lunch bag with a padded shoulder strap.", "21.00", 19, "#556b2f"),
    ("Backpack", "Daily backpack with padded laptop compartment.", "48.75", 13, "#36454f"),
    ("Travel Organizer", "Compact organizer for cables, chargers, and accessories.", "19.50", 22, "#d2691e"),
    ("Cotton Throw Blanket", "Soft woven throw for couches and reading corners.", "31.25", 15, "#dda0dd"),
    ("Memory Foam Pillow", "Medium-firm pillow with breathable removable cover.", "36.00", 10, "#f5f5dc"),
    ("Bedside Clock", "Digital clock with alarm, snooze, and dimmable display.", "26.80", 17, "#9ca3af"),
    ("Essential Oil Diffuser", "Quiet aroma diffuser with timer and color-changing light.", "29.99", 8, "#b0e0e6"),
    ("Indoor Plant Pot", "Modern ceramic planter for desks and windowsills.", "14.75", 27, "#8fbc8f"),
    ("Yoga Mat", "Textured, non-slip exercise mat with carrying strap.", "32.50", 12, "#7c5295"),
    ("Dumbbell Set", "Pair of coated dumbbells for home strength workouts.", "44.00", 6, "#343a40"),
    ("Resistance Bands", "Set of five bands for mobility and strength training.", "18.50", 23, "#9acd32"),
    ("Waterproof Gym Bag", "Spacious ventilated bag for clothing and workout gear.", "42.25", 9, "#2e8b57"),
    ("Leather Notebook", "Hardcover ruled notebook with a refillable look.", "17.99", 28, "#8b4513"),
    ("Desk Organizer", "Wooden organizer for pens, notes, and small supplies.", "28.40", 16, "#deb887"),
    ("Monitor Stand", "Elevated stand with storage space underneath.", "35.75", 11, "#a0522d"),
    ("Task Chair Cushion", "Ergonomic memory foam cushion for desk chairs.", "33.20", 14, "#483d8b"),
    ("Fountain Pen", "Smooth-writing pen with a polished metal finish.", "15.75", 21, "#191970"),
    ("Reusable Grocery Bags", "Set of four washable bags with reinforced handles.", "13.50", 35, "#6b8e23"),
    ("Compact Tool Kit", "Home tool set with screwdriver, pliers, tape, and case.", "54.95", 8, "#b22222"),
    ("LED Flashlight", "Rechargeable high-lumen flashlight for emergencies.", "23.75", 18, "#ffd700"),
    ("Canvas Wall Art", "Minimal abstract print on stretched canvas.", "58.00", 5, "#cd853f"),
    ("Decorative Cushion", "Soft accent cushion with removable washable cover.", "20.50", 26, "#ff7f50"),
    ("Scented Candle", "Long-burning soy candle with a warm cedar fragrance.", "16.99", 29, "#f0e68c"),
    ("Puzzle Box Set", "Collection of three relaxing jigsaw puzzles.", "25.25", 13, "#9370db"),
    ("Board Game", "Family strategy board game for two to five players.", "39.50", 7, "#ff6347"),
    ("Playing Card Deck", "Water-resistant deck for travel and game nights.", "9.99", 40, "#dc143c"),
    ("Gift Card", "Digital gift card for use across the store.", "50.00", 50, "#20b2aa"),
    ("Tabletop Organizer", "Rotating organizer for craft and office supplies.", "30.75", 15, "#bc8f8f"),
]


from ._product_photos import PHOTOS


class Command(BaseCommand):
    help = "Seed demo products with curated photos, or refresh only their images."

    def add_arguments(self, parser):
        parser.add_argument(
            "--images-only", action="store_true",
            help="Refresh existing seeded products without changing other fields.",
        )

    def create_image(self, name, photo_url):
        import hashlib

        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        version = hashlib.sha256(photo_url.encode()).hexdigest()[:10]
        filename = f"{slug}-{version}.jpg"
        directory = Path(settings.MEDIA_ROOT) / "products"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        if path.is_file():
            with Image.open(path) as cached:
                cached.verify()
            return f"products/{filename}"

        request = Request(photo_url, headers={"User-Agent": "Mozilla/5.0 (Trove demo photos)"})
        with urlopen(request, timeout=30) as response:
            payload = response.read(15 * 1024 * 1024 + 1)
        if len(payload) > 15 * 1024 * 1024:
            raise ValueError("Photo exceeds the 15 MB download limit")
        with Image.open(BytesIO(payload)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((1200, 1200))
            temporary = path.with_suffix(".tmp")
            try:
                image.save(temporary, "JPEG", quality=88, optimize=True)
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        return f"products/{filename}"

    def handle(self, *args, **options):
        created = updated = skipped = 0
        failures = []
        for name, description, price, quantity, color in PRODUCTS:
            existing = Product.objects.filter(name=name)
            if options["images_only"] and not existing.exists():
                skipped += 1
                continue
            photo = PHOTOS.get(name)
            if not photo:
                failures.append(name)
                self.stderr.write(f"No curated photo for {name}; existing image retained.")
                continue
            try:
                image_name = self.create_image(name, photo["url"])
            except (OSError, ValueError) as error:
                failures.append(name)
                self.stderr.write(f"Could not fetch {name}: {error}; existing image retained.")
                continue
            if options["images_only"]:
                updated += existing.update(image=image_name)
            else:
                _, was_created = Product.objects.update_or_create(
                    name=name,
                    defaults={
                        "description": description, "price": Decimal(price),
                        "quantity": quantity, "color": color, "image": image_name,
                    },
                )
                created += int(was_created)
                updated += int(not was_created)
            self.stdout.write(f"Photo ready: {name}")

        self.stdout.write(f"{created} created, {updated} updated, {skipped} skipped.")
        if failures:
            raise CommandError(f"Photos unavailable for: {', '.join(failures)}. Rerun to retry.")

