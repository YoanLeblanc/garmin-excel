"""Traduire une séance au format Garmin Connect et l'envoyer."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

from .seance import Repeat, Session, Step, summary

TOLERANCE_ALLURE_S = 10  # ±10 s/km autour de l'allure écrite

STEP_TYPES = {
    "warmup": (1, "warmup"),
    "cooldown": (2, "cooldown"),
    "interval": (3, "interval"),
    "recovery": (4, "recovery"),
}
RUNNING = {"sportTypeId": 1, "sportTypeKey": "running", "displayOrder": 1}

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def app_dir() -> Path:
    """Dossier des réglages : %APPDATA% (Windows), ~/Library/Application Support (Mac)."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("APPDATA") or Path.home())
    d = base / "ExcelVersGarmin"
    d.mkdir(parents=True, exist_ok=True)
    return d


def token_dir() -> str:
    return str(app_dir() / "connexion_garmin")


# ---------------------------------------------------------------------------
# Format Garmin


def workout_name(s: Session) -> str:
    parts = []
    if s.week is not None:
        parts.append(f"S{s.week:02d}-{s.column}")
    if s.phase:
        parts.append(s.phase)
    name = " ".join(parts)
    resume = summary(s)
    name = f"{name} · {resume}" if name else resume
    return name[:80]


def _cond(type_id: int, key: str) -> dict:
    return {"conditionTypeId": type_id, "conditionTypeKey": key,
            "displayOrder": type_id, "displayable": True}


def _target(type_id: int, key: str) -> dict:
    return {"workoutTargetTypeId": type_id, "workoutTargetTypeKey": key, "displayOrder": type_id}


def _executable(st: Step, order: int, tolerance: int) -> dict:
    type_id, type_key = STEP_TYPES[st.kind]
    d = {
        "type": "ExecutableStepDTO",
        "stepOrder": order,
        "stepType": {"stepTypeId": type_id, "stepTypeKey": type_key, "displayOrder": type_id},
        "targetType": _target(1, "no.target"),
    }
    if st.duration_s:
        d["endCondition"] = _cond(2, "time")
        d["endConditionValue"] = float(st.duration_s)
    elif st.distance_m:
        d["endCondition"] = _cond(3, "distance")
        d["endConditionValue"] = float(st.distance_m)
    else:
        d["endCondition"] = _cond(1, "lap.button")
    if st.pace_s_per_km:
        slow = st.pace_s_per_km + tolerance
        fast = max(st.pace_s_per_km - tolerance, 60)
        d["targetType"] = _target(6, "pace.zone")
        # Garmin stocke l'allure en vitesse (m/s) : la plus lente d'abord.
        d["targetValueOne"] = round(1000 / slow, 6)
        d["targetValueTwo"] = round(1000 / fast, 6)
    if st.note:
        d["description"] = st.note[:255]
    return d


def to_garmin_json(s: Session, tolerance: int = TOLERANCE_ALLURE_S) -> dict:
    order = 0
    steps = []
    child = 0
    for item in s.steps:
        order += 1
        if isinstance(item, Repeat):
            child += 1
            group_order = order
            sub = []
            for st in item.steps:
                order += 1
                e = _executable(st, order, tolerance)
                e["childStepId"] = child
                sub.append(e)
            steps.append({
                "type": "RepeatGroupDTO",
                "stepOrder": group_order,
                "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat", "displayOrder": 6},
                "childStepId": child,
                "numberOfIterations": item.count,
                "smartRepeat": False,
                "endCondition": {**_cond(7, "iterations"), "displayable": False},
                "endConditionValue": float(item.count),
                "workoutSteps": sub,
            })
        else:
            steps.append(_executable(item, order, tolerance))

    description = s.source_text
    if s.notes:
        description = " / ".join(s.notes) + "\n" + description
    return {
        "workoutName": workout_name(s),
        "description": description[:1000],
        "sportType": RUNNING,
        "estimatedDurationInSecs": int(s.estimated_s()),
        "workoutSegments": [{
            "segmentOrder": 1,
            "sportType": RUNNING,
            "workoutSteps": steps,
        }],
    }


def planned_date(s: Session, jours: dict[int, int], date_sans_planning: date | None = None) -> date | None:
    """Date du calendrier : lundi de la semaine + jour choisi pour la colonne."""
    if s.week_start is None:
        return date_sans_planning
    lundi = s.week_start - timedelta(days=s.week_start.weekday())
    jour = jours.get(s.column, min(s.column - 1, 6))
    return lundi + timedelta(days=jour)


# ---------------------------------------------------------------------------
# Connexion et envoi


class GarminService:
    def __init__(self):
        self.api = None

    def resume(self) -> bool:
        """Reprendre la connexion enregistrée, sans mot de passe."""
        from garminconnect import Garmin

        tokens = token_dir()
        if not Path(tokens).exists():
            return False
        try:
            api = Garmin()
            api.login(tokens)
            self.api = api
            return True
        except Exception:
            return False

    def login(self, email: str, password: str, ask_mfa) -> None:
        from garminconnect import Garmin

        api = Garmin(email=email, password=password, prompt_mfa=ask_mfa)
        api.login(token_dir())
        try:
            api.client.dump(token_dir())
        except Exception:
            pass
        self.api = api

    def logout(self) -> None:
        self.api = None
        d = Path(token_dir())
        if d.exists():
            for f in d.iterdir():
                try:
                    f.unlink()
                except OSError:
                    pass

    def display_name(self) -> str:
        try:
            return self.api.get_full_name() or ""
        except Exception:
            return ""

    def existing_names(self) -> dict[str, int]:
        names = {}
        start = 0
        while True:
            batch = self.api.get_workouts(start=start, limit=100)
            if not batch:
                break
            for w in batch:
                names.setdefault(w.get("workoutName", ""), w.get("workoutId"))
            if len(batch) < 100:
                break
            start += 100
        return names

    def send(self, workout: dict, when: date | None) -> int:
        result = self.api.upload_workout(workout)
        workout_id = result["workoutId"]
        if when is not None:
            self.api.schedule_workout(workout_id, when.isoformat())
        return workout_id


def friendly_error(exc: Exception) -> str:
    """Message d'erreur compréhensible."""
    name = type(exc).__name__
    text = str(exc)
    low = text.lower()
    if "AuthenticationError" in name or "401" in text or "password" in low or "credentials" in low:
        return "Connexion refusée : vérifie l'adresse e-mail et le mot de passe Garmin."
    if "TooManyRequests" in name or "429" in text:
        return ("Garmin bloque temporairement les connexions (trop d'essais). "
                "Attends une heure puis réessaie.")
    if "Connection" in name or "timed out" in low or "resolve" in low:
        return "Impossible de joindre Garmin Connect : vérifie la connexion Internet."
    return f"Erreur Garmin : {text or name}"
