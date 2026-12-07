#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gold Mine Escape — Python 桌面版
基于 tkinter 的网格地牢爬行游戏
纯 Python 标准库，零外部依赖
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import random
import math
import time
from collections import deque

# ============================================================
# 颜色常量（与 HTML 版一致）
# ============================================================
COLORS = {
    'gold_primary': '#FFD700',
    'gold_dark': '#B8860B',
    'gold_light': '#FFEC8B',
    'cave_brown': '#8B4513',
    'cave_deep': '#3E2723',
    'cave_surface': '#5D3A1A',
    'rock_gray': '#78909C',
    'rock_dark': '#546E7A',
    'health_red': '#FF4444',
    'health_green': '#4CAF50',
    'health_yellow': '#FFC107',
    'diamond_cyan': '#00E5FF',
    'warning_orange': '#FF9800',
    'text_cream': '#FFF8E1',
    'panel_bg': '#3E2723',
    'grid_bg': '#4A2C0A',
    'cell_empty': '#6B4226',
    'cell_empty_dark': '#4A2C0A',
}


# ============================================================
# 游戏逻辑核心
# ============================================================
class GameState:
    """集中式游戏状态"""

    def __init__(self):
        self.N = 8
        self.initial_hp = 50
        self.anim_speed = 300  # ms
        self.grid = []
        self.player_row = 0
        self.player_col = 0
        self.hp = 50
        self.gold_collected = 0
        self.moves = 0
        self.game_status = 'idle'  # idle | playing | won | lost
        self.auto_playing = False
        self.path_plan = []
        self.team_name = 'Team'
        self.visited = set()     # cells already stepped on
        self.hard_mode = True    # visited cells become impassable

    def reset(self):
        self.grid = generate_grid(self.N)
        self.player_row = 0
        self.player_col = 0
        self.hp = self.initial_hp
        self.gold_collected = 0
        self.moves = 0
        self.game_status = 'idle'
        self.auto_playing = False
        self.path_plan = []
        self.visited = set()
        if self.hard_mode:
            self.visited.add((0, 0))  # start cell is visited


# ============================================================
# 网格生成
# ============================================================
GOLD_COUNT = 20
ROCK_COUNT = 20


def generate_grid(N):
    """生成 N×N 随机网格：固定 20 个黄金 (1~9) + 20 个障碍 (1~9)，保证起点终点连通"""
    available = []
    for r in range(N):
        for c in range(N):
            if not (r == 0 and c == 0) and not (r == N - 1 and c == N - 1):
                available.append((r, c))

    random.shuffle(available)
    gold_cells = available[:GOLD_COUNT]
    rock_cells = available[GOLD_COUNT:GOLD_COUNT + ROCK_COUNT]

    grid = [[0] * N for _ in range(N)]
    for r, c in gold_cells:
        grid[r][c] = random.randint(1, 9)      # 黄金：正数 1~9
    for r, c in rock_cells:
        grid[r][c] = -random.randint(1, 9)     # 障碍：存负数以区分类型，abs() 得障碍数字

    ensure_viable_path(grid, N)
    return grid


def ensure_viable_path(grid, N):
    """BFS 确保从起点到终点存在几何通路，若无则打通第一行+最右列"""
    queue = deque([(0, 0)])
    visited = {('0,0')}
    dirs = [(0, 1), (1, 0), (0, -1), (-1, 0)]

    while queue:
        r, c = queue.popleft()
        if r == N - 1 and c == N - 1:
            return  # 通路存在
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            key = f"{nr},{nc}"
            if 0 <= nr < N and 0 <= nc < N and key not in visited:
                visited.add(key)
                queue.append((nr, nc))

    # 无通路：沿第一行和最右列清除岩石
    for c in range(N):
        if grid[0][c] < 0:
            grid[0][c] = 0
    for r in range(N):
        if grid[r][N - 1] < 0:
            grid[r][N - 1] = 0


# ============================================================
# HP 消耗计算
# ============================================================
def calculate_hp_cost(from_row, to_row, cell_value):
    """计算移动到目标格子的 HP 变化（正数=扣血，负数=回血）
    
    规则（作业要求）：
    - 每下降 1 格，血条 -= 当前行数（出发行 from_row）
    - 清除障碍物时，血条 -= 障碍物数字
    - 每捡到一个黄金，血条 += 黄金的一半
    """
    cost = 0
    # 下行惩罚 = 当前行数（出发行）
    if to_row > from_row:
        cost += from_row
    # 障碍伤害
    if cell_value < 0:
        cost += abs(cell_value)
    # 金矿治疗（负值 → hp -= cost 即回血）
    if cell_value > 0:
        cost -= cell_value // 2
    return cost


