"""Lire un fichier Excel de séances.

Deux formes sont acceptées :
1. Un tableau avec une ligne d'en-tête contenant « séance 1 », « séance 2 »…
   et, si on veut, « semaine », « date » (lundi de la semaine) et « phase ».
2. Un fichier qui ne contient qu'une séance : chaque cellule de texte qui
   ressemble à une séance est lue.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import openpyxl

from .seance import Session, normalize, parse_session_text

# « séance 1 », « Séance n°2 », « seances », « entraînement 3 »… (titre court uniquement)
SEANCE_HEADER_RE = re.compile(
    r"^(?:seances?|entrainements?|workouts?|sorties?)\s*(?:n\s*°|no\.?|#)?\s*(\d*)\s*$")


def _to_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", value)
        if m:
            d, mth, y = (int(x) for x in m.groups())
            if y < 100:
                y += 2000
            try:
                return date(y, mth, d)
            except ValueError:
                return None
    return None


def _to_int(value) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        m = re.search(r"\d+", value)
        if m:
            return int(m.group())
    return None


def _find_header(ws):
    """Retourne (n° de ligne, {colonne: rôle}) ou None."""
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 30)):
        roles = {}
        seance_n = 0
        for c in row:
            if not isinstance(c.value, str):
                continue
            t = normalize(c.value).strip()
            m = SEANCE_HEADER_RE.match(t)
            if m:
                seance_n += 1
                roles[c.column] = ("seance", int(m.group(1)) if m.group(1) else seance_n)
            elif t.startswith("semaine") or t in ("sem", "sem.", "week"):
                roles[c.column] = ("semaine", None)
            elif t.startswith("date") or t.startswith("jour") or t.startswith("lundi"):
                roles[c.column] = ("date", None)
            elif t.startswith("phase") or t.startswith("bloc") or t.startswith("cycle"):
                roles[c.column] = ("phase", None)
        if any(r[0] == "seance" for r in roles.values()):
            return row[0].row, roles
    return None


def _looks_like_session(text: str) -> bool:
    s = parse_session_text(text)
    return s.ok and s.estimated_s() > 0


def read_workbook(path: str | Path) -> list[Session]:
    path = Path(path)
    wb = openpyxl.load_workbook(path, data_only=True)
    sessions: list[Session] = []
    headers = {ws.title: _find_header(ws) for ws in wb.worksheets}
    any_header = any(headers.values())
    for ws in wb.worksheets:
        header = headers[ws.title]
        if not header and any_header:
            continue  # feuille d'aide ou de notes à côté d'un vrai planning
        if header:
            header_row, roles = header
            for row in ws.iter_rows(min_row=header_row + 1):
                info = {"semaine": None, "date": None, "phase": ""}
                for c in row:
                    role = roles.get(c.column)
                    if role and role[0] != "seance" and c.value is not None:
                        info[role[0]] = c.value
                for c in row:
                    role = roles.get(c.column)
                    if not role or role[0] != "seance":
                        continue
                    if c.value is None or not str(c.value).strip():
                        continue
                    s = parse_session_text(str(c.value))
                    s.week = _to_int(info["semaine"])
                    s.week_start = _to_date(info["date"])
                    s.phase = str(info["phase"] or "").strip()
                    s.column = role[1]
                    s.sheet = ws.title
                    s.cell = c.coordinate
                    sessions.append(s)
        else:
            # Fichier « une séance » : on prend les cellules qui ressemblent à une séance.
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.value.strip() and _looks_like_session(c.value):
                        s = parse_session_text(c.value)
                        s.sheet = ws.title
                        s.cell = c.coordinate
                        s.column = len(sessions) + 1
                        sessions.append(s)
    return sessions
