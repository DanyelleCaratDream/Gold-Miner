/* ============================================================
   GOLD MINE ESCAPE — Core Game Engine
   ============================================================ */

// ─── DOM References ─────────────────────────────────────────
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const dom = {
  gridContainer: $('#gridContainer'),
  actionLog: $('#actionLog'),
  goldDisplay: $('#goldDisplay'),
  hpText: $('#hpText'),
  hpMax: $('#hpMax'),
  hpBar: $('#hpBar'),
  movesDisplay: $('#movesDisplay'),
  posDisplay: $('#posDisplay'),
  warningBanner: $('#warningBanner'),
  screenPulse: $('#screenPulse'),
  recordIndicator: $('#recordIndicator'),
  minimap: $('#minimap'),
  settingsOverlay: $('#settingsOverlay'),
  resultOverlay: $('#resultOverlay'),
  resultTitle: $('#resultTitle'),
  resultStats: $('#resultStats'),
  recordCanvas: $('#recordCanvas'),
  teamNameInput: $('#teamNameInput'),
  gridSize: $('#gridSize'),
  initialHP: $('#initialHP'),
  animSpeed: $('#animSpeed'),
  sizeValue: $('#sizeValue'),
  hpValue: $('#hpValue'),
  speedValue: $('#speedValue'),
  gridArea: $('#gridArea'),
  sectorLabel: $('#sectorLabel'),
  statusLabel: $('#statusLabel'),
  pathLabel: $('#pathLabel'),
  btnAuto: $('#btnAuto'),
  btnReset: $('#btnReset'),
  btnSettings: $('#btnSettings'),
  btnRecord: $('#btnRecord'),
  btnExport: $('#btnExport'),
  btnApply: $('#btnApply'),
  btnCancel: $('#btnCancel'),
  btnPlayAgain: $('#btnPlayAgain'),
  btnUp: $('#btnUp'),
  btnDown: $('#btnDown'),
  btnLeft: $('#btnLeft'),
  btnRight: $('#btnRight'),
  hardModeToggle: $('#hardModeToggle'),
};

// ─── Game State ─────────────────────────────────────────────
const state = {
  N: 8,
  initialHP: 50,
  animSpeed: 300,       // ms delay between auto-play steps
  grid: [],              // 2D array of cell values
  playerRow: 0,
  playerCol: 0,
  hp: 50,
  goldCollected: 0,
  moves: 0,
  gameStatus: 'idle',    // 'idle' | 'playing' | 'won' | 'lost'
  autoPlaying: false,
  recordedFrames: [],    // canvas image data for recording
  isRecording: false,
  teamName: '',
  pathPlan: [],          // planned path from DFS optimal search
  pathIndex: 0,
  visited: new Set(),     // cells already stepped on (hard mode)
  hardMode: true,         // visited cells become impassable
};

// ─── Palette (mirrors the CSS custom properties) ────────────
const PALETTE = {
  gold: '#FFB300',
  goldHi: '#FFE066',
  goldDim: '#B57A00',
  rock: '#6C7CFF',
  mint: '#16C79A',
  red: '#E63946',
  cream: '#FFF3D6',
  muted: '#7A6C93',
  ink: '#241C33',
  white: '#FFFFFF',
  empty: '#F3E2BE',
  emptyLine: '#CDBB92',
};

// ─── Utility Functions ──────────────────────────────────────
function clamp(val, min, max) { return Math.max(min, Math.min(max, val)); }

function randInt(min, max) { return Math.floor(Math.random() * (max - min + 1)) + min; }

function formatTime(ms) {
  const s = Math.floor(ms / 1000);
  const m = Math.floor(s / 60);
  const sec = s % 60;
  return `${String(m).padStart(2,'0')}:${String(sec).padStart(2,'0')}`;
}

// ─── Logging ────────────────────────────────────────────────
function addLog(message, cssClass = 'log-move') {
  const entry = document.createElement('div');
  entry.className = `log-entry ${cssClass}`;
  const time = formatTime(Date.now() - logStartTime);
  entry.textContent = `[${time}] ${message}`;
  dom.actionLog.appendChild(entry);
  dom.actionLog.scrollTop = dom.actionLog.scrollHeight;
}

let logStartTime = Date.now();

// ─── Floating Text Effect ────────────────────────────────────
function showFloatText(x, y, text, type) {
  const el = document.createElement('div');
  el.className = `float-text ${type}`;
  el.textContent = text;
  el.style.left = x + 'px';
  el.style.top = y + 'px';
  document.body.appendChild(el);
  el.addEventListener('animationend', () => el.remove());
}

// ─── Particle Burst Effect ──────────────────────────────────
function spawnParticles(x, y, count, color) {
  for (let i = 0; i < count; i++) {
    const p = document.createElement('div');
    p.className = 'particle';
    p.style.left = x + 'px';
    p.style.top = y + 'px';
    p.style.background = color;
    const angle = Math.random() * Math.PI * 2;
    const dist = randInt(20, 50);
    p.style.setProperty('--dx', Math.cos(angle) * dist + 'px');
    p.style.setProperty('--dy', Math.sin(angle) * dist + 'px');
    document.body.appendChild(p);
    p.addEventListener('animationend', () => p.remove());
  }
}

// ─── Dust Trail ─────────────────────────────────────────────
function spawnDust(x, y) {
  const d = document.createElement('div');
  d.className = 'dust-trail';
  d.style.left = x + 'px';
  d.style.top = y + 'px';
  document.body.appendChild(d);
  d.addEventListener('animationend', () => d.remove());
}

