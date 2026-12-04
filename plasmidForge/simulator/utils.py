# Dans ce fichier, on run InsillyClo ! Brr Brr

import pathlib
import shutil
import tempfile
import zipfile
from pathlib import Path
from django.core.files import File
from .models import User, Resultats, DEFAULT_MASS_CONCENTRATION
import os
import io
import csv
import insillyclo.data_source
import insillyclo.observer
import insillyclo.simulator


# Fonction pour déziper les zip de plasmides
def _plasmids_in_zip(uploaded_zip):
    """Liste des id de plasmides (nom des .gb sans extension) contenus dans le zip uploadé."""
    with zipfile.ZipFile(uploaded_zip) as z:
        ids = [Path(n).stem for n in z.namelist() if is_genbank_member(n)]
    uploaded_zip.seek(0)  # on rembobine pour pouvoir enregistrer le fichier ensuite (lire dans le bon sens)
    return ids

# -----
def extract_dict_mapping_file(f):
    """
    Extract plasmids used in correspondance file
    f : fichier (InMemoryUploadedFile).
    Return {id_plasmid: (name, type)}
    """
    reader = csv.DictReader(io.StringIO(f.read().decode("utf-8")), delimiter=";")
    mapping = {}
    for row in reader:
        pid = (row["pID"] or "").strip()
        name = (row["Name"] or "").strip()
        type_moclo = (row.get("Type") or "").strip()
        if pid:
            mapping[pid] = (name, type_moclo)
    return mapping

# -----


# Petite fonction pour pouvoir verif que ce soit bien des fichier genbank
GENBANK_SUFFIXES = {".gb", ".gbk", ".genbank"}

def is_genbank_member(name):
    """True si ce nom (dans un zip ou sur disque) est un vrai fichier GenBank."""
    p = pathlib.PurePosixPath(name) # permet de bien découper les path en supprimant les "/"
    return (
        p.suffix.lower() in GENBANK_SUFFIXES
        and "__MACOSX" not in p.parts      # fichiers que macOS rajoute
        and not p.name.startswith("._")    # ca aussi
    )


# Jvais pas mentir, c'est claude qui m'a dit de faire ca :
# c'est pr éviter le "zip-slip" : archive piégé avec un chemin vers mon disque 
# car qd dézippage, z.extractall(seq_dir) extrait avec le chemin indiqué de l'archive
def _safe_extract(z, dest):
    for member in z.namelist():
        parts = pathlib.PurePosixPath(member).parts
        if member.startswith("/") or ".." in parts:
            raise ValueError(f"Archive invalide (chemin non autorisé : {member}).")
    z.extractall(dest)


def _compute(tmp, name, template_path, corresp_path, archive_path,
             primer_pair="", enzymes="", default_concentration=DEFAULT_MASS_CONCENTRATION,   
             primers_file=None, concentration_file=None):
    
    """Lance InSillyClo à partir de chemins. Renvoie le chemin du zip de résultats (dans tmp)."""

    # On extrait les sequences 
    seq_dir = tmp / "plasmids"
    seq_dir.mkdir()
    with zipfile.ZipFile(archive_path) as z:
        _safe_extract(z, seq_dir)
    gb_files = [p for p in seq_dir.rglob("*")
                if p.is_file() and is_genbank_member(p.relative_to(seq_dir).as_posix())]
    if not gb_files:
        raise ValueError("Aucun fichier .gb trouvé dans l'archive.") # petite mesure de sécurité 

    # créa du dossier de sortie 
    output_dir = tmp / "output"
    output_dir.mkdir()

    # On créer un super dico de ce qu'on doit rentrer dans insillyco !
    kwargs = dict(
        observer=insillyclo.observer.InSillyCloCliObserver(debug=False, fail_on_error=True),
        settings=None,
        input_template_filled=pathlib.Path(template_path),
        input_parts_files=[pathlib.Path(corresp_path)],
        gb_plasmids=gb_files,
        output_dir=output_dir,
        data_source=insillyclo.data_source.DataSourceHardCodedImplementation(),
        default_mass_concentration=default_concentration,
        sbol_export=False,
    )

    # ARGUMENTS OPTIONNELS : on les ajoute uniquement si ils sont remplie (j'ai jamais testé)

    # pour primer_pair je pars de ce format et je bouge pas : c'est les dossiers d'exemples X, Y puis retour à la ligne
    if primer_pair.strip():
        primers = [p.strip() for p in primer_pair.split(",")]
        if len(primers) != 2:
            raise ValueError("Les amorces doivent être au format P29,P30.") 
        if not primers_file:
            raise ValueError("Pour simuler une PCR, envoyez aussi un fichier d'amorces (CSV).")
        kwargs["primer_id_pairs"] = [(primers[0], primers[1])]
        kwargs["primers_file"] = pathlib.Path(primers_file)

    # les enzymes
    if enzymes.strip():
        kwargs["enzyme_names"] = [e.strip() for e in enzymes.split(",")]

    # la liste de concentration
    if concentration_file:
        kwargs["concentration_file"] = pathlib.Path(concentration_file)


    # ON LANCE LA SIMULATIOOOON
    insillyclo.simulator.compute_all(**kwargs)
    return pathlib.Path(shutil.make_archive(str(tmp / f"resultats_{name}"), "zip", output_dir))



