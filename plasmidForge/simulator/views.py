import os
import zipfile
import base64
from pathlib import Path
from django.shortcuts import render
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
import tempfile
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
from .models import *
from .utils import *
from .recherche import RecherchePlasmidForm
from django.core.paginator import Paginator

ELEMENTS_PAR_PAGE = 50

TRIS_PLASMID = {
    "id": "id_plasmid",
    "nom": "nom_tri",
    "longueur": "length",
    "visibilite": "is_public",
}

def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    list_of_users = get_user_same_team(request.user)
    print("LISTE USERS : ", list_of_users)
    visibles = Q(is_public=True)
    if request.user.is_authenticated :
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    templates = Template.objects.filter(visibles)

    # select_related va chercher le proprietaire dans la meme requete
    templates = templates.select_related("owner")
    templates = templates.order_by("name")

    pages = Paginator(templates, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    context = {
        "page" : page,
        "total" : pages.count,
    }
    return render(request, "simulator/see_public_templates.html", context)

def download_template(request, template_id) :
    print("Template pk : ", template_id)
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

def see_plasmid(request):
    # Un plasmide est visible s'il est public, ou s'il appartient à l'utilisatrice connectée
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(collectionplasmids__owner=request.user)  # all the palsmids in a collection owned by the user
        visibles |= Q(collectionplasmids__owner__in=get_user_same_team(request.user))

    plasmides = Plasmid.objects.filter(visibles).distinct()

    form = RecherchePlasmidForm(request.GET or None)

    if form.is_bound and not form.is_valid():
        plasmides = plasmides.none()
    elif form.is_valid():
        critere = form.cleaned_data
        if critere["q"]:
            plasmides = plasmides.filter(entrees__name__icontains=critere["q"])
        if critere["motif"]:
            plasmides = plasmides.filter(sequence__icontains=critere["motif"])
        if critere["lg_min"] is not None:
            plasmides = plasmides.filter(length__gte=critere["lg_min"])
        if critere["lg_max"] is not None:
            plasmides = plasmides.filter(length__lte=critere["lg_max"])
        if critere["identifiant"]:
            plasmides = plasmides.filter(id_plasmid__icontains=critere["identifiant"])
        if critere["enzyme"]:
            for enzyme in critere["enzyme"]:
                plasmides = plasmides.filter(enzyme__icontains=enzyme)
        if critere["types"]:
            plasmides = plasmides.filter(entrees__type__in=critere["types"])
        if critere["sans_type"]:
            # Un plasmide est "sans type" si aucune entree de correspondance ne lui en donne
            avec_type = PlasmideCorrespondance.objects.exclude(type="").values("plasmid")
            plasmides = plasmides.exclude(id__in=avec_type)
    
    plasmides = plasmides.annotate(nom_tri=Min("entrees__name"))

    tri = request.GET.get("tri", "id")
    sens = request.GET.get("sens", "asc")
    champ = TRIS_PLASMID.get(tri, "id_plasmid")

    if sens == "desc":
        plasmides = plasmides.order_by("-" + champ)
        sens_inverse = "asc"
    else:
        plasmides = plasmides.order_by(champ)
        sens_inverse = "desc"

    # prefetch_related charge toutes les entrees en une requete
    plasmides = plasmides.prefetch_related("entrees")

    pages = Paginator(plasmides, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    # Pour que les liens de tri et de pagination conservent les critères de recherche
    criteres_url = request.GET.copy()
    criteres_url.pop("tri", None)
    criteres_url.pop("sens", None)
    criteres_url.pop("page", None)

    context = {
        "form" : form,
        "page" : page,
        "total" : pages.count,
        "tri" : tri,
        "sens" : sens,
        "sens_inverse" : sens_inverse,
        "criteres_url" : criteres_url.urlencode(),
    }
    return render(request, "simulator/see_plasmids.html", context)

# Renvoie seulement la sequence d_un plasmide, sans le reste de la page : la liste
# s_en sert au clic sur une ligne. Mettre les 50 sequences d_une page directement
# dans le tableau la ferait passer de 40 Ko a plus de 680 Ko, meme sans rien ouvrir.
def fragment_sequence(request, plasmid_id) :
    plasmid = get_object_or_404(Plasmid, id=plasmid_id)

    # Meme regle de visibilite que la liste de recherche
    if not plasmid.is_public :
        if not request.user.is_authenticated :
            raise Http404("Plasmid not found")
        proprietaires = [request.user] + list(get_user_same_team(request.user))
        if not plasmid.collectionplasmids_set.filter(owner__in=proprietaires).exists() :
            raise Http404("Plasmid not found")

    context = {"plasmid" : plasmid}
    return render(request, "simulator/fragment_sequence.html", context)

# Petite fonction pour déziper les zip de plasmides
def _plasmids_in_zip(uploaded_zip):
    """Liste des id de plasmides (nom des .gb sans extension) contenus dans le zip uploadé."""
    with zipfile.ZipFile(uploaded_zip) as z:
        ids = [Path(n).stem for n in z.namelist() if is_genbank_member(n)]
    uploaded_zip.seek(0)  # on rembobine pour pouvoir enregistrer le fichier ensuite (lire dans le bon sens)
    return ids

def download_plasmid(request, plasmid_id) :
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


def see_correspondances(request) :
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(owner=request.user) 
        visibles |= Q(owner__in=get_user_same_team(request.user))

    correspondances = Correspondance.objects.filter(visibles)
    correspondances = correspondances.select_related("owner")
    correspondances = correspondances.annotate(nb_plasmides=Count("plasmids_in"))
    correspondances = correspondances.order_by("name")

    pages = Paginator(correspondances, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    context = {
        "page" : page,
        "total" : pages.count,
    }
    return render(request, "simulator/see_correspondances.html", context)


SIMULATE_PAGE = "simulator/see_simulate_campagne.html"


def see_simulate_campagne(request):
    # Récupère l'ID depuis l'URL (GET au retour de la page de sélection) 
    # ou depuis l'input hidden (POST à la soumission)
    
    template_id = request.GET.get("template_id") or request.POST.get("selected_template_id")
    if request.GET.get("clear_template"):
        template_id = None
    selected_template = Template.objects.filter(pk=template_id).first() if template_id else None

    collection_id = request.GET.get("collection_id") or request.POST.get("selected_collection_id")
    if request.GET.get("clear_collection"):
        collection_id = None
    selected_collection = CollectionPlasmids.objects.filter(pk=collection_id).first() if collection_id else None

    correspondance_id = request.GET.get("correspondance_id") or request.POST.get("selected_correspondance_id")
    if request.GET.get("clear_correspondance"):
        correspondance_id = None
    selected_correspondance = Correspondance.objects.filter(pk=correspondance_id).first() if correspondance_id else None

    # ptit raccourcis pour les erreurs
    def error(msg):
        return render(request, SIMULATE_PAGE, {
            "error": msg,
            "selected_template": selected_template,
            "selected_collection": selected_collection,
            "selected_correspondance": selected_correspondance,
        })

    if request.method == "GET":
        return render(request, SIMULATE_PAGE, {
            "selected_template": selected_template,
            "selected_collection": selected_collection,
            "selected_correspondance": selected_correspondance,
        })
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])

    if request.method == "POST":  # bon il est tjrs vrai mais flemme

        # On récupère les infos (lecture formulaire )
        name = (request.POST.get("name_campaign") or "").strip()
        primers_upload = request.FILES.get("primers_file")
        template_file = request.FILES.get("template_file")
        archive_seq = request.FILES.get("archive_sequence")
        file_corresp = request.FILES.get("file_corresp")

        # vérification
        if not name:
            return error("Le nom de la campagne est obligatoire.")  # comme ca on a bien notre pk
        if len(name) > 20:
            return error("Le nom de la campagne doit faire 20 caractères maximum.")  # pour que ce soit corda avec la bd
        if not (template_file or selected_template):
            return error("Le template est obligatoire.")
        if not (archive_seq or selected_collection):
            return error("L'archive de séquences est obligatoire.")
        if not (file_corresp or selected_correspondance):
            return error("Le fichier de correspondance est obligatoire.")
        if template_file and selected_template:
            return error("Choisissez soit un fichier de template, soit un template existant, mais pas les deux.")
        if archive_seq and selected_collection:
            return error("Choisissez soit une archive .zip, soit une collection existante, mais pas les deux.")
        if file_corresp and selected_correspondance:
            return error("Choisissez soit un fichier de correspondance, soit une correspondance existante, mais pas les deux.")

        primer_pair = (request.POST.get("amorces_PCR") or "").strip()
        enzymes = (request.POST.get("enzymes") or "").strip()
        is_public = request.POST.get("is_public") == "on"

        # Concentration : optionnelle, convertie en float. Je crois que le fichier html renvoie une chaine de cara
        # Donc on fait en sorte d'avoir un float pr insillyclo
        # + on rajoute un securité si None
        concentration = request.POST.get("concentration_plasmid", "").strip()
        if concentration:
            try:
                concentration = float(concentration)
            except ValueError:
                return error("La concentration doit être un nombre.")
        else:
            concentration = DEFAULT_MASS_CONCENTRATION

        # Vérif du zip : utile dans les deux cas -> AVANT le test de connexion
        try:
            # verif si on a un fichier uploadé, sinon on prend celui de la collection selectionnée
            if archive_seq:
                plasmid_ids = _plasmids_in_zip(archive_seq)
            else:
                with open(selected_collection.path_zip, "rb") as arch:
                    plasmid_ids = _plasmids_in_zip(arch)
        except zipfile.BadZipFile:
            return error("L'archive de séquences n'est pas un fichier .zip valide.")
        if not plasmid_ids:
            return error("Aucun fichier .gb trouvé dans l'archive.")

        # Si Pas connecté : on simule, on renvoie le zip, et on n'enregistre RIEN
        if not request.user.is_authenticated:
            tpl_source = None
            corresp_source = None
            archive_source = None
            try:
                tpl_source = template_file or selected_template.file_csv.open("rb")
                corresp_source = file_corresp or selected_correspondance.file_csv.open("rb")
                archive_source = archive_seq or open(selected_collection.path_zip, "rb")

                filename, content = run_simulation_anonyme(
                    name, tpl_source, corresp_source, archive_source,
                    primer_pair=primer_pair, enzymes=enzymes, default_concentration=concentration,
                    primers_upload=primers_upload
                )
            except Exception as e:
                return error(f"Erreur pendant la simulation : {e}")
            finally:
                if tpl_source is not template_file and tpl_source is not None:
                    tpl_source.close()
                if corresp_source is not file_corresp and corresp_source is not None:
                    corresp_source.close()
                if archive_source is not archive_seq and archive_source is not None:
                    archive_source.close()

            return render(request, "simulator/see_results.html", {
                "anonyme": True,
                "campagne": {
                    "name": name,
                    "primer_pair": primer_pair,
                    "enzymes": enzymes,
                    "default_concentration": concentration,
                },
                "fichiers_anonyme": {
                    "template": template_file.name if template_file else selected_template.name,
                    "archive": archive_seq.name if archive_seq else selected_collection.name,
                    "correspondance": file_corresp.name if file_corresp else selected_correspondance.name,
                    "nb_plasmides": len(plasmid_ids),
                },
                "download_name": filename,
                "download_url": "data:application/zip;base64," + base64.b64encode(content).decode(),  # le zip est mis dans le lien (donc dans la page)
            })

        # Connecté : on enregistre tout
        user = request.user

        # verification unicité
        if (Campagne.objects.filter(name=name).exists()
                or Template.objects.filter(name=name).exists()
                or Correspondance.objects.filter(name=name).exists()
                or CollectionPlasmids.objects.filter(name=name).exists()):
            return error(f"Le nom « {name} » existe déjà.")

        saved_files = []  # fichiers écrits sur le disque, à supprimer si ça plante

        # On enregistre tout !
        try:
            with transaction.atomic():  # permet l'annulation si erreur
                # verifie si le fichier de template est fourni, sinon on prend celui selectionné
                if template_file:
                    template = Template.objects.create(
                        name=name, owner=user, is_public=is_public, file_csv=template_file,
                    )
                    saved_files.append(template.file_csv.name)
                else:
                    template = selected_template
                    
                # verifie si le fichier de correspondance est fourni, sinon on prend celui selectionné
                if file_corresp:
                    correspondance = Correspondance.objects.create(
                        name=name, owner=user, is_public=is_public, file_csv=file_corresp,
                    )
                    saved_files.append(correspondance.file_csv.name)
                else:
                    correspondance = selected_correspondance

                primer = None
                if primers_upload:
                    primer = Primers.objects.create(
                        name=name, owner=user, is_public=is_public, file_csv=primers_upload
                    )
                    saved_files.append(primer.file_csv.name)
                if archive_seq:
                    zip_name = default_storage.save(f"plasmids/collections/{name}.zip", archive_seq)
                    saved_files.append(zip_name)
                    collection = CollectionPlasmids.objects.create(
                        name=name,
                        is_public=is_public,
                        owner=user,
                        path_zip=default_storage.path(zip_name),
                    )
                    for p in plasmid_ids:
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                        collection.plasmids_in.add(plasmid)
                else:
                    collection = selected_collection

                campagne = Campagne.objects.create(
                    name=name,
                    template=template,
                    collection=collection,
                    correspondance=correspondance,
                    owner=user,
                    is_public=is_public,
                    primer_pair=primer_pair,
                    enzymes=enzymes,
                    default_concentration=concentration,
                    primer=primer,
                )

                resultats = run_simulation(campagne)
                saved_files.append(resultats.file_res.name)
        except Exception as e:
            for f in saved_files:
                default_storage.delete(f)
            return error(f"Erreur pendant la simulation : {e}")

        return redirect("results", name_campaign=campagne.name)
    
def select_template_simulation(request):
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    templates = Template.objects.filter(visibles)

    q = (request.GET.get("q") or "").strip()
    if q:
        templates = templates.filter(name__icontains=q)

    templates = templates.select_related("owner").order_by("name")
    pages = Paginator(templates, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    return render(request, "simulator/select_template_simulation.html", {
        "page": page,
        "total": pages.count,
        "q": q,
    })
    

def select_collection_simulation(request):
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    collections = CollectionPlasmids.objects.filter(visibles)

    q = (request.GET.get("q") or "").strip()
    if q:
        collections = collections.filter(name__icontains=q)

    collections = collections.select_related("owner").order_by("name")
    pages = Paginator(collections, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    return render(request, "simulator/select_collection_simulation.html", {
        "page": page,
        "total": pages.count,
        "q": q,
    })
    

def select_correspondance_simulation(request):
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    correspondances = Correspondance.objects.filter(visibles)

    q = (request.GET.get("q") or "").strip()
    if q:
        correspondances = correspondances.filter(name__icontains=q)

    correspondances = correspondances.select_related("owner").order_by("name")
    pages = Paginator(correspondances, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    return render(request, "simulator/select_correspondance_simulation.html", {
        "page": page,
        "total": pages.count,
        "q": q,
    })


def see_results(request, name_campaign):
    campagne = get_object_or_404(Campagne, name=name_campaign)
    # Campagne privée : visible seulement par son propriétaire
    if not check_visibility(campagne, request.user):
        raise Http404("Campagne non accessible")
    resultats = Resultats.objects.filter(campagne=campagne).first()
    return render(request, "simulator/see_results.html",
                  {"campagne": campagne, "resultats": resultats})



def see_collections_plasmids(request):
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    collections = CollectionPlasmids.objects.filter(visibles)
    collections = collections.select_related("owner")

    # annotate compte les plasmides en une requete au lieu d'une par ligne affichee
    collections = collections.annotate(nb_plasmides=Count("plasmids_in"))
    collections = collections.order_by("name")

    pages = Paginator(collections, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    context = {
        "page" : page,
        "total" : pages.count,
    }
    return render(request, "simulator/see_collections_plasmids.html", context)


def download_collection(request, collection_id) :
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

    campagne = get_object_or_404(Campagne, id=campagne_id)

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

            # Générer le ZIP individuel
            campagne_zip = create_campagne_zip(campagne)

            # Ajouter ce ZIP dans le ZIP global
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
    # public collections + private collections owned by the user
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
        raise Http404("No downloadable collections found")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_collections.zip"
    )

def download_all_plasmids(request):
    # permissions
    if request.user.is_authenticated:
        plasmids = Plasmid.objects.filter(
            Q(is_public=True) | Q(collectionplasmids__owner=request.user) | Q(collectionplasmids__owner__in=get_user_same_team(request.user))
        )
    else:
        plasmids = Plasmid.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile()
    count = 0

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
        raise Http404("No downloadable plasmids found")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_plasmids.zip"
    )


def download_all_templates(request):
    if request.user.is_authenticated:
        templates = Template.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        )
    else:
        templates = Template.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024, mode="w+b")
    count = 0

    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for template in templates:
            if template.file_csv:
                with template.file_csv.open("rb") as file:
                    filename = f"{template.pk}_{os.path.basename(template.file_csv.name)}"
                    zf.writestr(filename, file.read())
                count += 1

    if count == 0:
        temp_zip.close()
        raise Http404("No downloadable templates found")

    temp_zip.seek(0)

    return FileResponse(
        temp_zip,
        as_attachment=True,
        filename="all_templates.zip"
    )


def download_all_correspondances(request):
    if request.user.is_authenticated:
        correspondances = Correspondance.objects.filter(
            Q(is_public=True) | Q(owner=request.user) | Q(owner__in=get_user_same_team(request.user))
        )
    else:
        correspondances = Correspondance.objects.filter(is_public=True)

    temp_zip = tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024, mode="w+b")
    count = 0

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
            return error("Le nom de la collection est obligatoire.")
        if len(name) > 20:
            return error("Le nom de la collection doit faire 20 caractères maximum.") # pour que ce soit corda avec la bd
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
                # If the collection is public and some plasmids were private we change their visibility to public
                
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


def see_campagnes(request) :
    context = {}
    visible_campagnes = []
    for c in Campagne.objects.all() :
        if check_visibility(c, request.user) :
            res = get_campagne_results(c) 
            visible_campagnes.append((c ,res))

    context['campagnes'] = visible_campagnes
    return render(request, 'simulator/see_campagnes.html', context)

def details_campagne(request, campagne_id) :
    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    if not check_visibility(campagne, request.user):
        raise Http404("Campagne not found")

    context = {'campagne' : [campagne]}
    return render(request, "simulator/details_campagne.html", context)
    
