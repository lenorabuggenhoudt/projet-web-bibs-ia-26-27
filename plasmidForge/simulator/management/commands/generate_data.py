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
        media_root = Path(getattr(settings, "MEDIA_ROOT", base_dir / "media"))
        
        nb_collections = self.generate_collections(owner, base_dir)
        nb_templates = self.generate_templates(owner, base_dir, media_root)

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
        
        plasmids_by_name = {}
        for src in self.COLLECTION_SOURCES:
            collection_name = src.stem  #remove the .zip extension to get the collection name
            # get the collection from the database, prefetching the related plasmids to prepare the many-to-many relationship
            collection_src = (
                CollectionPlasmids.objects.filter(name=collection_name)
                .prefetch_related("plasmids_in")
                .first()
            )

            plasmids_by_name[collection_name] = (list(collection_src.plasmids_in.all()))

        collections_list = []
        plasmids_to_assign = {}
        for i in range(1000):
            name = f"Collection_{i + 1}" 
            src_path = random.choice(self.COLLECTION_SOURCES)
            dest_path = f"collections/{name}.zip"
            
            src_abs = (base_dir / src_path).resolve() # absolute path to the source file

            self.duplicate_file(src_abs, base_dir / dest_path)
            plasmids_to_assign[name] = plasmids_by_name[src_path.stem]

            collections_list.append(
                CollectionPlasmids(
                    name=name,
                    is_public=True,
                    owner=owner,
                    path_zip=dest_path,
                )
            )

        CollectionPlasmids.objects.bulk_create(collections_list, ignore_conflicts=True)
        
        # Now that the collections are created, we need to assign the plasmids to them for the many-to-many relationship.
        # We do this in a separate loop to avoid issues with bulk_create and many-to-many relationships.
        # for collect in CollectionPlasmids.objects.filter(name__in=plasmids_to_assign.keys()):
        #             collect.plasmids_in.set(plasmids_to_assign[collect.name])
        through_model = CollectionPlasmids.plasmids_in.through
        through_items = []
        for collect in CollectionPlasmids.objects.filter(name__in=plasmids_to_assign.keys()):
            for plasmid in plasmids_to_assign[collect.name]:
                through_items.append(
                    through_model(
                        collectionplasmids_id=collect.id,
                        plasmid_id=plasmid.id,
                    )
                )

        if through_items:
            through_model.objects.bulk_create(through_items, ignore_conflicts=True, batch_size=1000)

        return len(collections_list)
    
    def generate_templates(self, owner, base_dir,media_root):
        """Generate 300 random public templates based on the provided sources"""
        templates_list = []
        idx = 1

        for src_path, template_type, count in self.TEMPLATE_SOURCES:
            src_abs = (base_dir / src_path).resolve() # absolute path to the source file
            for _ in range(count):
                name = f"Template_{template_type}_{idx}"
                idx += 1

                relative_media_path = f"campagnes/templates/{name}.xlsx"
                dest_abs = media_root / relative_media_path
                
                self.duplicate_file(src_abs, dest_abs)

                templates_list.append(
                    Template(
                        name=name,
                        owner=owner,
                        is_public=True,
                        file_csv=relative_media_path,
                    )
                )

        Template.objects.bulk_create(templates_list, ignore_conflicts=True)
        return len(templates_list)
    