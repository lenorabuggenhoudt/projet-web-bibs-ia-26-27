from django.shortcuts import render

def homepage(request):
    return render(request, "homepage.html", {})

def extract_from_db(request):
    return render(request, "extraction_from_db.html", {} )