// ─── Confetti ───────────────────────────────────────────────
function spawnConfetti() {
  const colors = [PALETTE.gold, PALETTE.mint, PALETTE.red, PALETTE.rock, PALETTE.ink, PALETTE.goldHi];
  for (let i = 0; i < 80; i++) {
    const c = document.createElement('div');
    c.className = 'confetti';
    c.style.left = Math.random() * 100 + '%';
    c.style.top = -(Math.random() * 40) + 'px';
    c.style.background = colors[randInt(0, colors.length - 1)];
    c.style.animationDelay = Math.random() * 1.5 + 's';
    c.style.animationDuration = (2 + Math.random() * 3) + 's';
    c.style.width = (6 + Math.random() * 12) + 'px';
    c.style.height = (6 + Math.random() * 12) + 'px';

    document.body.appendChild(c);
    c.addEventListener('animationend', () => c.remove());
  }
}

// ─── Grid Generation ────────────────────────────────────────
const GOLD_COUNT = 20;
const ROCK_COUNT = 20;

function generateGrid(N) {
  const grid = [];

  // 收集非起点终点的所有可用格子
  const available = [];
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      if (!(r === 0 && c === 0) && !(r === N - 1 && c === N - 1)) {
        available.push({ r, c });
      }
    }
  }

  // Fisher-Yates shuffle
  for (let i = available.length - 1; i > 0; i--) {
    const j = randInt(0, i);
    [available[i], available[j]] = [available[j], available[i]];
  }

  const goldCells = available.slice(0, GOLD_COUNT);
  const rockCells = available.slice(GOLD_COUNT, GOLD_COUNT + ROCK_COUNT);

  // 初始化
  for (let r = 0; r < N; r++) {
    grid[r] = [];
    for (let c = 0; c < N; c++) {
      grid[r][c] = 0;
    }
  }
  for (const { r, c } of goldCells) {
    grid[r][c] = randInt(1, 9);        // 黄金：正数 1~9
  }
  for (const { r, c } of rockCells) {
    grid[r][c] = -randInt(1, 9);       // 障碍：存负数以区分类型，abs() 得障碍数字
  }

  // 保证起点终点连通
  ensureViablePath(grid, N);
  return grid;
}

// Ensure at least one path exists from start to exit
function ensureViablePath(grid, N) {
  // BFS to check reachability, ignoring HP for now
  // Clear rocks on a random valid path if no path exists
  const queue = [{r:0, c:0}];
  const visited = new Set();
  visited.add('0,0');
  const dirs = [[0,1],[1,0],[0,-1],[-1,0]];

  while (queue.length > 0) {
    const {r, c} = queue.shift();
    if (r === N-1 && c === N-1) return; // Path exists

    for (const [dr, dc] of dirs) {
      const nr = r + dr;
      const nc = c + dc;
      const key = `${nr},${nc}`;
      if (nr >= 0 && nr < N && nc >= 0 && nc < N &&
          !visited.has(key)) { // all cells are passable (gold, empty, and rocks)
        visited.add(key);
        queue.push({r: nr, c: nc});
      }
    }
  }

  // No path found: clear a simple path (go right then down)
  for (let c = 0; c < N; c++) {
    if (grid[0][c] < 0) grid[0][c] = 0;
  }
  for (let r = 0; r < N; r++) {
    if (grid[r][N-1] < 0) grid[r][N-1] = 0;
  }
}

// ─── HP Cost Calculation ────────────────────────────────────
// 规则（作业要求）：
// - 每下降 1 格，血条 -= 当前行数（出发行 fromRow）
// - 清除障碍物时，血条 -= 障碍物数字
// - 每捡到一个黄金，血条 += 黄金的一半
function calculateHPCost(fromRow, toRow, cellValue) {
  let cost = 0;
  // 下行惩罚 = 当前行数（出发行）
  if (toRow > fromRow) {
    cost += fromRow;
  }
  // 障碍伤害
  if (cellValue < 0) {
    cost += Math.abs(cellValue);
  } else if (cellValue > 0) {
    cost -= Math.floor(cellValue / 2); // 黄金治疗（负值 → hp -= cost 即回血）
  }
  return cost;
}

// ─── Move Player ────────────────────────────────────────────
// ─── Trapped Check (Hard Mode) ────────────────────────────
function isPlayerTrapped() {
  const dirs = [[-1,0],[1,0],[0,-1],[0,1]];
  for (const [dr, dc] of dirs) {
    const nr = state.playerRow + dr;
    const nc = state.playerCol + dc;
    if (nr < 0 || nr >= state.N || nc < 0 || nc >= state.N) continue;
    const key = `${nr},${nc}`;
    if (!state.visited.has(key)) return false; // found an unvisited neighbor
  }
  return true; // all neighbors visited or out of bounds
}

// ─── Move Player ────────────────────────────────────────────
function movePlayer(dr, dc) {
  if (state.gameStatus !== 'playing' && state.gameStatus !== 'idle') return false;
  if (state.autoPlaying) return false;

  const newRow = state.playerRow + dr;
  const newCol = state.playerCol + dc;

  if (newRow < 0 || newRow >= state.N || newCol < 0 || newCol >= state.N) {
    addLog(`Cannot move outside the grid!`, 'log-warning');
    return false;
  }

  return executeMove(newRow, newCol);
}

