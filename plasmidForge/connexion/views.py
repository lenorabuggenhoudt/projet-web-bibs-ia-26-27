from django.shortcuts import render
from .models import User
# Create your views here.
def home(request):
    context = {
        'users' : User.objects.all()
    }
    return render(request, "connexion/home_connexion.html", context)

def login(request) :
    return render(request, "connexion/login_template.html", {})

def create_account(request) :
    return render(request, "connexion/createaccount_template.html", {})
