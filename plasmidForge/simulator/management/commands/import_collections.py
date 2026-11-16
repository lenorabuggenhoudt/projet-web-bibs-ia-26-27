
from django.core.management.base import BaseCommand
from django.core.files import File
from django.contrib.auth import get_user_model
from pathlib import Path
from simulator.models import CollectionPlasmids
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO
import shutil


class Command(BaseCommand):
    help = "Importation des collections de plasmides"

    def handle(self, *args, **kwargs):

        User = get_user_model()
        owner = User.objects.filter(is_superuser=True).first()

        if owner is None:
            self.stdout.write(self.style.ERROR("Aucun superuser trouvé."))
            return
        
        base_dir = Path(__file__).resolve().parents[3]
        data_dir = Path("../data_web")

        # Find assembly directories
        for folder in data_dir.glob("p*"):

            if not folder.is_dir():
                continue

            collection_name = folder.name[:10]

            # Check if collection already exists
            if CollectionPlasmids.objects.filter(name=collection_name).exists():
                self.stdout.write(f"Déjà importée : {folder.name}")
                continue

            shutil.make_archive(  format='zip', root_dir="../data_web/" + folder.name, base_name="../plasmidForge/collections/" + folder.name)
            # Create collection
            zip_path = "../plasmidForge/collections/" + folder.name +".zip"
            with open(zip_path, "rb") as f:

                if folder.name == "pYS" or folder.name == "pYTK" :
                    collection, created = CollectionPlasmids.objects.update_or_create(
                        name=collection_name,
                        defaults={
                            "path_zip": Path("../plasmidForge/collections/" + folder.name + ".zip"),
                            "is_public": True,
                            "proprietaire": owner,
                        },
                    )
                else : 
                    collection, created = CollectionPlasmids.objects.update_or_create(
                        name=collection_name,
                        defaults={
                            "path_zip": Path("../plasmidForge/collections/" + folder.name + ".zip"),
                            "is_public": False,
                            "proprietaire": owner,
                        },
                    )
            

            self.stdout.write(
                self.style.SUCCESS(f"Importée : {folder.name}")
            )
