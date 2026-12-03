import os
from pathlib import Path
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from Bio import SeqIO
from django.db.models import Q, Count, Min
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.shortcuts import render, redirect, get_object_or_404
import io
import csv
from django.core.files.base import ContentFile
from django.core.files import File
from django.contrib.auth.decorators import login_required
from .models import *
from simulator.models import *
from simulator.utils import *
from simulator.views import *
from django.core.paginator import Paginator



UPLOAD_TEMPLATE_PAGE = "designer/upload_modified.html"

# ptit raccourci pour les erreurs
def error(request, msg, id_template):
    return render(request, UPLOAD_TEMPLATE_PAGE, {"error": msg, "id_template" : id_template})

@login_required
def upload_modified_template(request, id_template):
    """ Televersement d'un fichier existant dans la abse pour le modifier """

    # Vérification de l'existence du template
    template = Template.objects.filter(id=id_template).first()

    if not template:
        return error(request, "L'identifiant du template n'est pas valide", id_template)

    if not (template.owner == request.user) :
        return error(request, "Vous n'avez pas accès à ce template.", id_template)

    if request.method == "GET":
        return render(request, UPLOAD_TEMPLATE_PAGE, {})

    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    # On récupère les infos (lecture formulaire)
    name = (request.POST.get("name_template") or "").strip()
    file_template = request.FILES.get("template_file")

    # Vérification
    if not name:
        return error(request, "Le nom du template est obligatoire.", id_template)

    if len(name) > 20:
        return error(request, "Le nom du template doit faire 20 caractères maximum.", id_template)

    if not file_template:
        return error(request, "Le template (format .xlsx) est obligatoire.", id_template)

    # Vérification format
    allowed_extensions = [".xlsx"]
    file_extension = os.path.splitext(file_template.name)[1].lower()

    if file_extension not in allowed_extensions:
        return error(request, "Le template doit être au format .xlsx.")

    is_public = request.POST.get("is_public") == "on"

    # Connecté : on enregistre tout
    user = request.user

    # Vérification unicité
    if is_public:
        if Template.objects.filter(name=name, is_public=True).exclude(id=id_template).exists():
            return error(request, f"Le nom « {name} » existe déjà comme template public.", id_template)
    else:
        if Template.objects.filter(name=name, owner=user, is_public=False).exclude(id=id_template).exists():
            return error(request, f"Le nom « {name} » existe déjà dans vos templates.", id_template)

    # On modifie le template existant !
    try:
        with transaction.atomic():

            print("AVANT :", template.id)

            template.name = name
            template.is_public = is_public
            template.owner = user
            template.file_csv = file_template

            template.full_clean()
            template.save()

            print("APRÈS :", template.id)

            print("Nombre de templates :", Template.objects.count())
            return render(request, "designer/upload_modified.html", {
                    "televersement": name, "id_template" : id_template 
            })
            
    except Exception as e:
        return error(request, f"Erreur pendant le téléversement : {e}", id_template)

    return render(request, "designer/upload_modified.html", {
        "televersement": name, "id_template" : id_template
    })


@login_required
def modify_template(request, id_template) :

    # vérification de propriteaire
    if (Template.objects.filter(id=id_template).first()) :
        template = Template.objects.filter(id=id_template).first()
        if (template.owner == request.user) :
            return render(request, f"designer/upload_modified.html", {
                'id_template': id_template,
            })
        else :
            return error(request, "Vous n'avez pas accès à ce template.", id_template)

    else :
        return error(request, "L'identifiant du template n'est pas valide", id_template)
