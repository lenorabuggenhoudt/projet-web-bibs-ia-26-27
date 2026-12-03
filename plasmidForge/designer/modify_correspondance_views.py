import os
from django.db import transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from simulator.models import *
from simulator.utils import *
from simulator.views import *
from django.core.paginator import Paginator
from django.contrib import messages
from django.shortcuts import redirect

#ptit raccourcis pour les erreurs
def error(request, msg, id_correspondance):
    """ Function renvoyant un message à une page html """
    return render(request, UPLOAD_CORRESPONDANCE_PAGE, {"error": msg, "id_correspondance" : id_correspondance})


UPLOAD_CORRESPONDANCE_PAGE = "designer/upload_modified_correspondance.html"

@login_required # ssi utilisateur connecté
def upload_modified_correspondance(request, id_correspondance) :
    """ Televersement d'une correspondance existante (dont l'id est id_correspondance) dans la base pour la modifier """
    # Vérification de l'existence de la correspondance
    correspondance = Correspondance.objects.filter(id=id_correspondance).first()
    if not correspondance:
        return error(request, "L'identifiant de la collection n'est pas valide", id_correspondance)
    # Vérification droits de modifications
    if not (correspondance.owner == request.user) :
        return error(request, "Vous n'avez pas accès à cette collection.", id_correspondance)

    if request.method == "GET":
        return render(request, UPLOAD_CORRESPONDANCE_PAGE, { "id_correspondance": id_correspondance})
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST": # toujours vrai
        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_correspondance") or "").strip()
        correspondance_name = name
        file_correspondance = request.FILES.get("correspondance_file")

        # vérification 
        if not name: 
            return error(request, "Le nom de la correspondance est obligatoire.", id_correspondance)
        if len(name) > 20:
            return error(request, "Le nom de la correspondance doit faire 20 caractères maximum.", id_correspondance) # pour que ce soit corda avec la bd
        if not file_correspondance:
            return error(request, "Le fichier de correspondance (format .csv ou .xlsx) est obligatoire.", id_correspondance)

        # Vérification format
        allowed_extensions = [".csv"]
        file_extension = os.path.splitext(file_correspondance.name)[1].lower()

        if file_extension not in allowed_extensions:
            return error(request, "Le fichier de correspondance doit être au format .csv ou .xlsx.", id_correspondance)
        
        is_public = request.POST.get("is_public") == "on"

        user = request.user

        # verification unicité
        if is_public :
            if (Correspondance.objects.filter(name=name).exclude(id=id_correspondance).exists()):
                return error(request, f"Le nom « {name} » existe déjà comme une correspondance public.", id_correspondance)
        else :
            if (Correspondance.objects.filter(name=name, owner=user).exclude(id=id_correspondance).exists()):
                return error(request, f"Le nom « {name} » existe déjà dans vos correspondances.", id_correspondance)

        # On modifie
        try:
            with transaction.atomic(): # permet l'annulation si erreur

                mapping = extract_dict_mapping_file(file_correspondance)
                for p in list(mapping.keys()) :
                    try:
                        # on vérifie que le plasmid cité dans la correspondance existe
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                    except Plasmid.DoesNotExist:
                        raise ValueError(f"Plasmid {p} introuvable dans la base")
                correspondance.owner=user
                correspondance.is_public=is_public
                correspondance.name=name
                correspondance.file_csv.save(
                    file_correspondance.name,
                    file_correspondance,
                    save=True
                )
                for pid, (name, type_moclo) in mapping.items() :
                    plasmid = Plasmid.objects.get(id_plasmid=pid)
                    PlasmideCorrespondance.objects.update_or_create(
                    correspondance=correspondance,
                    plasmid=plasmid,
                    defaults={"name": name, "type": type_moclo,}
                )

                # on enleve les anciennes correspondances (celles avant la modification)
                PlasmideCorrespondance.objects.filter(
                    correspondance=correspondance
                ).exclude(plasmid__id_plasmid__in=mapping.keys()).delete()

                messages.success(request, f"La correspondance « {correspondance_name} » a bien été modifiée.")

                return redirect("see-correspondance")
                
        except Exception as e:
            return error(request, f"Erreur pendant le televersement : {e}", id_correspondance)

        return render(request, "simulator/see_correspondances.html", {"televersement" : correspondance_name, "id_correspondance" : id_correspondance})

@login_required
def modify_correspondance(request, id_correspondance) :
    """ Accès à la modification de la correspondance, ssi les conditions nécessaires sont réunies """
    # vérification de propriteaire
    if (Correspondance.objects.filter(id=id_correspondance).first()) :
        correspondance = Correspondance.objects.filter(id=id_correspondance).first()
        if (correspondance.owner == request.user) :
            return render(request, f"designer/upload_modified_correspondance.html", {'id_correspondance': id_correspondance})
        else :
            return error(request, "Vous n'avez pas accès à cette correspondance.", id_correspondance)
    else :
        return error(request, "L'identifiant de cette correspondance n'est pas valide", id_correspondance)
