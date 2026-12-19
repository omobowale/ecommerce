from django.conf import settings
from django.contrib import admin

from .stats import build_dashboard


class StoreAdminSite(admin.AdminSite):
    """The admin site, branded with the shop's name, with a dashboard on its home page."""

    index_title = "Dashboard"

    @property
    def site_header(self):
        return settings.STORE_NAME

    @property
    def site_title(self):
        return f"{settings.STORE_NAME} admin"

    def index(self, request, extra_context=None):
        context = {"dashboard": build_dashboard(request.user)}
        context.update(extra_context or {})
        return super().index(request, context)
