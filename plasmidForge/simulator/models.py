from django.db import models
from django.conf import settings
from connexion.models import User   
class Plasmid(models.Model):
    id_plasmid = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=100)
    sequence = models.TextField()
    length = models.PositiveIntegerField()
    accession = models.CharField(max_length=100, blank=True)
    organism = models.CharField(max_length=150, blank=True)
    file_gb = models.FileField(upload_to="plasmids/genbank/", unique=True, blank=False, null=False)

    def __str__(self) :
        return self.name + " " + str(self.id_plasmid)


class Correspondance(models.Model) :
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField()
    file_csv = models.FileField(upload_to="plasmids/mapping/", blank=False, null=False)
    pk = models.CompositePrimaryKey("owner", "file_csv")


"""class CollectionPlasmids(models.Model):
    name = models.CharField(max_length=10, primary_key=True)
    is_public = models.BooleanField()
    date_creation = models.DateTimeField(auto_now_add=True)
    proprietaire = models.ForeignKey(User, on_delete=models.CASCADE)
    file_zip = models.FileField(upload_to="collections/", unique=True, blank=False, null=False)"""

class Results(models.Model):
    name_campaign = models.CharField(max_length=200, unique=True)
    result_file = models.FileField(upload_to="results/", blank=True)
    template_file = models.FileField(upload_to="templates/")
    archive_seq = models.FileField(upload_to="archives/")
    file_corresp = models.FileField(upload_to="mappings/")
    amorce_PCR = models.CharField(max_length=100, blank=True, default="")
    enzymes = models.CharField(max_length=200, blank=True, default="")
    concentration_plasmid = models.FloatField(null=True, blank=True)


"""class Plasmid_in_CollectionPlasmids(models.Model) :
    id_plasmid = models.ForeignKey(Plasmid, on_delete=models.CASCADE)
    id_collection = models.ForeignKey(CollectionPlasmids, on_delete=models.CASCADE)
    #pk = models.CompositePrimaryKey("id_plasmid", "id_collection")
    
    
class Template(models.Model) :
    name = models.CharField(max_length=20)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    is_public = models.BooleanField()
    file_csv = models.FileField()
    #pk = models.CompositePrimaryKey("name", "owner")


    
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