// Core move execution
function executeMove(newRow, newCol) {
  // Hard mode: cannot step on visited cells
  const targetKey = `${newRow},${newCol}`;
  if (state.hardMode && state.visited.has(targetKey)) {
    addLog('BLOCKED — this cell has already been stepped on.', 'log-warning');
    return false;
  }

  const cellValue = state.grid[newRow][newCol];

  // Start game on first move
  if (state.gameStatus === 'idle') {
    state.gameStatus = 'playing';
  }

  // Calculate HP change
  const hpCost = calculateHPCost(state.playerRow, newRow, cellValue);
  const oldHP = state.hp;
  state.hp -= hpCost;

  // Handle cell content
  let logMsg = '';
  let logClass = 'log-move';
  const dirName = newRow > state.playerRow ? 'down' :
                  newRow < state.playerRow ? 'up' :
                  newCol > state.playerCol ? 'right' : 'left';

  if (cellValue > 0) {
    // Gold collected (HP heal already applied via hpCost in calculateHPCost)
    const goldVal = cellValue;
    state.goldCollected += goldVal;
    logMsg = `Moved ${dirName} | +${goldVal} gold | HP ${oldHP} → ${state.hp}`;
    logClass = 'log-gold';
    // Particle effect will be handled in render
  } else if (cellValue < 0) {
    // Rock destroyed
    const rockDmg = Math.abs(cellValue);
    logMsg = `Moved ${dirName} | rock cleared (-${rockDmg} HP) | HP ${oldHP} → ${state.hp}`;
    logClass = 'log-rock';
  } else {
    if (newRow > state.playerRow) {
      logMsg = `Moved ${dirName} | Descend penalty (-${state.playerRow} HP) | HP ${oldHP} → ${state.hp}`;
    } else {
      logMsg = `Moved ${dirName} | HP ${oldHP} → ${state.hp}`;
    }
  }

  // Clear the cell
  state.grid[newRow][newCol] = 0;

  // Update position
  const oldRow = state.playerRow;
  const oldCol = state.playerCol;
  state.playerRow = newRow;
  state.playerCol = newCol;
  state.moves++;

  // Log
  addLog(logMsg, logClass);

  // Mark cell as visited (hard mode)
  if (state.hardMode) {
    state.visited.add(targetKey);
    addLog(`Cell (${newRow},${newCol}) is now sealed.`, 'log-move');
  }

  // Check if trapped (all 4 neighbors visited or out of bounds)
  if (state.hardMode && state.gameStatus === 'playing') {
    if (isPlayerTrapped()) {
      state.gameStatus = 'lost';
      addLog('TRAPPED — no open cell left to move to.', 'log-danger');
      renderGrid();
      updateStats();
      showResult('defeat');
      if (state.isRecording) stopRecording();
      return true;
    }
  }

  // Effects
  const cellRect = getCellRect(newRow, newCol);
  if (cellValue > 0) {
    spawnParticles(cellRect.x + cellRect.width/2, cellRect.y + cellRect.height/2, 8, '#FFD700');
    showFloatText(cellRect.x + cellRect.width/2, cellRect.y, `+${Math.floor(cellValue/2)} HP`, 'gain');
  } else if (cellValue < 0) {
    spawnParticles(cellRect.x + cellRect.width/2, cellRect.y + cellRect.height/2, 6, '#78909C');
    showFloatText(cellRect.x + cellRect.width/2, cellRect.y, `-${Math.abs(cellValue)} HP`, 'loss');
  } else if (newRow > oldRow) {
    showFloatText(cellRect.x + cellRect.width/2, cellRect.y, `-${oldRow} HP`, 'loss');
  }
  if (cellValue > 0) {
    spawnDust(cellRect.x + cellRect.width/2, cellRect.y + cellRect.height/2);
  }

  // Check win
  if (state.playerRow === state.N - 1 && state.playerCol === state.N - 1) {
    state.gameStatus = 'won';
    addLog(`EXIT REACHED — shaft cleared. Gold: $${state.goldCollected}`, 'log-success');
    renderGrid();
    updateStats();
    showResult('victory');
    if (state.isRecording) stopRecording();
    return true;
  }

  // Check death
  if (state.hp < 3) {
    state.gameStatus = 'lost';
    addLog(`GAME OVER — HP dropped below 3.`, 'log-danger');
    renderGrid();
    updateStats();
    showResult('defeat');
    if (state.isRecording) stopRecording();
    return true;
  }

  // Warning
  if (state.hp < 10) {
    addLog(`WARNING — HP critically low (${state.hp}).`, 'log-warning');
  }

  renderGrid();
  updateStats();
  recordFrame();

  return true;
}

// ─── Get Cell DOM Rect ──────────────────────────────────────
function getCellRect(row, col) {
  const cells = dom.gridContainer.children;
  const index = row * state.N + col;
  if (index < cells.length) {
    return cells[index].getBoundingClientRect();
  }
  return { x: 0, y: 0, width: 0, height: 0 };
}

// ─── Board Fit ──────────────────────────────────────────────
// Cells are fixed-size squares, so the board is scaled to the space it
// actually has (viewport height, rail width) instead of using CSS maths.
function fitBoard() {
  const n = state.N;
  const gap = 4;
  const narrow = window.innerWidth <= 1080;
  const cabinet = narrow ? 30 : 40;   // .cabinet horizontal padding
  const rail = narrow ? 0 : 309;      // right rail + column gap
  const chrome = 62;                  // frame + grid padding/border + slack
  const maxW = Math.min(window.innerWidth, 1080) - cabinet - rail - chrome;
  let cell = Math.floor((maxW - gap * (n - 1)) / n);

  // Desktop: the board column is content-sized, so height is the real limit.
  if (!narrow && dom.gridArea) {
    const inner = dom.gridArea.getBoundingClientRect().height - 16 - gap * (n - 1) - 2;
    if (inner > 0) cell = Math.min(cell, Math.floor(inner / n));
  }

  cell = clamp(cell, 22, 74);
  document.documentElement.style.setProperty('--cell-size', cell + 'px');
}

let resizeTimer = null;
window.addEventListener('resize', () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => renderGrid(), 120);
});

