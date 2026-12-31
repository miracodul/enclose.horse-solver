"""Local Web UI & CORS-enabled JSON API server for the enclose.horse solver."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import sys

from solver import EncloseHorseSolver


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>enclose.horse Solver</title>
<style>
  :root {
    --bg: #0f1419;
    --panel: #1a222d;
    --border: #2c3849;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #3fb950;
    --accent-hover: #2ea043;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    padding: 24px;
  }
  .container {
    max-width: 1100px;
    margin: 0 auto;
    display: grid;
    grid-template-columns: 380px 1fr;
    gap: 24px;
  }
  @media (max-width: 860px) {
    .container { grid-template-columns: 1fr; }
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px;
  }
  h1 {
    margin: 0 0 6px;
    font-size: 20px;
  }
  p.sub {
    margin: 0 0 16px;
    color: var(--muted);
    font-size: 13px;
  }
  label {
    display: block;
    font-size: 13px;
    font-weight: 600;
    margin: 12px 0 6px;
    color: var(--muted);
  }
  textarea {
    width: 100%;
    height: 280px;
    background: #0d1117;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    line-height: 1.35;
    resize: vertical;
  }
  input[type="number"] {
    width: 100%;
    background: #0d1117;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 15px;
  }
  button {
    margin-top: 14px;
    width: 100%;
    padding: 11px 16px;
    border: none;
    border-radius: 8px;
    background: var(--accent);
    color: #0b1117;
    font-weight: 700;
    font-size: 15px;
    cursor: pointer;
    transition: background 0.15s;
  }
  button:hover { background: var(--accent-hover); }
  button:disabled { opacity: 0.6; cursor: wait; }
  .stats {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 16px;
  }
  .stat {
    background: #0d1117;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 14px;
    min-width: 110px;
  }
  .stat .k { font-size: 11px; color: var(--muted); text-transform: uppercase; }
  .stat .v { font-size: 20px; font-weight: 700; margin-top: 2px; color: var(--accent); }
  .grid-wrap {
    overflow: auto;
    display: flex;
    justify-content: center;
    padding: 12px;
    background: #0d1117;
    border-radius: 8px;
    border: 1px solid var(--border);
  }
  .grid {
    display: grid;
    gap: 2px;
  }
  .cell {
    width: 28px;
    height: 28px;
    border-radius: 4px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: 700;
    position: relative;
    user-select: none;
  }
  .cell.grass { background: #1e4620; color: #7ee787; }
  .cell.water { background: #143d66; color: #58a6ff; }
  .cell.enclosed { background: #2ea043; color: #ffffff; box-shadow: inset 0 0 0 1px #7ee787; }
  .cell.wall { background: #d2691e; color: #fff; box-shadow: inset 0 0 0 2px #ffd199; }
  .cell.horse { background: #8957e5; color: #fff; }
  .coords {
    margin-top: 14px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    color: var(--muted);
    word-break: break-word;
  }
  .err { color: #f85149; font-size: 13px; margin-top: 10px; }
  .legend {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--muted);
    margin-top: 12px;
  }
  .legend span { display: inline-flex; align-items: center; gap: 5px; }
  .dot { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
</style>
</head>
<body>
<div class="container">
  <div class="card">
    <h1>enclose.horse Solver</h1>
    <p class="sub">Paste an ASCII grid or API JSON response to compute the optimal wall placement.</p>

    <label for="budget">Wall Budget</label>
    <input id="budget" type="number" min="1" max="50" value="9">

    <label for="mapInput">Map (ASCII or JSON)</label>
    <textarea id="mapInput">............~~..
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
.~~~~...~~~..~~.</textarea>

    <button id="solveBtn" onclick="solvePuzzle()">Solve</button>
    <div id="errBox" class="err"></div>
  </div>

  <div class="card">
    <div class="stats">
      <div class="stat"><div class="k">Optimal Score</div><div class="v" id="statScore">-</div></div>
      <div class="stat"><div class="k">Walls</div><div class="v" id="statWalls">-</div></div>
      <div class="stat"><div class="k">Time</div><div class="v" id="statTime">-</div></div>
    </div>

    <div class="grid-wrap">
      <div id="grid" class="grid"></div>
    </div>

    <div class="legend">
      <span><i class="dot" style="background:#d2691e"></i> Wall (#)</span>
      <span><i class="dot" style="background:#2ea043"></i> Enclosed</span>
      <span><i class="dot" style="background:#8957e5"></i> Horse (H)</span>
      <span><i class="dot" style="background:#143d66"></i> Water (~)</span>
      <span><i class="dot" style="background:#1e4620"></i> Outside Grass (.)</span>
    </div>

    <div id="coordsBox" class="coords"></div>
  </div>
</div>

<script>
const LABELS = {
  'H': 'H',
  'G': 'G',
  'C': 'C',
  'S': 'S',
  'B': 'B',
  '~': ''
};

function parseInput() {
  const raw = document.getElementById('mapInput').value.trim();
  let budget = parseInt(document.getElementById('budget').value, 10);
  if (raw.startsWith('{')) {
    const obj = JSON.parse(raw);
    if (obj.budget) {
      budget = obj.budget;
      document.getElementById('budget').value = budget;
    }
    return { map: obj.map, budget };
  }
  return { map: raw, budget };
}

async function solvePuzzle() {
  const btn = document.getElementById('solveBtn');
  const errBox = document.getElementById('errBox');
  errBox.textContent = '';
  btn.disabled = true;
  btn.textContent = 'Solving...';

  try {
    const payload = parseInput();
    const resp = await fetch('/solve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Solver error');

    document.getElementById('statScore').textContent = data.score;
    document.getElementById('statWalls').textContent = `${data.walls.length}/${payload.budget}`;
    document.getElementById('statTime').textContent = `${(data.elapsed_sec * 1000).toFixed(0)} ms`;

    renderGrid(payload.map, data.walls, data.enclosed_cells);
    document.getElementById('coordsBox').textContent =
      'Wall coordinates (0-indexed row, col): ' +
      data.walls.map(([r, c]) => `(${r},${c})`).join(', ');
  } catch (e) {
    errBox.textContent = e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Solve';
  }
}

function renderGrid(mapStr, walls, enclosed) {
  const lines = mapStr.trim().split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  const rows = lines.length;
  const cols = lines[0].length;
  const wallSet = new Set(walls.map(([r, c]) => `${r},${c}`));
  const encSet = new Set(enclosed.map(([r, c]) => `${r},${c}`));

  const gridEl = document.getElementById('grid');
  gridEl.style.gridTemplateColumns = `repeat(${cols}, 28px)`;
  gridEl.innerHTML = '';

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const ch = lines[r][c];
      const key = `${r},${c}`;
      const div = document.createElement('div');
      div.className = 'cell';
      div.title = `(${r}, ${c}) [${ch}]`;

      if (wallSet.has(key)) {
        div.classList.add('wall');
        div.textContent = '#';
      } else if (ch === 'H') {
        div.classList.add('horse');
        div.textContent = 'H';
      } else if (ch === '~') {
        div.classList.add('water');
        div.textContent = '';
      } else {
        div.classList.add(encSet.has(key) ? 'enclosed' : 'grass');
        div.textContent = LABELS[ch] !== undefined ? LABELS[ch] : (ch === '.' ? '' : ch);
      }
      gridEl.appendChild(div);
    }
  }
}

solvePuzzle();
</script>
</body>
</html>
"""


class SolverHandler(BaseHTTPRequestHandler):
    def _send_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/health":
            body = b'{"status":"ok"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        if self.path != "/solve":
            self.send_response(404)
            self.end_headers()
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            grid_map = data["map"]
            budget = int(data["budget"])

            solver = EncloseHorseSolver(grid_map, budget=budget)
            res = solver.solve(time_limit=30.0)
            out = {
                "status": res.status,
                "score": res.score,
                "walls": [list(w) for w in res.walls],
                "enclosed_cells": [list(c) for c in sorted(res.enclosed_cells)],
                "elapsed_sec": res.elapsed_sec,
            }
            body = json.dumps(out).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            body = json.dumps({"error": str(exc)}).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        pass


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = HTTPServer(("127.0.0.1", port), SolverHandler)
    print(f"enclose.horse Solver Web UI running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")


if __name__ == "__main__":
    main()
