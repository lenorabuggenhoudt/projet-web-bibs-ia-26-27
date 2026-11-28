import os
import zipfile
from pathlib import Path
from django.shortcuts import render
from Bio import SeqIO
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import render
import io
import csv
from django.core.files.base import ContentFile
from .models import *
from .utils import *
from .views import _plasmids_in_zip



def televersement(request) :
    return render(request, "simulator/upload.html", {})


def televersement_collection(request) :
    return render(request, "simulator/upload_collection.html", {})

def televersement_template(request) :
    return render(request, "simulator/upload_template.html", {})

def televersement_correspondance(request) :
    return render(request, "simulator/upload_correspondance.html", {})



UPLOAD_COLLECTION_PAGE = "simulator/upload_collection.html"


def upload_collection(request) :

    #ptit raccourcis pour les erreurs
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

        # vérification 
        if not name: 
            return error("Le nom de la campagne est obligatoire.")
        if len(name) > 20:
            return error("Le nom de la campagne doit faire 20 caractères maximum.") # pour que ce soit corda avec la bd
        if not (file_collection):
            return error("La collection (format .zip) est obligatoire") 
    
        is_public = request.POST.get("is_public") == "on"

        # Vérif du zip : utile dans les deux cas -> AVANT le test de connexion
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

        # Connecté : on enregistre tout
        user = request.user

        # verification unicité
        if is_public :
            if (CollectionPlasmids.objects.filter(name=name).exists()):
                            return error(f"Le nom « {name} » existe déjà comme collection publique.")
        else :
            if (CollectionPlasmids.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos collections.")
        
        saved_files = []  # fichiers écrits sur le disque, à supprimer si ça plante

        # On enregistre tout !
        try:
            with transaction.atomic(): # permet l'annulation si erreur

                # path_zip est un FilePathField (juste un chemin) : on écrit le zip nous-mêmes
                zip_name = default_storage.save(f"plasmids/collections/{name}.zip", file_collection)
                saved_files.append(zip_name)
                collection = CollectionPlasmids.objects.create(
                    name=name,
                    is_public=is_public,
                    owner=user,
                    path_zip=default_storage.path(zip_name)
                    #list_id_plasmids_in=plasmid_ids,
                )

                # On add the palsmids of the collection in the DB. 
                # If the collection is public and some plasmids were private we change their visibility to publi
                
                for id_p, file_content in plasmids.items():

                    # Check whether the plasmid already exists
                    plasmid = Plasmid.objects.filter(id_plasmid=id_p).first()

                    if plasmid:
                        # If the collection is public, make the existing plasmid public
                        if is_public and not plasmid.is_public:
                            plasmid.is_public = True
                            plasmid.save(update_fields=["is_public"])

                    else:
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

        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return render(request, "simulator/upload_collection.html", {"televersement" : name})


UPLOAD_TEMPLATE_PAGE = "simulator/upload_template.html"


def upload_template(request) :

    #ptit raccourcis pour les erreurs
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

        # Connecté : on enregistre tout
        user = request.user

        # verification unicité
        if is_public :
            if (Template.objects.filter(name=name).exists()):
                return error(f"Le nom « {name} » existe déjà comme template public.")
        else :
            if (Template.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos templates.")
        

        # On enregistre tout !
        try:
            with transaction.atomic(): # permet l'annulation si erreur

                template = Template.objects.create(
                    name=name,
                    is_public=is_public,
                    owner=user,
                    file_csv=file_template
                    #list_id_plasmids_in=plasmid_ids,
                )

        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return render(request, "simulator/upload_template.html", {"televersement" : name})
    


# ---- extract plasmids used in correspondance file
def extract_dict_mapping_file(f):
    """
    f : fichier (InMemoryUploadedFile).
    Return {id_plasmid: (name, type)}
    """
    reader = csv.DictReader(io.StringIO(f.read().decode("utf-8")), delimiter=";")
    mapping = {}
    for row in reader:
        pid = (row["pID"] or "").strip()
        name = (row["Name"] or "").strip()
        type_moclo = (row.get("Type") or "").strip()
        if pid:
            mapping[pid] = (name, type_moclo)
    return mapping

# -----


UPLOAD_CORRESPONDANCE_PAGE = "simulator/upload_correspondance.html"

def upload_correspondance(request) :

    #ptit raccourcis pour les erreurs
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

        # Connecté : on enregistre tout
        user = request.user

        # verification unicité
        if is_public :
            if (Correspondance.objects.filter(name=name).exists()):
                return error(f"Le nom « {name} » existe déjà comme une correspondance public.")
        else :
            if (Correspondance.objects.filter(name=name, owner=user).exists()):
                return error(f"Le nom « {name} » existe déjà dans vos correspondances.")
        

        # On enregistre tout !
        try:
            with transaction.atomic(): # permet l'annulation si erreur

                mapping = extract_dict_mapping_file(file_correspondance)
                for p in list(mapping.keys()) :
                    try:
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                    except Plasmid.DoesNotExist:
                        raise ValueError(f"Plasmid {p} introuvable en base")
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

        except Exception as e:
            return error(f"Erreur pendant le televersement : {e}")

        return render(request, "simulator/upload_correspondance.html", {"televersement" : name})

