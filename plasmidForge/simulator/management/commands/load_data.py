# Function to import all the data in data_web 

from django.core.management.base import BaseCommand
from Bio import SeqIO
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.files import File
from simulator.models import *
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO
import shutil


class Command(BaseCommand):
    help = "Importation des données"

    def handle(self, *args, **kwargs):

        User = get_user_model()
        
        # Retrieve superuser
        owner = User.objects.filter(is_superuser=True).first()

        if owner is None:
            self.stdout.write(
                self.style.ERROR("Aucun superuser trouvé.")
            )
            return
        
        # ----

        def import_plamids(folder, visu=False) :
            """ 
            Import all the plasmids (files genbank) from the folder given in parameter. 
            Add them to the Plasmids model
            Return liste des identifiants des plasmids ajoutés
            """
            list_plasmids_id = []
            for file in folder.glob("*.gb"):
            
                plasmid_id = file.stem
                list_plasmids_id.append(plasmid_id)
                # Check if plasmid already exists in the database
                if Plasmid.objects.filter(id_plasmid=plasmid_id).exists():
                    self.stdout.write(f"Déjà importé : {file.name}")
                    continue

                record = SeqIO.read(file, "genbank")

                with open(file, "rb") as gb_file:
                    plasmid, created = Plasmid.objects.update_or_create(
                        id_plasmid=plasmid_id,
                        defaults={
                            "is_public": visu,
                            "sequence": str(record.seq),
                            "length": len(record.seq),
                            "file_gb": File(gb_file, name=file.stem),
                        }
                    )
                
                self.stdout.write(self.style.SUCCESS(f"Importé : {file.name}"))
            return list_plasmids_id

        # -----
        def extract_dict_mapping_file(file) :
            mapping = {}
            with open(file) as f:
                next(f)  # skip header line
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    colonnes = line.split(";")
                    pid = colonnes[0]
                    name = colonnes[1]
                    type_moclo = ""
                    if len(colonnes) > 2:
                        type_moclo = colonnes[2]
                    mapping[pid] = (name, type_moclo)
            return mapping

        def import_correspondance(folder, name_campagne) :
            """ 
            Import all the correspondances files (called *mapping*) from the folder given in parameter. 
            Add them to the Correspondance model
            """
            list_path_file_mapping = []
            for file in folder.glob("*mapping*.csv"):
                
                try:
                    # Check if already imported
                    existing = Correspondance.objects.filter(
                        owner=owner,
                        name=name_campagne
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue
                    mapping = extract_dict_mapping_file(file)
                    # Import the CSV file
                    with open(file, "rb") as cor_file:

                        correspondance = Correspondance(
                            owner=owner,
                            is_public=True,
                            name= name_campagne,
                        )
                        correspondance.file_csv.save(
                            file.name,
                            File(cor_file),
                            save=True
                        )
                        for p in list(mapping.keys()) :
                            plasmid = Plasmid.objects.get(id_plasmid=p)
                            name, type_moclo = mapping[p]
                            PlasmideCorrespondance.objects.create(
                                correspondance=correspondance,
                                plasmid=plasmid,
                                name=name,
                                type=type_moclo
                            )

                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {file.name}"))

                except Exception as e:
                    self.stdout.write( self.style.ERROR(f"Erreur avec {file.name} : {e}") )
                list_path_file_mapping.append(f"plasmids/mapping/{file.name}")
            return list_path_file_mapping # normalement un seul element par folder
                

        # ---

        def import_collections(folder, zipped=False) :
            """
            Importe la collection de plasmids dans le folder en paramètres
            Le parametre zip indique si le folder en input est un zip ou non
            Ajoute dans la database
            Return nom de la collection
            """
            collection_name = folder.stem

            # Check if collection already exists
            if CollectionPlasmids.objects.filter(name=collection_name).exists():
                self.stdout.write(f"Déjà importée : {folder.name}")
                return CollectionPlasmids.objects.get(name=collection_name).name
            visu = ((collection_name=="pYS") or (collection_name=="pYTK"))
            if not zipped :
                list_id_plasmids_in = import_plamids(Path("../data_web/" + folder.name), visu)
                shutil.make_archive(  format='zip', root_dir="../data_web/" + folder.name, base_name="../plasmidForge/collections/" + folder.name)
                # Create collection
                zip_path = "../plasmidForge/collections/" + folder.name +".zip"
            else :
                zip_folder = list(folder.glob("*.zip"))
                if zip_folder:
                    zip_path = zip_folder[0]
                    #collection_name = zip_path.stem[:10]
                    # Décompression dans sous folder temporaire
                    extract_dir = folder / (zip_path.stem + "_extracted")
                    with ZipFile(zip_path) as z:
                        z.extractall(extract_dir)
                    list_id_plasmids_in = import_plamids(extract_dir)
                    # delete folder temporaire :
                    shutil.rmtree(extract_dir, ignore_errors=True)

            with open(zip_path, "rb") as f:

                if folder.name == "pYS" or folder.name == "pYTK" :
                    collection, created = CollectionPlasmids.objects.update_or_create(
                        name=collection_name,
                        defaults={
                            "path_zip": Path(zip_path),
                            "is_public": True,
                            "owner": owner,
                        },
                    )
                    for p in list_id_plasmids_in :
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                        collection.plasmids_in.add(plasmid)
                else : 
                    collection, created = CollectionPlasmids.objects.update_or_create(
                        name=collection_name,
                        defaults={
                            "path_zip": Path(zip_path),
                            "is_public": False,
                            "owner": owner,
                        },
                    )
                    for p in list_id_plasmids_in :
                        plasmid = Plasmid.objects.get(id_plasmid=p)
                        collection.plasmids_in.add(plasmid)
        
            self.stdout.write(
                self.style.SUCCESS(f"Importée : {folder.name}")
            )
            return collection_name
            
        # ---

        def import_templates(folder) :
            """ 
            Import all the templates files (called *mapping*) from the folder given in parameter. 
            Add them to the Tempaltes model
            """
            
            for file in folder.glob("Campaign*"):
                template_name = file.name
                name_campagne = file.stem
                try:
                    # Check if already imported
                    existing = Template.objects.filter(
                        owner=owner,
                        name=template_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue

                    # Import the CSV file
                    with open(file, "rb") as cor_file:
                        
                        template = Template(
                            owner=owner,
                            is_public=True,
                            name = file.name,
                        )
                        template.file_csv.save(
                            file.name,
                            File(cor_file),
                            save=True
                        )

                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {file.name}"))

                except Exception as e:
                    self.stdout.write( self.style.ERROR(f"Erreur avec {file.name} : {e}") )
                
            return name_campagne, template_name # normalement un seul element par folder

        # ---

        def import_primers(folder, name_campagne) :
            """ 
            Import all the primers files (called *primer*) from the folder given in parameter. 
            Add them to the Primers model
            """
            primer_name = name_campagne
            exist = False
            for file in folder.glob("*primer*.csv"):
                exist = True
                try:
                    # Check if already imported
                    existing = Primers.objects.filter(
                        owner=owner,
                        name=primer_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {primer_name}")
                        continue

                    # Import the CSV file
                    with open(file, "rb") as cor_file:
                        
                        primer = Primers(
                            owner=owner,
                            is_public=True,
                            name = primer_name,
                        )
                        primer.file_csv.save(
                            primer_name,
                            File(cor_file),
                            save=True
                        )

                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {primer_name}"))
                
                except Exception as e:
                    self.stdout.write( self.style.ERROR(f"Erreur avec {primer_name} : {e}") )
                
            return exist, primer_name # normalement un seul element par folder

        # ---

        def import_concentrations(folder, name_campagne) :
            """ 
            Import all the concentrations files (called *concentration_updated*) from the folder given in parameter. 
            Add them to the Concentrations model
            """
            concentration_name = name_campagne
            exist = False
            for file in folder.glob("*concentrations_updated*"):
                exist = True
                try:
                    # Check if already imported
                    existing = Concentrations.objects.filter(
                        owner=owner,
                        name=concentration_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {concentration_name}")
                        continue

                    # Import the CSV file
                    with open(file, "rb") as cor_file:
                        
                        concentration = Concentrations(
                            owner=owner,
                            is_public=True,
                            name = concentration_name,
                        )
                        concentration.file_csv.save(
                            concentration_name,
                            File(cor_file),
                            save=True
                        )

                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {concentration_name}"))
                
                except Exception as e:
                    self.stdout.write( self.style.ERROR(f"Erreur avec {concentration_name} : {e}") )
                
            return exist, concentration_name # normalement un seul element par folder

        # ---

        def import_campaign(f) :
            nom_campagne, nom_template = import_templates(f)
            primer_exist, primer_name = import_primers(f, name_campagne=nom_campagne)
            concentration_exist, concentration_name = import_concentrations(f, name_campagne = nom_campagne)
            
            mapping = import_correspondance(f, name_campagne = nom_campagne)
            collection_name = import_collections(f, zipped=True)

            existing = Campagne.objects.filter(
                owner=owner,
                name=nom_campagne,
            ).first()
            if existing:
                self.stdout.write(f"Déjà importé : {nom_campagne}")
                return

            # Récuperation instances
            template = Template.objects.filter(name=nom_template).first()
            collection = CollectionPlasmids.objects.filter(name=collection_name).first()
            correspondance = Correspondance.objects.filter(name=nom_campagne).first()
            # selon les options
            if concentration_exist :
                concentration = Concentrations.objects.filter(name=concentration_name).first()
                if primer_exist :
                    primer = Primers.objects.filter(name=primer_name).first()
                    campagne = Campagne.objects.update_or_create(
                        name = nom_campagne,
                        defaults = {
                        "template" : template,
                        "collection" : collection,
                        "correspondance" : correspondance,
                        "concentration" : concentration, 
                        "primer" : primer,
                        #"enzyme" : "", # à changer
                        "owner" : owner,
                        "is_public" : True},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importé")) 
                else : 
                    campagne = Campagne.objects.update_or_create(
                            name = nom_campagne,
                            defaults = {
                            "template" : template,
                            "collection" : collection,
                            "correspondance" : correspondance,
                            "concentration" : concentration, 
                            #"enzyme" : "", # à changer
                            "owner" : owner,
                            "is_public" : True},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importé"))
            else :
                if primer_exist :
                    primer = Primers.objects.filter(name=primer_name).first()
                    campagne = Campagne.objects.update_or_create(
                        name = nom_campagne,
                        defaults = {
                        "template" : template,
                        "collection" : collection,
                        "correspondance" : correspondance,
                        "primer" : primer,
                        #"enzyme" : "", # à changer
                        "owner" : owner,
                        "is_public" : True},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {nom_template}"))
                else :
                    campagne = Campagne.objects.update_or_create(
                            name = nom_campagne,
                            defaults = {
                            "template" : template,
                            "collection" : collection,
                            "correspondance" : correspondance,
                            #"enzyme" : "", # à changer
                            "owner" : owner,
                            "is_public" : True},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importé : {nom_template}"))

            







        # ---
        current_dir = "../data_web/"

        # folders p*
        for f in ["pMISC", "pMYTK", "pYS", "pYTK" ] : # all the folders containing plasmids, are collections
           import_collections(Path(current_dir + f))
           
        # folder all
        import_plamids(Path(current_dir + "all"))

        # folders assembly*, pour les campagnes
        for f in ["Simple_assembly", "Typed_assembly"] :
           import_campaign(Path(current_dir + f))
        


