from django.urls import path

from . import views

app_name = "student_side"

urlpatterns = [
    path("", views.start, name="start"),
    path("new/", views.register, name="register"),
    path("sign-in/", views.unlock, name="unlock"),
    path("edit/", views.edit, name="edit"),
    path("done/", views.done, name="done"),
]
