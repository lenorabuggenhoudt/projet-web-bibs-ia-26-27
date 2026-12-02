from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="designer-home"),
    path("create-template", views.create_template, name="designer-create-template"),
]