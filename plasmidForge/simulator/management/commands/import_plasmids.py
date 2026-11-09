from django.core.management.base import BaseCommand
from Bio import SeqIO
from pathlib import Path
from django.core.files import File
from simulator.models import Plasmid


class Command(BaseCommand):
    help = "Importation des plasmides GenBank"

    def handle(self, *args, **kwargs):

        base_dir = Path(__file__).resolve().parents[3]
        data_dir = Path("../data_web")

        for folder in data_dir.glob("p*"):
            if folder.is_dir():

                for file in folder.glob("*.gb"):

                    plasmid_id = file.stem

                    # Check if plasmid already exists
                    if Plasmid.objects.filter(id_plasmid=plasmid_id).exists():
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue

                    record = SeqIO.read(file, "genbank")

                    with open(file, "rb") as gb_file:
                        plasmid, created = Plasmid.objects.update_or_create(
                            id_plasmid=plasmid_id,
                            defaults={
                                #"name": file.stem,
                                "type": record.annotations.get("molecule_type", "unknown"),
                                "sequence": str(record.seq),
                                "length": len(record.seq),
                                "accession": record.annotations.get("accessions", [""])[0],
                                "organism": record.annotations.get("organism", ""),
                                "file_gb": File(gb_file, name=file.stem),
                            }
                        )

                    self.stdout.write(self.style.SUCCESS(f"Importé : {file.name}"))