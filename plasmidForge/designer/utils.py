from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="C6EFFF")  # Couleur bleu  
VALUE_FILL = PatternFill("solid", fgColor="C6EFCE")  # Couleur Vert
BOLD = Font(bold=True)

FIRST_PART_COL = 3  # colonne C

# Séparateurs proposés dans les menus déroulants 
SEPARATORS = ",,-,_,.,~,:,;,/,\\,',+,="


def _dropdown(ws, cellules, options):
    """Ajoute un menu déroulant sur une plage de cellules.
    """
    dv = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(cellules)
    return dv


def build_template_xlsx(enzymes, name, nb_parts):
    """Construit le template InSillyCo et renvoie son contenu (bytes).
    """
    
    wb = Workbook()
    ws = wb.active

    def header(cell, value):
        ws[cell] = value
        ws[cell].font = BOLD
        ws[cell].fill = HEADER_FILL

    def value(cell, val):
        ws[cell] = val
        ws[cell].fill = VALUE_FILL

    # Excel sépare les options par des virgules : pas d'espace autour
    liste_enzymes = ",".join(e.strip() for e in enzymes.split(",") if e.strip())
    premiere_enzyme = liste_enzymes.split(",")[0] if liste_enzymes else ""

    # Assembly settings
    header("A1", "Assembly settings")
    header("A2", "Restriction enzyme")
    value("B2", premiere_enzyme)
    header("A3", "Name")
    value("B3", name)
    header("A4", "Output separator")
    value("B4", "-")

    # Assembly composition 
    header("A9", "Assembly composition")
    header("B9", "Part name ->")
    header("B10", "Part types ->")
    header("B11", "Is optional part ->")
    header("B12", "Part name should be in output name ->")
    header("B13", "Part separator ->")
    header("A14", "Output plasmid id ↓")
    header("B14", "OutputType (optional) ↓")


    # Largeurs de colonnes et centrage
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 40
    
    for i in range(nb_parts):
        col = get_column_letter(FIRST_PART_COL + i)

        # cases vides : part name, part types
        for row in (9, 10):
            value(f"{col}{row}", None)

        # valeurs par défaut des menus déroulants
        value(f"{col}11", "True") 
        value(f"{col}12", "True")
        value(f"{col}13", "")
        
        header(f"{col}14", "↓")
        ws[f"{col}14"].font = Font(bold=False)
        ws.column_dimensions[col].width = 20.7

    # Les menus déroulants s'arrêtent à la dernière colonne créée
    last_col = get_column_letter(FIRST_PART_COL + nb_parts - 1)
    _dropdown(ws, "B2", liste_enzymes)
    _dropdown(ws, "B4", SEPARATORS)
    _dropdown(ws, f"C11:{last_col}12", "True,False")
    _dropdown(ws, f"C13:{last_col}13", SEPARATORS)

    # Centrage de toutes les cellules remplies
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(horizontal="center", vertical="center")

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()