import io
import csv
import os
import tempfile
import zipfile
import base64
from .models import *
from .utils import *
from pathlib import Path
from Bio import SeqIO
from django.shortcuts import render
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Min
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.shortcuts import render, redirect, get_object_or_404
from django.core.files.base import ContentFile
from .recherche import RecherchePlasmidForm
from django.core.paginator import Paginator

from .download_views import *
from .upload_views import *


ELEMENTS_PAR_PAGE = 50

TRIS_PLASMID = {
    "id": "id_plasmid",
    "nom": "nom_tri",
    "longueur": "length",
    "visibilite": "is_public",
}

def home(request):
    """ Page d'accueil de Simulator """
    return render(request, "simulator/home_simulator.html", {})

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

# ---------------------------------- Visualisation --------------------------------------------------------


def see_results(request, name_campaign):
    campagne = get_object_or_404(Campagne, name=name_campaign)
    # Campagne privée : visible seulement par son propriétaire
    if not check_visibility(campagne, request.user):
        raise Http404("Campagne non accessible")
    resultats = Resultats.objects.filter(campagne=campagne).first()
    return render(request, "simulator/see_results.html",
                  {"campagne": campagne, "resultats": resultats})


def see_public_campagne_template(request) :
    """ Selectionne les templates visibles par l'user et les affiche """

    # Selection des campagnes visibles par l'user
    list_of_users = get_user_same_team(request.user)
    visibles = Q(is_public=True)
    if request.user.is_authenticated :
        visibles |= Q(owner=request.user)
        visibles |= Q(owner__in=get_user_same_team(request.user))

    templates = Template.objects.filter(visibles)

    # select_related va chercher le proprietaire dans la meme requete
    templates = templates.select_related("owner")
    templates = templates.order_by("name")

    # permet la pagination de l'affichage
    pages = Paginator(templates, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    context = {
        "page" : page,
        "total" : pages.count,
    }
    return render(request, "simulator/see_public_templates.html", context)

def see_plasmid(request):
    """Visualisation des palsmids accessibles par l'utilisateur"""

    # Selection plasmids publiques
    # Un plasmide est visible s'il est public, ou s'il appartient à l'utilisatrice connectée
    visibles = Q(is_public=True)
    if request.user.is_authenticated:
        visibles |= Q(collectionplasmids__owner=request.user)  # all the palsmids in a collection owned by the user
        visibles |= Q(collectionplasmids__owner__in=get_user_same_team(request.user))

    plasmides = Plasmid.objects.filter(visibles).distinct()

    # Recherche de plasmids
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

def see_collections_plasmids(request):
    """Visualisation des collections accessibles à l'utilisateurs """

    # Selection des collections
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


def see_campagnes(request) :
    """Visualisation des campagnes accessibles à l'utilisateur"""
    context = {}
    visible_campagnes = []
    for c in Campagne.objects.all() :
        if check_visibility(c, request.user) :
            res = get_campagne_results(c) 
            visible_campagnes.append((c ,res))

    context['campagnes'] = visible_campagnes
    return render(request, 'simulator/see_campagnes.html', context)

def details_campagne(request, campagne_id) :
    """Visualisation des détails d'une campagne (ayant comme id campagne_id)"""
    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    if not check_visibility(campagne, request.user):
        raise Http404("Campagne not found")

    context = {'campagne' : [campagne]}
    return render(request, "simulator/details_campagne.html", context)


def see_correspondances(request) :
    """Visualisation des correspondances accessibles par l'utilisateur"""

    # Selection des correspondances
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

# --------------------------------------------------------------------------------------------

# -----
def extract_dict_mapping_file(f):
    """
    Extract plasmids used in correspondance file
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
    
