from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.StoreLoginView.as_view(), name="login"),
    path("logout/", views.StoreLogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
]
