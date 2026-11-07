
from django.core.management.base import BaseCommand
from Bio import SeqIO
from pathlib import Path

from simulator.models import Plasmid, Feature


class Command(BaseCommand):
    help = "Importation des plasmides GenBank"

    def handle(self, *args, **kwargs):

        folder = Path("data_web/pYS")

        for file in folder.glob("*.gb"):

            plasmid_id = file.stem
            record = SeqIO.read(file, "genbank")

            plasmid, created = Plasmid.objects.update_or_create(
                name=record.id,
                defaults={
                    "id_plasmid": plasmid_id,
                    "description": record.description,
                    "sequence": str(record.seq),
                    "length": len(record.seq),
                    "accession": record.annotations.get("accessions", [""])[0],
                    "organism": record.annotations.get("organism", ""),
                }
            )

            self.stdout.write(
                self.style.SUCCESS(f"Importé : {file.name}")
            )

