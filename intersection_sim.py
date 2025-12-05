import pygame
import json
import os
import time

TRAFFIC_FILE = "traffic_counts.txt"
LANES = ["North", "East", "South", "West"]

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("Smart Traffic Signal (Emergency Priority)")

FONT = pygame.font.SysFont("Arial", 24)
HEAD = pygame.font.SysFont("Arial", 30, True)

GREEN = (0, 220, 0)
RED = (255, 80, 80)
YELLOW = (240, 200, 80)
GREY = (180, 180, 180)
BLACK = (0, 0, 0)

BASE_TIME = 10
EXTRA_TIME = 5
YELLOW_TIME = 3
EMERGENCY_TIME = 20   # how long emergency lane stays green

class Signal:
    def __init__(self):
        self.state = "RED"
        self.time_left = 0.0

    def set(self, state, duration):
        self.state = state
        self.time_left = float(duration)

    def tick(self, dt):
        self.time_left = max(0.0, self.time_left - dt)

SIGNALS = {lane: Signal() for lane in LANES}
density = {lane: 5 for lane in LANES}
emergency = None
emergency_active = False
current_index = 0


def load_data():
    global density, emergency, emergency_active
    if not os.path.exists(TRAFFIC_FILE):
        return

    with open(TRAFFIC_FILE, "r") as f:
        data = json.load(f)

    density = data["density"]
    emergency = data["emergency"]
    emergency_active = emergency is not None


def compute_times():
    if emergency_active:
        return {lane: 0 for lane in LANES}  # will override in emergency mode

    busiest = max(density, key=density.get)
    times = {lane: BASE_TIME for lane in LANES}
    times[busiest] += EXTRA_TIME
    return times


def apply_normal_cycle(times):
    for lane in LANES:
        if lane == LANES[current_index]:
            SIGNALS[lane].set("GREEN", times[lane])
        else:
            SIGNALS[lane].set("RED", 0)


def apply_emergency_cycle():
    """Force emergency lane green."""
    lane = emergency["lane"]
    for l in LANES:
        if l == lane:
            SIGNALS[l].set("GREEN", EMERGENCY_TIME)
        else:
            SIGNALS[l].set("RED", 0)


def draw_screen():
    screen.fill(GREY)

    title = HEAD.render("SMART TRAFFIC MANAGEMENT", True, BLACK)
    screen.blit(title, (200, 20))

    if emergency_active:
        em_text = FONT.render(
            f"🚨 EMERGENCY → {emergency['lane']} ({emergency['label']})",
            True, RED
        )
        screen.blit(em_text, (200, 70))

    y = 150
    for lane in LANES:
        sig = SIGNALS[lane]
        color = GREEN if sig.state == "GREEN" else RED if sig.state == "RED" else YELLOW
        pygame.draw.circle(screen, color, (100, y + 10), 12)

        text = FONT.render(
            f"{lane}: {sig.state} | {int(sig.time_left)}s | Vehicles: {density[lane]}",
            True, BLACK
        )
        screen.blit(text, (150, y))
        y += 80

    pygame.display.flip()


# ------------------- INITIAL SETUP ---------------------

load_data()

if emergency_active:
    apply_emergency_cycle()
else:
    times = compute_times()
    apply_normal_cycle(times)

running = True
clock = pygame.time.Clock()

while running:
    dt = clock.tick(30) / 1000.0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                load_data()
                if emergency_active:
                    apply_emergency_cycle()
                else:
                    times = compute_times()
                    apply_normal_cycle(times)

    # ----------------- EMERGENCY MODE -----------------
    if emergency_active:
        lane = emergency["lane"]
        SIGNALS[lane].tick(dt)

        # emergency ends when timer hits 0
        if SIGNALS[lane].time_left <= 0:
            emergency_active = False
            emergency = None
            times = compute_times()
            apply_normal_cycle(times)

        draw_screen()
        continue

    # ----------------- NORMAL MODE -----------------
    active = LANES[current_index]
    SIGNALS[active].tick(dt)

    if SIGNALS[active].time_left <= 0:

        if SIGNALS[active].state == "GREEN":
            SIGNALS[active].set("YELLOW", YELLOW_TIME)

        elif SIGNALS[active].state == "YELLOW":
            SIGNALS[active].set("RED", 0)
            current_index = (current_index + 1) % 4
            times = compute_times()
            apply_normal_cycle(times)

    draw_screen()

pygame.quit()
