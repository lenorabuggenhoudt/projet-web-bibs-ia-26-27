from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from connexion.permissions import delete_object
from .models import Template
from .models import CollectionPlasmids
from .models import Correspondance

@login_required
@require_POST
def delete_template(request, template_id):
    # Récupère le template à supprimer ou renvoyer une erreur 404 si non trouvé
    template = get_object_or_404(Template, id=template_id)
    try:
        delete_object(request.user, template)
    except PermissionDenied as exc:
        return HttpResponseForbidden(str(exc))
    return redirect("simulator-find-templates")

@login_required
@require_POST
def delete_collection(request, collection_id):
    collection = get_object_or_404(CollectionPlasmids, id=collection_id)
    try:
        delete_object(request.user, collection)
    except PermissionDenied as exc:
        return HttpResponseForbidden(str(exc))
    return redirect("plasmid-collections")

@login_required
@require_POST
def delete_correspondance(request, correspondance_id):
    correspondance = get_object_or_404(Correspondance, id=correspondance_id)
    try:
        delete_object(request.user, correspondance)
    except PermissionDenied as exc:
        return HttpResponseForbidden(str(exc))
    return redirect("see-correspondance")