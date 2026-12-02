from django.shortcuts import render
from designer.modify_template_views import *
# Create your views here.
def home(request):
    return render(request, "designer/home_designer.html", {})