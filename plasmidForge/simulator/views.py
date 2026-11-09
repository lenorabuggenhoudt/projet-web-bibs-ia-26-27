
from django.shortcuts import render, redirect, get_object_or_404
from .models import Results


def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    return render(request, "simulator/see_public_templates.html", {})

def see_plasmid(request) :
    return render(request, "simulator/see_plasmids.html", {})

def see_simulate_campagne(request) :
    
    context = dict()
    
    if request.method == "POST":

        # On récupère les infos 
        name = request.POST.get("name_campaign")
        template_file = request.FILES.get("template_file")
        archive_seq = request.FILES.get("archive_sequence")
        file_corresp = request.FILES.get("file_corresp")
        amorce_PCR = request.POST.get("amorces_PCR")
        enzymes = request.POST.get("enzymes")
        concentration_plasmid = request.POST.get("concentration_plasmid")


        # Le nom c'est la clé primaire : PAS 2 FOIS LA MEME CAMPAGNE #neverforget
        if Results.objects.filter(name_campaign=name).exists():
            return render(request, "simulator/see_simulate_campagne.html",
                          {"error": f"Le nom « {name} » existe déjà."})

        concentration = request.POST.get("concentration_plasmid", "").strip()
        concentration = float(concentration) if concentration else None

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
    simulation = get_object_or_404(Results, name_campaign=name_campaign)
    return render(request, "simulator/see_results.html", {"simulation": simulation})

def see_collections_plasmids(request) :
    return render(request, "simulator/see_collections_plasmids.html", {})
