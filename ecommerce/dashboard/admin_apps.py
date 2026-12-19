"""
Django's admin, using our admin site (see sites.py) instead of the default one.

This lives in its own module, not in apps.py: Django picks an app's config from the classes in
its apps.py, and importing AdminConfig there would give the "dashboard" app two candidates
("declares more than one default AppConfig").
"""
from django.contrib.admin.apps import AdminConfig


class StoreAdminConfig(AdminConfig):
    default_site = "dashboard.sites.StoreAdminSite"