// ─── Render Grid ────────────────────────────────────────────
function renderGrid() {
  fitBoard();
  dom.gridContainer.innerHTML = '';
  dom.gridContainer.style.gridTemplateColumns = `repeat(${state.N}, var(--cell-size))`;
  dom.gridContainer.style.gridTemplateRows = `repeat(${state.N}, var(--cell-size))`;

  const pathSet = new Set(state.pathPlan.map(p => `${p.r},${p.c}`));

  for (let r = 0; r < state.N; r++) {
    for (let c = 0; c < state.N; c++) {
      const cell = document.createElement('div');
      cell.className = 'cell';
      cell.dataset.row = r;
      cell.dataset.col = c;

      const isPlayer = (r === state.playerRow && c === state.playerCol);
      const isExit = (r === state.N - 1 && c === state.N - 1);
      const isStart = (r === 0 && c === 0);
      const cellValue = state.grid[r][c];
      const onPath = pathSet.has(`${r},${c}`);

      // Cell type class
      if (isPlayer) {
        cell.classList.add('cell-player');
      } else if (isExit) {
        cell.classList.add('cell-exit');
      } else if (cellValue > 0) {
        cell.classList.add('cell-gold');
      } else if (cellValue < 0) {
        cell.classList.add('cell-rock');
      } else {
        cell.classList.add('cell-empty');
      }

      if (onPath && !isPlayer) cell.classList.add('cell-path');
      if (isStart) cell.classList.add('cell-start');
      // Hard mode: mark visited cells
      if (state.hardMode && state.visited.has(`${r},${c}`) && !isPlayer) {
        cell.classList.add('cell-visited');
      }

      // Content
      if (isExit) {
        cell.textContent = '';
      } else if (cellValue > 0) {
        cell.textContent = cellValue;
      } else if (cellValue < 0) {
        cell.textContent = cellValue;
      } else if (isPlayer) {
        cell.textContent = ''; // Pickaxe emoji is in ::after pseudo-element
      }

      // Tooltip
      if (cellValue !== 0 && !isPlayer) {
        const tooltip = document.createElement('span');
        tooltip.className = 'cell-tooltip';
        tooltip.textContent = cellValue > 0 ? `GOLD +${cellValue}` : `ROCK -${Math.abs(cellValue)}`;
        cell.appendChild(tooltip);
      }

      // Click handler
      cell.addEventListener('click', () => {
        if (state.autoPlaying) return;
        const dr = r - state.playerRow;
        const dc = c - state.playerCol;
        if (Math.abs(dr) + Math.abs(dc) === 1) {
          movePlayer(dr, dc);
        }
      });

      dom.gridContainer.appendChild(cell);
    }
  }

  updateMinimap(pathSet);
}

// ─── Update Minimap ─────────────────────────────────────────
function updateMinimap(pathSet) {
  dom.minimap.innerHTML = '';
  dom.minimap.style.gridTemplateColumns = `repeat(${state.N}, 1fr)`;
  dom.minimap.style.gridTemplateRows = `repeat(${state.N}, 1fr)`;

  for (let r = 0; r < state.N; r++) {
    for (let c = 0; c < state.N; c++) {
      const cell = document.createElement('div');
      cell.className = 'minimap-cell';
      const isPlayer = (r === state.playerRow && c === state.playerCol);
      const isExit = (r === state.N - 1 && c === state.N - 1);
      const val = state.grid[r][c];

      if (isPlayer) {
        cell.style.background = PALETTE.red;
      } else if (isExit) {
        cell.style.background = PALETTE.mint;
      } else if (pathSet.has(`${r},${c}`)) {
        cell.style.background = 'rgba(255,179,0,0.85)';
      } else if (val > 0) {
        cell.style.background = 'rgba(255,179,0,0.45)';
      } else if (val < 0) {
        cell.style.background = 'rgba(108,124,255,0.60)';
      } else {
        cell.style.background = 'rgba(36,28,51,0.07)';
      }

      dom.minimap.appendChild(cell);
    }
  }
}

// ─── Update Stats ───────────────────────────────────────────
function updateStats() {
  dom.goldDisplay.textContent = state.goldCollected;
  dom.hpText.textContent = state.hp;
  dom.hpMax.textContent = state.initialHP;
  dom.movesDisplay.textContent = state.moves;
  dom.posDisplay.textContent = `${state.playerRow},${state.playerCol}`;

  // HP Bar
  const hpPercent = Math.max(0, (state.hp / state.initialHP) * 100);
  dom.hpBar.style.width = hpPercent + '%';

  const hpCell = dom.hpText.closest('.hud-cell');
  if (state.hp < 10) {
    dom.hpBar.classList.add('danger');
    dom.hpBar.classList.remove('warning');
    if (hpCell) { hpCell.classList.add('crit'); hpCell.classList.remove('warn'); }
  } else if (state.hp < state.initialHP * 0.3) {
    dom.hpBar.classList.add('warning');
    dom.hpBar.classList.remove('danger');
    if (hpCell) { hpCell.classList.add('warn'); hpCell.classList.remove('crit'); }
  } else {
    dom.hpBar.classList.remove('warning', 'danger');
    if (hpCell) hpCell.classList.remove('warn', 'crit');
  }

  // Status chip + sector readout
  const statusMap = { idle: 'IDLE', playing: 'ACTIVE', won: 'CLEAR', lost: 'LOST' };
  const statusClass = { playing: ' active', won: ' clear', lost: ' lost' };
  dom.statusLabel.textContent = statusMap[state.gameStatus] || 'IDLE';
  dom.statusLabel.className = 'status-chip' + (statusClass[state.gameStatus] || '');
  dom.sectorLabel.textContent =
    `${String(state.N).padStart(2, '0')}×${String(state.N).padStart(2, '0')}`;

  // Warning banner
  if (state.hp < 10 && state.gameStatus === 'playing') {
    dom.warningBanner.classList.add('active');
    dom.screenPulse.classList.add('danger');
  } else {
    dom.warningBanner.classList.remove('active');
    dom.screenPulse.classList.remove('danger');
  }

  // Enable/disable record button
  dom.btnRecord.disabled = (state.gameStatus !== 'playing' && state.gameStatus !== 'idle');
}

