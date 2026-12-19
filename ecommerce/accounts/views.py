from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from productSystem.models import Product

from .forms import LoginForm, SignUpForm


def _showcase():
    """A few real products for the decorative panel beside the login and signup forms."""
    return Product.objects.order_by("-id")[:3]


class StoreLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["showcase"] = _showcase()
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember"):
            self.request.session.set_expiry(0)  # log out when the browser closes
        user = form.get_user()
        messages.success(self.request, f"Welcome back, {user.first_name or user.get_username()}!")
        return response


class StoreLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, "You've been logged out. See you soon!")
        return response


def signup(request):
    if request.user.is_authenticated:
        return redirect("products_list")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = ""

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome to {settings.STORE_NAME}, {user.first_name}! Your account is ready.")
            return redirect(next_url or "products_list")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form, "next": next_url, "showcase": _showcase()})
