from django.shortcuts import render, redirect, get_object_or_404
from .models import Results
from .utils import run_simulation



def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    templates = Template.objects.all()
    if request.user.is_authenticated :
        visible_templates = [t for t in templates if (t.is_public or t.owner == request.user)] # à vérifier
    else :
        visible_templates = [t for t in templates if t.is_public]
    context = { 'templates' : visible_templates }
    return render(request, "simulator/see_public_templates.html", context)

def download_template(request, template_name) :
    print("Template name : ", template_name)
    template = get_object_or_404(
        Template,
        name=template_name
    )
    # Check droits d'accès
    if not template.is_public:
        if not request.user.is_authenticated:
            raise Http404("Template not found")
        if template.proprietaire != request.user :
            raise Http404("Template not found")

    if not template.file_csv:
        raise Http404("Template file not found")

    return FileResponse(
        template.file_csv.open("rb"),
        as_attachment=True,
        filename=Path(template.file_csv.name).name
    )

def see_plasmid(request) :
    return render(request, "simulator/see_plasmids.html", {})

def see_simulate_campagne(request) :

    if request.method == "POST":

        # On récupère les infos
        name = request.POST.get("name_campaign")
        template_file = request.FILES.get("template_file")
        archive_seq = request.FILES.get("archive_sequence")
        file_corresp = request.FILES.get("file_corresp")
        # or "" : si le champ n'est pas envoyé, get() renvoie None et le .strip() de utils.py plante 
        # => force chaîne de cara vide.
        amorce_PCR = request.POST.get("amorces_PCR") or ""
        enzymes = request.POST.get("enzymes") or ""
        # Concentration : optionnelle, convertie en float. Je crois que le fichier html renvoie une chaine de cara
        # Donc on fait en sorte d'avoir un float pr insillyclo
        # + on rajoute un securité si None
        concentration = request.POST.get("concentration_plasmid", "").strip()
        if concentration:
            try:
                concentration = float(concentration)
            except ValueError:
                return render(request, "simulator/see_simulate_campagne.html",
                              {"error": "La concentration doit être un nombre."})
        else:
            concentration = None

        # Le nom c'est la clé primaire (pour l'instant c'est juste "unique" pr la simplicité) :
        # PAS 2 FOIS LA MEME CAMPAGNE #neverforget
        if Results.objects.filter(name_campaign=name).exists():
            return render(request, "simulator/see_simulate_campagne.html",
                          {"error": f"Le nom « {name} » existe déjà."})


        # On rentre les infos dans la table Results ! (merci lenora pour les travaux)
        simulation = Results.objects.create(
            name_campaign = name, 
            template_file = template_file,
            archive_seq = archive_seq,
            file_corresp = file_corresp,
            amorce_PCR = amorce_PCR,
            enzymes = enzymes,
            concentration_plasmid = concentration
        )

        # On envoie
        try:
            run_simulation(simulation)
        except Exception as e:
            simulation.delete()   # On degage de la BD car sinon on se retrouve avec un nom pris et inutitlisable
            return render(request, "simulator/see_simulate_campagne.html",
                          {"error": f"Erreur pendant la simulation : {e}"})


        # On redirect vers la pages resultats (quand on a cliqué sur submit du coup)
        return redirect("results", name_campaign=simulation.name_campaign)

    # Pour qu'il ne ce passe rien quand on arrive sur la page
    elif request.method == "GET":
        pass
    else:
        raise ValueError("Invalid request method. Only GET and POST are allowed.")

    # par defaut (quand GET) = on renvoie rien
    return render(request, "simulator/see_simulate_campagne.html", {})


def see_results(request, name_campaign):
    # on récup les infos dans la BD grace au nom de la campgange(ou alors error 404) car unicité.
    # permet l'affichage des res + des params (car pr l'instant tout est dans la meme table)
    simulation = get_object_or_404(Results, name_campaign=name_campaign) 
    return render(request, "simulator/see_results.html", {"simulation": simulation})

def see_collections_plasmids(request) :
    collections = CollectionPlasmids.objects.all()
    if request.user.is_authenticated :
        visible_collections = [c for c in collections if (c.is_public or c.proprietaire == request.user)] # à vérifier
    else :
        visible_collections = [c for c in collections if c.is_public]
    context = { 'collections' : visible_collections }
    return render(request, "simulator/see_collections_plasmids.html", context)


def download_collection(request, collection_name) :
    collection = get_object_or_404(
        CollectionPlasmids,
        name=collection_name
    )
    # Check droits d'accès
    if not collection.is_public:
        if not request.user.is_authenticated:
            raise Http404("Collection not found")
        if collection.proprietaire != request.user :
            raise Http404("Collection not found")

    file_path = collection.path_zip

    if not os.path.isfile(file_path):
        raise Http404("File not found")

    return FileResponse(
        open(file_path, "rb"),
        as_attachment=True,
        filename=os.path.basename(file_path)
    )
