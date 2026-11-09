from django.contrib.auth.forms import UserCreationForm
from django import forms
import connexion.models as models

# Create your views here.
class CustomUserCreationForm(UserCreationForm):    # add additional fields
    email = forms.EmailField()
    first_name = forms.CharField()
    last_name = forms.CharField()

    # include Meta class
    class Meta:
        model = models.User
        fields = ["first_name", "last_name", "email", "password1", "password2"]
        
    