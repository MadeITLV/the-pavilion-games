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

    def test_the_wires_never_end_a_flight_they_shake_seeds_out(self):
        g = core.Balodis(seed=3)
        g.update(DT, flap=0.5)
        g.ushanka = False                                  # not even without the hat
        g.fat = g.seeds = 5
        gate = g.gates[0]
        gate.x, g.y = core.PIGEON_X - 4, gate.wires - 2
        g.update(DT)
        self.assertEqual(g.state, "play")
        self.assertIn("vadi", g.events)
        self.assertEqual((g.seeds, g.fat, g.tangles), (5 - core.WIRE_DROPS, 5 - core.WIRE_DROPS, 1))
        self.assertGreater(g.vy, 0)                        # thrown back down
        g.y = gate.wires - 2
        g.update(DT)                                       # and not caught again straight away
        self.assertEqual(g.tangles, 1)

    def test_the_rooster_is_a_milestone_and_the_flight_goes_on(self):
        g = core.Balodis(seed=5)
        g.update(DT, flap=0.5)
        g.dist = (core.GOAL_M - 2) * core.PX_PER_M
        g.gates.clear(); g.gulls.clear()
        seen = 0
        for _ in range(int(6 / DT)):
            g.safe = 9.0                                   # this test is about the rooster, not the flying
            g.update(DT, flap=0.4 if g.y > 70 else None)
            seen += g.events.count("majas")
        self.assertEqual(seen, 1)                          # paid once
        self.assertTrue(g.won and g.state == "play")       # and still flying
        self.assertGreater(g.metres, core.GOAL_M + 20)
        self.assertEqual(g.bonus, core.HOME_PTS + core.HAT_PTS)
        self.assertTrue(g.details()["gailis"])
        self.assertTrue(g.gates)                           # the city goes on behind it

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
