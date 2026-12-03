import zipfile
import base64
from pathlib import Path
from django.shortcuts import render
from django.db.models import Q, Count
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import render, redirect, get_object_or_404


from .models import *
from .utils import *
from .recherche import RecherchePlasmidForm
from django.core.paginator import Paginator

ELEMENTS_PAR_PAGE = 50

TRIS_PLASMID = {
    "id": "id_plasmid",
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
            plasmides = plasmides.filter(id_plasmid__icontains=critere["q"])
        if critere["motif"]:
            plasmides = plasmides.filter(sequence__icontains=critere["motif"])
        if critere["lg_min"] is not None:
            plasmides = plasmides.filter(length__gte=critere["lg_min"])
        if critere["lg_max"] is not None:
            plasmides = plasmides.filter(length__lte=critere["lg_max"])
        if critere["nom"]:
            plasmides = plasmides.filter(entrees__name__icontains=critere["nom"])
        if critere["types"]:
            plasmides = plasmides.filter(entrees__type__in=critere["types"])
        if critere["sans_type"]:
            # Un plasmide est "sans type" si aucune entree de correspondance ne lui en donne
            avec_type = PlasmideCorrespondance.objects.exclude(type="").values("plasmid")
            plasmides = plasmides.exclude(id__in=avec_type)

    tri = request.GET.get("tri", "id")
    sens = request.GET.get("sens", "asc")
    champ = TRIS_PLASMID.get(tri, "id_plasmid")

    if sens == "desc":
        plasmides = plasmides.order_by("-" + champ)
        sens_inverse = "asc"
    else:
        plasmides = plasmides.order_by(champ)
        sens_inverse = "desc"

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

# Petite fonction pour déziper les zip de plasmides
def _plasmids_in_zip(uploaded_zip):
    """Liste des id de plasmides (nom des .gb sans extension) contenus dans le zip uploadé."""
    with zipfile.ZipFile(uploaded_zip) as z:
        ids = [Path(n).stem for n in z.namelist() if is_genbank_member(n)]
    uploaded_zip.seek(0)  # on rembobine pour pouvoir enregistrer le fichier ensuite (lire dans le bon sens)
    return ids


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


# Helper de visibilité ajouté pour vérifier les droits d'accès en POST
def _visible_q(user):
    visibles = Q(is_public=True)
    if user.is_authenticated:
        visibles |= Q(owner=user)
        visibles |= Q(owner__in=get_user_same_team(user))
    return visibles


def see_simulate_campagne(request):

    visibles = _visible_q(request.user)

    template_id = request.POST.get("template_id") or request.POST.get("selected_template_id")
    if request.POST.get("clear_template"):
        template_id = None
    selected_template = Template.objects.filter(visibles, pk=template_id).first() if template_id else None

    collection_id = request.POST.get("collection_id") or request.POST.get("selected_collection_id")
    if request.POST.get("clear_collection"):
        collection_id = None
    selected_collection = CollectionPlasmids.objects.filter(visibles, pk=collection_id).first() if collection_id else None

    correspondance_id = request.POST.get("correspondance_id") or request.POST.get("selected_correspondance_id")
    if request.POST.get("clear_correspondance"):
        correspondance_id = None
    selected_correspondance = Correspondance.objects.filter(visibles, pk=correspondance_id).first() if correspondance_id else None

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

    # Si l'utilisateur vient de choisir un élément en POST et revient sur le formulaire sans cliquer sur "Simuler"
    if request.POST.get("action") != "simulate":
        return render(request, SIMULATE_PAGE, {
            "selected_template": selected_template,
            "selected_collection": selected_collection,
            "selected_correspondance": selected_correspondance,
        })

    # Si l'utilisateur vient de cliquer sur un bouton "Retirer" en POST, on réaffiche le formulaire
    if (request.POST.get("clear_template")
            or request.POST.get("clear_collection")
            or request.POST.get("clear_correspondance")):
        return render(request, SIMULATE_PAGE, {
            "selected_template": selected_template,
            "selected_collection": selected_collection,
            "selected_correspondance": selected_correspondance,
        })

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
    visibles = _visible_q(request.user)

    templates = Template.objects.filter(visibles)

    # Récupération des autres IDs en POST pour les conserver lors de la sélection
    selected_collection_id = request.POST.get("selected_collection_id") or ""
    selected_correspondance_id = request.POST.get("selected_correspondance_id") or ""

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
        "selected_collection_id": selected_collection_id,
        "selected_correspondance_id": selected_correspondance_id,
    })
    

def select_collection_simulation(request):
    visibles = _visible_q(request.user)

    collections = CollectionPlasmids.objects.filter(visibles)

    # Récupération des autres IDs en POST pour les conserver lors de la sélection
    selected_template_id = request.POST.get("selected_template_id") or ""
    selected_correspondance_id = request.POST.get("selected_correspondance_id") or ""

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
        "selected_template_id": selected_template_id,
        "selected_correspondance_id": selected_correspondance_id,
    })


def select_correspondance_simulation(request):
    visibles = _visible_q(request.user)

    correspondances = Correspondance.objects.filter(visibles)

    # Récupération des autres IDs en POST pour les conserver lors de la sélection
    selected_template_id = request.POST.get("selected_template_id") or ""
    selected_collection_id = request.POST.get("selected_collection_id") or ""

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
        "selected_template_id": selected_template_id,
        "selected_collection_id": selected_collection_id,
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
    
