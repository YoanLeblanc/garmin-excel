"""Démarre l'appli « Excel vers Garmin » (sans fenêtre noire)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from garmin_excel.gui import main  # noqa: E402

main()
