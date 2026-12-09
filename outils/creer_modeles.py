"""Crée les fichiers Excel modèles du dossier « modeles »."""

import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "modeles"
OUT.mkdir(exist_ok=True)

WRAP = Alignment(wrap_text=True, vertical="top")
BOLD = Font(bold=True)
HEAD_FILL = PatternFill("solid", fgColor="FFD9E1F2")


def lundi_prochain():
    d = date.today()
    return d + timedelta(days=(7 - d.weekday()) % 7 or 7)


def planning():
    wb = Workbook()
    ws = wb.active
    ws.title = "Planning"
    ws.append(["semaine", "date", "phase", "séance 1", "séance 2", "séance 3"])
    l1 = lundi_prochain()
    rows = [
        (1, l1, "Reprise", "Reprise 40min",
         "-10 min échauffement\n-5 fois:\n       -1' allure 5'00/km\n       -1' de récup active\n-10 min récup",
         ""),
        (2, l1 + timedelta(days=7), "Vitesse",
         "-10 min échauffement\n-8 fois:\n       -400m à 5'00/km\n       -1'30 de récup active\n-7 min récup",
         "10km", "13km dont 4km à 5'50/km"),
        (3, l1 + timedelta(days=14), "Spécifique",
         "-10 min échauffement\n-35min à 5'40\n-10 min récup",
         "10km EF + 6km à 5'40/km", "1h"),
    ]
    for r in rows:
        ws.append(list(r))
    for c in ws[1]:
        c.font = BOLD
        c.fill = HEAD_FILL
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = WRAP
        row[1].number_format = "dd/mm/yyyy"
    for col, w in zip("ABCDEF", (9, 12, 12, 34, 34, 28)):
        ws.column_dimensions[col].width = w

    aide = wb.create_sheet("Comment écrire")
    lignes = [
        ("Comment écrire une séance (une cellule = une séance)", True),
        ("", False),
        ("Colonnes : « semaine », « date » (le lundi de la semaine), « phase », « séance 1 », « séance 2 », « séance 3 ».", False),
        ("Seules les colonnes « séance … » sont obligatoires. Sans date, la séance est placée à la date choisie dans l'appli.", False),
        ("", False),
        ("Une étape par ligne, commencée par un tiret :", True),
        ("-10 min échauffement          → échauffement de 10 minutes", False),
        ("-15 min 5'40/km               → 15 minutes à 5'40 au kilomètre", False),
        ("-10 min récup                 → retour au calme (si c'est la dernière ligne)", False),
        ("", False),
        ("Répétitions : « -N fois: » puis les lignes répétées, décalées avec des espaces :", True),
        ("-6 fois:", False),
        ("       -1000m à 5'25/km", False),
        ("       -1'30 de récup active", False),
        ("Ou sur une seule ligne : 6x1000m à 5'25/km / 1'30 récup", False),
        ("", False),
        ("Durées : 1'  1'30  10 min  35min  1h  1h10      Distances : 200m  1000m  8km  semi  marathon", True),
        ("Allures : allure 5'00/km   à 5'40/km   à 5'40   (la montre accepte ±10 s autour)", True),
        ("", False),
        ("Séances sur une ligne :", True),
        ("50min   ·   8km   ·   10km allure 5'40   ·   13km dont 4km à 5'50/km   ·   10km EF + 6km à 5'40/km", False),
        ("", False),
        ("Une ligne qui finit par « : » (ex. « La veille de la course: ») ou commence par « Objectif » est gardée comme note.", False),
        ("Si une ligne n'est pas comprise, la séance apparaît en rouge dans l'appli avec la ligne en cause.", False),
    ]
    for i, (txt, bold) in enumerate(lignes, 1):
        c = aide.cell(row=i, column=1, value=txt)
        if bold:
            c.font = BOLD
    aide.column_dimensions["A"].width = 110
    wb.save(OUT / "modele_planning.xlsx")


def une_seance():
    wb = Workbook()
    ws = wb.active
    ws.title = "Séance"
    ws["A1"] = "séance"
    ws["A1"].font = BOLD
    ws["A1"].fill = HEAD_FILL
    ws["A2"] = ("-15 min échauffement\n-6 fois:\n       -1000m à 5'25/km\n"
                "       -1'30 de récup active\n-10 min récup")
    ws["A2"].alignment = WRAP
    ws.column_dimensions["A"].width = 40
    ws.row_dimensions[2].height = 80
    wb.save(OUT / "modele_une_seance.xlsx")


if __name__ == "__main__":
    planning()
    une_seance()
    print("Modèles créés dans", OUT)
    sys.exit(0)
