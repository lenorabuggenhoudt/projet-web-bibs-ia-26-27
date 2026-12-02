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


# Utils ----------------------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------------------------
def extract_dict_mapping_file(file) :
    """
    Pour un fichier de correspondance donnée en paramètres
    Récupère sa correspondance (son "nom synonyme") et son type si celui-ci est indiqué (string vide sinon)
    Renvoie un dictionnaire plasmid_id : (nom_synonyme, type)
    """
    mapping = {}
    with open(file) as f:
        next(f)  # Non prise en compte de l'entête
        # parcours du fichier
        for line in f:
            line = line.strip()
            if not line:
                continue
            colonnes = line.split(";")
            pid = colonnes[0]
            name = colonnes[1]
            type_moclo = ""
            if len(colonnes) > 2: # une troisième colonne signifie que le type est donné
                type_moclo = colonnes[2]
            mapping[pid] = (name, type_moclo)
    return mapping

# ----------------------------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------------------------





class Command(BaseCommand):
    help = "Importation des données dans data_web"

    def handle(self, *args, **kwargs):

        # Récupération du superuser, déterminer au préalable avec la ligne de commande 
        # 'python manage.py createsuperuser' dans le terminal
        User = get_user_model()
        owner = User.objects.filter(is_superuser=True).first()
        # erreur si il n'en existe pas
        if owner is None:
            self.stdout.write(
                self.style.ERROR("Aucun superuser trouvé.")
            )
            return
        # ----

        def import_plasmids(folder, visu=False) :
            """ 
            Importe tous les plasmids (fichiers genbank) du dossier entré en paramètres. 
            Les plasmids sont ajoutés au model Plasmids
            Renvoye la liste des identifiants des plasmids ajoutés
            input : Folder (Path), 
                    en option la visibilité des plasmids de ce dossiers (visible de façon public ou non)
            output : liste des identifiants des plasmids ajoutés
            """
            # liste des identifiants des plasmids ajoutés
            list_plasmids_id = []
            for file in folder.glob("*.gb"): # on ne regarde que les fichiers genbank
                # L'identifiant du plasmid est le nom du fichier (sans l'extension)
                plasmid_id = file.stem
                list_plasmids_id.append(plasmid_id)
                # On regarde si le plasmid existe déjà dans le modèle Plasmids
                if Plasmid.objects.filter(id_plasmid=plasmid_id).exists():
                    self.stdout.write(f"Déjà importé : {file.name}")
                    continue
                # On lit le fichier pour essayer d'en extraire des informations
                record = SeqIO.read(file, "genbank")

                enzyme = []

                for feature in record.features:
                    if feature.type == "protein_bind":
                        enzyme.append(feature.qualifiers["label"][0])

                enzyme = ";".join(enzyme)  
                
                with open(file, "rb") as gb_file:
                    # On créer l'instance du plasmid dans le modèle Plasmids
                    plasmid, created = Plasmid.objects.update_or_create(
                        id_plasmid=plasmid_id,
                        defaults={
                            "is_public": visu,
                            "sequence": str(record.seq),  # la séquence du plasmid, récupérée dans le fichier
                            "length": len(record.seq),
                            "sites_fixation": enzyme, # les sites annotes (BsaI, BsmBI...)
                            "file_gb": File(gb_file, name=file.stem), # le fichier genbank du plasmid
                        }
                    )
                
                self.stdout.write(self.style.SUCCESS(f"Importé : {file.name}"))
            return list_plasmids_id

        # -----


        def import_correspondance(folder, name, visu=False) :
            """ 
            Importe toutes les correspondances (fichiers contenant *mapping*) dans le dossier donné en paramètres. 
            Elles sont ajoutées au model Correspondances
            input : Folder (Path), name (str) nom de la correspondance, visu indique la visibilité de l'instance
            output : Liste des paths des fichiers de correspondances conservés (normalement unique)
            """
            # Liste des paths des fichiers de correspondances conservés
            list_path_file_mapping = []
            # parcourt des fichiers contenant 'mapping' dans le dossier
            for file in folder.glob("*mapping*.csv"):
                
                try:
                    # Vérification si la correspondance existe déjà dans le modèle Correspondance
                    existing = Correspondance.objects.filter(
                        owner=owner,
                        name=name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue
                    # Recuperation d'un dict plasmid_id : (nom, type)
                    mapping = extract_dict_mapping_file(file)

                    # Importe le fichier dans le modèle Correspondance
                    with open(file, "rb") as cor_file:
                        # création de l'instance
                        correspondance = Correspondance(
                            owner=owner,
                            is_public=visu,
                            name= name,
                        )
                        # importation du fichier
                        correspondance.file_csv.save(
                            file.name,
                            File(cor_file),
                            save=True
                        )
                        # Pour tous les plasmids décris dedans
                        for p in list(mapping.keys()) :
                            plasmid = Plasmid.objects.get(id_plasmid=p)
                            name, type_moclo = mapping[p]

                            # vérification si instance existe dans modèle PlasmideCorrespondance 
                            # (pour éviter de potentielles erreurs, n'est pas sensé exister)
                            existing = PlasmideCorrespondance.objects.filter(
                                correspondance=correspondance,
                                plasmid=plasmid,
                                name=name,
                                type=type_moclo
                            ).first()
        
                            if existing:
                                continue

                            # création instance dans modèle PlasmideCorrespondance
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
                # conservation du path vers le fichier
                list_path_file_mapping.append(f"plasmids/mapping/{file.name}")
            return list_path_file_mapping # normalement un seul element par folder
                

        # ---

        def import_collections(folder, zipped=False, visu=False) :
            """
            Importe la collection de plasmids correspondant au dossier donné en paramètres
            (Le parametre zip indique si le dossier en input est un zip ou non)
            (Le paramètre visu indique la visibilité de l'instance)
            Ajout dans le modèle Collection
            Renvoye le nom de la collection
            """
            # On considère le nom de la collection comme le nom du dossier
            collection_name = folder.stem

            # Vérification si collection existe déjà
            if CollectionPlasmids.objects.filter(name=collection_name).exists():
                self.stdout.write(f"Déjà importée : {folder.name}")
                return CollectionPlasmids.objects.get(name=collection_name).name

            # si le dossier n'est pas un .zip
            if not zipped :
                # on importe les plasmids de la collection et on récupére la liste de leurs id 
                list_id_plasmids_in = import_plasmids(Path("../data_web/" + folder.name), visu=visu)
                # on créer un dossier zip de la collection
                shutil.make_archive(  format='zip', root_dir="../data_web/" + folder.name, base_name="../plasmidForge/collections/" + folder.name)
                zip_path = "../plasmidForge/collections/" + folder.name +".zip"
            
            # si le dossier est un .zip : besoin de décompresser pour accéder aux plasmids
            else :
                zip_folder = list(folder.glob("*.zip"))
                if zip_folder:
                    zip_path = zip_folder[0]
                    # Décompression dans sous folder temporaire
                    extract_dir = folder / (zip_path.stem + "_extracted")
                    with ZipFile(zip_path) as z:
                        z.extractall(extract_dir)
                    # on importe les plasmids de la collection et on récupére la liste de leurs id 
                    list_id_plasmids_in = import_plasmids(extract_dir, visu=visu)
                    # delete folder temporaire :
                    shutil.rmtree(extract_dir, ignore_errors=True)

            with open(zip_path, "rb") as f:
                # on créer l'instance dans CollectionPlasmids
                collection, created = CollectionPlasmids.objects.update_or_create(
                        name=collection_name,
                        defaults={
                            "path_zip": Path(zip_path),
                            "is_public": visu,
                            "owner": owner,
                        },
                )
                for p in list_id_plasmids_in :
                    # on récupére son identifiant unique pour le modèle
                    plasmid = Plasmid.objects.get(id_plasmid=p)
                    # on ajoute le plasmid comme étant au sein de la collection
                    collection.plasmids_in.add(plasmid)
                
            self.stdout.write(
                self.style.SUCCESS(f"Importée : {folder.name}")
            )
            return collection_name
            
        # ---

        def import_templates(folder, visu=False) :
            """ 
            Importe le template d'une campagne stocké dans le dossier donné en paramètres (fichier *Campaign*)
            (Le paramètres visu indique la visibilité de l'instance)
            Ajout dans le modèle Template
            Renvoye le nom de la campagne et le nom du template
            """
            # récupération du fichier
            for file in folder.glob("Campaign*"):
                # Template name est le nom du fichier
                template_name = file.stem
                name_campagne = file.stem
                try:
                    # Vérifie si est déjà dans modèle Template
                    existing = Template.objects.filter(
                        owner=owner,
                        name=template_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {file.name}")
                        continue

                    # Importe le fichier
                    with open(file, "rb") as cor_file:
                        # création de l'instance
                        template = Template(
                            owner=owner,
                            is_public=visu,
                            name = template_name,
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

        def import_primers(folder, name_campagne, visu=False) :
            """ 
            Importe tous les primers (fichiers *primer*) dans le dossier donné en paramètres
            Ajout au modèle Primers
            Le paramètre visu indique la visibilité du primer (si il existe)
            On décide que pour les données data_web, le nom du primer est celui de la campagne
            Etant optionnel, on renvoye si le fichier primer existe (dans le dossier) et son nom
            """
            primer_name = name_campagne
            exist = False

            # On aprcourt les fichiers primers, normalement un par dossier
            for file in folder.glob("*primer*.csv"):
                exist = True # si un tel fichier existe alors le primer existe
                try:
                    # Vérification de l'existence du primers dans le modèle Primers
                    existing = Primers.objects.filter(
                        owner=owner,
                        name=primer_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {primer_name}")
                        continue

                    # Importation du fichier
                    with open(file, "rb") as cor_file:
                        
                        primer = Primers(
                            owner=owner,
                            is_public=visu,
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

        def import_concentrations(folder, name_campagne, visu=False) :
            """ 
            Importe tous les fichiers de fichiers de concentrations (nommés *concentration_updated*) du dossieur en paramètres
            Ajout dans le modèle Concentrations
            Le paramètre visu indique la visibilité de la concentration
            On décide que pour les données data_web, le nom de la concentration est celui de la campagne
            Etant optionnel, on renvoye si le fichier concentration existe (dans le dossier) et son nom
            """
            concentration_name = name_campagne
            exist = False
            for file in folder.glob("*concentrations_updated*"):
                exist = True
                try:
                    # Vérification si existe déjà dans Concentrations
                    existing = Concentrations.objects.filter(
                        owner=owner,
                        name=concentration_name
                    ).first()

                    if existing:
                        self.stdout.write(f"Déjà importé : {concentration_name}")
                        continue

                    # Importe le fichier
                    with open(file, "rb") as cor_file:
                        # Création de l'instance
                        concentration = Concentrations(
                            owner=owner,
                            is_public=visu,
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

        def import_campaign(f, visu=False) :
            """
            Input : dossier f (Path), visu indiquant la visibilité de la campagne
            Returns : Créer l'instance Campagne (et ses élements), ne renvoie rien 
            """
            # On ajoute aux modèles les élements composants la campagne
            nom_campagne, nom_template = import_templates(f, visu=visu)
            primer_exist, primer_name = import_primers(f, name_campagne=nom_campagne, visu=visu)
            concentration_exist, concentration_name = import_concentrations(f, name_campagne = nom_campagne, visu=visu)
            
            mapping = import_correspondance(f, name = nom_campagne, visu=visu)
            collection_name = import_collections(f, zipped=True, visu =visu)

            # On vérifie si l'instance existe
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
            
            # Selon les options, on créer l'instance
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
                        "owner" : owner,
                        "is_public" : visu},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importée : {nom_campagne}")) 
                else : 
                    campagne = Campagne.objects.update_or_create(
                            name = nom_campagne,
                            defaults = {
                            "template" : template,
                            "collection" : collection,
                            "correspondance" : correspondance,
                            "concentration" : concentration, 
                            "owner" : owner,
                            "is_public" : visu},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importée : {nom_campagne}"))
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
                        "owner" : owner,
                        "is_public" : visu},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importée : {nom_campagne}"))
                else :
                    campagne = Campagne.objects.update_or_create(
                            name = nom_campagne,
                            defaults = {
                            "template" : template,
                            "collection" : collection,
                            "correspondance" : correspondance,
                            "owner" : owner,
                            "is_public" : visu},
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f"Importée : {nom_campagne}"))

            







        # ---
        current_dir = "../data_web/"

        # Charge toutes les collections (dossiers p*)
        for f in ["pMISC", "pMYTK", "pYS", "pYTK" ] :
            visu = f in ["pYS", "pYTK"]
            import_collections(Path(current_dir + f), visu=visu)
           

        # Charge toutes les campagnes (dossiers assembly*)
        for f in ["Simple_assembly", "Typed_assembly"] :
           import_campaign(Path(current_dir + f), visu = (f =='Simple_assembly'))

        # Charge tous les plasmids individuels (dossier all)
        import_plasmids(Path(current_dir + "all"))
        


