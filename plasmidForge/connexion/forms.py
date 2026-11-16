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
        
    