// ─── DFS 回溯搜索：保障 HP ≥ 3 前提下最大化收集黄金总价值 ───
function findOptimalPath(timeLimitMs = 3000) {
  const N = state.N;
  const grid = state.grid;
  const goalR = N - 1, goalC = N - 1;
  const startR = state.playerRow, startC = state.playerCol;
  const initialHP = state.hp;
  const hardMode = state.hardMode;

  // 剩余黄金总价值（用于上界剪枝）
  let remainingGoldTotal = 0;
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      if (grid[r][c] > 0 && !(hardMode && state.visited.has(`${r},${c}`))) {
        remainingGoldTotal += grid[r][c];
      }
    }
  }

  const best = { gold: -1, path: null, hp: 0 };
  const dirs = [[0, 1], [1, 0], [0, -1], [-1, 0]];
  const startTime = Date.now();

  function dfs(r, c, visited, hp, goldCollected, path) {
    // 超时保护
    if (Date.now() - startTime > timeLimitMs) return;

    // 上界剪枝
    if (best.path !== null && goldCollected + remainingGoldTotal <= best.gold) return;

    if (r === goalR && c === goalC) {
      if (goldCollected > best.gold) {
        best.gold = goldCollected;
        best.path = path.slice(); // copy
        best.hp = hp;
      }
      return;
    }

    // 启发式排序邻接格
    const candidates = [];
    for (const [dr, dc] of dirs) {
      const nr = r + dr, nc = c + dc;
      if (nr < 0 || nr >= N || nc < 0 || nc >= N) continue;
      const key = `${nr},${nc}`;
      if (visited.has(key)) continue;
      if (hardMode && state.visited.has(key)) continue;

      const cellVal = grid[nr][nc];
      const cost = calculateHPCost(r, nr, cellVal);
      const newHP = hp - cost;
      if (newHP < 3) continue;

      let score = 0;
      if (cellVal > 0) score += cellVal * 5;
      else if (cellVal < 0) score -= Math.abs(cellVal);
      score -= newHP * 0.01;
      score -= (Math.abs(goalR - nr) + Math.abs(goalC - nc)) * 0.1;

      candidates.push({ score, nr, nc, cellVal, newHP });
    }

    candidates.sort((a, b) => b.score - a.score);

    for (const cand of candidates) {
      const { nr, nc, cellVal, newHP } = cand;
      const newGold = goldCollected + (cellVal > 0 ? cellVal : 0);

      visited.add(`${nr},${nc}`);
      path.push({ r: nr, c: nc });

      dfs(nr, nc, visited, newHP, newGold, path);

      path.pop();
      visited.delete(`${nr},${nc}`);

      if (Date.now() - startTime > timeLimitMs) return;
    }
  }

  const visitedInit = new Set([`${startR},${startC}`]);
  dfs(startR, startC, visitedInit, initialHP, 0, []);

  if (best.path === null) return null;
  return { path: best.path, gold: best.gold, hp: best.hp };
}

// ─── Check if path is viable (HP never < 3 at any step) ─────
function isPathViable(path) {
  let simHP = state.hp;
  let simRow = state.playerRow;
  const simGrid = state.grid.map(row => [...row]);

  for (const step of path) {
    const cellVal = simGrid[step.r][step.c];
    const cost = calculateHPCost(simRow, step.r, cellVal);
    simHP -= cost;
    // Gold heal already included in calculateHPCost, so no extra heal here
    if (simHP < 3) return false;
    simGrid[step.r][step.c] = 0;
    simRow = step.r;
  }
  return true;
}

