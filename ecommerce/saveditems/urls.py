from django.urls import path
from saveditems.views import saved_list, save_item

urlpatterns = [
    path("saved/", saved_list, name="saved_list"),
    path("saved/add/<int:productId>", save_item, name="save_item")
]