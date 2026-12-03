import os
import tempfile
import zipfile
from .models import *
from .utils import *
from pathlib import Path
from django.shortcuts import render
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator

from .views import *

def download_template(request, template_id) :
    """ Fonction qui download le template (le fichier lié) avec l'id 'template_id' """
    # Recuperation du template
    template = get_object_or_404(
        Template,
        id=template_id
    )
    # Check droits d'accès
    if not template.is_public:
        if not request.user.is_authenticated:
            raise Http404("Template not found")
        if template.owner != request.user and (template.owner not in get_user_same_team(request.user)) :
            raise Http404("Template not found")

    if not template.file_csv:
        raise Http404("Template file not found")

    return FileResponse(
        template.file_csv.open("rb"),
        as_attachment=True,
        filename=Path(template.file_csv.name).name
    )

def download_primer(request, primer_id) :
    """ Fonction qui download le primer (le fichier lié) avec l'id 'primer_id' """
    # Vérification que le primer existe et récupération
    primer = get_object_or_404(
        Primers,
        id=primer_id
    )
    # Check droits d'accès
    if not check_visibility(primer, request.user) :
        raise Http404("Primer not found")

    if not primer.file_csv:
        raise Http404("Primer file not found")

    return FileResponse(
        primer.file_csv.open("rb"),
        as_attachment=True,
        filename=Path(primer.file_csv.name).name
    )

def download_concentration(request, concentration_id) :
    """ Fonction qui download la concentration (le fichier lié) avec l'id 'concentration' """
    # Récupération et vérification qu'existe
    concentration = get_object_or_404(
        Concentrations,
        id=concentration_id
    )
    # Check droits d'accès
    if not check_visibility(concentration, request.user) :
        raise Http404("Concentration not found")

    if not concentration.file_csv:
        raise Http404("Concentration file not found")

    return FileResponse(
        concentration.file_csv.open("rb"),
        as_attachment=True,
        filename=Path(concentration.file_csv.name).name
    )

def download_plasmid(request, plasmid_id) :
    """ Fonction qui download le plasmid (le fichier .gb lié) avec l'id 'plasmid_id' """
    # Récupération si existe
    plasmid = get_object_or_404(
        Plasmid,
        id=plasmid_id
    )
    # Check droits d'accès
    if not plasmid.is_public:
        if not request.user.is_authenticated:
            raise Http404("Plasmid not found")
        if ( plasmid.collectionplasmids__owner != request.user and plasmid.collectionplasmids__owner not in get_user_same_team(request.user) ) :
            raise Http404("Plasmid not found")

    if not plasmid.file_gb:
            raise Http404("Plasmid file not found")
    
    return FileResponse(
        plasmid.file_gb.open("rb"),
        as_attachment=True,
        filename=Path(plasmid.file_gb.name).name
    )

def download_selection_plasmids(request):
    """ Fonction qui download uen sélection de plasmids """
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # obliger pour qu'on télécharge bien ceux aux quelles on a acces
    if request.user.is_authenticated:
        visibles = Q(is_public=True) | Q(collectionplasmids__owner=request.user) | Q(collectionplasmids__owner__in=get_user_same_team(request.user))
    else:
        visibles = Q(is_public=True)

    ids = request.POST.getlist("plasmides")
    plasmids = Plasmid.objects.filter(visibles, id__in=ids).distinct()

    temp_zip = tempfile.SpooledTemporaryFile()
    count = 0

    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for plasmid in plasmids:
            if plasmid.file_gb:
                with plasmid.file_gb.open("rb") as gb_file:
                    zf.writestr(
                        f"{plasmid.id_plasmid}.gb",
                        gb_file.read())
                count += 1

    if count == 0:
        temp_zip.close()
        raise Http404("Aucun plasmide selectionne n'est telechargeable")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="selection_plasmids.zip"
    )

