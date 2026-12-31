// ==UserScript==
// @name         enclose.horse Auto Solver
// @namespace    http://127.0.0.1:8765/
// @version      1.0
// @description  Reads the active enclose.horse puzzle, solves it via the local Python server, and highlights/places walls.
// @match        https://enclose.horse/*
// @grant        none
// ==/UserScript==

(function () {
  "use strict";

  const SOLVER_URL = "http://127.0.0.1:8765/solve";
  let lastPuzzle = null;

  // Hook fetch to capture daily/archive/weekly puzzle JSON automatically
  const origFetch = window.fetch;
  window.fetch = async function (...args) {
    const resp = await origFetch.apply(this, args);
    try {
      const url = typeof args[0] === "string" ? args[0] : args[0]?.url || "";
      if (url.includes("api.enclose.horse/api/") && resp.ok) {
        const clone = resp.clone();
        clone.json().then((data) => {
          if (data && data.map && typeof data.budget === "number") {
            lastPuzzle = data;
            updateStatus(`Captured: ${data.name || "Puzzle"} (budget: ${data.budget})`);
          }
        }).catch(() => {});
      }
    } catch (_) {}
    return resp;
  };

  function createHUD() {
    if (document.getElementById("eh-solver-hud")) return;
    const box = document.createElement("div");
    box.id = "eh-solver-hud";
    box.style.cssText = [
      "position:fixed", "top:12px", "right:12px", "z-index:99999",
      "background:#161b22", "color:#e6edf3", "border:1px solid #30363d",
      "border-radius:10px", "padding:12px 14px", "width:250px",
      "font-family:system-ui,sans-serif", "font-size:13px",
      "box-shadow:0 8px 24px rgba(0,0,0,0.45)"
    ].join(";");

    box.innerHTML = `
      <div style="font-weight:700;margin-bottom:6px;display:flex;justify-content:space-between;align-items:center">
        <span>enclose.horse Solver</span>
        <button id="eh-close" style="background:none;border:none;color:#8b949e;cursor:pointer;font-size:15px">x</button>
      </div>
      <div id="eh-status" style="color:#8b949e;font-size:12px;margin-bottom:10px">
        Ready. Click Solve.
      </div>
      <div style="display:flex;gap:6px">
        <button id="eh-solve" style="flex:1;padding:7px;border:none;border-radius:6px;background:#3fb950;color:#0d1117;font-weight:700;cursor:pointer">Solve</button>
        <button id="eh-place" disabled style="flex:1;padding:7px;border:none;border-radius:6px;background:#f0883e;color:#0d1117;font-weight:700;cursor:pointer;opacity:0.5">Place</button>
      </div>
    `;
    document.body.appendChild(box);
    document.getElementById("eh-close").onclick = () => box.remove();
    document.getElementById("eh-solve").onclick = runSolve;
  }

  function updateStatus(msg) {
    const el = document.getElementById("eh-status");
    if (el) el.textContent = msg;
  }

  async function fetchTodayIfNeeded() {
    if (lastPuzzle) return lastPuzzle;
    const today = new Date().toISOString().slice(0, 10);
    const resp = await origFetch(`https://api.enclose.horse/api/daily/${today}`);
    if (!resp.ok) throw new Error("Failed to fetch daily puzzle from API.");
    lastPuzzle = await resp.json();
    return lastPuzzle;
  }

  function drawOverlay(rows, cols, walls) {
    const canvas = document.getElementById("game");
    if (!canvas) return;
    let overlay = document.getElementById("eh-overlay");
    if (overlay) overlay.remove();

    const rect = canvas.getBoundingClientRect();
    overlay = document.createElement("div");
    overlay.id = "eh-overlay";
    overlay.style.cssText = `position:fixed;left:${rect.left}px;top:${rect.top}px;width:${rect.width}px;height:${rect.height}px;pointer-events:none;z-index:9999;`;
    const cw = rect.width / cols;
    const ch = rect.height / rows;

    for (const [r, c] of walls) {
      const marker = document.createElement("div");
      marker.style.cssText = `position:absolute;left:${c * cw + 2}px;top:${r * ch + 2}px;width:${cw - 4}px;height:${ch - 4}px;border:3px solid #ff9f1c;background:rgba(255,159,28,0.28);border-radius:4px;box-sizing:border-box;`;
      overlay.appendChild(marker);
    }
    document.body.appendChild(overlay);
  }

  function clickWalls(rows, cols, walls) {
    const canvas = document.getElementById("game");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const cw = rect.width / cols;
    const ch = rect.height / rows;

    for (const [r, c] of walls) {
      const x = rect.left + (c + 0.5) * cw;
      const y = rect.top + (r + 0.5) * ch;
      for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
        canvas.dispatchEvent(new MouseEvent(type, {
          bubbles: true,
          cancelable: true,
          clientX: x,
          clientY: y,
          view: window
        }));
      }
    }
  }

  async function runSolve() {
    try {
      updateStatus("Fetching map...");
      const puzzle = await fetchTodayIfNeeded();
      const lines = puzzle.map.trim().split(/\r?\n/).filter(Boolean);
      const rows = lines.length;
      const cols = lines[0].length;

      updateStatus("Solving...");
      const resp = await origFetch(SOLVER_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ map: puzzle.map, budget: puzzle.budget })
      });
      const res = await resp.json();
      if (!resp.ok) throw new Error(res.error || "Server error");

      drawOverlay(rows, cols, res.walls);
      updateStatus(`Score: ${res.score} | Walls: ${res.walls.length}/${puzzle.budget} (${(res.elapsed_sec * 1000).toFixed(0)} ms)`);

      const placeBtn = document.getElementById("eh-place");
      placeBtn.disabled = false;
      placeBtn.style.opacity = "1";
      placeBtn.onclick = () => clickWalls(rows, cols, res.walls);
    } catch (err) {
      updateStatus("Error: " + err.message + " (is app.py running?)");
    }
  }

  createHUD();
})();
