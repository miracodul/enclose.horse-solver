"""Exact solver for enclose.horse puzzles using HiGHS MILP."""

from collections import deque
from dataclasses import dataclass
import time
from typing import Dict, List, Optional, Set, Tuple

import highspy


# Tile scoring rules for enclose.horse:
# Every enclosed walkable tile scores 1 base point, plus item bonuses/penalties.
TILE_BONUSES = {
    ".": 0,   # Grass: 1
    "H": 0,   # Horse: 1
    "C": 3,   # Cherry: 1 + 3 = 4
    "G": 10,  # Golden Apple: 1 + 10 = 11
    "S": -5,  # Bee Swarm / Skull: 1 - 5 = -4
    "B": -5,  # Alternate Bee char if any
}


@dataclass
class SolveResult:
    score: int
    walls: List[Tuple[int, int]]
    enclosed_cells: Set[Tuple[int, int]]
    elapsed_sec: float
    status: str = "Optimal"


class EncloseHorseSolver:
    """Exact MILP solver for enclose.horse grids."""

    def __init__(self, grid_str: str, budget: int):
        lines = [line.strip() for line in grid_str.strip().splitlines() if line.strip()]
        if not lines:
            raise ValueError("Empty grid.")
        self.rows = len(lines)
        self.cols = len(lines[0])
        self.grid = lines
        self.budget = budget

        self.horse: Optional[Tuple[int, int]] = None
        self.portals: Dict[str, List[Tuple[int, int]]] = {}
        self.wallable = [[False] * self.cols for _ in range(self.rows)]
        self.passable = [[False] * self.cols for _ in range(self.rows)]
        self.cell_value = [[0] * self.cols for _ in range(self.rows)]

        for r in range(self.rows):
            if len(lines[r]) != self.cols:
                raise ValueError(f"Row {r} has length {len(lines[r])}, expected {self.cols}.")
            for c in range(self.cols):
                ch = self.grid[r][c]
                if ch == "~":
                    continue
                self.passable[r][c] = True
                if ch == "H":
                    self.horse = (r, c)
                    self.cell_value[r][c] = 1
                elif ch == ".":
                    self.wallable[r][c] = True
                    self.cell_value[r][c] = 1
                elif ch in TILE_BONUSES:
                    self.cell_value[r][c] = 1 + TILE_BONUSES[ch]
                else:
                    # Portals ('0'-'9', 'a'-'z', etc.)
                    self.cell_value[r][c] = 1
                    self.portals.setdefault(ch, []).append((r, c))

        if self.horse is None:
            raise ValueError("No horse ('H') found on the grid.")

        # Build adjacency list for passable cells (orthogonal + portal links)
        n = self.rows * self.cols
        self.adj: List[List[int]] = [[] for _ in range(n)]
        self.is_border = [False] * n
        self.flat_wallable = [False] * n
        self.flat_value = [0] * n

        for r in range(self.rows):
            for c in range(self.cols):
                if not self.passable[r][c]:
                    continue
                u = r * self.cols + c
                self.flat_wallable[u] = self.wallable[r][c]
                self.flat_value[u] = self.cell_value[r][c]
                if r == 0 or r == self.rows - 1 or c == 0 or c == self.cols - 1:
                    self.is_border[u] = True
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < self.rows and 0 <= nc < self.cols and self.passable[nr][nc]:
                        self.adj[u].append(nr * self.cols + nc)

        for pts in self.portals.values():
            if len(pts) >= 2:
                ids = [r * self.cols + c for r, c in pts]
                for u in ids:
                    for v in ids:
                        if u != v and v not in self.adj[u]:
                            self.adj[u].append(v)

        self.horse_idx = self.horse[0] * self.cols + self.horse[1]

        # Restrict to the connected component of the horse in the unwalled grid
        self.comp_nodes: List[int] = []
        visited = [False] * n
        q = deque([self.horse_idx])
        visited[self.horse_idx] = True
        while q:
            u = q.popleft()
            self.comp_nodes.append(u)
            for v in self.adj[u]:
                if not visited[v]:
                    visited[v] = True
                    q.append(v)

    def _reachable_from_horse(self, walled_set: Set[int]) -> Tuple[Set[int], bool]:
        """BFS from horse given walled_set. Returns (reachable, escaped)."""
        visited: Set[int] = {self.horse_idx}
        q = deque([self.horse_idx])
        escaped = False
        while q:
            u = q.popleft()
            if self.is_border[u]:
                escaped = True
            for v in self.adj[u]:
                if v not in visited and v not in walled_set:
                    visited.add(v)
                    q.append(v)
        return visited, escaped

    def solve(self, time_limit: Optional[float] = 30.0) -> SolveResult:
        start = time.perf_counter()
        if self.is_border[self.horse_idx]:
            return SolveResult(score=0, walls=[], enclosed_cells=set(), elapsed_sec=0.0, status="Infeasible")

        nodes = self.comp_nodes
        k = len(nodes)
        node_to_local = {u: i for i, u in enumerate(nodes)}

        h = highspy.Highs()
        h.silent()
        if time_limit is not None:
            h.setOptionValue("time_limit", float(time_limit))

        # Variables:
        # x[0..k-1]: 1 if node i is enclosed (inside pen)
        # w[0..k-1]: 1 if wall is placed on node i (only if wallable)
        x_vars = [h.addBinary() for _ in range(k)]
        w_vars = [h.addBinary() if self.flat_wallable[u] else None for u in nodes]

        # Horse must be inside
        h_local = node_to_local[self.horse_idx]
        h.addConstr(x_vars[h_local] == 1)

        # Border cells can never be inside the enclosure
        for i, u in enumerate(nodes):
            if self.is_border[u]:
                h.addConstr(x_vars[i] == 0)

        # Cannot both be inside and have a wall on the same cell
        for i, u in enumerate(nodes):
            if w_vars[i] is not None:
                h.addConstr(x_vars[i] + w_vars[i] <= 1)

        # Propagation: if u is inside and v is not walled, v must be inside:
        # x[u] - x[v] <= w[v] (or x[u] <= x[v] if v is not wallable)
        for i, u in enumerate(nodes):
            for v in self.adj[u]:
                j = node_to_local[v]
                if w_vars[j] is not None:
                    h.addConstr(x_vars[i] - x_vars[j] <= w_vars[j])
                else:
                    h.addConstr(x_vars[i] <= x_vars[j])

        # Wall budget constraint
        wall_expr = sum(w for w in w_vars if w is not None)
        if not isinstance(wall_expr, int):
            h.addConstr(wall_expr <= self.budget)

        # Objective: maximize sum(value[u] * x[i])
        obj = sum(self.flat_value[u] * x_vars[i] for i, u in enumerate(nodes))
        h.maximize(obj)

        # Lazy-cut loop to guarantee all x==1 cells are actually connected to H
        # (prevents disconnected enclosed pockets from inflating the objective).
        while True:
            h.run()
            status = h.modelStatusToString(h.getModelStatus())
            if status not in ("Optimal", "Time limit reached"):
                return SolveResult(
                    score=0,
                    walls=[],
                    enclosed_cells=set(),
                    elapsed_sec=time.perf_counter() - start,
                    status=status,
                )

            sol = h.getSolution()
            col_val = sol.col_value

            walled_local = {
                i for i, w in enumerate(w_vars)
                if w is not None and col_val[w.index] > 0.5
            }
            walled_global = {nodes[i] for i in walled_local}
            x_ones_local = {i for i in range(k) if col_val[x_vars[i].index] > 0.5}

            reachable_global, escaped = self._reachable_from_horse(walled_global)
            reachable_local = {node_to_local[u] for u in reachable_global}

            disconnected = x_ones_local - reachable_local
            if not disconnected and not escaped:
                score = sum(self.flat_value[u] for u in reachable_global)
                walls_rc = sorted((nodes[i] // self.cols, nodes[i] % self.cols) for i in walled_local)
                enclosed_rc = {(u // self.cols, u % self.cols) for u in reachable_global}
                return SolveResult(
                    score=score,
                    walls=walls_rc,
                    enclosed_cells=enclosed_rc,
                    elapsed_sec=time.perf_counter() - start,
                    status=status,
                )

            # Add cut forbidding this exact wall configuration if disconnected pocket occurred
            # Better: for any disconnected node d, require at least one cell on a path from H to d
            #? Actually no-good cut on the walled set that isolated d, or even simpler:
            # if d is disconnected from H, then x[d] <= sum_{w in cut} (1 - w) is hard,
            # so forbid the current walled_local set or require fewer disconnected walls.
            # Specifically, at least one wall in walled_local must be removed if all x_ones are kept:
            if disconnected:
                # No-good cut on the walls that created the disconnected pocket:
                # Actually, we only need to forbid setting x[d]=1 when this wall set is used:
                # sum_{i in walled_local} w[i] - len(walled_local) <= 1 - x[d]
                # => for a single disconnected node d: x[d] + sum_{i in walled_local} w[i] <= len(walled_local)
                d = next(iter(disconnected))
                h.addConstr(x_vars[d] + sum(w_vars[i] for i in walled_local) <= len(walled_local))


if __name__ == "__main__":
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

    solver = EncloseHorseSolver(day367_map, budget=9)
    res = solver.solve()
    print(f"Status: {res.status}")
    print(f"Score: {res.score}")
    print(f"Walls ({len(res.walls)}): {res.walls}")
    print(f"Time: {res.elapsed_sec:.4f}s")

    # Render ASCII solution
    grid_chars = [list(line) for line in day367_map.splitlines()]
    for r, c in res.enclosed_cells:
        if grid_chars[r][c] == ".":
            grid_chars[r][c] = "*"
    for r, c in res.walls:
        grid_chars[r][c] = "#"
    print("\nSolution (* = enclosed, # = wall):")
    for row in grid_chars:
        print("".join(row))
