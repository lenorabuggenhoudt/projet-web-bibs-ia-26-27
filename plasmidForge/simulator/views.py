import os
from pathlib import Path
from django.shortcuts import render
from .models import CollectionPlasmids, Template, Plasmid
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

# Create your views here.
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
    plasmides = Plasmid.objects.all()
    nom_plasmids = [p for p in plasmides]
    context = { 'plasmids' : nom_plasmids }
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
    collections = CollectionPlasmids.objects.all()
    if request.user.is_authenticated :
        print("balbla")
        for c in collections :
            print(c.is_public) 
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
