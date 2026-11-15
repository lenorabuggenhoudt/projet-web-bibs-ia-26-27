import os
from django.shortcuts import render
from .models import CollectionPlasmids
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

# Create your views here.
def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    return render(request, "simulator/see_public_templates.html", {})

def see_plasmid(request) :
    return render(request, "simulator/see_plasmids.html", {})

def see_simulate_campagne(request) :
    return render(request, "simulator/see_simulate_campagne.html", {})

def see_collections_plasmids(request) :
    collections = CollectionPlasmids.objects.all()
    public_collections = [c for c in collections if c.is_public]
    context = { 'collections' : public_collections }
    return render(request, "simulator/see_collections_plasmids.html", context)


def download_collection(request, collection_name) :
    collection = get_object_or_404(
        CollectionPlasmids,
        name=collection_name,
        is_public=True # à changer pour autoriser aussi l'utilisateur actuel
    )
    file_path = collection.path_zip

    if not os.path.isfile(file_path):
        raise Http404("File not found")

    return FileResponse(
        open(file_path, "rb"),
        as_attachment=True,
        filename=os.path.basename(file_path)
    )
