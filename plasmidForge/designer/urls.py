from django.urls import path
from simulator.urls import *
from . import views

urlpatterns = [
    path("", views.home, name="designer-home"),
    path("modify-template/<int:id_template>", views.modify_template, name='modify_template'),
    
    path("upload-modified-template/<int:id_template>", views.upload_modified_template, name='upload_modified_template'),
    path("designer-create-template", views.create_template, name='designer-create-template'),

    path("modify-correspondance/<int:id_correspondance>", views.modify_correspondance, name='modify_correspondance'),
    path("upload-modified-correspondance/<int:id_correspondance>", views.upload_modified_correspondance, name='upload_modified_correspondance'),

    path("modify-collection/<int:id_collection>", views.modify_collection, name='modify_collection'),
    path("upload-modified-collection/<int:id_collection>", views.upload_modified_collection, name='upload_modified_collection'),

]