def download_collection(request, collection_id) :
    """ Fonction qui download la collection (le fichier .zip lié) avec l'id 'collection_id' """
    collection = get_object_or_404(
        CollectionPlasmids,
        id=collection_id
    )
    # Check droits d'accès
    if not check_visibility(collection, request.user):
        raise Http404("Collection not found")

    file_path = collection.path_zip

    if not os.path.isfile(file_path):
        raise Http404("File not found")

    return FileResponse(
        open(file_path, "rb"),
        as_attachment=True,
        filename=os.path.basename(file_path)
    )

def download_correspondance(request, correspondance_id) :
    """ Fonction qui download la correspondance (le fichier lié) avec l'id 'correspondance_id' """
    correspondance = get_object_or_404(
        Correspondance,
        id=correspondance_id
    )
    # Check droits d'accès
    if not correspondance.is_public:
        if not request.user.is_authenticated:
            raise Http404("Collection not found")
        if correspondance.owner != request.user and (correspondance.owner not in get_user_same_team(request.user)) :
            raise Http404("Collection not found")
    
    if not correspondance.file_csv:
        raise Http404("Template file not found")
    
    return FileResponse(
        correspondance.file_csv.open("rb"),
        as_attachment=True,
        filename=Path(correspondance.file_csv.name).name
    )

def download_campagne(request, campagne_id):
    """ Fonction qui download la campagne (et ses élements) (le dossier lié) avec l'id 'campagne_id' """
    campagne = get_object_or_404(Campagne, id=campagne_id)
    # Vérification des droits de visibilité
    if not check_visibility(campagne, request.user):
        raise Http404("Campagne not found")

    temp_file = create_campagne_zip(campagne)
    return FileResponse(
        temp_file,
        as_attachment=True,
        filename=f"{campagne.name}.zip",
        content_type="application/zip"
    )

def download_all_campagnes(request):
    """ Fonction qui download toutes les campagnes auxquelles l'utilisateur a accès (dans un .zip global) """
    if request.user.is_authenticated:
        campagnes = Campagne.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        ).distinct()
    else:
        campagnes = Campagne.objects.filter(is_public=True)

    temp_file = tempfile.SpooledTemporaryFile(
        max_size=10 * 1024 * 1024,
        mode="w+b"
    )

    with zipfile.ZipFile(temp_file, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for campagne in campagnes:
            # Zip de la campagne
            campagne_zip = create_campagne_zip(campagne)
            # ajout dans zip global
            zip_file.writestr(
                f"{campagne.name}_{campagne.id}.zip",
                campagne_zip.read()
            )
            campagne_zip.close()
    temp_file.seek(0)
    return FileResponse(
        temp_file,
        as_attachment=True,
        filename="all_campagnes.zip",
        content_type="application/zip"
    )

def download_all_collections(request):
    """ Fonction qui download toutes les collections auxquelles l'utilisateur a accès (dans un .zip global) """
    # vérification des droits d'accès
    if request.user.is_authenticated:
        collections = CollectionPlasmids.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        )
    else:
        collections = CollectionPlasmids.objects.filter(is_public=True)

    #temporary ZIP archive
    temp_zip = tempfile.SpooledTemporaryFile()
    count = 0
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for c in collections:
            file_path = c.path_zip
            if file_path and os.path.isfile(file_path):
                # Add each collection ZIP to the global ZIP
                zf.write(
                    file_path,
                    arcname=f"{c.name}.zip"
                )
                count += 1
    if count == 0:
        temp_zip.close()
        raise Http404("Aucune collection trouvées")

    temp_zip.seek(0)
    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_collections.zip"
    )

