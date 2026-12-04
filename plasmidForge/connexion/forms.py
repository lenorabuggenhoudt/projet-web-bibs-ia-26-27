from django.contrib.auth.forms import UserCreationForm
from django import forms
import connexion.models as models
from .models import User, Team

class CustomUserCreationForm(UserCreationForm):    # ajout d'un formulaire personnalisé pour la création d'utilisateur
    email = forms.EmailField()
    first_name = forms.CharField()
    last_name = forms.CharField()

    # include Meta class
    class Meta:
        model = models.User
        fields = ["first_name", "last_name", "email"]
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        # set the username to the email address
        user.username = self.cleaned_data["email"]
        if commit:
            user.save()
        return user

# --------- Option : team -----------
# Formulaire pour créer une team

class TeamCreationForm(forms.ModelForm):

    name_team = forms.CharField(
        label="Nom de l'équipe",
        max_length=50
    )

    password = forms.CharField(
        label="Mot de passe de l'équipe",
        widget=forms.PasswordInput,
        min_length=8,
        help_text="Le mot de passe doit contenir au moins 8 caractères."
    )

    class Meta:
        model = Team
        fields = ["name_team", "password"]

# Formulaire pour joindre une team
class TeamJoinForm(forms.Form):
    name_team = forms.CharField(
        max_length=50,
        label="Nom de l'équipe"
    )

    password = forms.CharField(
        widget=forms.PasswordInput,
        label="Mot de passe"
    )
    