# ============================================================
# DFS 回溯搜索：保障 HP ≥ 3 前提下最大化收集黄金总价值
# ============================================================
import time as _time

AUTO_SEARCH_SECONDS = 5.0


def _build_gold_tables(gold_values):
    """把每个 16 格分块的所有子集黄金和预计算成表，便于 O(1) 求可达黄金。"""
    n_chunks = (len(gold_values) + 15) // 16
    tables = []
    for ch in range(n_chunks):
        base = ch * 16
        vals = [gold_values[base + k] if base + k < len(gold_values) else 0
                for k in range(16)]
        tab = [0] * (1 << 16)
        for s in range(1, 1 << 16):
            lb = s & -s
            tab[s] = tab[s ^ lb] + vals[lb.bit_length() - 1]
        tables.append(tab)
    return tables


def find_optimal_path(state, time_limit=AUTO_SEARCH_SECONDS):
    """搜索"全程 HP ≥ 3 且不回头"前提下黄金最多的路径。

    返回 (path, gold, final_hp, proven)：
    - path 为 [(r, c), ...]，无可行解时为 None
    - proven=True 表示搜索已穷尽，结果一定是全局最优；
      proven=False 表示达到时间上限，返回的是目前找到的最好路径（近似）。

    剪枝（均为可采纳上界，不会误删最优解）：
    - 终点可达性剪枝：若从当前格已无法（在不回头的约束下）走到终点，直接放弃。
    - 可达黄金剪枝：当前黄金 + 未访问区域里实际可达的黄金 ≤ 已知最优 → 放弃。
    - HP 剪枝：走完一步后 HP < 3 → 放弃该分支。
    """
    N = state.N
    grid = state.grid
    M = N * N
    goal_r, goal_c = N - 1, N - 1
    goal_idx = goal_r * N + goal_c
    start_idx = state.player_row * N + state.player_col
    hard_mode = state.hard_mode

    gold_values = [max(0, grid[r][c]) for r in range(N) for c in range(N)]
    gold_tables = _build_gold_tables(gold_values)

    # 每个格子的四邻接位掩码
    adj = [0] * M
    for r in range(N):
        for c in range(N):
            i = r * N + c
            mask = 0
            if r > 0:
                mask |= 1 << (i - N)
            if r + 1 < N:
                mask |= 1 << (i + N)
            if c > 0:
                mask |= 1 << (i - 1)
            if c + 1 < N:
                mask |= 1 << (i + 1)
            adj[i] = mask

    # Hard Mode 下已走过的格子不可再进入
    base_blocked = 0
    if hard_mode:
        for (r, c) in state.visited:
            base_blocked |= 1 << (r * N + c)

    def gold_sum(mask):
        total = 0
        for ch, tab in enumerate(gold_tables):
            total += tab[(mask >> (ch * 16)) & 0xFFFF]
        return total

    def reach_mask(cur, blocked):
        """当前格出发、穿过未封锁格子能到达的区域（位掩码）。"""
        frontier = adj[cur] & ~blocked
        reached = 0
        while frontier:
            reached |= frontier
            nxt = 0
            f = frontier
            while f:
                lb = f & -f
                nxt |= adj[lb.bit_length() - 1]
                f ^= lb
            frontier = nxt & ~blocked & ~reached
        return reached

    best = {'gold': -1, 'path': None, 'hp': 0}
    timed_out = False
    start_time = _time.perf_counter()

    if start_idx == goal_idx:
        return [], 0, state.hp, True

    if start_idx != goal_idx:
        def dfs(cur, visited_mask, hp, gold, path):
            nonlocal timed_out
            if _time.perf_counter() - start_time > time_limit:
                timed_out = True
                return

            if cur == goal_idx:
                if gold > best['gold']:
                    best['gold'] = gold
                    best['path'] = list(path)
                    best['hp'] = hp
                return

            blocked = visited_mask | base_blocked
            reached = reach_mask(cur, blocked)
            # 终点或未来黄金都已不可达 → 这条分支没用
            if not ((reached >> goal_idx) & 1):
                return
            if best['path'] is not None and gold + gold_sum(reached) <= best['gold']:
                return

            r, c = divmod(cur, N)
            candidates = []
            nb = adj[cur] & ~blocked
            while nb:
                lb = nb & -nb
                j = lb.bit_length() - 1
                nb ^= lb
                nr, nc = divmod(j, N)
                cell_val = grid[nr][nc]
                new_hp = hp - calculate_hp_cost(r, nr, cell_val)
                if new_hp < 3:
                    continue
                score = (cell_val * 5 if cell_val > 0 else -abs(cell_val))
                score -= (abs(goal_r - nr) + abs(goal_c - nc)) * 0.1
                candidates.append((score, j, nr, nc, cell_val, new_hp))

            candidates.sort(key=lambda x: x[0], reverse=True)
            for _score, j, nr, nc, cell_val, new_hp in candidates:
                path.append((nr, nc))
                dfs(j, visited_mask | (1 << j), new_hp,
                    gold + (cell_val if cell_val > 0 else 0), path)
                path.pop()
                if timed_out:
                    return

        dfs(start_idx, 1 << start_idx, state.hp, 0, [])

    if best['path'] is None:
        return None, 0, 0, not timed_out
    return best['path'], best['gold'], best['hp'], not timed_out


