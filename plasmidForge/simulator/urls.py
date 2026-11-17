from django.urls import path


from . import views

urlpatterns = [
    path("", views.home, name="simulator-home"),

    path("find-templates", views.see_public_campagne_template, name="simulator-find-templates"),
    path("find-plasmid", views.see_plasmid, name="simulator-find-plasmid"),
    path("simulate-campaign", views.see_simulate_campagne, name="simulate-campagne"),
    path("find-plamids-collection", views.see_collections_plasmids, name="plasmid-collections"),
    path("results-InSillyCo/<str:name_campaign>", views.see_results, name="results"),
    path("download/collection/<str:collection_name>/",views.download_collection,name="download_collection"),
    path("download/template/<str:template_name>/",views.download_template,name="download_template")
]
