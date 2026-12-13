import json
import os
import random
import sys
import time

if os.name == "nt":
    import msvcrt

WIDTH = 58
HEIGHT = 23
FPS = 18
FRAME_DT = 1.0 / FPS
HIGH_SCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shooter_highscore.json")

# ANSI color codes
RESET = "\033[0m"
DIM = "\033[90m"
BOLD = "\033[1m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
WHITE = "\033[97m"


def enable_ansi():
    if os.name == "nt":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass


def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, "r", encoding="utf-8") as f:
            return int(json.load(f).get("high_score", 0))
    except Exception:
        return 0


def save_high_score(score):
    try:
        with open(HIGH_SCORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"high_score": int(score)}, f)
    except Exception:
        pass


def read_keys_nt():
    keys = []
    if os.name != "nt":
        return keys
    while msvcrt.kbhit():
        ch = msvcrt.getch()
        if ch in (b"\x00", b"\xe0"):
            if msvcrt.kbhit():
                ch2 = msvcrt.getch()
                arrow_map = {b"H": "w", b"P": "s", b"K": "a", b"M": "d"}
                if ch2 in arrow_map:
                    keys.append(arrow_map[ch2])
        else:
            try:
                keys.append(ch.decode("utf-8", errors="ignore").lower())
            except Exception:
                pass
    return keys


