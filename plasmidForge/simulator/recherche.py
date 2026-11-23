import re

from django import forms


class RecherchePlasmidForm(forms.Form):
    q = forms.CharField(required=False, label="Identifiant")
    motif = forms.CharField(required=False, label="Motif de séquence")
    organisme = forms.CharField(required=False, label="Organisme")
    lg_min = forms.IntegerField(required=False, min_value=0, label="Longueur minimale (pb)")
    lg_max = forms.IntegerField(required=False, min_value=0, label="Longueur maximale (pb)")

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
        return donnees