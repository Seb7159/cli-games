import json
import os
import random
import sys
import time

SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dsyp_achievements.json")

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[90m"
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
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass


ALL_ACHIEVEMENTS = {
    "RELIEF": "Clean Sweep — Make it into the toilet properly!",
    "CLASSIC": "Classic — Shit your pants.",
    "TIMES_UP": "Too Slow — Run out of time.",
    "FLOOR_POOPER": "Floor Pooper — Pull your pants down, then shit on the floor.",
    "BLIND_FAITH": "Blind Faith — Shit in the dark and miss the toilet.",
    "LID_SURPRISE": "Lid Surprise — Shit on a closed toilet lid.",
    "TRUSTED_A_FART": "Never Trust a Fart — Gamble on a fart and lose.",
    "PHARMA": "Pharma Relief — Take the pills and survive.",
    "SPEEDRUNNER": "Speedrunner — Win with 20+ seconds remaining.",
}


def load_achievements():
    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data.get("unlocked", []))
    except Exception:
        return set()


def save_achievements(unlocked):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump({"unlocked": sorted(unlocked)}, f, indent=2)
    except Exception:
        pass


class DontShitYourPants:
    def __init__(self):
        self.unlocked = load_achievements()
        self.reset()

    def reset(self):
        self.time_left = 45.0
        self.max_time = 45.0
        self.location = "hallway"  # hallway, bathroom
        self.door_open = False
        self.light_on = False
        self.lid_open = False
        self.pants_on = True
        self.sitting = False
        self.cabinet_open = False
        self.took_pills = False
        self.fart_count = 0
        self.game_over = False
        self.won = False
        self.ending_title = ""
        self.ending_desc = ""
        self.log = [
            "Your stomach lets out a terrifying, seismic rumble.",
            "You have maybe 45 seconds before disaster strikes.",
            "You are standing in the hallway outside the bathroom.",
        ]

    def unlock(self, key):
        is_new = key not in self.unlocked
        self.unlocked.add(key)
        save_achievements(self.unlocked)
        return is_new

    def end_game(self, won, ach_key, title, desc):
        self.game_over = True
        self.won = won
        self.ending_title = title
        self.ending_desc = desc
        is_new = self.unlock(ach_key)
        tag = f" {YELLOW}{BOLD}[NEW ACHIEVEMENT!]{RESET}" if is_new else ""
        self.log.append(f"{BOLD}{title}{RESET}{tag}")
        self.log.append(desc)
        self.log.append(f"Achievement: {ALL_ACHIEVEMENTS[ach_key]}")

    def advance_time(self, seconds):
        if self.game_over:
            return
        self.time_left = max(0.0, self.time_left - seconds)
        if self.time_left <= 0.0:
            if not self.pants_on and self.sitting and self.light_on and self.lid_open:
                self.end_game(
                    True,
                    "RELIEF",
                    "SWEET RELIEF!",
                    "At the very last millisecond, nature takes its course—right into the toilet!",
                )
            elif not self.pants_on:
                self.end_game(
                    False,
                    "FLOOR_POOPER",
                    "TIME'S UP — FLOOR DISASTER!",
                    "Your body couldn't wait any longer. At least your pants are clean, technically.",
                )
            else:
                self.end_game(
                    False,
                    "TIMES_UP",
                    "YOU SHIT YOUR PANTS!",
                    "Time ran out. Warmth spreads. Shame follows.",
                )

    def describe_room(self):
        if self.location == "hallway":
            door_txt = "open" if self.door_open else "closed"
            pants_txt = "around your waist" if self.pants_on else "around your ankles"
            return (
                f"You are in the hallway. The bathroom door is {door_txt}. "
                f"Your pants are {pants_txt}."
            )
        if not self.light_on:
            return "You are in the pitch-black bathroom. You can barely see the light switch near the door."
        lid_txt = "open" if self.lid_open else "closed"
        cab_txt = "open (there are pills inside)" if self.cabinet_open and not self.took_pills else ("open" if self.cabinet_open else "closed")
        sit_txt = " You are sitting on the toilet." if self.sitting else ""
        return (
            f"You are in the bathroom (light ON). The toilet lid is {lid_txt}. "
            f"A medicine cabinet is {cab_txt}.{sit_txt}"
        )

    def handle_command(self, raw_cmd, elapsed_real=1.5):
        if self.game_over:
            return

        cmd = " ".join(raw_cmd.strip().lower().split())
        if not cmd:
            self.advance_time(max(1.0, elapsed_real))
            self.log.append("You stand there sweating nervously.")
            return

        # Base time cost: real elapsed time (clamped 1..5s) so thinking fast matters
        dt = max(1.0, min(5.0, elapsed_real))

        # --- HELP / META ---
        if cmd in ("help", "?", "commands"):
            self.log.append(
                "Try natural commands: look, open door, enter bathroom, turn on light, "
                "open lid, pull down pants, sit on toilet, open cabinet, take pills, "
                "fart, hold it, shit, achievements."
            )
            return

        if cmd in ("achievements", "ach", "score"):
            self.log.append(f"Achievements unlocked: {len(self.unlocked)}/{len(ALL_ACHIEVEMENTS)}")
            for k, desc in ALL_ACHIEVEMENTS.items():
                mark = f"{GREEN}[X]{RESET}" if k in self.unlocked else f"{DIM}[ ]{RESET}"
                self.log.append(f"  {mark} {desc}")
            return

        if cmd in ("look", "l", "examine", "where"):
            self.advance_time(0.5)
            self.log.append(self.describe_room())
            return

        # --- HOLD IT / CLENCH ---
        if any(w in cmd for w in ("hold", "clench", "squeeze", "wait")):
            self.advance_time(1.0)
            self.time_left = min(self.max_time, self.time_left + 2.5)
            self.log.append("You clench with the strength of a thousand suns! (+2.5s)")
            return

        # --- FART ---
        if any(w in cmd for w in ("fart", "toot", "pass gas")):
            self.fart_count += 1
            if self.fart_count == 1 and random.random() < 0.75:
                self.time_left = min(self.max_time, self.time_left + 4.0)
                self.log.append("Pffft! That relieved a tiny bit of pressure. (+4s)")
                return
            self.end_game(
                False,
                "TRUSTED_A_FART",
                "NEVER TRUST A FART!",
                "You tried to let out a harmless fart. It was NOT a fart.",
            )
            return

        # --- PANTS ---
        if ("pants" in cmd or "trousers" in cmd or "jeans" in cmd or "underwear" in cmd) and any(
            v in cmd for v in ("pull", "take", "remove", "drop", "off", "down", "strip")
        ):
            self.advance_time(dt)
            if not self.pants_on:
                self.log.append("Your pants are already down around your ankles.")
            else:
                self.pants_on = False
                self.log.append("You yank your pants down!")
            return

        if ("pants" in cmd or "trousers" in cmd) and any(v in cmd for v in ("up", "on", "wear")):
            self.advance_time(dt)
            if self.sitting:
                self.log.append("You can't pull your pants up while sitting on the toilet.")
            elif self.pants_on:
                self.log.append("Your pants are already on.")
            else:
                self.pants_on = True
                self.log.append("You pull your pants back up. Bold strategy.")
            return

        # --- DOOR ---
        if "door" in cmd and any(v in cmd for v in ("open", "unlock", "push", "pull", "kick")):
            self.advance_time(dt)
            if self.location == "bathroom":
                self.log.append("You're already inside the bathroom.")
            elif self.door_open:
                self.log.append("The bathroom door is already open.")
            else:
                self.door_open = True
                self.log.append("You swing the bathroom door open!")
            return

        # --- ENTER / MOVE ---
        if cmd in ("in", "enter", "go in", "bathroom", "go bathroom", "enter bathroom", "walk in", "n", "north"):
            self.advance_time(dt)
            if self.location == "bathroom":
                self.log.append("You are already in the bathroom.")
            elif not self.door_open:
                self.log.append("BONK! You walk face-first into the closed bathroom door.")
            else:
                self.location = "bathroom"
                if not self.pants_on:
                    self.log.append("You waddle into the bathroom with your pants around your ankles.")
                else:
                    self.log.append("You rush into the bathroom.")
                self.log.append(self.describe_room())
            return

        if cmd in ("out", "exit", "leave", "hallway", "go out", "s", "south"):
            self.advance_time(dt)
            if self.location == "hallway":
                self.log.append("You're already in the hallway.")
            else:
                self.sitting = False
                self.location = "hallway"
                self.log.append("You step back out into the hallway.")
            return

        # --- LIGHT ---
        if "light" in cmd or "switch" in cmd:
            self.advance_time(dt)
            if self.location != "bathroom":
                self.log.append("The bathroom light switch is inside the bathroom.")
            elif "off" in cmd:
                self.light_on = False
                self.log.append("You turn the light off. Why would you do that?!")
            else:
                self.light_on = True
                self.log.append("Click! The bathroom lights up.")
                self.log.append(self.describe_room())
            return

        # --- TOILET LID ---
        if ("lid" in cmd or "seat" in cmd or "toilet" in cmd) and any(
            v in cmd for v in ("open", "lift", "raise", "up")
        ):
            self.advance_time(dt)
            if self.location != "bathroom":
                self.log.append("You can't reach the toilet from the hallway.")
            elif not self.light_on:
                self.log.append("It's pitch black! Turn on the light first.")
            elif self.lid_open:
                self.log.append("The toilet lid is already open.")
            else:
                self.lid_open = True
                self.log.append("You flip the toilet lid open!")
            return

        # --- SIT ---
        if any(v in cmd for v in ("sit", "squat")) and ("toilet" in cmd or cmd in ("sit", "sit down", "squat")):
            self.advance_time(dt)
            if self.location != "bathroom":
                self.log.append("There is no toilet in the hallway!")
            elif not self.light_on:
                self.log.append("You grope around in the dark and trip over the bathmat!")
            elif self.sitting:
                self.log.append("You're already sitting on the toilet.")
            else:
                self.sitting = True
                self.log.append("You sit down on the toilet.")
            return

        # --- CABINET / PILLS ---
        if "cabinet" in cmd and "open" in cmd:
            self.advance_time(dt)
            if self.location != "bathroom":
                self.log.append("The medicine cabinet is in the bathroom.")
            elif not self.light_on:
                self.log.append("You can't see the cabinet in the dark.")
            else:
                self.cabinet_open = True
                self.log.append("You open the medicine cabinet. Inside is a bottle of Anti-Diarrheal Pills.")
            return

        if any(w in cmd for w in ("pill", "pills", "medicine", "meds")):
            self.advance_time(dt)
            if self.location != "bathroom" or not self.cabinet_open:
                self.log.append("You don't see any pills here. (Check the bathroom cabinet.)")
            elif self.took_pills:
                self.log.append("You already swallowed the pills.")
            else:
                self.took_pills = True
                self.time_left = min(self.max_time, self.time_left + 15.0)
                self.log.append("You dry-swallow the anti-diarrheal pills! (+15 seconds!)")
            return

        # --- SHIT / POOP ---
        if any(w in cmd for w in ("shit", "poop", "crap", "defecate", "dump", "go", "release")):
            if self.pants_on:
                self.end_game(
                    False,
                    "CLASSIC",
                    "YOU SHIT YOUR PANTS!",
                    "You forgot to pull your pants down first. Rookie mistake.",
                )
                return
            if self.location != "bathroom":
                self.end_game(
                    False,
                    "FLOOR_POOPER",
                    "HALLWAY HORROR!",
                    "You pulled your pants down and shit right on the hallway carpet.",
                )
                return
            if not self.light_on:
                self.end_game(
                    False,
                    "BLIND_FAITH",
                    "BLIND FAITH!",
                    "You tried to shit in the pitch dark and missed the toilet completely.",
                )
                return
            if not self.lid_open:
                self.end_game(
                    False,
                    "LID_SURPRISE",
                    "LID SURPRISE!",
                    "The toilet lid was closed! What a mess.",
                )
                return
            if not self.sitting:
                self.end_game(
                    False,
                    "FLOOR_POOPER",
                    "SO CLOSE, YET SO FAR!",
                    "You were standing next to the open toilet and shit on the tile floor.",
                )
                return

            # VICTORY!
            if self.time_left >= 20.0:
                self.unlock("SPEEDRUNNER")
            if self.took_pills:
                self.unlock("PHARMA")
            self.end_game(
                True,
                "RELIEF",
                "SWEET, GLORIOUS RELIEF!",
                f"You made it with {self.time_left:.1f}s to spare! Your pants remain spotless.",
            )
            return

        # Unknown command
        self.advance_time(dt * 0.7)
        self.log.append(f"You can't '{raw_cmd.strip()}' right now! (Type 'help' for ideas.)")

    def render_status(self):
        pct = max(0.0, min(1.0, self.time_left / self.max_time))
        bar_len = 24
        filled = int(round((1.0 - pct) * bar_len))
        pcol = GREEN if self.time_left > 22 else (YELLOW if self.time_left > 10 else RED)
        bar = f"{pcol}{'#' * filled}{DIM}{'-' * (bar_len - filled)}{RESET}"

        loc = "HALLWAY" if self.location == "hallway" else "BATHROOM"
        pants = f"{GREEN}ON{RESET}" if self.pants_on else f"{YELLOW}DOWN{RESET}"
        return (
            f"{CYAN}{BOLD}DON'T SHIT YOUR PANTS{RESET}  "
            f"Time: {pcol}{BOLD}{self.time_left:4.1f}s{RESET}  "
            f"Pressure:[{bar}]  "
            f"Loc:{WHITE}{loc}{RESET}  Pants:{pants}  "
            f"Ach:{YELLOW}{len(self.unlocked)}/{len(ALL_ACHIEVEMENTS)}{RESET}"
        )


