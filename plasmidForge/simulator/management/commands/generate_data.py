from pathlib import Path
import random
import shutil

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from simulator.models import CollectionPlasmids, Template


class Command(BaseCommand):
    help = "Generate 1000 random public collections and 300 public templates (150 Simple, 150 Typed)"

    TEMPLATE_SOURCES = [
        (Path("../data_web/Simple_assembly/Campaign_Venus.xlsx"), "Simple", 150),
        (Path("../data_web/Typed_assembly/Campaign_display_L1.xlsx"), "Typed", 150),
    ]

    COLLECTION_SOURCES = [
        Path("collections/pMISC.zip"),
        Path("collections/pMYTK.zip"),
        Path("collections/pYS.zip"),
        Path("collections/pYTK.zip"),
    ]

    def handle(self, *args, **kwargs):
        
        # all collections and templates will be owned by the first superuser found in the database
        owner = get_user_model().objects.filter(is_superuser=True).first()
        if not owner:
            self.stdout.write(self.style.ERROR("No superuser found."))
            return
        
        # get the base directory from settings, or use the current working directory as a fallback
        # this is useful for running the command from any location of the project, not just the root directory plasmidForge
        base_dir = Path(getattr(settings, "BASE_DIR", Path.cwd()))
        
        nb_collections = self.generate_collections(owner, base_dir)
        nb_templates = self.generate_templates(owner, base_dir)

        self.stdout.write(
            self.style.SUCCESS(f"Generated {nb_collections} collections and {nb_templates} templates.")
        )

    def duplicate_file(self, src, dest):
        """copy a file from src to dest, creating parent directories if necessary
        """
        if not src.exists():
            self.stdout.write(self.style.WARNING(f"Source introuvable : {src}"))
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return True

    def generate_collections(self, owner, base_dir):
        """Generate 1000 random public collections based on the provided sources"""
        
        ids_by_name = {}
        for src in self.COLLECTION_SOURCES:
            collection_name = src.stem  #remove the .zip extension to get the collection name

            collection_ids = (
                CollectionPlasmids.objects.filter(name=collection_name)
                .values_list("list_id_plasmids_in", flat=True)
                .first()
            )

            ids_by_name[collection_name] = list(collection_ids)

        collections_list = []
        for i in range(1000):
            name = f"Collection_{i + 1}" 
            src_path = random.choice(self.COLLECTION_SOURCES)
            dest_path = f"collections/{name}.zip"
            
            src_abs = (base_dir / src_path).resolve() # absolute path to the source file

            self.duplicate_file(src_abs, base_dir / dest_path)
            ids_plasmid_collection_src = ids_by_name[src_path.stem]

            collections_list.append(
                CollectionPlasmids(
                    name=name,
                    is_public=True,
                    proprietaire=owner,
                    path_zip=dest_path,
                    list_id_plasmids_in=ids_plasmid_collection_src,
                )
            )

        CollectionPlasmids.objects.bulk_create(collections_list, ignore_conflicts=True)
        return len(collections_list)

    def generate_templates(self, owner, base_dir):
        """Generate 300 random public templates based on the provided sources"""
        templates_list = []
        idx = 1

        for src_path, template_type, count in self.TEMPLATE_SOURCES:
            src_abs = (base_dir / src_path).resolve() # absolute path to the source file
            for _ in range(count):
                name = f"Template_{template_type}_{idx}"
                idx += 1
                dest_path = str(src_path.parent / f"{name}.xlsx")

                self.duplicate_file(src_abs, base_dir / dest_path)

                templates_list.append(
                    Template(
                        name=name,
                        owner=owner,
                        is_public=True,
                        file_csv=dest_path,
                    )
                )

        Template.objects.bulk_create(templates_list, ignore_conflicts=True)
        return len(templates_list)