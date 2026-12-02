import re

from django import forms
from .models import Plasmid, PlasmideCorrespondance


class RecherchePlasmidForm(forms.Form):
    q = forms.CharField(required=False, label="Nom du plasmide")
    motif = forms.CharField(required=False, label="Motif de séquence")
    lg_min = forms.IntegerField(required=False, min_value=0, label="Longueur minimale (pb)")
    lg_max = forms.IntegerField(required=False, min_value=0, label="Longueur maximale (pb)")
    identifiant = forms.CharField(required=False, label="Identifiant")
    types = forms.MultipleChoiceField(required=False, choices=[], label="Types",
                                    widget=forms.SelectMultiple(attrs={"size": 8}))
    enzyme = forms.MultipleChoiceField(required=False, choices=[], label="Enzymes",
                                    widget=forms.SelectMultiple(attrs={"size": 8}))
    sans_type = forms.BooleanField(required=False, label="Sans type")

    # Les types viennent de la base, pas d_une liste figee dans le code :
    # le sujet demande l_autocompletion "en fonction des valeurs existantes"
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        valeurs = PlasmideCorrespondance.objects.exclude(type="")
        valeurs = valeurs.values_list("type", flat=True).distinct().order_by("type")
        self.fields["types"].choices = [(v, v) for v in valeurs]
        
        chaines = Plasmid.objects.exclude(enzyme="")
        chaines = chaines.values_list("enzyme", flat=True).distinct()
        enzymes = set()
        for chaine in chaines :
            for nom in chaine.split(";") :
                if nom :
                    enzymes.add(nom)
        self.fields["enzyme"].choices = [(e, e) for e in sorted(enzymes)]

    # Le sujet fixe la taille minimale du motif à 3 résidus
    def clean_motif(self):
        motif = self.cleaned_data.get("motif", "").strip()
        if not motif:
            return ""
        if len(motif) < 3:
            raise forms.ValidationError("Le motif doit faire au moins 3 résidus.")
        if not re.fullmatch("[ACGTUacgtu]+", motif):
            raise forms.ValidationError("Le motif ne peut contenir que A, C, G, T ou U.")
        return motif.upper()

    # On ne peut vérifier la cohérence des deux longueurs qu'une fois les deux validées
    def clean(self):
        donnees = super().clean()
        lg_min = donnees.get("lg_min")
        lg_max = donnees.get("lg_max")
        if lg_min and lg_max and lg_min > lg_max:
            raise forms.ValidationError("La longueur minimale dépasse la maximale.")
        if donnees.get("sans_type") and donnees.get("types"):
            raise forms.ValidationError("« Sans type » et une liste de types sont incompatibles.")
        return donnees