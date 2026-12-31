"""Unit tests for the enclose.horse exact solver."""

import unittest
from solver import EncloseHorseSolver


class TestEncloseHorseSolver(unittest.TestCase):
    def test_day_367_exact_optimal(self):
        day367_map = """
............~~..
~G...~...~~~~.G.
~..~...~.~.....~
~..~...~.~....~~
~..~.~...C..~~~.
~.0~.~.~..~~~..~
~.~....~......~~
~~~C~.0~..~~.~~.
....~.~.H.......
..~.~.....~~.~~~
~.~...~~.~~....~
~.~.~~......C...
~........~~~~~~.
~..~~~.~~.......
................
.~~~~...~~~..~~.
""".strip()
        res = EncloseHorseSolver(day367_map, budget=9).solve(time_limit=15.0)
        self.assertEqual(res.status, "Optimal")
        self.assertEqual(res.score, 84)
        self.assertLessEqual(len(res.walls), 9)

    def test_portals_must_be_blocked(self):
        # Horse at (2,2), portal 0 at (2,3) linked to (0,0) on border.
        # Must block (2,3)? Portal cannot be walled, so must wall around (2,3) or (0,1)/(1,0).
        grid = """
0.....
......
..H.0.
......
......
......
""".strip()
        res = EncloseHorseSolver(grid, budget=4).solve()
        self.assertEqual(res.status, "Optimal")
        self.assertGreater(res.score, 0)
        # Ensure no border cell is in enclosed_cells
        for r, c in res.enclosed_cells:
            self.assertNotIn(r, (0, 5))
            self.assertNotIn(c, (0, 5))

    def test_bee_swarm_penalty_avoidance(self):
        # 7x7 grid with a bee swarm 'S' (-5 bonus, net -4) that should be avoided/excluded
        grid = """
.......
.......
...S...
...H...
.......
.......
.......
""".strip()
        res = EncloseHorseSolver(grid, budget=10).solve()
        self.assertEqual(res.status, "Optimal")
        self.assertGreater(res.score, 0)

    def test_horse_on_border_infeasible(self):
        grid = """
H....
.....
.....
""".strip()
        res = EncloseHorseSolver(grid, budget=5).solve()
        self.assertEqual(res.score, 0)


if __name__ == "__main__":
    unittest.main()