def download_all_plasmids(request):
    """ Fonction qui download tous les plasmids auquels l'utilisateur a accès (dans un .zip global) """
    # permissions
    if request.user.is_authenticated:
        plasmids = Plasmid.objects.filter(
            Q(is_public=True) | Q(collectionplasmids__owner=request.user) | Q(collectionplasmids__owner__in=get_user_same_team(request.user))
        )
    else:
        plasmids = Plasmid.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile()
    count = 0

    # Ajout dans le .zip global
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for plasmid in plasmids:
            if plasmid.file_gb:
                with plasmid.file_gb.open("rb") as gb_file:
                    zf.writestr(
                        os.path.basename(plasmid.file_gb.name),
                        gb_file.read())
                count += 1

    if count == 0:
        temp_zip.close()
        raise Http404("Pas de plasmids trouvés")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_plasmids.zip"
    )


def download_all_templates(request):
    """ Fonction qui download tous les templates auquels l'utilisateur a accès (dans un .zip global) """
    # Vérifie permissions
    if request.user.is_authenticated:
        templates = Template.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        )
    else:
        templates = Template.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024, mode="w+b")
    count = 0
    # Ajout dans le .zip global
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for template in templates:
            if template.file_csv:
                with template.file_csv.open("rb") as file:
                    filename = f"{template.pk}_{os.path.basename(template.file_csv.name)}"
                    zf.writestr(filename, file.read())
                count += 1

    if count == 0:
        temp_zip.close()
        raise Http404("Pas de templates trouvés")
    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_templates.zip"
    )


def download_all_correspondances(request):
    """ Fonction qui download toutes les correspondances auquelles l'utilisateur a accès (dans un .zip global) """
    # Vérification permissions
    if request.user.is_authenticated:
        correspondances = Correspondance.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        )
    else:
        correspondances = Correspondance.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024, mode="w+b")
    count = 0
    # Ajout dans le zip global
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for correspondance in correspondances:
            if correspondance.file_csv:
                with correspondance.file_csv.open("rb") as file:
                    filename = f"{correspondance.pk}_{os.path.basename(correspondance.file_csv.name)}"
                    zf.writestr(filename, file.read())
                count += 1

    if count == 0:
        temp_zip.close()
        raise Http404("No downloadable correspondances found")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_correspondances.zip"
    )


def extraction(request) :
    """ Fonction qui dirige vers un html avec tous les éléments de la base accessibles par l'utilisateurs"""
    context = {}
    # collections
    collections = CollectionPlasmids.objects.all()
    if request.user.is_authenticated:
        visible_collections = [c for c in collections if (c.is_public or c.owner == request.user or c.owner in get_user_same_team(request.user))]
    else:
        visible_collections = [c for c in collections if c.is_public]
    
    context['collections'] = visible_collections


    # plasmids
    plasmides = Plasmid.objects.all()
    nom_plasmids = [p for p in plasmides]
    if request.user.is_authenticated :
        visible_plasmids = [p for p in plasmides if (p.is_public or p.collectionplasmids__owner == request.user or p.collectionplasmids__owner in get_user_same_team(request.user) )] # à vérifier
    else :
        visible_plasmids = [p for p in plasmides if p.is_public]

    context['plasmids'] = visible_plasmids

    # correspondances
    correspondances = Correspondance.objects.all()
    if request.user.is_authenticated:
        visible_correspondances = [c for c in correspondances if (c.is_public or c.owner == request.user or c.owner in get_user_same_team(request.user))]
    else:
        visible_correspondances = [c for c in correspondances if c.is_public]
    
    context['correspondances'] = visible_correspondances

    # templates
    templates = Template.objects.all()
    if request.user.is_authenticated:
        visible_templates = [c for c in templates if (c.is_public or c.owner == request.user or c.owner in get_user_same_team(request.user))]
    else:
        visible_templates = [c for c in templates if c.is_public]
    
    context['templates'] = visible_templates

    # campagnes
    campagnes = Campagne.objects.all()
    if request.user.is_authenticated:
        visible_campagnes = [c for c in campagnes if (c.is_public or c.owner == request.user or c.owner in get_user_same_team(request.user))]
    else:
        visible_campagnes = [c for c in campagnes if c.is_public]
    
    context['campagnes'] = visible_campagnes

    return render(request, "simulator/extraction_from_db.html", context)