class SpaceShooterCLI:
    def __init__(self):
        self.high_score = load_high_score()
        self.state = "TITLE"  # TITLE, PLAYING, PAUSED, GAME_OVER
        self.stars = [
            [random.randint(1, WIDTH - 2), random.randint(1, HEIGHT - 2), random.choice([".", ".", "`"])]
            for _ in range(38)
        ]
        self.reset()

    def reset(self):
        self.px = WIDTH // 2
        self.py = HEIGHT - 3
        self.hp = 4
        self.max_hp = 5
        self.shield = 0
        self.bombs = 2
        self.invuln = 0
        self.weapon_level = 1
        self.weapon_timer = 0
        self.shoot_cd = 0
        self.tick = 0
        self.flash_timer = 0
        self.flash_color = WHITE

        self.score = 0
        self.combo = 1
        self.combo_timer = 0
        self.wave = 1
        self.wave_kills = 0
        self.wave_target = 10
        self.spawn_cd = 10
        self.banner = ""
        self.banner_timer = 0

        self.bullets = []        # [x, y, vx, vy, char, color]
        self.enemy_bullets = []  # [x, y, vx, vy, char]
        self.enemies = []        # dict
        self.powerups = []       # [x, y, type]
        self.explosions = []     # [x, y, timer]
        self.boss = None

    def set_banner(self, text, duration=28):
        self.banner = text
        self.banner_timer = duration

    def add_score(self, base_points):
        self.score += base_points * self.combo
        self.combo = min(8, self.combo + 1)
        self.combo_timer = 45

    def spawn_enemy(self):
        if self.boss is not None:
            return
        r = random.random()
        if self.wave == 1:
            etype = "basic" if r < 0.75 else "fast"
        elif self.wave == 2:
            etype = "basic" if r < 0.5 else ("fast" if r < 0.8 else "shooter")
        else:
            if r < 0.35:
                etype = "basic"
            elif r < 0.6:
                etype = "fast"
            elif r < 0.82:
                etype = "shooter"
            else:
                etype = "tank"

        specs = {
            "basic":   {"hp": 1 + self.wave // 4, "char": "V", "color": RED,     "speed": 6, "score": 10},
            "fast":    {"hp": 1,                   "char": "Y", "color": MAGENTA, "speed": 3, "score": 20},
            "tank":    {"hp": 4 + self.wave // 2, "char": "H", "color": YELLOW,  "speed": 9, "score": 45},
            "shooter": {"hp": 2 + self.wave // 3, "char": "S", "color": YELLOW,  "speed": 7, "score": 30},
        }
        s = specs[etype]
        self.enemies.append({
            "type": etype,
            "x": random.randint(3, WIDTH - 4),
            "y": 1,
            "hp": s["hp"],
            "char": s["char"],
            "color": s["color"],
            "speed": max(2, s["speed"] - self.wave // 4),
            "move_cd": s["speed"],
            "shoot_cd": random.randint(15, 35),
            "score": s["score"],
            "dir": random.choice([-1, 1]),
        })

    def spawn_boss(self):
        hp = 40 + self.wave * 15
        self.boss = {
            "x": WIDTH // 2,
            "y": 2,
            "hp": hp,
            "max_hp": hp,
            "dir": 1,
            "move_cd": 3,
            "shoot_cd": 16,
        }
        self.enemies.clear()
        self.set_banner(f"!! WAVE {self.wave} BOSS !!", 40)

    def defeat_boss(self):
        bx, by = self.boss["x"], self.boss["y"]
        for dx in (-3, 0, 3):
            self.explosions.append([bx + dx, by, 6])
        bonus = 300 + self.wave * 50
        self.score += bonus
        self.powerups.append([max(2, bx - 2), by + 1, "weapon"])
        self.powerups.append([min(WIDTH - 3, bx + 2), by + 1, "health"])
        self.boss = None
        self.wave += 1
        self.wave_kills = 0
        self.wave_target = 10 + self.wave * 3
        self.flash_timer = 6
        self.flash_color = YELLOW
        self.set_banner(f"BOSS DEFEATED! +{bonus}", 40)

    def trigger_bomb(self):
        if self.bombs <= 0:
            return
        self.bombs -= 1
        self.flash_timer = 5
        self.flash_color = CYAN
        self.enemy_bullets.clear()
        for e in self.enemies:
            self.explosions.append([e["x"], e["y"], 5])
            self.add_score(e["score"])
            self.wave_kills += 1
        self.enemies.clear()
        if self.boss:
            self.boss["hp"] -= 20
            self.explosions.append([self.boss["x"], self.boss["y"], 6])
            if self.boss["hp"] <= 0:
                self.defeat_boss()
        self.set_banner("BOOM! SCREEN CLEARED!", 25)

    def fire(self):
        if self.weapon_level == 1:
            self.bullets.append([self.px, self.py - 1, 0, -1, "|", CYAN])
            self.shoot_cd = 3
        elif self.weapon_level == 2:
            self.bullets.append([max(1, self.px - 1), self.py - 1, 0, -1, "|", CYAN])
            self.bullets.append([min(WIDTH - 2, self.px + 1), self.py - 1, 0, -1, "|", CYAN])
            self.shoot_cd = 3
        elif self.weapon_level == 3:
            self.bullets.append([self.px, self.py - 1, 0, -1, "|", GREEN])
            self.bullets.append([max(1, self.px - 1), self.py - 1, -0.5, -1, "\\", CYAN])
            self.bullets.append([min(WIDTH - 2, self.px + 1), self.py - 1, 0.5, -1, "/", CYAN])
            self.shoot_cd = 3
        else:
            for ox, vx, ch in [(-2, -0.6, "\\"), (-1, 0, "|"), (1, 0, "|"), (2, 0.6, "/")]:
                nx = max(1, min(WIDTH - 2, self.px + ox))
                self.bullets.append([nx, self.py - 1, vx, -1, ch, MAGENTA])
            self.shoot_cd = 2

    def damage_player(self):
        if self.invuln > 0:
            return
        if self.shield > 0:
            self.shield = 0
            self.invuln = 18
            self.flash_timer = 4
            self.flash_color = BLUE
            self.set_banner("SHIELD ABSORBED HIT!", 25)
            return
        self.hp -= 1
        self.invuln = 24
        self.combo = 1
        self.combo_timer = 0
        self.weapon_level = max(1, self.weapon_level - 1)
        self.flash_timer = 5
        self.flash_color = RED
        self.explosions.append([self.px, self.py, 5])
        if self.hp <= 0:
            self.state = "GAME_OVER"
            if self.score > self.high_score:
                self.high_score = self.score
                save_high_score(self.high_score)

    def step(self, keys):
        for k in keys:
            if k == "q":
                return False

        if self.state == "TITLE":
            if any(k in (" ", "\r", "\n") for k in keys):
                self.reset()
                self.state = "PLAYING"
                self.set_banner("WAVE 1 - GOOD LUCK!", 28)
            return True

        if self.state == "GAME_OVER":
            if any(k in ("r", " ", "\r", "\n") for k in keys):
                self.reset()
                self.state = "PLAYING"
                self.set_banner("WAVE 1 - GOOD LUCK!", 28)
            return True

        if self.state == "PAUSED":
            if "p" in keys:
                self.state = "PLAYING"
            return True

        # PLAYING
        self.tick += 1
        for k in keys:
            if k == "p":
                self.state = "PAUSED"
                return True
            elif k == "a" and self.px > 3:
                self.px -= 2
            elif k == "d" and self.px < WIDTH - 4:
                self.px += 2
            elif k == "w" and self.py > 3:
                self.py -= 1
            elif k == "s" and self.py < HEIGHT - 3:
                self.py += 1
            elif k == " " and self.shoot_cd <= 0:
                self.fire()
            elif k == "b":
                self.trigger_bomb()

        if self.shoot_cd > 0:
            self.shoot_cd -= 1
        if self.invuln > 0:
            self.invuln -= 1
        if self.flash_timer > 0:
            self.flash_timer -= 1
        if self.banner_timer > 0:
            self.banner_timer -= 1
        if self.combo_timer > 0:
            self.combo_timer -= 1
            if self.combo_timer == 0:
                self.combo = 1
        if self.weapon_timer > 0:
            self.weapon_timer -= 1
            if self.weapon_timer == 0 and self.weapon_level > 1:
                self.weapon_level -= 1

        # Scroll stars
        if self.tick % 3 == 0:
            for s in self.stars:
                s[1] += 1
                if s[1] >= HEIGHT - 1:
                    s[1] = 1
                    s[0] = random.randint(1, WIDTH - 2)

        # Spawn enemies / advance wave
        if self.boss is None:
            self.spawn_cd -= 1
            if self.spawn_cd <= 0 and len(self.enemies) < 12:
                self.spawn_enemy()
                self.spawn_cd = max(6, 18 - self.wave)

            if self.wave_kills >= self.wave_target:
                if self.wave % 3 == 0:
                    self.spawn_boss()
                else:
                    self.wave += 1
                    self.wave_kills = 0
                    self.wave_target = 10 + self.wave * 3
                    self.set_banner(f"WAVE {self.wave}!", 30)

        # Move player bullets
        for b in self.bullets[:]:
            b[0] += b[2]
            b[1] += b[3]
            if b[1] < 1 or b[0] < 1 or b[0] >= WIDTH - 1:
                self.bullets.remove(b)

        # Move enemy bullets
        for b in self.enemy_bullets[:]:
            b[0] += b[2]
            b[1] += b[3]
            bx, by = int(round(b[0])), int(round(b[1]))
            if by >= HEIGHT - 1 or bx < 1 or bx >= WIDTH - 1:
                self.enemy_bullets.remove(b)
            elif abs(bx - self.px) <= 1 and by == self.py:
                self.enemy_bullets.remove(b)
                self.damage_player()

        # Move & update enemies
        for e in self.enemies[:]:
            e["move_cd"] -= 1
            if e["move_cd"] <= 0:
                e["move_cd"] = e["speed"]
                if e["type"] == "fast":
                    e["x"] += e["dir"] * 2
                    if e["x"] <= 2 or e["x"] >= WIDTH - 3:
                        e["dir"] *= -1
                        e["x"] = max(2, min(WIDTH - 3, e["x"]))
                if e["type"] == "shooter" and e["y"] >= 8:
                    e["x"] += e["dir"]
                    if e["x"] <= 2 or e["x"] >= WIDTH - 3:
                        e["dir"] *= -1
                else:
                    e["y"] += 1

            if e["type"] == "shooter":
                e["shoot_cd"] -= 1
                if e["shoot_cd"] <= 0:
                    e["shoot_cd"] = max(14, 30 - self.wave * 2)
                    self.enemy_bullets.append([e["x"], e["y"] + 1, 0, 0.7, "*"])

            if e["y"] >= HEIGHT - 1:
                self.enemies.remove(e)
                continue

            if abs(e["x"] - self.px) <= 1 and e["y"] == self.py:
                self.explosions.append([e["x"], e["y"], 4])
                self.enemies.remove(e)
                self.damage_player()
                continue

        # Player bullet vs enemy collision
        for b in self.bullets[:]:
            bx, by = int(round(b[0])), int(round(b[1]))
            hit = False
            for e in self.enemies[:]:
                if abs(bx - e["x"]) <= 1 and abs(by - e["y"]) <= 1:
                    self.bullets.remove(b)
                    e["hp"] -= 1
                    hit = True
                    if e["hp"] <= 0:
                        self.explosions.append([e["x"], e["y"], 4])
                        self.add_score(e["score"])
                        self.wave_kills += 1
                        chance = 0.40 if e["type"] == "tank" else 0.15
                        if random.random() < chance:
                            ptype = random.choices(["weapon", "health", "bomb", "shield"], weights=[40, 25, 15, 20])[0]
                            self.powerups.append([e["x"], e["y"], ptype])
                        self.enemies.remove(e)
                    break
            if hit:
                continue

        # Boss logic
        if self.boss:
            boss = self.boss
            boss["move_cd"] -= 1
            if boss["move_cd"] <= 0:
                boss["move_cd"] = 3
                boss["x"] += boss["dir"] * 2
                if boss["x"] <= 6 or boss["x"] >= WIDTH - 7:
                    boss["dir"] *= -1
                    boss["x"] = max(6, min(WIDTH - 7, boss["x"]))

            boss["shoot_cd"] -= 1
            if boss["shoot_cd"] <= 0:
                boss["shoot_cd"] = max(10, 18 - self.wave)
                for vx in (-0.4, 0.0, 0.4):
                    self.enemy_bullets.append([boss["x"], boss["y"] + 1, vx, 0.75, "v"])

            for b in self.bullets[:]:
                bx, by = int(round(b[0])), int(round(b[1]))
                if abs(bx - boss["x"]) <= 4 and abs(by - boss["y"]) <= 1:
                    self.bullets.remove(b)
                    boss["hp"] -= 1
                    self.explosions.append([bx, by, 2])
                    if boss["hp"] <= 0:
                        self.defeat_boss()
                        break

        # Powerups
        if self.tick % 3 == 0:
            for p in self.powerups:
                p[1] += 1
        for p in self.powerups[:]:
            if p[1] >= HEIGHT - 1:
                self.powerups.remove(p)
            elif abs(p[0] - self.px) <= 2 and abs(p[1] - self.py) <= 1:
                self.powerups.remove(p)
                if p[2] == "weapon":
                    self.weapon_level = min(4, self.weapon_level + 1)
                    self.weapon_timer = 220
                    self.set_banner("WEAPON UPGRADED!", 22)
                elif p[2] == "health":
                    self.hp = min(self.max_hp, self.hp + 1)
                    self.set_banner("+1 HP!", 22)
                elif p[2] == "bomb":
                    self.bombs += 1
                    self.set_banner("+1 BOMB!", 22)
                elif p[2] == "shield":
                    self.shield = 1
                    self.set_banner("SHIELD ACTIVE!", 22)

        # Explosions
        for ex in self.explosions[:]:
            ex[2] -= 1
            if ex[2] <= 0:
                self.explosions.remove(ex)

        return True

    def render(self):
        # Each cell stores a rendered string (may include ANSI color)
        grid = [[" " for _ in range(WIDTH)] for _ in range(HEIGHT)]

        bcol = self.flash_color if self.flash_timer > 0 else DIM
        for x in range(WIDTH):
            grid[0][x] = f"{bcol}#{RESET}"
            grid[HEIGHT - 1][x] = f"{bcol}#{RESET}"
        for y in range(HEIGHT):
            grid[y][0] = f"{bcol}#{RESET}"
            grid[y][WIDTH - 1] = f"{bcol}#{RESET}"

        # Dim background stars so foreground entities pop
        for sx, sy, sch in self.stars:
            if 1 <= sy < HEIGHT - 1 and 1 <= sx < WIDTH - 1:
                grid[sy][sx] = f"{DIM}{sch}{RESET}"

        if self.state == "TITLE":
            lines = [
                ("SPACE DEFENDER - CLI", CYAN + BOLD),
                ("", WHITE),
                ("WASD / Arrows : Move", WHITE),
                ("SPACE         : Shoot", WHITE),
                ("B             : Bomb (clears screen)", YELLOW),
                ("P             : Pause", WHITE),
                ("Q             : Quit", WHITE),
                ("", WHITE),
                (f"HIGH SCORE: {self.high_score}", YELLOW + BOLD),
                ("Press SPACE or ENTER to start!", GREEN + BOLD),
            ]
            start_y = 5
            for i, (txt, col) in enumerate(lines):
                y = start_y + i
                x0 = max(2, (WIDTH - len(txt)) // 2)
                for j, ch in enumerate(txt):
                    if x0 + j < WIDTH - 1:
                        grid[y][x0 + j] = f"{col}{ch}{RESET}"
        else:
            # Powerups
            p_style = {
                "weapon": (CYAN + BOLD, "W"),
                "health": (GREEN + BOLD, "+"),
                "bomb":   (YELLOW + BOLD, "B"),
                "shield": (BLUE + BOLD, "S"),
            }
            for px, py, pt in self.powerups:
                if 1 <= py < HEIGHT - 1 and 1 <= px < WIDTH - 1:
                    col, ch = p_style[pt]
                    grid[py][px] = f"{col}{ch}{RESET}"

            # Bullets
            for b in self.bullets:
                bx, by = int(round(b[0])), int(round(b[1]))
                if 1 <= by < HEIGHT - 1 and 1 <= bx < WIDTH - 1:
                    grid[by][bx] = f"{b[5]}{BOLD}{b[4]}{RESET}"
            for b in self.enemy_bullets:
                bx, by = int(round(b[0])), int(round(b[1]))
                if 1 <= by < HEIGHT - 1 and 1 <= bx < WIDTH - 1:
                    grid[by][bx] = f"{RED}{BOLD}{b[4]}{RESET}"

            # Enemies
            for e in self.enemies:
                ex, ey = e["x"], e["y"]
                if 1 <= ey < HEIGHT - 1 and 1 <= ex < WIDTH - 1:
                    ch = str(e["hp"]) if e["type"] == "tank" and e["hp"] > 1 else e["char"]
                    grid[ey][ex] = f"{e['color']}{BOLD}{ch}{RESET}"

            # Boss
            if self.boss:
                bx, by = self.boss["x"], self.boss["y"]
                art = "<==[M]==>"
                x0 = bx - len(art) // 2
                for i, ch in enumerate(art):
                    if 1 <= x0 + i < WIDTH - 1:
                        grid[by][x0 + i] = f"{RED}{BOLD}{ch}{RESET}"

            # Explosions
            for ex, ey, et in self.explosions:
                ch = "*" if et > 2 else "."
                col = YELLOW + BOLD if et > 2 else RED
                for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = ex + dx, ey + dy
                    if 1 <= ny < HEIGHT - 1 and 1 <= nx < WIDTH - 1:
                        grid[ny][nx] = f"{col}{ch}{RESET}"

            # Player ship: bright cyan bold /^\ with animated thruster underneath!
            if self.invuln == 0 or (self.invuln % 2 == 0):
                ship = "/^\\"
                for i, ch in enumerate(ship):
                    sx = self.px - 1 + i
                    if 1 <= sx < WIDTH - 1:
                        grid[self.py][sx] = f"{CYAN}{BOLD}{ch}{RESET}"
                # Thruster flame directly below player center
                if self.py + 1 < HEIGHT - 1:
                    flame = "v" if self.tick % 2 == 0 else "'"
                    grid[self.py + 1][self.px] = f"{YELLOW}{BOLD}{flame}{RESET}"
                if self.shield > 0:
                    if self.px - 2 >= 1:
                        grid[self.py][self.px - 2] = f"{BLUE}{BOLD}({RESET}"
                    if self.px + 2 < WIDTH - 1:
                        grid[self.py][self.px + 2] = f"{BLUE}{BOLD}){RESET}"

            # Overlay
            overlay = None
            ocol = WHITE + BOLD
            if self.state == "PAUSED":
                overlay = ["=== PAUSED ===", "Press P to resume"]
                ocol = CYAN + BOLD
            elif self.state == "GAME_OVER":
                overlay = [
                    "=== GAME OVER ===",
                    f"Score: {self.score}  Wave: {self.wave}",
                    "Press R or SPACE to restart, Q to quit",
                ]
                ocol = RED + BOLD
            elif self.banner_timer > 0 and self.banner:
                overlay = [self.banner]
                ocol = YELLOW + BOLD

            if overlay:
                sy = HEIGHT // 2 - len(overlay) // 2
                for i, txt in enumerate(overlay):
                    y = sy + i
                    x0 = max(2, (WIDTH - len(txt)) // 2)
                    for j, ch in enumerate(txt):
                        if x0 + j < WIDTH - 1:
                            grid[y][x0 + j] = f"{ocol}{ch}{RESET}"

        hp_bar = f"{RED}{'#' * max(0, self.hp)}{DIM}{'-' * max(0, self.max_hp - self.hp)}{RESET}"
        combo_str = f"  {MAGENTA}{BOLD}x{self.combo}{RESET}" if self.combo > 1 else ""
        if self.boss:
            filled = max(0, int(12 * self.boss["hp"] / self.boss["max_hp"]))
            boss_hud = f"  {RED}{BOLD}BOSS:[{'#' * filled}{'-' * (12 - filled)}]{RESET}"
        else:
            boss_hud = f"  {GREEN}KILL:{self.wave_kills}/{self.wave_target}{RESET}"

        hud = (
            f"{WHITE}{BOLD}SCORE:{self.score}{RESET}{combo_str}  "
            f"{YELLOW}HI:{max(self.high_score, self.score)}{RESET}  "
            f"{CYAN}W:{self.wave}{RESET}  "
            f"HP:[{hp_bar}]  "
            f"{CYAN}WPN:{self.weapon_level}{RESET}  "
            f"{YELLOW}B:{self.bombs}{RESET}"
            f"{boss_hud}"
        )
        footer = f"{DIM}WASD/Arrows:Move  SPACE:Shoot  B:Bomb  P:Pause  Q:Quit{RESET}"
        return hud + "\n" + "\n".join("".join(row) for row in grid) + "\n" + footer


def main():
    enable_ansi()
    game = SpaceShooterCLI()

    if "--demo" in sys.argv:
        game.step([" "])
        for _ in range(15):
            game.step([" ", "d"])
        print(game.render())
        return

    sys.stdout.write("\033[?25l\033[2J")
    sys.stdout.flush()
    try:
        while True:
            t0 = time.perf_counter()
            keys = read_keys_nt()
            if not game.step(keys):
                break
            frame = "\033[H" + game.render() + "\033[J"
            sys.stdout.write(frame)
            sys.stdout.flush()
            elapsed = time.perf_counter() - t0
            if elapsed < FRAME_DT:
                time.sleep(FRAME_DT - elapsed)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[?25h\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
