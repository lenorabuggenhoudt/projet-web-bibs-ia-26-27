from django.shortcuts import render

# Create your views here.
def home(request):
    return render(request, "connexion/home_connexion.html", {})

def login(request) :
    return render(request, "connexion/login_template.html", {})

def create_account(request) :
    return render(request, "connexion/createaccount_template.html", {})
