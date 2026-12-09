"""Affiche ce que l'appli comprend d'un fichier Excel (sans rien envoyer).

Utilisation : python outils\\apercu.py "chemin\\vers\\fichier.xlsx"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from garmin_excel.excel import read_workbook  # noqa: E402
from garmin_excel.garmin import planned_date, workout_name  # noqa: E402
from garmin_excel.seance import describe_session  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
jours = {1: 1, 2: 3, 3: 6}
for s in read_workbook(sys.argv[1]):
    flag = "OK " if s.ok else "!! "
    print(f"{flag}{s.cell:5} {workout_name(s)}  -> {planned_date(s, jours)}")
    for n in s.notes:
        print(f"        note: {n}")
    for line in describe_session(s):
        print("        " + line)
    for w in s.warnings:
        print("        ATTENTION " + w)
