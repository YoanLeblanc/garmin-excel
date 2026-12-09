"""Comprendre le texte libre d'une séance de course à pied.

Exemple de texte accepté (une cellule Excel) :

    -10 min échauffement
    -5 fois:
           -1' min allure 5'00/km
           -1' de recup active
    -10 min récup

Le résultat est une liste d'étapes (Step) et de répétitions (Repeat).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

# Allure supposée pour estimer la durée d'une étape en distance sans allure.
ALLURE_FACILE_S_PAR_KM = 375  # 6'15/km

SEMI_M = 21097.5
MARATHON_M = 42195.0


@dataclass
class Step:
    kind: str  # "warmup", "interval", "recovery", "cooldown"
    duration_s: float | None = None
    distance_m: float | None = None
    pace_s_per_km: int | None = None  # allure cible (centre de la plage)
    note: str = ""

    def estimated_s(self) -> float:
        if self.duration_s:
            return self.duration_s
        if self.distance_m:
            pace = self.pace_s_per_km or ALLURE_FACILE_S_PAR_KM
            return self.distance_m / 1000 * pace
        return 0.0


@dataclass
class Repeat:
    count: int
    steps: list[Step]

    def estimated_s(self) -> float:
        return self.count * sum(s.estimated_s() for s in self.steps)


@dataclass
class Session:
    source_text: str
    steps: list = field(default_factory=list)  # Step | Repeat
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    week: int | None = None
    phase: str = ""
    column: int = 1  # numéro de la séance dans la semaine (1, 2, 3…)
    week_start: date | None = None  # date écrite dans l'Excel
    sheet: str = ""
    cell: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.steps) and not self.warnings

    def estimated_s(self) -> float:
        return sum(s.estimated_s() for s in self.steps)


# ---------------------------------------------------------------------------
# Normalisation du texte


def normalize(text: str) -> str:
    """Minuscules, sans accents, apostrophes et guillemets unifiés."""
    text = str(text)
    for ch in "’‘´`′ʼ":
        text = text.replace(ch, "'")
    for ch in "″“”":
        text = text.replace(ch, '"')
    text = text.replace("''", '"').replace("×", "x")
    text = text.replace(" ", " ").replace(" ", " ").replace("\t", "    ")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


BULLET_RE = re.compile(r"^[\s\-–—•*·>]+")


def _split_lines(text: str) -> list[tuple[int, str, str]]:
    """Retourne (retrait, texte normalisé sans puce, texte d'origine)."""
    out = []
    for raw in str(text).replace("\r", "\n").split("\n"):
        if not raw.strip():
            continue
        expanded = raw.replace("\t", "    ")
        indent = len(expanded) - len(expanded.lstrip("  "))
        clean = BULLET_RE.sub("", normalize(raw)).strip()
        if clean:
            out.append((indent, clean, raw.strip()))
    return out


# ---------------------------------------------------------------------------
# Allure, durée, distance

NUM = r"\d+(?:[.,]\d+)?"

# 5'00/km, 5'40 /km, 5:40/km, 5'40"/km, 5min40/km
PACE_KM_RE = re.compile(r"(\d{1,2})\s*(?:'|:|min|mn|m)\s*(\d{2})?\s*\"?\s*(?:min)?\s*/\s*km")
# allure 5'40, a 5'40, @5'40 (sans /km)
PACE_WORD_RE = re.compile(r"(?:allure|\ba\b|@)\s*(\d{1,2})\s*(?:'|:)\s*(\d{2})?(?!\s*(?:\d|min|mn|\"|s\b|de\b))")

DURATION_HM_RE = re.compile(r"(\d+)\s*h\s*(\d{1,2})?(?:\s*(?:min|mn|'))?")
DURATION_MS_RE = re.compile(r"(\d+)\s*(?:'|min\b|mins\b|minutes?\b|mn\b)\s*(\d{1,2})?\s*(?:\"|s\b|sec\b)?")
DURATION_S_RE = re.compile(r"(\d+)\s*(?:\"|s\b|sec\b|secondes?\b)")
DISTANCE_RE = re.compile(r"(" + NUM + r")\s*(km|m)\b")


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def extract_pace(text: str) -> tuple[int | None, str]:
    """Trouve une allure (en s/km) et la retire du texte."""
    for rx in (PACE_KM_RE, PACE_WORD_RE):
        m = rx.search(text)
        if m:
            mins = int(m.group(1))
            secs = int(m.group(2) or 0)
            if 2 <= mins <= 15 and secs < 60:
                return mins * 60 + secs, (text[: m.start()] + " " + text[m.end():]).strip()
    return None, text


def extract_quantity(text: str) -> tuple[float | None, float | None]:
    """Retourne (durée en s, distance en m) : la première quantité trouvée."""
    found = []
    m = DURATION_HM_RE.search(text)
    if m:
        found.append((m.start(), int(m.group(1)) * 3600 + int(m.group(2) or 0) * 60, None))
    m = DURATION_MS_RE.search(text)
    if m:
        found.append((m.start(), int(m.group(1)) * 60 + int(m.group(2) or 0), None))
    m = DURATION_S_RE.search(text)
    if m:
        found.append((m.start(), int(m.group(1)), None))
    m = DISTANCE_RE.search(text)
    if m:
        value = _num(m.group(1))
        found.append((m.start(), None, value * 1000 if m.group(2) == "km" else value))
    if not found:
        if re.search(r"\bsemi\b|semi[- ]marathon", text):
            return None, SEMI_M
        if re.search(r"\bmarathon\b", text):
            return None, MARATHON_M
        return None, None
    found.sort(key=lambda f: f[0])
    _, dur, dist = found[0]
    return dur, dist


# ---------------------------------------------------------------------------
# Lignes

REPEAT_RE = re.compile(r"^(\d+)\s*(?:fois|x|series?|repetitions?|reps?)\s*:?\s*$")
INLINE_REPEAT_RE = re.compile(r"^(\d+)\s*(?:x|fois)\s*(?!\s*$)(.+)$")
NOTE_START_RE = re.compile(r"^(objectif|note|remarque|conseil|attention|nb\b|ps\b|course\s*:)")
WARMUP_RE = re.compile(r"echauf|warm")
COOLDOWN_RE = re.compile(r"retour au calme|cool ?down")
RECOVERY_RE = re.compile(r"recup|repos|recovery|trot")


def _kind_of(text: str, in_repeat: bool) -> str:
    if WARMUP_RE.search(text):
        return "warmup"
    if COOLDOWN_RE.search(text):
        return "cooldown"
    if RECOVERY_RE.search(text):
        return "recovery"
    return "interval"


def parse_step(text: str, raw: str = "", in_repeat: bool = False) -> Step | None:
    """Une ligne → une étape, ou None si la ligne n'est pas comprise."""
    pace, rest = extract_pace(text)
    duration, distance = extract_quantity(rest)
    kind = _kind_of(text, in_repeat)
    if duration is None and distance is None and pace is None:
        # « récup » ou « échauffement » seuls : étape libre (bouton Lap).
        if kind == "interval":
            return None
    return Step(kind=kind, duration_s=duration, distance_m=distance,
                pace_s_per_km=pace, note=(raw or text).strip(" -"))


def _parse_one_liner(text: str, raw: str) -> list | None:
    """Séances écrites sur une ligne : « 13km dont 4km à 5'50 », « 10km EF + 6km à 5'40 »."""
    m = re.match(r"^(" + NUM + r")\s*km\b.*?\bdont\b(.+)$", text)
    if m:
        total = _num(m.group(1)) * 1000
        part = parse_step(m.group(2).strip(), m.group(2).strip())
        if part and part.distance_m and part.distance_m < total:
            part.kind = "interval"
            easy = (total - part.distance_m) / 2
            return [
                Step("warmup", distance_m=easy, note="facile"),
                part,
                Step("cooldown", distance_m=easy, note="facile"),
            ]
        return None
    if "+" in text:
        steps = []
        for chunk in text.split("+"):
            st = parse_step(chunk.strip(), chunk.strip())
            if st is None:
                return None
            steps.append(st)
        return steps
    return None


def parse_session_text(text: str) -> Session:
    session = Session(source_text=str(text).strip())
    lines = _split_lines(text)
    i = 0
    while i < len(lines):
        indent, line, raw = lines[i]
        i += 1

        if NOTE_START_RE.match(line):
            session.notes.append(raw)
            continue

        m = REPEAT_RE.match(line)
        if m:
            count = int(m.group(1))
            children = []
            # Lignes en retrait sous « 5 fois: »
            while i < len(lines) and lines[i][0] > indent:
                children.append(lines[i])
                i += 1
            if not children:
                # Pas de retrait : on prend jusqu'à la première récup incluse.
                while i < len(lines):
                    children.append(lines[i])
                    i += 1
                    if RECOVERY_RE.search(children[-1][1]):
                        break
            sub = []
            for _, ctext, craw in children:
                st = parse_step(ctext, craw, in_repeat=True)
                if st is None:
                    session.warnings.append(f"Ligne non comprise : « {craw.strip(' -')} »")
                else:
                    if st.kind in ("warmup", "cooldown"):
                        st.kind = "interval"
                    sub.append(st)
            if sub:
                session.steps.append(Repeat(count, sub))
            else:
                session.warnings.append(f"Répétition sans contenu : « {raw} »")
            continue

        m = INLINE_REPEAT_RE.match(line)
        if m:
            count = int(m.group(1))
            parts = re.split(r"\s*(?:/(?!\s*km)|,(?!\d)|;|\bpuis\b|\br\s*=?\s*(?=\d))\s*", m.group(2))
            sub = []
            bad = False
            for k, part in enumerate(p for p in parts if p.strip()):
                st = parse_step(part, part, in_repeat=True)
                if st is None:
                    bad = True
                    break
                if k > 0 and st.kind == "interval" and st.pace_s_per_km is None:
                    st.kind = "recovery"
                sub.append(st)
            if sub and not bad:
                session.steps.append(Repeat(count, sub))
            else:
                session.warnings.append(f"Ligne non comprise : « {raw} »")
            continue

        if line.endswith(":"):
            # Titre du type « Run en début de semaine 40min: »
            session.notes.append(raw.rstrip(":").strip())
            continue

        one = _parse_one_liner(line, raw)
        if one:
            session.steps.extend(one)
            continue

        st = parse_step(line, raw)
        if st is None:
            session.warnings.append(f"Ligne non comprise : « {raw.strip(' -')} »")
        else:
            session.steps.append(st)

    # Une récup en fin de séance = retour au calme.
    if len(session.steps) > 1:
        last = session.steps[-1]
        if isinstance(last, Step) and last.kind == "recovery":
            last.kind = "cooldown"
    if not session.steps and not session.warnings:
        session.warnings.append("Aucune étape trouvée dans cette séance.")
    return session


# ---------------------------------------------------------------------------
# Affichage


def fmt_duration(seconds: float, short: bool = False) -> str:
    s = int(round(seconds))
    if s < 60:
        return f"{s}s" if short else f"{s} s"
    if s < 3600:
        m, sec = divmod(s, 60)
        if short:
            return f"{m}'" + (f"{sec:02d}" if sec else "")
        return f"{m} min" + (f" {sec:02d} s" if sec else "")
    h, rem = divmod(s, 3600)
    m = rem // 60
    return f"{h}h{m:02d}" if m else f"{h}h"


def fmt_distance(meters: float) -> str:
    if abs(meters - SEMI_M) < 1:
        return "21,1 km"
    if abs(meters - MARATHON_M) < 1:
        return "42,2 km"
    if meters < 1000:
        return f"{int(round(meters))} m"
    km = meters / 1000
    return (f"{km:.1f}".rstrip("0").rstrip(".") + " km").replace(".", ",")


def fmt_pace(sec_per_km: int) -> str:
    return f"{sec_per_km // 60}'{sec_per_km % 60:02d}/km"


KIND_LABEL = {
    "warmup": "Échauffement",
    "interval": "Course",
    "recovery": "Récupération",
    "cooldown": "Retour au calme",
}


def describe_step(st: Step) -> str:
    if st.duration_s:
        qty = fmt_duration(st.duration_s)
    elif st.distance_m:
        qty = fmt_distance(st.distance_m)
    else:
        qty = "jusqu'à appui sur Lap"
    txt = f"{KIND_LABEL[st.kind]} : {qty}"
    if st.pace_s_per_km:
        txt += f" à {fmt_pace(st.pace_s_per_km)}"
    return txt


def describe_session(session: Session) -> list[str]:
    out = []
    for item in session.steps:
        if isinstance(item, Repeat):
            out.append(f"Répéter {item.count} fois :")
            out.extend("    • " + describe_step(s) for s in item.steps)
        else:
            out.append(describe_step(item))
    return out


def _qty_short(st: Step) -> str:
    if st.duration_s:
        return fmt_duration(st.duration_s, short=True) if st.duration_s < 600 else fmt_duration(st.duration_s).replace(" ", "")
    if st.distance_m:
        return fmt_distance(st.distance_m).replace(" ", "")
    return ""


def summary(session: Session) -> str:
    """Résumé court pour le nom de la séance dans Garmin : « 5x1' », « 10km @5'40 »."""
    reps = [s for s in session.steps if isinstance(s, Repeat)]
    if reps:
        r = reps[0]
        main = next((s for s in r.steps if s.kind == "interval"), r.steps[0])
        txt = f"{r.count}x{_qty_short(main)}"
        if main.pace_s_per_km:
            txt += f" @{fmt_pace(main.pace_s_per_km)[:-3]}"
        return txt
    steps = [s for s in session.steps if isinstance(s, Step)]
    paced = [s for s in steps if s.pace_s_per_km]
    if len(steps) == 1:
        st = steps[0]
        txt = _qty_short(st)
        if abs((st.distance_m or 0) - SEMI_M) < 1:
            txt = "Semi-marathon"
        if st.pace_s_per_km:
            txt += f" @{fmt_pace(st.pace_s_per_km)[:-3]}"
        return txt
    if paced:
        main = max(paced, key=lambda s: s.estimated_s())
        return f"{_qty_short(main)} @{fmt_pace(main.pace_s_per_km)[:-3]}"
    return fmt_duration(session.estimated_s()).replace(" ", "")
