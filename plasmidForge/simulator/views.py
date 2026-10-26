from django.shortcuts import render

# Create your views here.
def home(request):
    return render(request, "simulator/home_simulator.html", {})