// ─── Auto Play ──────────────────────────────────────────────
async function autoPlay() {
  if (state.autoPlaying) return;
  if (state.gameStatus === 'won' || state.gameStatus === 'lost') return;

  state.autoPlaying = true;
  state.gameStatus = 'playing';
  dom.btnAuto.disabled = true;
  dom.btnReset.disabled = true;
  updateDpadState(true);

  const result = findOptimalPath();

  if (!result) {
    addLog('NO SAFE ROUTE — nothing keeps HP at 3 or above.', 'log-danger');
    state.autoPlaying = false;
    dom.btnAuto.disabled = false;
    dom.btnReset.disabled = false;
    updateDpadState(false);
    return;
  }

  const path = result.path;

  // Store path plan for visualization
  state.pathPlan = [{ r: state.playerRow, c: state.playerCol }, ...path];
  state.pathIndex = 0;
  renderGrid();

  dom.pathLabel.textContent = `${path.length} STEPS`;

  for (let i = 0; i < path.length; i++) {
    if (!state.autoPlaying) break; // cancelled

    const step = path[i];
    state.pathPlan = path.slice(i);
    renderGrid();

    await sleep(state.animSpeed);
    executeMove(step.r, step.c);

    if (state.gameStatus === 'won' || state.gameStatus === 'lost') break;
  }

  state.pathPlan = [];
  dom.pathLabel.textContent = '--';
  state.autoPlaying = false;
  dom.btnAuto.disabled = false;
  dom.btnReset.disabled = false;
  updateDpadState(false);
  renderGrid();
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// ─── D-Pad State ────────────────────────────────────────────
function updateDpadState(disabled) {
  ['btnUp', 'btnDown', 'btnLeft', 'btnRight'].forEach(id => {
    $('#' + id).disabled = disabled;
  });
}

// ─── Show Result ────────────────────────────────────────────
function showResult(type) {
  dom.resultOverlay.classList.add('active');
  if (type === 'victory') {
    dom.resultOverlay.classList.add('result-victory');
    dom.resultOverlay.classList.remove('result-defeat');
    dom.resultTitle.textContent = 'SHAFT CLEARED';
    dom.resultStats.innerHTML = `
      <div class="stat-row"><span>GOLD COLLECTED</span><b>$${state.goldCollected}</b></div>
      <div class="stat-row"><span>FINAL HP</span><b>${state.hp}</b></div>
      <div class="stat-row"><span>MOVES</span><b>${state.moves}</b></div>
      <div class="stat-row"><span>SECTOR</span><b>${state.N}×${state.N}</b></div>
    `;
    spawnConfetti();
  } else {
    dom.resultOverlay.classList.add('result-defeat');
    dom.resultOverlay.classList.remove('result-victory');
    dom.resultTitle.textContent = 'GAME OVER';
    dom.resultStats.innerHTML = `
      <div class="stat-row"><span>GOLD COLLECTED</span><b>$${state.goldCollected}</b></div>
      <div class="stat-row"><span>FINAL HP</span><b>${state.hp}</b></div>
      <div class="stat-row"><span>MOVES</span><b>${state.moves}</b></div>
      <div class="stat-row"><span>SECTOR</span><b>${state.N}×${state.N}</b></div>
    `;
  }
  dom.btnExport.disabled = false;
  updateDpadState(true);
}

// ─── Reset Game ─────────────────────────────────────────────
function resetGame() {
  state.autoPlaying = false;
  state.N = parseInt(dom.gridSize.value);
  state.initialHP = parseInt(dom.initialHP.value);
  state.animSpeed = parseInt(dom.animSpeed.value);
  state.hardMode = dom.hardModeToggle.checked;
  state.grid = generateGrid(state.N);
  state.playerRow = 0;
  state.playerCol = 0;
  state.hp = state.initialHP;
  state.goldCollected = 0;
  state.moves = 0;
  state.gameStatus = 'idle';
  state.pathPlan = [];
  state.pathIndex = 0;
  state.recordedFrames = [];
  state.visited = new Set();
  if (state.hardMode) state.visited.add('0,0'); // start cell is visited

  dom.actionLog.innerHTML = '';
  logStartTime = Date.now();
  addLog('Game initialized. Use arrows or WASD to move.', 'log-move');

  dom.resultOverlay.classList.remove('active', 'result-victory', 'result-defeat');
  dom.warningBanner.classList.remove('active');
  dom.screenPulse.classList.remove('danger');
  dom.btnAuto.disabled = false;
  dom.btnReset.disabled = false;
  dom.btnExport.disabled = true;
  dom.btnRecord.textContent = 'Record';
  state.isRecording = false;
  dom.recordIndicator.classList.remove('active');
  updateDpadState(false);

  renderGrid();
  updateStats();
  updateSettingsDisplay();
}

// ─── Update Settings Display ────────────────────────────────
function updateSettingsDisplay() {
  dom.sizeValue.textContent = state.N;
  dom.hpValue.textContent = state.initialHP;
  dom.speedValue.textContent = state.animSpeed + 'ms';
  dom.gridSize.value = state.N;
  dom.initialHP.value = state.initialHP;
  dom.animSpeed.value = state.animSpeed;
  dom.hardModeToggle.checked = state.hardMode;
}

// ─── Recording Functions ────────────────────────────────────
let mediaRecorder = null;
let recordedChunks = [];
let recordStream = null;

function recordFrame() {
  if (!state.isRecording) return;
  // Capture grid as canvas frame
  captureFrameToCanvas();
}

function captureFrameToCanvas() {
  const canvas = dom.recordCanvas;

  // Set canvas size to match the full game view
  const scale = 2; // 2x for quality
  canvas.width = window.innerWidth * scale;
  canvas.height = window.innerHeight * scale;

  const ctx = canvas.getContext('2d');
  ctx.scale(scale, scale);

  // We'll use a simpler approach: store frame data as image
  // For actual MediaRecorder, we use the canvas stream
  if (recordStream && mediaRecorder && mediaRecorder.state === 'recording') {
    // Canvas stream is already feeding MediaRecorder
  }
}

async function startRecording() {
  if (state.isRecording) return;

  state.teamName = dom.teamNameInput.value.trim() || 'Team';

  const canvas = dom.recordCanvas;
  canvas.width = 1280;
  canvas.height = 720;

  try {
    recordStream = canvas.captureStream(30); // 30 fps
    mediaRecorder = new MediaRecorder(recordStream, { mimeType: 'video/webm;codecs=vp9' });

    recordedChunks = [];
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) recordedChunks.push(e.data);
    };

    mediaRecorder.onstop = () => {
      const blob = new Blob(recordedChunks, { type: 'video/webm' });
      const outcome = state.gameStatus === 'won' ? 'success' : 'unsuccessful';
      const filename = `${state.teamName}_${outcome}.webm`;
      downloadBlob(blob, filename);
      addLog(`Video exported: ${filename}`, 'log-success');
    };

    mediaRecorder.start();
    state.isRecording = true;
    state.recordStart = Date.now();
    dom.recordIndicator.classList.add('active');
    dom.btnRecord.textContent = 'Stop';
    dom.btnExport.disabled = true;
    addLog('Recording started.', 'log-move');

    // Start rendering frames to canvas
    renderToRecordCanvas();
  } catch (err) {
    addLog(`RECORDING FAILED: ${err.message}`, 'log-danger');
    console.error('Recording error:', err);
  }
}

function stopRecording() {
  if (!state.isRecording) return;

  state.isRecording = false;
  dom.recordIndicator.classList.remove('active');
  dom.btnRecord.textContent = 'Record';
  dom.btnExport.disabled = false;

  if (mediaRecorder && mediaRecorder.state === 'recording') {
    mediaRecorder.stop();
    addLog('Recording stopped.', 'log-move');
  }

  // Stop stream tracks
  if (recordStream) {
    recordStream.getTracks().forEach(t => t.stop());
    recordStream = null;
  }
}

function drawMiner(ctx, x, y, s, color) {
  const u = s / 14;
  ctx.fillStyle = color;
  ctx.fillRect(x + 4 * u, y + 1.5 * u, 6 * u, 2.5 * u);
  ctx.fillRect(x + 2.5 * u, y + 4 * u, 9 * u, 1.6 * u);
  ctx.fillRect(x + 4.5 * u, y + 5.6 * u, 5 * u, 3 * u);
  ctx.fillRect(x + 3.5 * u, y + 8.6 * u, 7 * u, 3.4 * u);
  ctx.fillRect(x + 3.5 * u, y + 12 * u, 2.4 * u, 1.8 * u);
  ctx.fillRect(x + 8.1 * u, y + 12 * u, 2.4 * u, 1.8 * u);
}

