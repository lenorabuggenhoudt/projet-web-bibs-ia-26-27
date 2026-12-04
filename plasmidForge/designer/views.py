from django.contrib.auth.decorators import login_required
from django.shortcuts import render
import base64
from django.shortcuts import render
from .utils import build_template_xlsx

from .utils import build_template_xlsx

# Dit au navigateur que le fichier qu'on met dans le lien est un xlsx
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


from designer.modify_template_views import *
from designer.modify_collection_views import *
from designer.modify_correspondance_views import *

# Create your views here.
def home(request):
    return render(request, "designer/home.html")


@login_required
def create_template(request):
    """
    Affiche le formulaire de création d'un template Excel (GET) et
    génère le fichier à partir des paramètres saisis (POST).
    """
    
    if request.method == "POST":
        template_name = request.POST.get("template_name")
        name = request.POST.get("name")
        enzymes = request.POST.get("enzymes", "")
        nb_parts = int(request.POST.get("nb_parts", 8))

        content = build_template_xlsx(enzymes, name, nb_parts)
        filename = f"{template_name}.xlsx"

        return render(request, "designer/create_result.html", {
            "template_name": template_name,
            "name": name,
            "enzymes": enzymes,
            "nb_parts": nb_parts,
            "download_name": filename,
            # le xlsx est mis dans le lien (donc dans la page)
            "download_url": f"data:{XLSX_MIME};base64,"
                            + base64.b64encode(content).decode(),
        })

    return render(request, "designer/create_template.html")


