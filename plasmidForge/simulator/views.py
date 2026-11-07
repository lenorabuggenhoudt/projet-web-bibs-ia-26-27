from django.shortcuts import render, redirect

# Create your views here.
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
        name_campaign = request.POST.get("name_campaign")
        template_file = request.FILES.get("template_file")
        archive_sequence = request.FILES.get("archive_sequence")
        file_corresp = request.FILES.get("file_corresp")
        amorces_PCR = request.POST.get("amorces_PCR")
        enzymes = request.POST.get("enzymes")
        concentration_plasmid = request.POST.get("concentration_plasmid")

        # Nous permet de garder les infos d'une page à une autre 
        request.session["simulation_data"] = {
            "name_campaign": name_campaign,
            "template_file": template_file.name if template_file else None,
            "archive_sequence": archive_sequence.name if archive_sequence else None,
            "file_corresp": file_corresp.name if file_corresp else None,
            "amorces_PCR": amorces_PCR,
            "enzymes": enzymes,
            "concentration_plasmid": concentration_plasmid,
        }

        # On redirect vers la pages resultats (quand on a cliqué sur submit du coup)
        return redirect("results")

    # Pour qu'il ne ce passe rien quand on arrive sur la page
    elif request.method == "GET":
        pass
    else: 
        raise ValueError("Invalid request method. Only GET and POST are allowed.")
    
    # par defaut (quand GET)
    return render(request, "simulator/see_simulate_campagne.html", context)



def see_results(request):
    
    # On charge les datas qu'on a eu à simulate campaign
    data = request.session.get("simulation_data")

    # Si pas de formulaire soumis : retour au formulaire (sécurité)
    if data is None:
        return redirect("simulate-campagne")
    
    return render(request, "simulator/see_results.html", {"data": data})



def see_collections_plasmids(request) :
    return render(request, "simulator/see_collections_plasmids.html", {})
