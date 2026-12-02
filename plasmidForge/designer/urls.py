from django.urls import path
from simulator.urls import *
from . import views

urlpatterns = [
    path("", views.home, name="designer-home"),
    path("modify-template/<int:id_template>", views.modify_template, name='modify_template'),
    path("upload-modified-template/<int:id_template>", views.upload_modified_template, name='upload_modified_template'),
    path("designer-create-template", views.create_template, name='designer-create-template')
]