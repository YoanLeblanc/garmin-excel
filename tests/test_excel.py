import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from garmin_excel.excel import read_workbook  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TestExcel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_planning_avec_en_tete_et_aide(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["semaine", "date", "phase", "séance 1", "séance 2", "Volume"])
        ws.append([1, datetime(2026, 12, 7), "Reprise", "Reprise 40min", "50min", "1h30"])
        ws.append([2, "14/12/2026", "Vitesse", "8km", None, "2h"])
        aide = wb.create_sheet("Aide")
        aide["A1"] = "Écrire 10 min échauffement puis 50min"
        path = self.dir / "plan.xlsx"
        wb.save(path)
        sessions = read_workbook(path)
        self.assertEqual([s.cell for s in sessions], ["D2", "E2", "D3"])
        self.assertEqual(sessions[1].week, 1)
        self.assertEqual(sessions[1].column, 2)
        self.assertEqual(sessions[2].week_start.isoformat(), "2026-12-14")
        self.assertEqual(sessions[2].phase, "Vitesse")

    def test_une_seance_sans_en_tete(self):
        wb = Workbook()
        wb.active["B3"] = "-10 min échauffement\n-6 fois:\n   -1' vite\n   -1' récup\n-10 min récup"
        path = self.dir / "seance.xlsx"
        wb.save(path)
        sessions = read_workbook(path)
        self.assertEqual(len(sessions), 1)
        self.assertIsNone(sessions[0].week_start)
        self.assertTrue(sessions[0].ok)

    def test_modeles(self):
        for name, n in (("modele_planning.xlsx", 8), ("modele_une_seance.xlsx", 1)):
            path = ROOT / "modeles" / name
            if path.exists():
                sessions = read_workbook(path)
                self.assertEqual(len(sessions), n, name)
                self.assertTrue(all(s.ok for s in sessions), name)


if __name__ == "__main__":
    unittest.main()