def find_safe_path(state):
    """在所有安全路径中找一条（HP ≥ 3 全程），按黄金最大优先。返回 [(r,c), ...] 或 None"""
    path, _gold, _hp, _proven = find_optimal_path(state)
    return path


def is_path_viable(state, path):
    """模拟走完路径，检查 HP 是否始终 >= 3"""
    sim_hp = state.hp
    sim_row = state.player_row
    sim_grid = [row[:] for row in state.grid]

    for r, c in path:
        val = sim_grid[r][c]
        cost = calculate_hp_cost(sim_row, r, val)
        sim_hp -= cost
        if sim_hp < 3:
            return False
        sim_grid[r][c] = 0
        sim_row = r
    return True


# ============================================================
# tkinter GUI
# ============================================================
class GoldMineApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gold Mine Escape — 黄金矿工大逃亡")
        self.root.configure(bg=COLORS['cave_deep'])
        self.root.minsize(900, 650)

        self.state = GameState()
        self.cell_size = 64
        self._auto_stop = False  # 中断自动播放标志
        self._log_lines = []

        self._build_ui()
        self._new_game()

    # ─── UI 构建 ──────────────────────────────────────────

    def _build_ui(self):
        # 顶部标题
        title_frame = tk.Frame(self.root, bg=COLORS['cave_deep'])
        title_frame.pack(pady=(10, 4))

        tk.Label(
            title_frame, text="Gold Mine Escape",
            font=('Segoe UI', 24, 'bold'), fg=COLORS['gold_primary'],
            bg=COLORS['cave_deep']
        ).pack()

        tk.Label(
            title_frame, text="NAVIGATE THE DEPTHS. CLAIM THE GOLD. SURVIVE.",
            font=('Segoe UI', 8), fg='#B8A080',
            bg=COLORS['cave_deep']
        ).pack()

        # 状态栏
        self._build_status_bar()

        # 主区域：网格 + 侧面板
        main_frame = tk.Frame(self.root, bg=COLORS['cave_deep'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=8)

        # 左侧：游戏网格
        self._build_grid_panel(main_frame)

        # 右侧：侧面板
        self._build_side_panel(main_frame)

        # 警告标签
        self.warning_label = tk.Label(
            self.root, text='⚠️ DANGER! HP CRITICAL!',
            font=('Segoe UI', 14, 'bold'), fg='white', bg=COLORS['health_red']
        )

        # 底部状态
        self.status_label = tk.Label(
            self.root, text='使用方向键/WASD 移动 | 点击相邻格子 | Auto Play 自动寻路',
            font=('Segoe UI', 9), fg='#9E8A7A', bg=COLORS['cave_deep']
        )
        self.status_label.pack(pady=(0, 8))

        # 键盘绑定
        self.root.bind('<Up>', lambda e: self._move(-1, 0))
        self.root.bind('<Down>', lambda e: self._move(1, 0))
        self.root.bind('<Left>', lambda e: self._move(0, -1))
        self.root.bind('<Right>', lambda e: self._move(0, 1))
        self.root.bind('<w>', lambda e: self._move(-1, 0))
        self.root.bind('<s>', lambda e: self._move(1, 0))
        self.root.bind('<a>', lambda e: self._move(0, -1))
        self.root.bind('<d>', lambda e: self._move(0, 1))

    def _build_status_bar(self):
        bar = tk.Frame(self.root, bg=COLORS['panel_bg'], bd=1,
                       relief=tk.RIDGE, highlightbackground=COLORS['gold_dark'],
                       highlightthickness=1)
        bar.pack(fill=tk.X, padx=16, pady=4, ipady=6)

        # 金币
        left = tk.Frame(bar, bg=COLORS['panel_bg'])
        left.pack(side=tk.LEFT, padx=20)
        self.gold_var = tk.StringVar(value='💰 GOLD: $0')
        tk.Label(left, textvariable=self.gold_var,
                 font=('Segoe UI', 14, 'bold'), fg=COLORS['gold_primary'],
                 bg=COLORS['panel_bg']).pack()

        # HP
        center = tk.Frame(bar, bg=COLORS['panel_bg'])
        center.pack(side=tk.LEFT, expand=True)
        hp_frame = tk.Frame(center, bg=COLORS['panel_bg'])
        hp_frame.pack()
        self.hp_var = tk.StringVar(value='❤️ 50 / 50')
        tk.Label(hp_frame, textvariable=self.hp_var,
                 font=('Segoe UI', 12, 'bold'), fg=COLORS['health_green'],
                 bg=COLORS['panel_bg']).pack(side=tk.LEFT, padx=4)
        self.hp_canvas = tk.Canvas(hp_frame, width=140, height=14,
                                   bg='#1A0A00', highlightthickness=0)
        self.hp_canvas.pack(side=tk.LEFT, padx=4)
        self._hp_bar_rect = self.hp_canvas.create_rectangle(
            0, 0, 140, 14, fill=COLORS['health_green'], outline='')

        # 移动次数 & 位置
        right = tk.Frame(bar, bg=COLORS['panel_bg'])
        right.pack(side=tk.RIGHT, padx=20)
        self.moves_var = tk.StringVar(value='👣 Moves: 0')
        tk.Label(right, textvariable=self.moves_var,
                 font=('Courier New', 11), fg='#B8A080',
                 bg=COLORS['panel_bg']).pack()
        self.pos_var = tk.StringVar(value='Pos: (0, 0)')
        tk.Label(right, textvariable=self.pos_var,
                 font=('Segoe UI', 9), fg='#9E8A7A',
                 bg=COLORS['panel_bg']).pack()

    def _build_grid_panel(self, parent):
        grid_frame = tk.Frame(parent, bg=COLORS['panel_bg'], bd=2,
                              relief=tk.RIDGE, highlightbackground=COLORS['gold_dark'],
                              highlightthickness=1)
        grid_frame.pack(side=tk.LEFT, padx=(0, 12))

        self.grid_canvas = tk.Canvas(
            grid_frame, bg=COLORS['grid_bg'],
            highlightthickness=0, cursor='hand2'
        )
        self.grid_canvas.pack(padx=10, pady=10)
        self.grid_canvas.bind('<Button-1>', self._on_canvas_click)

    def _build_side_panel(self, parent):
        side = tk.Frame(parent, bg=COLORS['cave_deep'])
        side.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 动作日志
        log_frame = tk.LabelFrame(
            side, text='📜 Action Log', fg=COLORS['gold_dark'],
            bg=COLORS['panel_bg'], font=('Segoe UI', 9, 'bold'),
            padx=6, pady=6
        )
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.log_text = tk.Text(
            log_frame, height=10, width=35, bg='#2A1A10', fg=COLORS['text_cream'],
            font=('Courier New', 9), wrap=tk.WORD, state=tk.DISABLED,
            relief=tk.FLAT, borderwidth=0
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        # 配置 tag 颜色
        self.log_text.tag_configure('gold', foreground=COLORS['gold_primary'])
        self.log_text.tag_configure('rock', foreground='#FF5252')
        self.log_text.tag_configure('move', foreground='#B8A080')
        self.log_text.tag_configure('warn', foreground=COLORS['warning_orange'])
        self.log_text.tag_configure('good', foreground=COLORS['health_green'])
        self.log_text.tag_configure('bad', foreground=COLORS['health_red'])

        scrollbar = tk.Scrollbar(log_frame, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        # D-Pad 方向键
        dpad_frame = tk.LabelFrame(
            side, text='🎮 Controls', fg=COLORS['gold_dark'],
            bg=COLORS['panel_bg'], font=('Segoe UI', 9, 'bold'),
            padx=6, pady=6
        )
        dpad_frame.pack(fill=tk.X, pady=(0, 8))

        dpad = tk.Frame(dpad_frame, bg=COLORS['panel_bg'])
        dpad.pack()

        btn_style = {'font': ('Segoe UI', 16), 'width': 3, 'height': 1}

        tk.Button(dpad, text='⬆', command=lambda: self._move(-1, 0),
                  **btn_style, bg=COLORS['cave_brown'], fg='white',
                  activebackground=COLORS['gold_dark']).grid(row=0, column=1, padx=2, pady=2)
        tk.Button(dpad, text='⬅', command=lambda: self._move(0, -1),
                  **btn_style, bg=COLORS['cave_brown'], fg='white',
                  activebackground=COLORS['gold_dark']).grid(row=1, column=0, padx=2, pady=2)
        tk.Button(dpad, text='➡', command=lambda: self._move(0, 1),
                  **btn_style, bg=COLORS['cave_brown'], fg='white',
                  activebackground=COLORS['gold_dark']).grid(row=1, column=2, padx=2, pady=2)
        tk.Button(dpad, text='⬇', command=lambda: self._move(1, 0),
                  **btn_style, bg=COLORS['cave_brown'], fg='white',
                  activebackground=COLORS['gold_dark']).grid(row=2, column=1, padx=2, pady=2)

        # 操作按钮
        action_frame = tk.LabelFrame(
            side, text='⚡ Actions', fg=COLORS['gold_dark'],
            bg=COLORS['panel_bg'], font=('Segoe UI', 9, 'bold'),
            padx=6, pady=6
        )
        action_frame.pack(fill=tk.X)

        btn_w = 14
        self.auto_btn = tk.Button(
            action_frame, text='🤖 Auto Play', width=btn_w,
            command=self._auto_play, bg=COLORS['gold_primary'],
            fg=COLORS['cave_deep'], font=('Segoe UI', 10, 'bold'),
            activebackground=COLORS['gold_light']
        )
        self.auto_btn.pack(pady=3)

        self.reset_btn = tk.Button(
            action_frame, text='🔄 Reset', width=btn_w,
            command=self._new_game, bg=COLORS['rock_gray'],
            fg='white', font=('Segoe UI', 10, 'bold'),
            activebackground=COLORS['rock_dark']
        )
        self.reset_btn.pack(pady=3)

        tk.Button(
            action_frame, text='⚙️ Settings', width=btn_w,
            command=self._open_settings, bg=COLORS['cave_surface'],
            fg=COLORS['text_cream'], font=('Segoe UI', 10, 'bold'),
            activebackground=COLORS['cave_brown']
        ).pack(pady=3)

    # ─── 日志 ─────────────────────────────────────────────

    def _log(self, msg, tag='move'):
        self._log_lines.append((msg, tag))
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg + '\n', tag)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    # ─── 网格渲染 ─────────────────────────────────────────

    def _render_grid(self):
        self.grid_canvas.delete('all')
        N = self.state.N
        cs = self.cell_size
        gap = 5
        total = N * cs + (N + 1) * gap
        self.grid_canvas.configure(width=total, height=total)

        path_set = set()
        if self.state.path_plan:
            path_set = {f"{r},{c}" for r, c in self.state.path_plan}

        for r in range(N):
            for c in range(N):
                x = gap + c * (cs + gap)
                y = gap + r * (cs + gap)
                val = self.state.grid[r][c]
                is_player = (r == self.state.player_row and c == self.state.player_col)
                is_exit = (r == N - 1 and c == N - 1)
                on_path = f"{r},{c}" in path_set

                # 背景色
                if is_player:
                    fill = COLORS['health_green']
                    outline = '#2E7D32'
                    ow = 3
                elif is_exit:
                    fill = COLORS['diamond_cyan']
                    outline = '#0097A7'
                    ow = 2
                elif val > 0:
                    fill = COLORS['gold_primary']
                    outline = COLORS['gold_dark']
                    ow = 1
                elif val < 0:
                    fill = COLORS['rock_gray']
                    outline = COLORS['rock_dark']
                    ow = 1
                else:
                    fill = COLORS['cell_empty']
                    outline = COLORS['cell_empty_dark']
                    ow = 1

                if on_path and not is_player and not is_exit:
                    outline = COLORS['gold_primary']
                    ow = 2

                # 绘制圆角矩形（用普通矩形近似）
                self.grid_canvas.create_rectangle(
                    x, y, x + cs, y + cs,
                    fill=fill, outline=outline, width=ow
                )

                # 文字
                if is_exit:
                    text = '🚪'
                elif val > 0:
                    text = str(val)
                elif val < 0:
                    text = str(val)
                elif is_player:
                    text = '⛏️'
                else:
                    text = ''

                if text:
                    self.grid_canvas.create_text(
                        x + cs / 2, y + cs / 2,
                        text=text,
                        font=('Segoe UI', 12, 'bold'),
                        fill=COLORS['cave_deep'] if val > 0 else 'white'
                    )

                # 起点标记
                if r == 0 and c == 0 and not is_player:
                    self.grid_canvas.create_text(
                        x + 12, y + 8,
                        text='🚪', font=('Segoe UI', 9), anchor=tk.NW
                    )

                # 已走过标记（hard mode）
                if (self.state.hard_mode and (r, c) in self.state.visited
                        and not is_player):
                    # 半透明暗色覆盖
                    self.grid_canvas.create_rectangle(
                        x, y, x + cs, y + cs,
                        fill='', outline='', stipple='gray25'
                    )
                    # 覆盖层
                    self.grid_canvas.create_rectangle(
                        x, y, x + cs, y + cs,
                        fill='#000000', outline='', stipple='gray50'
                    )
                    self.grid_canvas.create_text(
                        x + cs / 2, y + cs / 2,
                        text='🔒', font=('Segoe UI', 11)
                    )

    def _on_canvas_click(self, event):
        if self.state.auto_playing:
            return
        N = self.state.N
        cs = self.cell_size
        gap = 5
        total_offset = gap
        col = (event.x - total_offset) // (cs + gap)
        row = (event.y - total_offset) // (cs + gap)

        if 0 <= row < N and 0 <= col < N:
            dr = row - self.state.player_row
            dc = col - self.state.player_col
            if abs(dr) + abs(dc) == 1:
                self._move(dr, dc)

    # ─── 更新状态显示 ─────────────────────────────────────

    def _update_stats(self):
        s = self.state
        self.gold_var.set(f'💰 GOLD: ${s.gold_collected}')
        self.hp_var.set(f'❤️ {s.hp} / {s.initial_hp}')
        self.moves_var.set(f'👣 Moves: {s.moves}')
        self.pos_var.set(f'Pos: ({s.player_row}, {s.player_col})')

        # HP 条
        ratio = max(0, s.hp / s.initial_hp)
        bar_w = int(140 * ratio)
        self.hp_canvas.coords(self._hp_bar_rect, 0, 0, bar_w, 14)
        if s.hp < 10:
            self.hp_canvas.itemconfig(self._hp_bar_rect, fill=COLORS['health_red'])
        elif s.hp < s.initial_hp * 0.3:
            self.hp_canvas.itemconfig(self._hp_bar_rect, fill=COLORS['health_yellow'])
        else:
            self.hp_canvas.itemconfig(self._hp_bar_rect, fill=COLORS['health_green'])

        # 警告横幅
        if s.hp < 10 and s.game_status == 'playing':
            self.warning_label.pack(before=self.status_label, fill=tk.X)
        else:
            self.warning_label.pack_forget()

    # ─── 移动逻辑 ─────────────────────────────────────────

    def _is_player_trapped(self):
        """Hard mode: check if all 4 neighbors are visited or out of bounds"""
        s = self.state
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = s.player_row + dr, s.player_col + dc
            if nr < 0 or nr >= s.N or nc < 0 or nc >= s.N:
                continue
            if (nr, nc) not in s.visited:
                return False  # found an unvisited neighbor
        return True  # all neighbors visited or out of bounds

    def _move(self, dr, dc):
        s = self.state
        if s.auto_playing:
            return
        if s.game_status not in ('idle', 'playing'):
            return

        nr, nc = s.player_row + dr, s.player_col + dc
        if not (0 <= nr < s.N and 0 <= nc < s.N):
            self._log('⚠ 不能移动到网格外！', 'warn')
            return

        self._execute_move(nr, nc)

    def _execute_move(self, nr, nc):
        s = self.state

        # Hard mode: cannot step on visited cells
        if s.hard_mode and (nr, nc) in s.visited:
            self._log('🔒 Cannot go back! This cell has already been stepped on.', 'warn')
            return False

        cell_val = s.grid[nr][nc]

        if s.game_status == 'idle':
            s.game_status = 'playing'

        old_hp = s.hp
        hp_cost = calculate_hp_cost(s.player_row, nr, cell_val)
        s.hp -= hp_cost

        # 方向名
        if nr > s.player_row:
            dname = 'down'
        elif nr < s.player_row:
            dname = 'up'
        elif nc > s.player_col:
            dname = 'right'
        else:
            dname = 'left'

        # 处理格子内容
        if cell_val > 0:
            s.gold_collected += cell_val
            # HP 恢复已在 calculate_hp_cost 中处理（负 cost）
            self._log(f'Moved {dname} | 💰 +${cell_val} gold | HP {old_hp} → {s.hp}', 'gold')
        elif cell_val < 0:
            dmg = abs(cell_val)
            self._log(f'Moved {dname} | 🪨 Rock destroyed (-{dmg} HP) | HP {old_hp} → {s.hp}', 'rock')
        else:
            if nr > s.player_row:
                self._log(f'Moved {dname} | Descend penalty (-{s.player_row} HP) | HP {old_hp} → {s.hp}', 'move')
            else:
                self._log(f'Moved {dname} | HP {old_hp} → {s.hp}', 'move')

        # 清除格子
        s.grid[nr][nc] = 0
        old_row = s.player_row
        s.player_row = nr
        s.player_col = nc
        s.moves += 1

        # 标记为已走过（hard mode）
        if s.hard_mode:
            s.visited.add((nr, nc))
            self._log(f'🔒 Cell ({nr},{nc}) is now blocked.', 'move')

        # 胜利判定（必须先于困死判定：到达出口即使无路可走也算成功）
        if s.player_row == s.N - 1 and s.player_col == s.N - 1:
            s.game_status = 'won'
            self._log(f'🎉 EXIT REACHED! Gold: ${s.gold_collected}, HP: {s.hp}, Moves: {s.moves}', 'good')
            self._render_grid()
            self._update_stats()
            self._show_result('won')
            return

        # 困死判定（hard mode）
        if s.hard_mode and s.game_status == 'playing':
            if self._is_player_trapped():
                s.game_status = 'lost'
                self._log('💀 TRAPPED! No unvisited cells to move to!', 'bad')
                self._render_grid()
                self._update_stats()
                self._show_result('lost')
                return True

        # 死亡判定
        if s.hp < 3:
            s.game_status = 'lost'
            self._log(f'💀 GAME OVER! HP dropped below 3!', 'bad')
            self._render_grid()
            self._update_stats()
            self._show_result('lost')
            return

        if s.hp < 10:
            self._log(f'⚠️ WARNING: HP critically low! ({s.hp})', 'warn')

        self._render_grid()
        self._update_stats()

    # ─── 自动播放 ─────────────────────────────────────────

    def _auto_play(self):
        s = self.state
        if s.auto_playing:
            return
        if s.game_status in ('won', 'lost'):
            return

        path, opt_gold, opt_hp, proven = find_optimal_path(s)
        if not path:
            self._log('❌ 找不到安全路径（HP 全程 ≥ 3）！', 'bad')
            return

        s.auto_playing = True
        s.game_status = 'playing'
        self._auto_stop = False
        self.auto_btn.configure(state=tk.DISABLED, text='🤖 Running...')
        self.reset_btn.configure(state=tk.DISABLED)

        tag = '最优' if proven else '近似最优'
        self._log(f'🤖 {tag}路径 — {len(path)} 步 | 预期黄金: {opt_gold} | 剩余HP: {opt_hp}', 'move')
        self._auto_step(path, 0)

    def _auto_step(self, path, idx):
        if self._auto_stop or idx >= len(path):
            self._finish_auto()
            return

        s = self.state
        if s.game_status in ('won', 'lost'):
            self._finish_auto()
            return

        # 更新路径显示
        s.path_plan = path[idx:]
        self._render_grid()

        nr, nc = path[idx]
        self.root.after(s.anim_speed, lambda: self._do_auto_move(path, idx, nr, nc))

    def _do_auto_move(self, path, idx, nr, nc):
        self._execute_move(nr, nc)
        self.root.after(50, lambda: self._auto_step(path, idx + 1))

    def _finish_auto(self):
        s = self.state
        s.auto_playing = False
        s.path_plan = []
        self.auto_btn.configure(state=tk.NORMAL, text='🤖 Auto Play')
        self.reset_btn.configure(state=tk.NORMAL)
        self._render_grid()

    # ─── 结果显示 ─────────────────────────────────────────

    def _show_result(self, result):
        s = self.state
        if result == 'won':
            title = '🏆 SUCCESS!'
            msg = (f'金币: ${s.gold_collected}\n'
                   f'剩余 HP: {s.hp}\n'
                   f'移动次数: {s.moves}\n'
                   f'网格: {s.N}×{s.N}')
        else:
            title = '💀 GAME OVER'
            msg = (f'金币: ${s.gold_collected}\n'
                   f'最终 HP: {s.hp}\n'
                   f'移动次数: {s.moves}\n'
                   f'网格: {s.N}×{s.N}')

        ans = messagebox.askquestion(title, msg + '\n\n重新开始？')
        if ans == 'yes':
            self._new_game()

    # ─── 新游戏 ───────────────────────────────────────────

    def _new_game(self):
        self._auto_stop = True
        s = self.state
        s.reset()
        self._log_lines.clear()
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete('1.0', tk.END)
        self.log_text.configure(state=tk.DISABLED)

        mode_tag = ' [HARD MODE: no backtracking!]' if s.hard_mode else ''
        self._log('🏔️ Welcome to Gold Mine Escape!' + mode_tag, 'move')
        self._log('Use Arrow Keys / WASD / D-Pad / Click cells.', 'move')
        if s.hard_mode:
            self._log('⚠️ Hard Mode ON: visited cells are BLOCKED — plan wisely!', 'warn')
        self._log('Beware: descending costs HP, rocks damage, gold heals!', 'warn')

        self.auto_btn.configure(state=tk.NORMAL, text='🤖 Auto Play')
        self.reset_btn.configure(state=tk.NORMAL)
        self.warning_label.pack_forget()
        self._render_grid()
        self._update_stats()

    # ─── 设置面板 ─────────────────────────────────────────

    def _open_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title('⚙️ Settings')
        dialog.configure(bg=COLORS['cave_deep'])
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        frame = tk.Frame(dialog, bg=COLORS['panel_bg'], padx=24, pady=20)
        frame.pack(padx=4, pady=4)

        tk.Label(frame, text='⚙️ Game Settings', font=('Segoe UI', 14, 'bold'),
                 fg=COLORS['gold_primary'], bg=COLORS['panel_bg']).pack(pady=(0, 16))

        # 网格大小
        tk.Label(frame, text='Grid Size (N)', font=('Segoe UI', 9),
                 fg='#B8A080', bg=COLORS['panel_bg']).pack(anchor=tk.W)
        size_var = tk.IntVar(value=self.state.N)
        size_scale = tk.Scale(frame, from_=4, to=12, orient=tk.HORIZONTAL,
                              variable=size_var, bg=COLORS['panel_bg'],
                              fg='white', highlightbackground=COLORS['panel_bg'],
                              length=300, resolution=1)
        size_scale.pack(fill=tk.X, pady=(0, 12))

        # 初始 HP
        tk.Label(frame, text='Initial HP', font=('Segoe UI', 9),
                 fg='#B8A080', bg=COLORS['panel_bg']).pack(anchor=tk.W)
        hp_var = tk.IntVar(value=self.state.initial_hp)
        hp_scale = tk.Scale(frame, from_=10, to=100, orient=tk.HORIZONTAL,
                            variable=hp_var, bg=COLORS['panel_bg'],
                            fg='white', highlightbackground=COLORS['panel_bg'],
                            length=300, resolution=5)
        hp_scale.pack(fill=tk.X, pady=(0, 12))

        # 动画速度
        tk.Label(frame, text='Animation Speed (ms)', font=('Segoe UI', 9),
                 fg='#B8A080', bg=COLORS['panel_bg']).pack(anchor=tk.W)
        spd_var = tk.IntVar(value=self.state.anim_speed)
        spd_scale = tk.Scale(frame, from_=100, to=1000, orient=tk.HORIZONTAL,
                             variable=spd_var, bg=COLORS['panel_bg'],
                             fg='white', highlightbackground=COLORS['panel_bg'],
                             length=300, resolution=50)
        spd_scale.pack(fill=tk.X, pady=(0, 8))

        # Hard mode checkbox
        hard_var = tk.BooleanVar(value=self.state.hard_mode)
        hard_cb = tk.Checkbutton(
            frame, text='🔒 Hard Mode: visited cells become impassable',
            variable=hard_var, bg=COLORS['panel_bg'],
            fg=COLORS['warning_orange'], font=('Segoe UI', 9, 'bold'),
            selectcolor=COLORS['cave_deep'],
            activebackground=COLORS['panel_bg'],
            activeforeground=COLORS['warning_orange']
        )
        hard_cb.pack(anchor=tk.W, pady=(0, 16))

        # 按钮
        btn_frame = tk.Frame(frame, bg=COLORS['panel_bg'])
        btn_frame.pack()

        tk.Button(btn_frame, text='✅ Apply & Restart',
                  command=lambda: self._apply_settings(
                      dialog, size_var.get(), hp_var.get(),
                      spd_var.get(), hard_var.get()),
                  bg=COLORS['gold_primary'], fg=COLORS['cave_deep'],
                  font=('Segoe UI', 10, 'bold'), padx=16, pady=4,
                  activebackground=COLORS['gold_light']).pack(side=tk.LEFT, padx=6)

        tk.Button(btn_frame, text='❌ Cancel', command=dialog.destroy,
                  bg=COLORS['rock_gray'], fg='white',
                  font=('Segoe UI', 10, 'bold'), padx=16, pady=4,
                  activebackground=COLORS['rock_dark']).pack(side=tk.LEFT, padx=6)

        # 居中对话框
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f'+{x}+{y}')

    def _apply_settings(self, dialog, new_n, new_hp, new_speed, new_hard):
        self.state.N = new_n
        self.state.initial_hp = new_hp
        self.state.anim_speed = new_speed
        self.state.hard_mode = new_hard
        dialog.destroy()
        self._new_game()
        # 动态调整格子大小
        if new_n >= 10:
            self.cell_size = 50
        elif new_n >= 8:
            self.cell_size = 64
        else:
            self.cell_size = 72


# ============================================================
# 入口
# ============================================================
def main():
    root = tk.Tk()
    # 尝试设置窗口图标（忽略错误）
    try:
        root.iconbitmap(default='')
    except Exception:
        pass
    app = GoldMineApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
