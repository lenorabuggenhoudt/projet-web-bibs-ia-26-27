
from django.core.management.base import BaseCommand
from simulator.models import CollectionPlasmids, Template, Plasmid
from django.contrib.auth import get_user_model
import random

class Command(BaseCommand):
    help = "Generate 1000 random public collections and 300 public templates saved in the database"
    
    def handle(self, *args, **kwargs):
        name = "generate_data"
        User = get_user_model()
        # get the first superuser to be the owner of the collections and templates
        owner = User.objects.filter(is_superuser=True).first()
        if not owner:
            self.stdout.write(self.style.ERROR("No superuser found. Please create a superuser first."))
            return
        
        # Generate random collections and templates
        self.generate_random_collections(owner)
        self.generate_random_templates(owner)

        self.stdout.write(
            self.style.SUCCESS(
                "1000 public collections and 300 public templates have been generated successfully in the database"
            )
        )
        
    def create_zip_file(self, path, list_id_plasmids):
        # to do to have a zip file with the plasmids in the list_id_plasmids
        pass
    
    def  create_csv_file(self, path):
        # to do to have a csv file with the template
        pass
    
    def generate_random_collections(self, owner):
        existing_ids = list(Plasmid.objects.values_list("id_plasmid", flat=True)[:200])

        collections = []
        for i in range(1000):
            collection_name = f"Collection_{i + 1:04d}"
            sample_k = min(len(existing_ids), random.randint(3, 10))
            chosen_ids = random.sample(existing_ids, k=sample_k) if sample_k > 0 else []
            zip_path = f"plasmids/collections/{collection_name}.zip"
            collections.append(
                CollectionPlasmids(
                    name=collection_name,
                    is_public=True,
                    proprietaire=owner,
                    path_zip=zip_path,
                    list_id_plasmids_in=chosen_ids,
                )
            )

        CollectionPlasmids.objects.bulk_create(collections, ignore_conflicts=True)
        self.stdout.write(
            self.style.SUCCESS(f"Creation of {len(collections)} public collections completed")
        )
        
    def generate_random_templates(self, owner):
        templates = []
        for i in range(300):
            template_name = f"Template_{i + 1:03d}"
            csv_path = f"campagnes/templates/{template_name}.csv"
            templates.append(
                Template(
                    name=template_name,
                    owner=owner,
                    is_public=True,
                    file_csv=csv_path,
                )
            )

        Template.objects.bulk_create(templates, ignore_conflicts=True)
        self.stdout.write(
            self.style.SUCCESS(f"Creation of {len(templates)} public templates completed")
        )