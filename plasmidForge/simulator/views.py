from django.shortcuts import render
from .models import *
# Create your views here.
def home(request):
    return render(request, "simulator/home_simulator.html", {})

def see_public_campagne_template(request) :
    return render(request, "simulator/see_public_templates.html", {})

def see_plasmid(request) :
    context = { 'plasmids' : Plasmid.objects.all() }
    return render(request, "simulator/see_plasmids.html", context)

def see_simulate_campagne(request) :
    return render(request, "simulator/see_simulate_campagne.html", {})

def see_collections_plasmids(request) :
    return render(request, "simulator/see_collections_plasmids.html", {})
