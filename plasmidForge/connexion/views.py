from django.shortcuts import render,redirect
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as logout_auth
from django.contrib import messages
from connexion.forms import CustomUserCreationForm
from .models import User
from django.contrib.auth.decorators import login_required
from simulator.models import CollectionPlasmids, Correspondance, Template, Campagne
from django.utils.http import url_has_allowed_host_and_scheme

# Create your views here.
def home(request):
    context = {
        'users' : User.objects.all()
    }
    return render(request, "connexion/home_connexion.html", context)

# On ne redirige jamais vers une URL venue du navigateur sans la verifier :
# sinon ?next=https://site-pirate.fr emmenerait l_utilisatrice ailleurs apres sa connexion
def page_de_retour(request) :
    suivante = request.POST.get("next") or request.GET.get("next")
    if suivante and url_has_allowed_host_and_scheme(suivante, allowed_hosts={request.get_host()}) :
        return suivante
    return "/"


def login(request) :
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST) # the data is passed to the form to check if the user exists in the database
        if form.is_valid():
            #login user 
            user = form.get_user()
            auth_login(request, user)
            return redirect(page_de_retour(request)) # retour sur la page d'ou l'on vient
    else : 
        form = AuthenticationForm()
    return render(request, "connexion/login_template.html", {
        "form" : form,
        "next" : request.GET.get("next", ""),
    })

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
        "nb_collections": CollectionPlasmids.objects.filter(owner=request.user).count(),
        "nb_correspondances": Correspondance.objects.filter(owner=request.user).count(),
        "nb_templates": Template.objects.filter(owner=request.user).count(),
        "nb_campagnes": Campagne.objects.filter(owner=request.user).count(),
    }
    return render(request, "connexion/profil.html", context)

@login_required
def display_users(request):
    users = User.objects.all()
    return render(request, "connexion/admin_interface.html", {"users": users})

@login_required
def change_role(request):
    if request.method == "POST":
        user_pk = request.POST.get("user_pk")
    else:
        user_pk = None
    if not user_pk:
        messages.error(request, "No user specified.")
        return redirect("connexion-admin-interface")
    user = User.objects.get(pk=user_pk)
    if user.is_superuser:
        user.is_superuser = False
        user.save()
        messages.success(request, f"{user.last_name} n'est plus administratrice.")
    else:
        user.is_superuser = True
        user.save()
        messages.success(request, f"{user.last_name} est maintenant administratrice.")
    return redirect("connexion-admin-interface")
