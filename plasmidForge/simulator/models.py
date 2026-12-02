from django.db import models
from django.conf import settings
from connexion.models import User 
from django.db.models import Q

DEFAULT_MASS_CONCENTRATION = 200

class Plasmid(models.Model):
    # Auto PK
    is_public = models.BooleanField(default=False)
    id_plasmid = models.CharField(max_length=10)
    sequence = models.TextField()
    length = models.PositiveIntegerField()
    sites_fixation = models.CharField(max_length=200, blank=True, db_index=True)
    file_gb = models.FileField(upload_to="plasmids/genbank/", unique=True, blank=False, null=False)

    # Pour rendre la séquence toute jolie
    def sequence_formatee(self) :
        lignes = []
        sequence = self.sequence.upper()
        for debut in range(0, len(sequence), 60) :
            tranche = sequence[debut:debut + 60]
            blocs = []
            for i in range(0, len(tranche), 10) :
                blocs.append(tranche[i:i + 10])
            lignes.append({"position" : debut + 1, "blocs" : blocs})
        return lignes

    # Les sites annotes sont stockes dans une seule chaine separee par des ;
    def sites(self) :
        if not self.sites_fixation :
            return []
        return self.sites_fixation.split(";")

    # Gestion des noms
    def noms(self) :
        noms = set()
        for entree in self.entrees.all() :
            if entree.name :
                noms.add(entree.name)
        return sorted(noms)

    # Gestion des types
    def types_moclo(self) :
        types = set()
        for entree in self.entrees.all() :
            if entree.type :
                types.add(entree.type)
        return sorted(types)

    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['id_plasmid'], name="plasmid_unique"),
        ]
    # décrit comment afficher un objet Plasmids
    def __str__(self) :
        return str(self.id_plasmid)


class Correspondance(models.Model) :
    # Auto PK
    name = models.CharField(max_length=20, default="")
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="plasmids/mapping/", blank=False, null=False)
    plasmids_in = models.ManyToManyField(Plasmid, through="PlasmideCorrespondance")
    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="corr_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='corr_unique_name_if_public'
            )
        ]

class PlasmideCorrespondance(models.Model) :
    # Auto PK
    correspondance = models.ForeignKey(Correspondance, on_delete=models.CASCADE, related_name="entrees")
    plasmid = models.ForeignKey(Plasmid, on_delete=models.CASCADE, related_name="entrees")
    name = models.CharField(max_length=20, db_index=True)
    type = models.CharField(max_length=20, blank=True, db_index=True)

    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['correspondance', 'plasmid'], name="plasmide_corresp_unique"),
        ]
    # Décrit comment afficher une instance
    def __str__(self) :
        return str(self.name)

class CollectionPlasmids(models.Model):
    # Auto PK
    name = models.CharField(max_length=20)
    is_public = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    path_zip = models.FilePathField( unique=True, blank=False, null=False)
    plasmids_in = models.ManyToManyField(Plasmid)

    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="collect_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='collect_unique_name_if_public'
            )
        ]



class Concentrations(models.Model) :
    # Auto PK
    name = models.CharField(max_length=10)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, null=False)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/concentrations/")

    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="concen_name_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='concen_unique_name_if_public'
            )
        ]

class Primers(models.Model) :
    # Auto PK
    name = models.CharField(max_length=20)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/primers/", blank=False, null=False)

    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="prim_name_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='prim_unique_name_if_public'
            )
        ]

class Template(models.Model) :
    # Auto PK
    name = models.CharField(max_length=20)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/templates/")
    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="temp_name_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='temp_unique_name_if_public'
            )
        ]


class Campagne(models.Model) :
    # Auto PK
    name = models.CharField(max_length=20)
    template = models.ForeignKey(Template, on_delete=models.CASCADE)
    collection = models.ForeignKey(CollectionPlasmids, on_delete=models.CASCADE)
    correspondance = models.ForeignKey(Correspondance, on_delete=models.CASCADE)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)

    # Options
    concentration = models.ForeignKey(Concentrations, on_delete=models.CASCADE, default=None, null=True, blank=True)
    primer = models.ForeignKey(Primers, on_delete=models.CASCADE, default=None, null=True, blank=True)
    primer_pair = models.CharField(max_length=100, blank=True, default="")
    enzymes = models.CharField(max_length=200, blank=True, default="")
    default_concentration = models.FloatField(default = DEFAULT_MASS_CONCENTRATION) 


    class Meta: # decrit les relations d'uniqueness
        constraints = [
            models.UniqueConstraint(fields=['name', 'owner'], name="camp_name_owner_unique"),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_public=True),
                name='camp_unique_name_if_public'
            )
        ]



class Resultats(models.Model) :
    # PK is the FK to Campagne
    campagne = models.OneToOneField(Campagne, on_delete=models.CASCADE, primary_key=True, related_name="resultats")
    file_res = models.FileField(upload_to="results/", blank=False, null=False)
    