function drawLadder(ctx, x, y, s, color) {
  const u = s / 12;
  ctx.fillStyle = color;
  ctx.fillRect(x + 3.5 * u, y + 1.5 * u, 1.4 * u, 9 * u);
  ctx.fillRect(x + 7.1 * u, y + 1.5 * u, 1.4 * u, 9 * u);
  for (let k = 0; k < 3; k++) {
    ctx.fillRect(x + 3.5 * u, y + (2.8 + k * 2.6) * u, 5 * u, 1.1 * u);
  }
}

function renderToRecordCanvas() {
  if (!state.isRecording) return;

  const canvas = dom.recordCanvas;
  const ctx = canvas.getContext('2d');
  const W = canvas.width;
  const H = canvas.height;
  const n = state.N;

  const C = {
    bg: '#FCEBCB',
    panel: '#FFFFFF',
    ink: '#241C33',
    muted: '#7A6C93',
    gold: '#FFB300',
    goldInk: '#3A2400',
    rock: '#5B6BE8',
    rockInk: '#FFFFFF',
    empty: '#F3E2BE',
    emptyLine: '#CDBB92',
    exit: '#16C79A',
    exitInk: '#FFFFFF',
    player: '#FF4D6D',
    playerInk: '#FFFFFF',
    red: '#E63946',
  };

  ctx.fillStyle = C.bg;
  ctx.fillRect(0, 0, W, H);

  // Header band
  ctx.fillStyle = C.panel;
  ctx.fillRect(0, 0, W, 88);
  ctx.fillStyle = C.ink;
  ctx.fillRect(0, 88, W, 4);

  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = C.ink;
  ctx.font = '18px "Press Start 2P", monospace';
  ctx.fillText('GOLD MINE ESCAPE', 36, 44);
  ctx.fillStyle = C.muted;
  ctx.font = '14px "VT323", monospace';
  ctx.fillText(`TEAM ${state.teamName || 'ANON'}   SECTOR ${n}x${n}`, 36, 70);

  // Stat strip
  const stats = [
    ['GOLD', '$' + state.goldCollected],
    ['HP', state.hp + '/' + state.initialHP],
    ['MOVES', String(state.moves)],
    ['HARD MODE', state.hardMode ? 'ON' : 'OFF'],
  ];
  const boxW = Math.floor((W - 72 - 3 * 16) / 4);
  stats.forEach((pair, i) => {
    const bx = 36 + i * (boxW + 16);
    ctx.fillStyle = C.panel;
    ctx.fillRect(bx, 104, boxW, 64);
    ctx.strokeStyle = C.ink;
    ctx.lineWidth = 3;
    ctx.strokeRect(bx + 1.5, 105.5, boxW - 3, 61);
    ctx.fillStyle = C.muted;
    ctx.font = '9px "Press Start 2P", monospace';
    ctx.fillText(pair[0], bx + 16, 128);
    ctx.fillStyle = C.ink;
    ctx.font = '25px "VT323", monospace';
    ctx.fillText(pair[1], bx + 16, 156);
  });

  // Board geometry
  const gap = 5;
  const fpad = 14;
  const boardTop = 196;
  const footerH = 64;
  const maxBoard = Math.min(W - 220, H - boardTop - footerH - fpad * 2);
  const cellSize = Math.max(14, Math.floor((maxBoard - gap * (n - 1)) / n));
  const boardW = n * cellSize + gap * (n - 1);
  const gx = Math.round((W - boardW) / 2);
  const frame = boardW + fpad * 2;
  const gy = Math.round(boardTop + Math.max(0, (H - boardTop - footerH - frame) / 2));

  ctx.fillStyle = C.ink;
  ctx.fillRect(gx - fpad + 8, gy - fpad + 8, boardW + fpad * 2, boardW + fpad * 2);
  ctx.fillStyle = C.panel;
  ctx.fillRect(gx - fpad, gy - fpad, boardW + fpad * 2, boardW + fpad * 2);
  ctx.strokeStyle = C.ink;
  ctx.lineWidth = 3;
  ctx.strokeRect(gx - fpad + 1.5, gy - fpad + 1.5, boardW + fpad * 2 - 3, boardW + fpad * 2 - 3);

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const x = gx + c * (cellSize + gap);
      const y = gy + r * (cellSize + gap);
      const val = state.grid[r][c];
      const isPlayer = (r === state.playerRow && c === state.playerCol);
      const isExit = (r === n - 1 && c === n - 1);
      const isVisited = state.hardMode && state.visited.has(`${r},${c}`) && !isPlayer;

      let bg = C.empty;
      let border = C.emptyLine;
      let tone = C.ink;
      if (isPlayer) { bg = C.player; border = C.ink; }
      else if (isExit) { bg = C.exit; border = C.ink; }
      else if (val > 0) { bg = C.gold; border = C.goldInk; tone = C.goldInk; }
      else if (val < 0) { bg = C.rock; border = C.ink; tone = C.rockInk; }

      ctx.fillStyle = bg;
      ctx.fillRect(x, y, cellSize, cellSize);
      ctx.strokeStyle = border;
      ctx.lineWidth = 2;
      ctx.strokeRect(x + 1, y + 1, cellSize - 2, cellSize - 2);

      if (isPlayer) {
        drawMiner(ctx, x, y, cellSize, C.playerInk);
      } else if (isExit) {
        drawLadder(ctx, x, y, cellSize, C.exitInk);
      } else if (val !== 0) {
        ctx.fillStyle = tone;
        ctx.font = `${Math.round(cellSize * 0.44)}px "Press Start 2P", monospace`;
        ctx.textAlign = 'center';
        ctx.fillText((val > 0 ? '' : '-') + Math.abs(val), x + cellSize / 2, y + cellSize / 2 + cellSize * 0.15);
        ctx.textAlign = 'left';
      }

      if (isVisited) {
        ctx.fillStyle = 'rgba(36,28,51,0.45)';
        ctx.fillRect(x, y, cellSize, cellSize);
      }
    }
  }

  // Footer
  ctx.textAlign = 'left';
  ctx.fillStyle = C.muted;
  ctx.font = '10px "Press Start 2P", monospace';
  ctx.fillText(`POS ${state.playerRow},${state.playerCol}`, 36, H - 32);
  ctx.fillText(`REC ${Math.floor((Date.now() - state.recordStart) / 1000)}s`, W - 300, H - 32);

  ctx.fillStyle = C.red;
  ctx.fillRect(W - 116, H - 44, 12, 12);
  ctx.fillStyle = C.ink;
  ctx.textAlign = 'right';
  ctx.fillText('REC', W - 34, H - 32);

  if (state.isRecording) {
    requestAnimationFrame(renderToRecordCanvas);
  }
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ─── Toggle Recording ───────────────────────────────────────
async function toggleRecording() {
  if (state.isRecording) {
    stopRecording();
  } else {
    await startRecording();
  }
}

