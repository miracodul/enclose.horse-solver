# enclose.horse Solver

Exact MILP solver for [enclose.horse](https://enclose.horse), backed by HiGHS (`highspy`). Includes a local web UI and an optional browser userscript to overlay and place walls directly on the game canvas.

## How it works

The puzzle is modeled as a graph-cut MILP on the grid:

- Each passable cell $u$ has binary variables $x_u \in \{0, 1\}$ (enclosed) and $w_u \in \{0, 1\}$ (walled, for grass `.` tiles).
- $x_H = 1$ for the horse, $x_u = 0$ for all border cells, and $x_u - x_v \le w_v$ for every orthogonal or portal edge $(u, v)$.
- $\sum w_u \le \text{budget}$, maximizing $\sum \text{value}(u) \cdot x_u$.
- A lazy-cut loop eliminates any disconnected enclosed pockets not reachable from the horse.

### Supported tiles

| Char | Meaning | Score | Wallable |
|------|---------|-------|----------|
| `.` | Grass | +1 | Yes |
| `~` | Water | — | No (impassable) |
| `H` | Horse | +1 | No |
| `C` | Cherry | +4 (+3 bonus) | No |
| `G` | Golden Apple | +11 (+10 bonus) | No |
| `S` / `B` | Bee Swarm | -4 (-5 penalty) | No |
| `0`-`9`, `a`-`z` | Portal | +1 | No |

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### Web UI & local API

```bash
python app.py
```

Open `http://127.0.0.1:8765`, paste an ASCII map or the JSON payload from `api.enclose.horse`, set the wall budget, and click **Solve**.

### Browser userscript

1. Start `python app.py` locally.
2. Install `browser_helper.js` in Tampermonkey/Violentmonkey (or paste it into the browser console on `https://enclose.horse`).
3. Click **Solve** in the top-right HUD to highlight the optimal walls on the canvas, then **Place** to click them automatically.

### Python / CLI

```bash
python solver.py
```

Or import `EncloseHorseSolver` directly:

```python
from solver import EncloseHorseSolver

result = EncloseHorseSolver(grid_str, budget=9).solve()
print(result.score, result.walls)
```

## Tests

```bash
python -m unittest test_solver.py -v
```
