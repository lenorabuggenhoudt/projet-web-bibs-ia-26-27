# Dans ce fichier, on run InsillyClo ! Brr Brr

import pathlib
import shutil
import tempfile
import zipfile

from django.conf import settings
from django.core.files import File

import insillyclo.data_source
import insillyclo.observer
import insillyclo.simulator

# Fichiers fixes optionnels, on verra ce qu'on en fait après 
# (je les gèrent après, mais jsuis pas sur que ce soit utiles : il faudrait en parler)
DATA_DIR = pathlib.Path(settings.BASE_DIR).parent / "data_web"
PRIMERS_FILE = DATA_DIR / "DB_primer.csv"
CONCENTRATION_FILE = DATA_DIR / "input-plasmid-concentrations_updated.csv"

DEFAULT_MASS_CONCENTRATION = 200 # par defaut (comme ds le scripte, mais je sais pas pq par contre)

# Jvais pas mentir, c'est claude qui m'a dit de faire ca :
# c'est pr éviter le "zip-slip" : archive piégé avec un chemin vers mon disque 
# car qd dézippage, z.extractall(seq_dir) extrait avec le chemin indiqué de l'archive
def _safe_extract(z, dest):
    for member in z.namelist():
        parts = pathlib.PurePosixPath(member).parts
        if member.startswith("/") or ".." in parts:
            raise ValueError(f"Archive invalide (chemin non autorisé : {member}).")
    z.extractall(dest)


def run_simulation(simulation):
    """Lance InSillyClo pour un objet Results et enregistre le zip de résultats."""

    # créa dossier temporaires
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)

        # Archive de séquences -> liste de .gb
        seq_dir = tmp / "plasmids"
        seq_dir.mkdir()
        with zipfile.ZipFile(simulation.archive_seq.path) as z:
            _safe_extract(z, seq_dir)
        gb_files = [
            p for p in seq_dir.rglob("*") 
            if p.suffix.lower() in {".gb", ".gbk", ".genbank"} # On ne garde que les fichiers genbank
            and "__MACOSX" not in p.parts # fichiers chiant que macOs rajoute
            and not p.name.startswith("._")]
        if not gb_files:
            raise ValueError("Aucun fichier .gb trouvé dans l'archive.")

        # Dossier de sortie
        output_dir = tmp / "output"
        output_dir.mkdir()

        # Arguments obligatoires pr inSillycclo
        kwargs = dict(
            observer=insillyclo.observer.InSillyCloCliObserver(
                debug=False, fail_on_error=True
            ),
            settings=None,
            input_template_filled=pathlib.Path(simulation.template_file.path),
            input_parts_files=[pathlib.Path(simulation.file_corresp.path)],
            gb_plasmids=gb_files,
            output_dir=output_dir,
            data_source=insillyclo.data_source.DataSourceHardCodedImplementation(),
            default_mass_concentration=(
                simulation.concentration_plasmid or DEFAULT_MASS_CONCENTRATION
            ),
            sbol_export=False, # format de sortie annex, je crois on s'en fout
        )

        # Arguments optionnelson les ajoutes s'ils sont fournis.
        # amorce_PCR et enzymes sont des CharField (jamais None car on force "" )

        # /!\ PAS ENCORE TESTE CA, PAS TROUVE DE FICHIERS POUR VERIFIER (pas bcp cherché)
        if simulation.amorce_PCR.strip():
            primers = [p.strip() for p in simulation.amorce_PCR.split(",")]
            if len(primers) != 2:
                raise ValueError("Les amorces doivent être au format P29,P30.")
            if not PRIMERS_FILE.exists():
                raise ValueError("Fichier d'amorces introuvable : impossible de simuler la PCR.")
            kwargs["primer_id_pairs"] = [(primers[0], primers[1])]
            kwargs["primers_file"] = PRIMERS_FILE

        if simulation.enzymes.strip():
            kwargs["enzyme_names"] = [e.strip() for e in simulation.enzymes.split(",")]

        if CONCENTRATION_FILE.exists():
            kwargs["concentration_file"] = CONCENTRATION_FILE

        # 5. Simulation
        insillyclo.simulator.compute_all(**kwargs)

        # 6. Zip des résultats -> result_file
        zip_base = tmp / f"resultats_{simulation.name_campaign}"
        zip_path = shutil.make_archive(str(zip_base), "zip", output_dir)
        with open(zip_path, "rb") as f:
            simulation.result_file.save(pathlib.Path(zip_path).name, File(f))