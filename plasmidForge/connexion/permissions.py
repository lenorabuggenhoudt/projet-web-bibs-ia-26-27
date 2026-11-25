# handle the permissions for superusers 
# any superuser can delete public collections,
# public  templates and public correspondance tables 

from django.core.exceptions import PermissionDenied

# def check_delete_permission(user, obj):
#     if not user or not user.is_authenticated:
#         return False
#     if obj.is_public:
#         return user.is_superuser
#     return obj.owner== user.pk

def check_superuser_permissions(user, obj):
    if not user or not user.is_superuser:
        return False
    if obj.is_public:
        return user.is_superuser
    else:
        return False
    
def delete_object(user, obj):
    if not check_superuser_permissions(user, obj):
        raise PermissionDenied("You do not have permission to delete this object")
    else: 
        obj.delete()
    