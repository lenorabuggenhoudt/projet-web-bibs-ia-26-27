from django.urls import path

from designer.urls import *
from . import views
from . import delete_views
from . import download_views
from . import upload_views

urlpatterns = [
    path("", views.home, name="simulator-home"),
    path("find-templates", views.see_public_campagne_template, name="simulator-find-templates"),
    path("find-plasmid", views.see_plasmid, name="simulator-find-plasmid"),
    
    path("simulate-campaign", views.see_simulate_campagne, name="simulate-campagne"),
    
    path("select-template-simulation", views.select_template_simulation, name="select-template-simulation"),
    path("select-collection-simulation", views.select_collection_simulation, name="select-collection-simulation"),
    path("select-correspondance-simulation", views.select_correspondance_simulation, name="select-correspondance-simulation"),
    
    path("find-correspondance", views.see_correspondances, name="see-correspondance"),
    path("find-plamids-collection", views.see_collections_plasmids, name="plasmid-collections"),
    path("find-campaign", views.see_campagnes, name="see-campagnes"),
    path("results-InSillyCo/<str:name_campaign>", views.see_results, name="results"),
    
    path("download/collection/<int:collection_id>/",download_views.download_collection,name="download_collection"),
    path("download/correspondance/<int:correspondance_id>/",download_views.download_correspondance,name="download_correspondance"),
    path("download/template/<int:template_id>/",download_views.download_template,name="download_template"),
    path("download/plasmid/<int:plasmid_id>/",download_views.download_plasmid,name="download_plasmid"),
    path("download/primer/<int:primer_id>/",download_views.download_primer,name="download_primer"),
    path("download/concentration/<int:concentration_id>/",download_views.download_concentration,name="download_concentration"),
    path("download/campagne/<int:campagne_id>/",download_views.download_campagne,name="download_campagne"),


    path("extraction", views.extraction, name="accessible-data"),
    
    path("televersement", upload_views.televersement, name="televersement"),
    path("televersement-collection", upload_views.televersement_collection, name="televersement-collection"),
    path("televersement-template", upload_views.televersement_template, name="televersement-template"),
    path("televersement-correspondance", upload_views.televersement_correspondance, name="televersement-correspondance"),
    path("upload-collection", upload_views.upload_collection, name="upload-collection"),
    path("upload-template", upload_views.upload_template, name="upload-template"),
    path("upload-correspondance", upload_views.upload_correspondance, name="upload-correspondance"),

    path("download/all-collections/", download_views.download_all_collections,name="download_all_collections"),
    path("download/all-campagnes/", download_views.download_all_campagnes,name="download_all_campagnes"),
    path("download/all-plasmids/", download_views.download_all_plasmids,name="download_all_plasmids"),
    path("download/all-templates/", download_views.download_all_templates,name="download_all_templates"),
    path("download/all-correspondances/", download_views.download_all_correspondances,name="download_all_correspondances"),
    path("download/selection-plasmids/", download_views.download_selection_plasmids,name="download_selection_plasmids"),

    path("details/campagne/<int:campagne_id>/",views.details_campagne,name="details_campagne"),
    path("plasmid/<int:plasmid_id>/sequence", views.fragment_sequence, name="fragment_sequence"),


    
    path("templates/<int:template_id>/delete/", delete_views.delete_template, name="delete_template"),
    path("collection/<int:collection_id>/delete/", delete_views.delete_collection, name="delete_collection"),
    path("correspondance/<int:correspondance_id>/delete/", delete_views.delete_correspondance, name="delete_correspondance"),
    
]