// ─── Export Video ───────────────────────────────────────────
function exportVideo() {
  if (recordedChunks.length === 0) {
    addLog('No recording data — record a game first.', 'log-warning');
    return;
  }
  const outcome = state.gameStatus === 'won' ? 'success' : 'unsuccessful';
  const teamName = state.teamName || 'Team';
  const blob = new Blob(recordedChunks, { type: 'video/webm' });
  downloadBlob(blob, `${teamName}_${outcome}.webm`);
  addLog(`Video exported: ${teamName}_${outcome}.webm`, 'log-success');
}

// ============================================================
// EVENT HANDLERS
// ============================================================

// Keyboard Controls
document.addEventListener('keydown', (e) => {
  if (state.autoPlaying) return;
  if (dom.settingsOverlay.classList.contains('active')) return;
  if (dom.resultOverlay.classList.contains('active')) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = (e.target.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

  const key = e.key.toLowerCase();
  if (!['arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'w', 'a', 's', 'd'].includes(key)) return;
  e.preventDefault();

  switch (key) {
    case 'arrowup': case 'w': movePlayer(-1, 0); break;
    case 'arrowdown': case 's': movePlayer(1, 0); break;
    case 'arrowleft': case 'a': movePlayer(0, -1); break;
    case 'arrowright': case 'd': movePlayer(0, 1); break;
  }
});

// D-Pad Buttons
$('#btnUp').addEventListener('click', () => movePlayer(-1, 0));
$('#btnDown').addEventListener('click', () => movePlayer(1, 0));
$('#btnLeft').addEventListener('click', () => movePlayer(0, -1));
$('#btnRight').addEventListener('click', () => movePlayer(0, 1));

// Action Buttons
$('#btnAuto').addEventListener('click', autoPlay);
$('#btnReset').addEventListener('click', resetGame);
$('#btnSettings').addEventListener('click', () => {
  dom.settingsOverlay.classList.add('active');
  updateSettingsDisplay();
});
$('#btnRecord').addEventListener('click', toggleRecording);
$('#btnExport').addEventListener('click', exportVideo);

// Settings Panel
$('#btnApply').addEventListener('click', () => {
  dom.settingsOverlay.classList.remove('active');
  resetGame();
});
$('#btnCancel').addEventListener('click', () => {
  dom.settingsOverlay.classList.remove('active');
  updateSettingsDisplay();
});

// Settings sliders live update
$('#gridSize').addEventListener('input', () => {
  dom.sizeValue.textContent = $('#gridSize').value;
});
$('#initialHP').addEventListener('input', () => {
  dom.hpValue.textContent = $('#initialHP').value;
});
$('#animSpeed').addEventListener('input', () => {
  dom.speedValue.textContent = $('#animSpeed').value + 'ms';
});

// Play Again
$('#btnPlayAgain').addEventListener('click', resetGame);

// Close overlays with Escape
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    dom.settingsOverlay.classList.remove('active');
  }
});

// ============================================================
// INITIALIZATION
// ============================================================
function init() {
  state.N = parseInt(dom.gridSize.value);
  state.initialHP = parseInt(dom.initialHP.value);
  state.animSpeed = parseInt(dom.animSpeed.value);
  state.hardMode = dom.hardModeToggle.checked;
  state.grid = generateGrid(state.N);
  state.playerRow = 0;
  state.playerCol = 0;
  state.hp = state.initialHP;
  state.goldCollected = 0;
  state.moves = 0;
  state.gameStatus = 'idle';
  state.visited = new Set();
  if (state.hardMode) state.visited.add('0,0'); // start cell is visited

  logStartTime = Date.now();
  dom.actionLog.innerHTML = '';
  const modeTag = state.hardMode ? ' [HARD MODE: no backtracking!]' : '';
  addLog('Welcome to Gold Mine Escape.' + modeTag, 'log-move');
  addLog('Use Arrow Keys / WASD / D-Pad to move.', 'log-move');
  if (state.hardMode) {
    addLog('HARD MODE ON — visited cells are sealed. Plan the route.', 'log-warning');
  }
  addLog('Descending costs HP. Rocks hurt. Gold heals.', 'log-warning');

  renderGrid();
  updateStats();
  updateSettingsDisplay();
}

// Start the game
init();

if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => renderGrid());
}

console.log('Gold Mine Escape — Ready.');
console.log('Controls: Arrow Keys / WASD / Click adjacent cells');
console.log('Rules: Reach bottom-right exit. Avoid death (HP < 3).');
