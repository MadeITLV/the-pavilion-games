"""Rule checks that need no engine:  python -m unittest test_core  (run inside this folder)"""
import unittest

import core
from core import Balodis

DT = 1 / 60


class Rules(unittest.TestCase):
    def test_hovers_until_first_flap(self):
        g = Balodis(seed=1)
        for _ in range(300):
            g.update(DT)
        self.assertEqual(g.state, "play")
        self.assertEqual(g.metres, 0)

    def test_bigger_flap_lifts_more(self):
        a, b = Balodis(seed=1), Balodis(seed=1)
        a.update(DT, flap=0.1)
        b.update(DT, flap=1.0)
        self.assertLess(b.vy, a.vy)

    def test_seeds_make_the_pigeon_heavy(self):
        a, b = Balodis(seed=1), Balodis(seed=1)
        b.fat = core.FAT_MAX
        a.update(DT, flap=0.5)
        b.update(DT, flap=0.5)
        self.assertLess(a.vy, b.vy)

    def test_glide_slows_the_fall(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.0)
        for _ in range(60):
            g.update(DT, glide=1.0)
        self.assertLessEqual(g.vy, core.GLIDE_FALL + 0.01)

    def test_squat_needs_seeds_and_lightens(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.5)
        g.update(DT, squat=True)
        self.assertEqual(len(g.presents), 0)
        g.fat = 4
        g.update(DT, squat=True)
        self.assertEqual((g.fat, len(g.presents)), (1, 1))

    def test_luck_then_the_hat_then_the_pigeon(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.5)
        g.luck = True
        want = [("play", True, False), ("play", False, False), ("crash", False, False)]
        for state in want:
            g.safe = 0.0
            g.y = core.ROOF_Y
            g.update(DT)
            self.assertEqual((g.state, g.ushanka, g.luck), state)

    def test_a_new_district_gives_the_hat_back(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.5)
        g.ushanka = False
        g.dist = core.ZONE_M * core.PX_PER_M - 0.5
        g.safe = 5.0
        g.update(DT)
        self.assertTrue(g.ushanka)
        self.assertEqual(g.zone, "tilts")

    def test_falling_ends_the_round_with_a_score(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.0)
        for _ in range(1200):
            g.update(DT)
        self.assertTrue(g.finished)
        self.assertEqual(g.crash_by, "jumts")
        self.assertEqual(g.score, g.metres + g.seeds * core.SEED_PTS + g.bonus)

    def test_same_seed_same_city(self):
        a, b = Balodis(seed=7), Balodis(seed=7)
        self.assertEqual([(q.x, q.top) for q in a.gates], [(q.x, q.top) for q in b.gates])

    def test_a_cheering_crowd_gives_seeds_or_a_new_hat(self):
        g = Balodis(seed=1)
        self.assertFalse(g.cheer())                   # nothing before the first flap
        g.update(DT, flap=0.6)
        g.cheer_cd = 0
        before = len(g.seed_items)
        self.assertTrue(g.cheer())
        self.assertGreater(len(g.seed_items), before)
        self.assertFalse(g.cheer())                   # then the crowd has to wait
        g.cheer_cd = 0
        g.ushanka = False
        self.assertTrue(g.cheer())
        self.assertTrue(g.ushanka)

    def test_a_gull_steals_seeds_from_a_fed_pigeon_and_only_pecks_an_empty_one(self):
        g = Balodis(seed=1)
        g.update(DT, flap=0.6)
        g.fat, g.seeds, g.safe = 5, 5, 0.0
        g.gulls.append(core.Gull(core.PIGEON_X, g.y, -40.0))
        g._on_hit("kaija")
        self.assertEqual((g.fat, g.seeds, g.stolen), (2, 2, 3))
        self.assertTrue(g.ushanka)
        self.assertEqual(g.gulls, [])
        g.fat = 0
        g._on_hit("kaija")
        self.assertFalse(g.ushanka)                   # nothing to steal: the hat goes


if __name__ == "__main__":
    unittest.main()
