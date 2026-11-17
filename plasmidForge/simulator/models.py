from django.db import models
from django.conf import settings
from connexion.models import User 

class Plasmid(models.Model):
    id_plasmid = models.CharField(max_length=10, primary_key=True)
    sequence = models.TextField()
    length = models.PositiveIntegerField()
    accession = models.CharField(max_length=100, blank=True)
    organism = models.CharField(max_length=150, blank=True)
    file_gb = models.FileField(upload_to="plasmids/genbank/", unique=True, blank=False, null=False)

    def __str__(self) :
        return self.name + " " + str(self.id_plasmid)


class Correspondance(models.Model) :
    name_campagne = models.CharField(max_length=20, primary_key=True, default="")
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField()
    file_csv = models.FileField(upload_to="plasmids/mapping/", blank=False, null=False)
    #pk = models.CompositePrimaryKey("owner", "file_csv")
    dict_plasmids_in = models.JSONField(default=dict) # dict id_plasmids : name in the file


class CollectionPlasmids(models.Model):
    name = models.CharField(max_length=10, primary_key=True)
    is_public = models.BooleanField()
    date_creation = models.DateTimeField(auto_now_add=True)
    proprietaire = models.ForeignKey(User, on_delete=models.CASCADE)
    path_zip = models.FilePathField( unique=True, blank=False, null=False)
    list_id_plasmids_in = models.JSONField(default=list) # liste des plasmids in the collection

class Results(models.Model):
    name_campaign = models.CharField(max_length=200, unique=True)
    result_file = models.FileField(upload_to="results/", blank=True)
    template_file = models.FileField(upload_to="templates/")
    archive_seq = models.FileField(upload_to="archives/")
    file_corresp = models.FileField(upload_to="mappings/")
    amorce_PCR = models.CharField(max_length=100, blank=True, default="")
    enzymes = models.CharField(max_length=200, blank=True, default="")
    concentration_plasmid = models.FloatField(null=True, blank=True)

class Concentrations(models.Model) :
    name = models.CharField(max_length=10, primary_key=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, null=False)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/concentrations/")

class Primers(models.Model) :
    name = models.CharField(max_length=10, primary_key=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/primers/", blank=False, null=False)

class Template(models.Model) :
    name = models.CharField(max_length=20, primary_key=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)
    file_csv = models.FileField(upload_to="campagnes/templates/")
    #pk = models.CompositePrimaryKey("name", "owner")

class Resultats(models.Model) :
    name_campagne = models.CharField(max_length=20, primary_key=True, default="")
    file_res = models.FileField(upload_to="results/", blank=False, null=False)

class Campagne(models.Model) :
    name = models.CharField(max_length=20, primary_key=True)
    template = models.ForeignKey(Template, on_delete=models.CASCADE)
    collection = models.ForeignKey(CollectionPlasmids, on_delete=models.CASCADE)
    correspondance = models.ForeignKey(Correspondance, on_delete=models.CASCADE)
    concentration = models.ForeignKey(Concentrations, on_delete=models.CASCADE, default=None, null=True)
    primer = models.ForeignKey(Primers, on_delete=models.CASCADE, max_length=100, default=None, null=True)
    #enzyme = models.CharField(max_length=100, default="")
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField(default=False)


    
class Results(models.Model) :
    #owner = models.ForeignKey(User, on_delete=models.CASCADE)
    result_file = models.FileField()
    name_campaign = models.CharField(max_length=200, primary_key=True)
    template_file = models.ForeignKey(Template, on_delete=models.CASCADE)
    archive_seq = models.FileField()
    file_corresp = models.ForeignKey(Correspondance, on_delete=models.CASCADE)
    amorce_PCR = models.CharField(max_length=100)
    enzymes = models.CharField(max_length=200)
    concentration_plasmid = models.FloatField()





    #question = models.ForeignKey(Question, on_delete=models.CASCADE)
    #choice_text = models.CharField(max_length=200)
    #votes = models.IntegerField(default=0)
    #pub_date = models.DateTimeField("date published")"""
