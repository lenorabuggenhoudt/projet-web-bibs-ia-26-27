import io
import csv
import os
import zipfile
from .models import *
from .utils import *
from pathlib import Path
from Bio import SeqIO
from django.shortcuts import render
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import render
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from .utils import _plasmids_in_zip, extract_dict_mapping_file
from django.contrib import messages
from django.shortcuts import redirect

def televersement(request) :
    """ Page d'accueil du televersement """
    return render(request, "simulator/upload.html", {})

def televersement_collection(request) :
    """ Formulaire de televersement d'une collection """
    return render(request, "simulator/upload_collection.html", {})

def televersement_template(request) :
    """ Formulaire de televersement d'un template """
    return render(request, "simulator/upload_template.html", {})

def televersement_correspondance(request) :
    """ Formulaire de televersement d'une correspondance """
    return render(request, "simulator/upload_correspondance.html", {})


UPLOAD_COLLECTION_PAGE = "simulator/upload_collection.html"

def upload_collection(request) :
    """ Televerse une collection à partir des informations données dans le form """
    # raccourcis pour les erreurs
    def error(msg):
        return render(request, UPLOAD_COLLECTION_PAGE, {"error": msg})

    if request.method == "GET":
        return render(request, UPLOAD_COLLECTION_PAGE, {})
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST": # toujours vrai
        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_collection") or "").strip()
        file_collection = request.FILES.get("collection_file")
        name_collection = name
        # vérification 
        if not name: 
            return error("Le nom de la collection est obligatoire.")
        if len(name) > 20:
            return error("Le nom de la collection doit faire 20 caractères maximum.") # pour que ce soit corda avec la bd
        if not (file_collection):
            return error("La collection (format .zip) est obligatoire") 
    
        is_public = request.POST.get("is_public") == "on"

        # Vérification du zip
        try:
            plasmid_ids = _plasmids_in_zip(file_collection)
        except zipfile.BadZipFile:
            return error("L'archive de séquences n'est pas un fichier .zip valide.")
        if not plasmid_ids:
            return error("Aucun fichier .gb trouvé dans l'archive.")

        with zipfile.ZipFile(file_collection) as f:
            plasmids = {
                Path(n).stem: f.read(n)
                for n in f.namelist()
                if is_genbank_member(n)
            }
        user = request.user
        # verification unicité du nom de la colelction à téléverser
        if is_public :
            if (CollectionPlasmids.objects.filter(name=name).exists()):
                            return error(f"Le nom « {name} » existe déjà comme collection publique.")
        else :
            if (CollectionPlasmids.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos collections.")
    

        # On créer l'instance
        try:
            with transaction.atomic(): # permet l'annulation si erreur
                # path_zip est un FilePathField (juste un chemin) : on écrit le zip nous-mêmes
                zip_name = default_storage.save(f"plasmids/collections/{name}.zip", file_collection)
                collection = CollectionPlasmids.objects.create(
                    name=name,
                    is_public=is_public,
                    owner=user,
                    path_zip=default_storage.path(zip_name)
                )

                # On ajoute tous les plasmides de la collection dans la base
                # si la collection à créer est publique et que certains plasmids étaient privé, on les mets à publics
                
                for id_p, file_content in plasmids.items():
                    # On vérifie si le plasmids existe
                    plasmid = Plasmid.objects.filter(id_plasmid=id_p).first()
                    if plasmid:
                        # Si la collection ets publique on rend le palsmid public
                        if is_public and not plasmid.is_public:
                            plasmid.is_public = True
                            plasmid.save(update_fields=["is_public"])

                    else: # on créer l'instance du plasmid
                        record = SeqIO.read(io.StringIO(file_content.decode("utf-8")), "genbank")
                        plasmid = Plasmid(
                            id_plasmid=id_p,
                            is_public=is_public,
                            sequence=str(record.seq),
                            length=len(record.seq),
                        )
                        plasmid.file_gb.save(
                            f"{id_p}.gb",
                            ContentFile(file_content),
                            save=True
                        )

                    # associe plasmid et collection
                    collection.plasmids_in.add(plasmid)
                
                for p in plasmid_ids :
                    plasmid = Plasmid.objects.get(id_plasmid=p)
                    collection.plasmids_in.add(plasmid)

                messages.success(request, f"Televersement de « {name_collection} » réussi.")

        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return redirect("televersement")

UPLOAD_TEMPLATE_PAGE = "simulator/upload_template.html"


def upload_template(request) :
    """ Televerse un template à partir des informations données dans le form """
    #raccourcis pour les erreurs
    def error(msg):
        return render(request, UPLOAD_TEMPLATE_PAGE, {"error": msg})

    if request.method == "GET":
        return render(request, UPLOAD_TEMPLATE_PAGE, {})
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST": # toujours vrai
        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_template") or "").strip()
        file_template = request.FILES.get("template_file")

        # vérification 
        if not name: 
            return error("Le nom du template est obligatoire.")
        if len(name) > 20:
            return error("Le nom du template doit faire 20 caractères maximum.") # pour que ce soit corda avec la bd
        if not file_template:
            return error("Le template (format .xlsx) est obligatoire.")

        # Vérification format
        allowed_extensions = [".xlsx"]
        file_extension = os.path.splitext(file_template.name)[1].lower()

        if file_extension not in allowed_extensions:
            return error("Le template doit être au format .csv ou .xlsx.")
        
        is_public = request.POST.get("is_public") == "on"
        user = request.user
        # verification unicité du nom du template
        if is_public :
            if (Template.objects.filter(name=name).exists()):
                return error(f"Le nom « {name} » existe déjà comme template public.")
        else :
            if (Template.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos templates.")

        try:
            with transaction.atomic(): # permet l'annulation si erreur
                # on créer l'instance du template
                template = Template.objects.create(
                    name=name,
                    is_public=is_public,
                    owner=user,
                    file_csv=file_template
                )
                messages.success(request, f"Televersement de « {name} » réussi.")
        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return redirect("televersement")

UPLOAD_CORRESPONDANCE_PAGE = "simulator/upload_correspondance.html"

def upload_correspondance(request) :
    """ Televerse une correspondance à partir des informations données dans le form """
    # raccourcis pour les erreurs
    def error(msg):
        return render(request, UPLOAD_CORRESPONDANCE_PAGE, {"error": msg})

    if request.method == "GET":
        return render(request, UPLOAD_CORRESPONDANCE_PAGE, {})
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST": # toujours vrai
        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_correspondance") or "").strip()
        file_correspondance = request.FILES.get("correspondance_file")
        name_correspondance = name
        # vérification 
        if not name: 
            return error("Le nom de la correspondance est obligatoire.")
        if len(name) > 20:
            return error("Le nom de la correspondance doit faire 20 caractères maximum.") # pour que ce soit corda avec la bd
        if not file_correspondance:
            return error("Le fichier de correspondance (format .csv ou .xlsx) est obligatoire.")

        # Vérification format
        allowed_extensions = [".csv"]
        file_extension = os.path.splitext(file_correspondance.name)[1].lower()

        if file_extension not in allowed_extensions:
            return error("Le fichier de correspondance doit être au format .csv ou .xlsx.")
        
        is_public = request.POST.get("is_public") == "on"
        user = request.user

        # verification unicité du nom de la correspondance
        if is_public :
            if (Correspondance.objects.filter(name=name).exists()):
                return error(f"Le nom « {name} » existe déjà comme une correspondance public.")
        else :
            if (Correspondance.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos correspondances.")

        try:
            with transaction.atomic(): # permet l'annulation si erreur
                # On vérifie que chacun des palsmids décrit existe
                mapping = extract_dict_mapping_file(file_correspondance)
                for p in list(mapping.keys()) :
                    try:
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                    except Plasmid.DoesNotExist:
                        raise ValueError(f"Plasmid {p} introuvable en base")
                # on créer l'instance de la correspondance
                correspondance = Correspondance(
                    owner=user,
                    is_public=is_public,
                    name= name,
                )
                correspondance.file_csv.save(
                    file_correspondance.name,
                    file_correspondance,
                    save=True
                )
                for pid, (name, type_moclo) in mapping.items() :
                    plasmid = Plasmid.objects.get(id_plasmid=pid)
                    PlasmideCorrespondance.objects.create(
                        correspondance=correspondance,
                        plasmid=plasmid,
                        name=name,
                        type=type_moclo,
                    )

                messages.success(request, f"Televersement de « {name_correspondance} » réussi.")

        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return redirect("televersement")
    