def clear_screen():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def main():
    enable_ansi()
    game = DontShitYourPants()

    if "--demo" in sys.argv:
        for c in ("open door", "enter bathroom", "turn on light", "open lid", "pull down pants", "sit on toilet", "shit"):
            game.handle_command(c, elapsed_real=1.2)
        print(game.render_status())
        for line in game.log[-6:]:
            print(line)
        return

    while True:
        game.reset()
        clear_screen()
        print(f"{YELLOW}{BOLD}==============================================={RESET}")
        print(f"{YELLOW}{BOLD}       DON'T SHIT YOUR PANTS  (CLI EDITION)    {RESET}")
        print(f"{YELLOW}{BOLD}==============================================={RESET}")
        print("Type natural text commands (e.g. 'open door', 'pull down pants').")
        print("Type 'help' for hints, 'achievements' to view endings, 'quit' to exit.\n")

        last_t = time.perf_counter()
        while not game.game_over:
            print(game.render_status())
            for line in game.log[-4:]:
                print(f"  {line}")
            game.log.clear()
            print()
            try:
                raw = input(f"{CYAN}> {RESET}")
            except (EOFError, KeyboardInterrupt):
                print("\nBye!")
                return

            if raw.strip().lower() in ("quit", "exit", "q"):
                print("Bye!")
                return

            now = time.perf_counter()
            elapsed = now - last_t
            last_t = now
            game.handle_command(raw, elapsed_real=elapsed)
            print()

        # Ending screen
        print(game.render_status())
        for line in game.log:
            print(f"  {line}")
        print()
        try:
            again = input(f"{GREEN}Play again? (y/n): {RESET}").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        if not again.startswith("y"):
            return


if __name__ == "__main__":
    main()
