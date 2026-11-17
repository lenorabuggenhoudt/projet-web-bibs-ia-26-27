from django.shortcuts import render,redirect
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as logout_auth
from django.contrib import messages
from connexion.forms import CustomUserCreationForm
from .models import User
from django.contrib.auth.decorators import login_required
from simulator.models import CollectionPlasmids, Correspondance, Template, Campagne

# Create your views here.
def home(request):
    context = {
        'users' : User.objects.all()
    }
    return render(request, "connexion/home_connexion.html", context)

def login(request) :
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST) # the data is passed to the form to check if the user exists in the database
        if form.is_valid():
            #login user 
            user = form.get_user()
            auth_login(request, user)
            return redirect("/") # redirect to the homepage
    else : 
        form = AuthenticationForm()
    return render(request, "connexion/login_template.html", {"form" : form})

def create_account(request) :
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save() # the user is created and saved in the database
            messages.success(request, "Account created successfully!")
            return redirect("connexion-home")
        else:
            messages.error(request, "Error creating account. Please check the form for errors.")
    else : 
        form = CustomUserCreationForm()
    return render(request, "connexion/createaccount_template.html", {"form": form})

def logout(request) :
    logout_auth(request)
    return redirect("/")

@login_required
def profil(request):
    context = {
        "nb_collections": CollectionPlasmids.objects.filter(proprietaire=request.user).count(),
        "nb_correspondances": Correspondance.objects.filter(owner=request.user).count(),
        "nb_templates": Template.objects.filter(owner=request.user).count(),
        "nb_campagnes": Campagne.objects.filter(owner=request.user).count(),
    }
    return render(request, "connexion/profil.html", context)