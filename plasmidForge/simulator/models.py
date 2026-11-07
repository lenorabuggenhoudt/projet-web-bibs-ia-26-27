from django.db import models
#from connexion.models import User   
class Plasmid(models.Model):
    id_plasmid = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=200, unique=True)
    type = models.CharField(max_length=100)
    sequence = models.CharField(max_length=500)


class CollectionPlasmids(models.Model):
    name = models.CharField(max_length=10, primary_key=True)
    is_public = models.BooleanField()
    date_creation = models.DateTimeField("date creation")
    #proprietaire = models.ForeignKey(User, on_delete=models.CASCADE)


class Plasmid_in_CollectionPlasmids(models.Model) :
    id_plasmid = models.ForeignKey(Plasmid, on_delete=models.CASCADE)
    id_collection = models.ForeignKey(CollectionPlasmids, on_delete=models.CASCADE)
    pk = models.CompositePrimaryKey("product_id", "order_id")
    
    
    
    
    
    #question = models.ForeignKey(Question, on_delete=models.CASCADE)
    #choice_text = models.CharField(max_length=200)
    #votes = models.IntegerField(default=0)
    #pub_date = models.DateTimeField("date published")