"""Explicit demo photo choices; source pages are retained for attribution/review.

Pexels license: https://www.pexels.com/license/
These illustrate demo product categories, not exact models or specifications.
"""

PHOTO_IDS = {
    "Wireless Mouse": 7172694,
    "Mechanical Keyboard": 36203655,
    "USB-C Hub": 7742586,
    "Noise-Canceling Headphones": 5269735,
    "Portable Speaker": 4917455,
    "Smart Watch": 39076661,
    "Phone Stand": 2587993,
    "Desk Lamp": 28461167,
    "Table Fan": 8102643,
    "Ceramic Coffee Mug": 9261415,
    "Stainless Water Bottle": 2832062,
    "Insulated Lunch Bag": 8988500,
    "Backpack": 16359294,
    "Travel Organizer": 9185998,
    "Cotton Throw Blanket": 30350479,
    "Memory Foam Pillow": 13245207,
    "Bedside Clock": 5942143,
    "Essential Oil Diffuser": 6914656,
    "Indoor Plant Pot": 6968197,
    "Yoga Mat": 4028197,
    "Dumbbell Set": 15442382,
    "Resistance Bands": 4920436,
    "Waterproof Gym Bag": 8555349,
    "Leather Notebook": 6690902,
    "Desk Organizer": 8489056,
    "Monitor Stand": 31726724,
    "Task Chair Cushion": 13814960,
    "Fountain Pen": 7431849,
    "Reusable Grocery Bags": 5719885,
    "Compact Tool Kit": 8985918,
    "LED Flashlight": 18678168,
    "Canvas Wall Art": 26424656,
    "Decorative Cushion": 37023122,
    "Scented Candle": 6311846,
    "Puzzle Box Set": 5484671,
    "Board Game": 5649413,
    "Playing Card Deck": 1796794,
    "Gift Card": 10907272,
    "Tabletop Organizer": 36111407,
}

PHOTOS = {
    name: {
        "url": f"https://images.pexels.com/photos/{photo_id}/pexels-photo-{photo_id}.jpeg?auto=compress&cs=tinysrgb&w=1200",
        "source": f"https://www.pexels.com/photo/{photo_id}/",
        "license": "https://www.pexels.com/license/",
    }
    for name, photo_id in PHOTO_IDS.items()
}

PHOTOS["Webcam HD"] = {
    "url": "https://upload.wikimedia.org/wikipedia/commons/5/55/Webcam_01.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Webcam_01.jpg",
    "author": "Pmwiki1",
    "license": "https://creativecommons.org/publicdomain/zero/1.0/",
}
