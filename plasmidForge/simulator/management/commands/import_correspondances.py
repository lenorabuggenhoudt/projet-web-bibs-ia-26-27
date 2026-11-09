
from django.core.management.base import BaseCommand
from django.core.files import File
from django.contrib.auth import get_user_model
from pathlib import Path
from simulator.models import Correspondance


class Command(BaseCommand):
    help = "Importation des correspondances de plasmides"

    def handle(self, *args, **kwargs):

        User = get_user_model()

        # Retrieve superuser
        owner = User.objects.filter(is_superuser=True).first()

        if owner is None:
            self.stdout.write(
                self.style.ERROR("Aucun superuser trouvé.")
            )
            return

        # Locate data_web
        base_dir = Path(__file__).resolve().parents[3]
        data_dir = Path("../data_web")

        # Find assembly directories
        for folder in data_dir.glob("*assembly*"):

            if not folder.is_dir():
                continue

            # Find mapping CSV files
            for file in folder.glob("*mapping*.csv"):

                try:
                    # Check if already imported
                    existing = Correspondance.objects.filter(
                        owner=owner,
                        file_csv=f"plasmids/mapping/{file.name}"
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue

                    # Import the CSV file
                    with open(file, "rb") as cor_file:

                        correspondance = Correspondance(
                            owner=owner,
                            is_public=True
                        )

                        correspondance.file_csv.save(
                            file.name,
                            File(cor_file),
                            save=True
                        )

                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {file.name}"))

                except Exception as e:
                    self.stdout.write( self.style.ERROR(f"Erreur avec {file.name} : {e}") )

