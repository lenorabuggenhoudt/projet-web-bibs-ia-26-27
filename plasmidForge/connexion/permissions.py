# handle the permissions for superusers 
# any superuser can delete public collections,
# public  templates and public correspondance tables 

from django.core.exceptions import PermissionDenied

def check_delete_permission(user, obj):
    """ Verifie si l'utilisateur a la permission de supprimer l'objet donné."""
    if not user or not user.is_authenticated:
        return False
    if obj.is_public:
        return user.is_superuser
    return obj.owner== user

    
def delete_object(user, obj):
    """ Supprime l'objet donné si l'utilisateur a la permission de le faire, 
    sinon lève une exception PermissionDenied."""
    if not check_delete_permission(user, obj):
        raise PermissionDenied("You do not have permission to delete this object")
    else: 
        obj.delete()
    