from django.shortcuts import render,redirect
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as logout_auth
from django.contrib import messages
from connexion.forms import *
from .models import User, Team, UserTeam
from django.contrib.auth.decorators import login_required
from simulator.models import CollectionPlasmids, Correspondance, Template, Campagne
from django.utils.http import url_has_allowed_host_and_scheme
from django.core.paginator import Paginator

ELEMENTS_PAR_PAGE = 10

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
    """ View pour la connexion de l'utilisateur"""
    if request.method == "POST":
        form = AuthenticationForm(data=request.POST) # the data is passed to the form to check if the user exists in the database
        if form.is_valid():
            #login user 
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, "Connexion réussie!")
            return redirect(page_de_retour(request)) # retour sur la page d'ou l'on vient
    else : 
        form = AuthenticationForm()
    return render(request, "connexion/login_template.html", {
        "form" : form,
        "next" : request.GET.get("next", ""),
    })

def create_account(request) :
    """ View pour la création d'un compte utilisateur"""
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save() # creation de l'utilisateur et sauvegarde dans la base de données
            messages.success(request, "Compte créé avec succès!")
            return redirect("connexion-home")
        else:
            messages.error(request, "Erreur creation du compte. Veuillez vérifier le formulaire pour les erreurs.")
    else : 
        form = CustomUserCreationForm()
    return render(request, "connexion/createaccount_template.html", {"form": form})

def logout(request) :
    """ View pour la déconnexion de l'utilisateur"""
    logout_auth(request)
    return redirect("/")

@login_required
def profil(request):
    # Recuperation des teams dont l'user fait parti
    is_in = (UserTeam.objects.filter(user=request.user).select_related("team"))
    teams = [team_is_in.team for team_is_in in is_in]

    pages = Paginator(teams, ELEMENTS_PAR_PAGE)
    page = pages.get_page(request.GET.get("page"))

    context = {
        "nb_collections": CollectionPlasmids.objects.filter(owner=request.user).count(),
        "nb_correspondances": Correspondance.objects.filter(owner=request.user).count(),
        "nb_templates": Template.objects.filter(owner=request.user).count(),
        "nb_campagnes": Campagne.objects.filter(owner=request.user).count(),
        "page" : page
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


# ------------ Option : Team -----------------
@login_required
def create_team(request):

    if request.method == "POST":
        form = TeamCreationForm(request.POST)

        if form.is_valid():
            team_name = form.cleaned_data["name_team"]
            # Vérifie si l'user a déjà une équipe du même nom --> règle d'unicité non respectée
            if Team.objects.filter(
                name_team=team_name,
                leader=request.user
            ).exists():
                messages.error(request, "Vous possédez déjà une équipe avec ce nom")
            else:
                # créer l'instance
                team = form.save(commit=False)
                # L'utilisateur qui crée la team est le leader
                team.leader = request.user
                # Hash le mdp
                team.set_password(form.cleaned_data["password"])
                team.save()
                messages.success(request, "Équipe créée avec succès !")

                # rejoint automatiquement l'équipe
                membership, created = UserTeam.objects.get_or_create(
                    user=request.user,
                    team=team
                )
                
                return redirect("connexion-profil")

    else:
        form = TeamCreationForm()

    return render(request, "connexion/team_creation.html", {"form": form})


@login_required
def join_team(request):

    if request.method == "POST":
        form = TeamJoinForm(request.POST)

        if form.is_valid():
            team_name = form.cleaned_data["name_team"]
            password = form.cleaned_data["password"]

            # Trouve team avec ce nom
            teams = Team.objects.filter(name_team=team_name)

            # Trouve team avec le bon nom et le bon mdp
            matching_teams = [
                team for team in teams
                if team.check_password(password)
            ]

            if len(matching_teams) == 0:
                messages.error(request, "Nom d'équipe ou mot de passe incorrect.")

            elif len(matching_teams) > 1:
                messages.error(request, "Plusieurs équipes correspondent. Contactez leur responsable.")
            else:
                team = matching_teams[0]
                # Add user to the team if not already a member
                membership, created = UserTeam.objects.get_or_create(
                    user=request.user,
                    team=team
                )
                if created:
                    messages.success(request,f"Vous avez rejoint l'équipe {team.name_team} !")
                else:
                    messages.info(request,"Vous êtes déjà membre de cette équipe.")
                return redirect("connexion-profil")
    else:
        form = TeamJoinForm()

    return render(
        request,
        "connexion/team_signin.html",
        {"form": form}
    )
