import io
from pathlib import Path
from Bio import SeqIO
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import render
from django.core.files.base import ContentFile
from django.contrib.auth.decorators import login_required
from simulator.models import *
from simulator.utils import *
from simulator.views import *
from django.core.paginator import Paginator
from django.contrib import messages
from django.shortcuts import redirect


# Fonction pour déziper les zip de plasmides
def _plasmids_in_zip(uploaded_zip):
    """Liste des id de plasmides (nom des .gb sans extension) contenus dans le zip uploadé."""
    with zipfile.ZipFile(uploaded_zip) as z:
        ids = [Path(n).stem for n in z.namelist() if is_genbank_member(n)]
    uploaded_zip.seek(0)  # on rembobine pour pouvoir enregistrer le fichier ensuite (lire dans le bon sens)
    return ids


UPLOAD_COLLECTION_PAGE = "designer/upload_modified_collection.html"

def error(request, msg, id_collection):
    """ Function renvoyant un message à une page html """
    return render(request, UPLOAD_COLLECTION_PAGE, {"error": msg, "id_collection" : id_collection})

@login_required
def upload_modified_collection(request, id_collection) :
    """ Televersement d'une collection existante (dont l'id est id_collection) dans la base pour la modifier """
    # Vérification de l'existence de la collection
    collection = CollectionPlasmids.objects.filter(id=id_collection).first()
    if not collection:
        return error(request, "L'identifiant de la collection n'est pas valide", id_collection)

    # Vérification des droits de modification
    if not (collection.owner == request.user) :
        return error(request, "Vous n'avez pas accès à cette collection.", id_collection)

    if request.method == "GET":
        return render(request, UPLOAD_COLLECTION_PAGE, { "id_collection": id_collection } )
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST": # toujours vrai
        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_collection") or "").strip()
        file_collection = request.FILES.get("collection_file")

        # vérification 
        if not name: 
            return error(request, "Le nom de la collection est obligatoire.", id_collection)
        if len(name) > 20:
            return error(request, "Le nom de la collection doit faire 20 caractères maximum.", id_collection) # pour que ce soit corda avec la bd
        if not (file_collection):
            return error(request, "La collection (format .zip) est obligatoire", id_collection) 
    
        is_public = request.POST.get("is_public") == "on"

        # Vérification du zip
        try:
            plasmid_ids = _plasmids_in_zip(file_collection)
        except zipfile.BadZipFile:
            return error(request, "L'archive de séquences n'est pas un fichier .zip valide.", id_collection)
        if not plasmid_ids:
            return error(request, "Aucun fichier .gb trouvé dans l'archive.", id_collection)

        with zipfile.ZipFile(file_collection) as f:
            plasmids = {
                Path(n).stem: f.read(n)
                for n in f.namelist()
                if is_genbank_member(n)
            }

        user = request.user

        # verification unicité
        if is_public :
            if (CollectionPlasmids.objects.filter(name=name).exclude(id=id_collection).exists()):
                return error(request, f"Le nom « {name} » existe déjà comme collection publique.", id_collection)
        else :
            if (CollectionPlasmids.objects.filter(name=name, owner=user).exclude(id=id_collection).exists()):
                return error(request, f"Le nom « {name} » existe déjà dans vos collections.", id_collection)
        
        saved_files = []  # fichiers écrits sur le disque, à supprimer si ça plante

        # Modification de la collection, ajout des plasmids si nécessaire
        try:
            with transaction.atomic(): # permet l'annulation si erreur
                # path_zip est un FilePathField (juste un chemin) : on écrit le zip nous-mêmes
                zip_name = default_storage.save(f"plasmids/collections/{name}.zip", file_collection)
                saved_files.append(zip_name)
                collection.name=name
                collection.is_public=is_public
                collection.path_zip=default_storage.path(zip_name)
                collection.save()

                # On ajoute les palsmids de la collection dans la DB. 
                # Si la collection est publique et que certains plasmids sont en privé on change leur visibilité à public
                
                for id_p, file_content in plasmids.items():
                    # On vérifie si le plasmid existe pas déjà dans la base
                    plasmid = Plasmid.objects.filter(id_plasmid=id_p).first()
                    # si le plasmid existe :
                    if plasmid: 
                        # si la collection est publique, on le rend public
                        if is_public and not plasmid.is_public:
                            plasmid.is_public = True
                            plasmid.save(update_fields=["is_public"])
                    else:
                        # on créer le plasmid
                        record = SeqIO.read(io.StringIO(file_content.decode("utf-8")), "genbank")
                        enzyme = []
                        for feature in record.features:
                            if feature.type == "protein_bind":
                                enzyme.append(feature.qualifiers["label"][0])
                        enzyme = ";".join(enzyme)

                        plasmid = Plasmid(
                            id_plasmid=id_p,
                            is_public=is_public,
                            sequence=str(record.seq),
                            length=len(record.seq),
                            enzyme=enzyme,
                        )
                        plasmid.file_gb.save(
                            f"{id_p}.gb",
                            ContentFile(file_content),
                            save=True
                        )
                    # associe plasmid et collection
                    collection.plasmids_in.add(plasmid)
                # lien many to many
                for p in plasmid_ids :
                    plasmid = Plasmid.objects.get(id_plasmid=p)
                    collection.plasmids_in.add(plasmid)
                messages.success(request, f"La collection « {name} » a bien été modifiée.")
        except Exception as e:
            return error(request, f"Erreur pendant le televersement : {e}", id_collection)

        return redirect("plasmid-collections")


@login_required
def modify_collection(request, id_collection) :
    """ Accès à la modification de la collection, ssi les conditions nécessaires sont réunies """
    # vérification de propriteaire
    if (CollectionPlasmids.objects.filter(id=id_collection).first()) :
        template = CollectionPlasmids.objects.filter(id=id_collection).first()
        if (template.owner == request.user) :
            return render(request, f"designer/upload_modified_collection.html", {'id_collection': id_collection})
        else :
            return error(request, "Vous n'avez pas accès à cette collection.", id_collection)
    else :
        return error(request, "L'identifiant de cette collection n'est pas valide", id_collection)
