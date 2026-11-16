from django.shortcuts import render
# Create your views here.
def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    return render(request, "simulator/see_public_templates.html", {})

def see_plasmid(request) :
    context = { 'plasmids' : Plasmid.objects.all() }
    return render(request, "simulator/see_plasmids.html", context)

def see_simulate_campagne(request) :
    
    context = dict()
    
    if request.method == "POST":
        name_campaign = request.POST.get("name_campaign")
        template_file = request.FILES.get("template_file")
        archive_sequence = request.FILES.get("archive_sequence")
        file_corresp = request.FILES.get("file_corresp")
        amorces_PCR = request.POST.get("amorces_PCR")
        enzymes = request.POST.get("enzymes")
        concentration_plasmid = request.POST.get("concentration_plasmid")
        context = {
            "name_campaign": name_campaign,
            "template_file": template_file,
            "archive_sequence": archive_sequence,
            "file_corresp": file_corresp,
            "amorces_PCR": amorces_PCR,
            "enzymes": enzymes,
            "concentration_plasmid": concentration_plasmid
        }
    elif request.method == "GET":
        pass
    else: 
        raise ValueError("Invalid request method. Only GET and POST are allowed.")
    return render(request, "simulator/see_simulate_campagne.html", context)

def see_collections_plasmids(request) :
    return render(request, "simulator/see_collections_plasmids.html", {})