def run_simulation(campagne):
    """Utilisateur connecté : simule à partir d'une Campagne et enregistre Resultats."""
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = _compute(
            pathlib.Path(tmp), campagne.name,
            template_path=campagne.template.file_csv.path,
            corresp_path=campagne.correspondance.file_csv.path,
            archive_path=campagne.collection.path_zip,
            primer_pair=campagne.primer_pair,
            enzymes=campagne.enzymes,
            default_concentration=campagne.default_concentration,
            primers_file=campagne.primer.file_csv.path if campagne.primer else None,
            concentration_file=campagne.concentration.file_csv.path if campagne.concentration else None,
        )
        resultats = Resultats(campagne=campagne)
        with open(zip_path, "rb") as f:
            resultats.file_res.save(zip_path.name, File(f))
        return resultats



def _write_upload(uploaded, dest):
    """Écrit un fichier uploadé (qui peut n'exister qu'en mémoire) sur le disque.
        Si le fichier est choisi depuis la base de données, on le réécrit sur le disque pour pouvoir le passer à insillyco.
    """
    with open(dest, "wb") as f:
        if hasattr(uploaded, "chunks"):
            for chunk in uploaded.chunks():
                f.write(chunk)
        else:
            shutil.copyfileobj(uploaded, f) 
    return dest


def run_simulation_anonyme(name, template_file, file_corresp, archive_seq,
                           primer_pair="", enzymes="", default_concentration=None, primers_upload=None):
    """Utilisateur non connecté : simule sans rien enregistrer. Renvoie (nom_du_zip, contenu)."""

     # en gros on met tout dans un fichier temporaire qu'on écrit sur le Ddur pr ensuite pouvoir filer les chemin d'accés à insillyco 
     # Pour ce qui est du resultats, pas besoin de le mettre dans la table "Resultat", on envoie juste le tuple du nom et du ZIP
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        inputs = tmp / "inputs"
        inputs.mkdir()
        template_path = _write_upload(template_file, inputs / f"template_{pathlib.Path(template_file.name).name}")
        corresp_path = _write_upload(file_corresp, inputs / f"corresp_{pathlib.Path(file_corresp.name).name}")
        archive_path = _write_upload(archive_seq, inputs / "archive.zip")
        primers_file = None                                            
        if primers_upload:                                             
            primers_file = _write_upload(primers_upload, inputs / "primers.csv")

        zip_path = _compute(tmp, name, template_path, corresp_path, archive_path,
                            primer_pair=primer_pair, enzymes=enzymes,
                            default_concentration=default_concentration,
                            primers_file=primers_file)
        return zip_path.name, zip_path.read_bytes()

def check_visibility(object, user) :
    return ( object.is_public or (object.owner == user) or (object.owner in get_user_same_team(user)))




# download campagne
def create_campagne_zip(campagne):

    temp_file = tempfile.SpooledTemporaryFile(
        max_size=10 * 1024 * 1024,
        mode="w+b"
    )

    with zipfile.ZipFile(temp_file, "w", zipfile.ZIP_DEFLATED) as zip_file:

        template = campagne.template

        if template.file_csv:
            with template.file_csv.open("rb") as f:
                zip_file.writestr(
                    f"template/{Path(template.file_csv.name).name}",
                    f.read()
                )

        collection = campagne.collection

        if collection.path_zip and os.path.isfile(collection.path_zip):
            zip_file.write(
                collection.path_zip,
                arcname=f"collection/{Path(collection.path_zip).name}"
            )

        info = f"""
                Campagne : {campagne.name}
                Owner : {campagne.owner.email}

                Template : {template.name}
                Collection : {collection.name}

                Primer pair : {campagne.primer_pair}
                Enzymes : {campagne.enzymes}
                Default concentration : {campagne.default_concentration}

                Concentration : {campagne.concentration}
                Primer : {campagne.primer}
                """

        zip_file.writestr("campagne.txt", info)

    temp_file.seek(0)
    return temp_file


# -------------------------------- Option Team --------------------------------------
def get_user_same_team(user) :
    """ Renvoie tous les utilisateurs étant dans une équipe où user est"""
    return User.objects.filter(
        userteam__team__userteam__user=user
    ).exclude(pk=user.pk).distinct()


# -----------------------------------------------------------------------------------


def get_campagne_results(campagne):
    return Resultats.objects.filter(campagne=campagne).first()