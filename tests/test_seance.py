import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from garmin_excel.garmin import planned_date, to_garmin_json, workout_name  # noqa: E402
from garmin_excel.seance import Repeat, Step, parse_session_text  # noqa: E402


def kinds(session):
    out = []
    for it in session.steps:
        if isinstance(it, Repeat):
            out.append((it.count, [s.kind for s in it.steps]))
        else:
            out.append(it.kind)
    return out


class TestTexte(unittest.TestCase):
    def test_repetition_en_retrait(self):
        s = parse_session_text(
            "-10 min échauffement\n-5 fois:\n       -1' min allure 5'00/km\n"
            "       -1' de recup active\n-10 min récup")
        self.assertTrue(s.ok, s.warnings)
        self.assertEqual(kinds(s), ["warmup", (5, ["interval", "recovery"]), "cooldown"])
        rep = s.steps[1]
        self.assertEqual(rep.steps[0].duration_s, 60)
        self.assertEqual(rep.steps[0].pace_s_per_km, 300)
        self.assertEqual(rep.steps[1].duration_s, 60)
        self.assertEqual(s.steps[0].duration_s, 600)

    def test_distances_et_secondes(self):
        s = parse_session_text(
            "-10 min échauffement\n-8 fois:\n       -400m à 5'00/km\n"
            "       -1'30 de récup active\n-7 min récup")
        rep = s.steps[1]
        self.assertEqual(rep.steps[0].distance_m, 400)
        self.assertEqual(rep.steps[0].pace_s_per_km, 300)
        self.assertEqual(rep.steps[1].duration_s, 90)
        self.assertEqual(s.steps[2].duration_s, 420)

    def test_repetition_sans_retrait(self):
        s = parse_session_text("10 min échauffement\n3 fois:\n4' allure 5'30/km\n4' récup\n6 min récup")
        self.assertTrue(s.ok, s.warnings)
        self.assertEqual(kinds(s), ["warmup", (3, ["interval", "recovery"]), "cooldown"])

    def test_repetition_sur_une_ligne(self):
        s = parse_session_text("20 min échauffement\n6x1000m à 5'25/km / 1'30 récup\n10 min récup")
        self.assertTrue(s.ok, s.warnings)
        rep = s.steps[1]
        self.assertEqual(rep.count, 6)
        self.assertEqual(rep.steps[0].distance_m, 1000)
        self.assertEqual(rep.steps[0].pace_s_per_km, 325)
        self.assertEqual(rep.steps[1].duration_s, 90)

    def test_une_ligne(self):
        cases = {
            "Reprise 40min": (2400, None, None),
            "50min": (3000, None, None),
            "1h": (3600, None, None),
            "1h10": (4200, None, None),
            "8km": (None, 8000, None),
            "10km allure 5'40": (None, 10000, 340),
        }
        for text, (dur, dist, pace) in cases.items():
            s = parse_session_text(text)
            self.assertTrue(s.ok, text)
            st = s.steps[0]
            self.assertEqual((st.duration_s, st.distance_m, st.pace_s_per_km), (dur, dist, pace), text)

    def test_dont(self):
        s = parse_session_text("13km dont 4km à 5'50/km")
        self.assertEqual([st.distance_m for st in s.steps], [4500, 4000, 4500])
        self.assertEqual(s.steps[1].pace_s_per_km, 350)

    def test_plus(self):
        s = parse_session_text("10km EF + 6km à 5'40/km")
        self.assertEqual([st.distance_m for st in s.steps], [10000, 6000])
        self.assertEqual([st.pace_s_per_km for st in s.steps], [None, 340])

    def test_titre_et_note(self):
        s = parse_session_text("Run en début de semaine 40min:\n-15 min échauffement\n"
                               "-15 min 5'40/km\n-10 min récup")
        self.assertEqual(s.notes, ["Run en début de semaine 40min"])
        self.assertEqual(kinds(s), ["warmup", "interval", "cooldown"])
        self.assertEqual(s.steps[1].pace_s_per_km, 340)

    def test_semi(self):
        s = parse_session_text("SEMI\nOBJECTIF FACILE moins de 2H")
        self.assertTrue(s.ok)
        self.assertEqual(len(s.steps), 1)
        self.assertAlmostEqual(s.steps[0].distance_m, 21097.5)

    def test_ligne_incomprise(self):
        s = parse_session_text("-10 min échauffement\n-du gainage tranquille\n-10 min récup")
        self.assertFalse(s.ok)
        self.assertIn("gainage", s.warnings[0])


class TestGarmin(unittest.TestCase):
    def test_json(self):
        s = parse_session_text(
            "-10 min échauffement\n-5 fois:\n       -1' min allure 5'00/km\n"
            "       -1' de recup active\n-10 min récup")
        s.week, s.column, s.phase = 1, 2, "Reprise"
        w = to_garmin_json(s)
        self.assertEqual(w["workoutName"], "S01-2 Reprise · 5x1' @5'00")
        steps = w["workoutSegments"][0]["workoutSteps"]
        self.assertEqual([x["stepOrder"] for x in steps], [1, 2, 5])
        group = steps[1]
        self.assertEqual(group["type"], "RepeatGroupDTO")
        self.assertEqual(group["numberOfIterations"], 5)
        self.assertEqual([x["stepOrder"] for x in group["workoutSteps"]], [3, 4])
        effort = group["workoutSteps"][0]
        self.assertEqual(effort["targetType"]["workoutTargetTypeKey"], "pace.zone")
        # 5'00 ± 10 s → 5'10 (plus lent) à 4'50 (plus rapide)
        self.assertAlmostEqual(effort["targetValueOne"], 1000 / 310, places=4)
        self.assertAlmostEqual(effort["targetValueTwo"], 1000 / 290, places=4)
        self.assertEqual(w["estimatedDurationInSecs"], 600 + 5 * 120 + 600)

    def test_date(self):
        s = parse_session_text("50min")
        s.week_start, s.column = date(2026, 12, 14), 2
        self.assertEqual(planned_date(s, {1: 1, 2: 3, 3: 6}), date(2026, 12, 17))
        s.week_start = None
        self.assertIsNone(planned_date(s, {}))
        self.assertEqual(workout_name(s), "50min")


if __name__ == "__main__":
    unittest.main()
