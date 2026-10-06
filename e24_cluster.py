"""
E24-style gauge cluster: your dashboard artwork (e24_face.png) with live
needles drawn on top.

    python e24_cluster.py                  # simulated data, windowed
    python e24_cluster.py --fullscreen     # on the Pi's screen
    python e24_cluster.py --source udp     # real data on UDP port 5005

Needles: speedometer (mph), tachometer, fuel economy (L/100km, bottom of
the tach), coolant temperature and fuel level. Turn signal arrows light up
in the empty box in the middle.

Every needle position comes from tick angles measured on the artwork, so
the needles line up with the printed scales. If you change the artwork,
re-measure the constants in the GEOMETRY section.

Keys: ESC or Q quits, F toggles fullscreen.
"""

import argparse
import json
import math
import os
import socket
import threading

import pygame
import pygame.gfxdraw


FACE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "e24_face.png")

# ---------------------------------------------------------------- GEOMETRY
# All positions are in pixels on e24_face.png (4054 x 2375). Angles are in
# degrees, counter-clockwise from 3 o'clock.

FACE_W, FACE_H = 4054, 2375
CONTENT_CENTER_Y = 1132     # vertical middle of the gauges
CONTENT_MIN_H = 1600        # never crop tighter than this (keeps the dials whole)

SPEED_PIVOT = (762, 1132.5)
TACH_PIVOT = (3290, 1129.5)
HUB_RADIUS = 75
HUB_COLOR = (54, 52, 54)

# (value, angle) pairs; values between them are interpolated
SPEED_SCALE = [(0, 243.0), (10, 225.0), (160, -45.0), (165, -54.0)]          # mph
RPM_SCALE = [(0, 204.6), (7000, 204.6 - 32.7 * 7), (7500, 204.6 - 32.7 * 7.5)]
ECONOMY_SCALE = [(0, 220.1), (10, 247.9), (20, 278.6), (30, 309.9), (35, 316.5)]  # L/100km

# Coolant and fuel share the same arc shape; their pivots sit below the arcs
COOLANT_PIVOT = (2030, 1083.4)
FUEL_PIVOT = (2030.5, 1952.2)
SMALL_ARC_RADIUS = 517
COOLANT_SCALE = [(100, 116.5), (140, 113.0), (195, 90.0), (250, 66.5), (270, 63.6)]  # deg F
FUEL_SCALE = [(0, 116.5), (25, 102.9), (50, 83.0), (75, 73.0), (100, 63.6)]         # percent

# Empty box in the middle panel used for turn signals
TURN_LEFT = (1760, 1201)
TURN_RIGHT = (2300, 1201)

NEEDLE_COLOR = (255, 85, 25)     # BMW orange-red
TURN_COLOR = (40, 220, 90)


def interp(scale, value):
    value = max(scale[0][0], min(scale[-1][0], value))
    for (v0, a0), (v1, a1) in zip(scale, scale[1:]):
        if value <= v1:
            return a0 + (a1 - a0) * (value - v0) / (v1 - v0)
    return scale[-1][1]


def estimate_economy(speed, rpm):
    """Rough L/100km when the data source doesn't send one. Pegs at idle."""
    if speed < 3:
        return 35.0
    return min(35.0, 4.0 + rpm / speed * 0.35)


# Used by the simulator and UDP source below
RPM_MAX = 7000
COOLANT_MIN = 100


# ---------------------------------------------------------------- data sources

class SimulatedCar:
    """Generates a plausible drive: pull away, shift through gears, cruise,
    brake to a stop, repeat. Fuel slowly drains, coolant warms up."""

    # Overall gearing: mph per 1000 rpm in each gear
    GEARS = [7.0, 12.0, 18.0, 25.0, 31.0, 38.0]
    IDLE_RPM = 750

    def __init__(self):
        self.t = 0.0
        self.speed = 0.0
        self.gear = 0
        self.rpm = self.IDLE_RPM
        self.fuel_pct = 78.0
        self.coolant = 120.0
        self.phase = "accel"
        self.phase_time = 0.0
        self.target_cruise = 65.0
        self.left_turn = False
        self.right_turn = False

    def update(self, dt):
        self.t += dt
        self.phase_time += dt

        if self.phase == "accel":
            # Strong pull in low gears, tapering off higher up
            accel = 9.0 - self.gear * 1.2
            self.speed += accel * dt
            # Shift up near 5800 rpm
            if self.rpm > 5800 and self.gear < len(self.GEARS) - 1:
                self.gear += 1
            if self.speed >= self.target_cruise:
                self.phase, self.phase_time = "cruise", 0.0
        elif self.phase == "cruise":
            self.speed += math.sin(self.t * 0.7) * 0.8 * dt
            # Short-shift into the tallest gear that keeps the engine above ~1800 rpm
            while (self.gear < len(self.GEARS) - 1
                   and self.speed / self.GEARS[self.gear + 1] * 1000 > 1800):
                self.gear += 1
            self.right_turn = 4.0 < self.phase_time < 7.0
            if self.phase_time > 9.0:
                self.phase, self.phase_time = "brake", 0.0
                self.right_turn = False
        elif self.phase == "brake":
            self.speed = max(0.0, self.speed - 12.0 * dt)
            self.left_turn = self.speed < 20
            if self.speed == 0.0:
                self.phase, self.phase_time = "stopped", 0.0
                self.left_turn = False
        elif self.phase == "stopped":
            if self.phase_time > 2.5:
                self.phase, self.phase_time = "accel", 0.0
                self.gear = 0
                # Alternate between a city run and a highway run
                self.target_cruise = 120.0 if self.target_cruise < 100 else 65.0

        # Downshift while braking so RPM stays sensible
        while self.gear > 0 and self.speed / self.GEARS[self.gear] * 1000 < 1500:
            self.gear -= 1

        if self.speed < 1:
            target_rpm = self.IDLE_RPM
        else:
            target_rpm = max(self.IDLE_RPM, self.speed / self.GEARS[self.gear] * 1000)
        # Engine inertia
        self.rpm += (target_rpm - self.rpm) * min(1.0, dt * 8)

        # Warm-up toward ~195 F, with a little load-dependent wobble
        target_coolant = 195 + (self.rpm / RPM_MAX) * 12
        self.coolant += (target_coolant - self.coolant) * dt * 0.04
        # Drains fast enough to see it move; refills when nearly empty
        self.fuel_pct -= (0.15 + self.rpm / RPM_MAX * 0.5) * dt
        if self.fuel_pct < 4:
            self.fuel_pct = 85.0

    def snapshot(self):
        return {
            "speed": self.speed,
            "rpm": self.rpm,
            "fuel_pct": self.fuel_pct,
            "coolant_temp": self.coolant,
            "gear": self.gear + 1 if self.speed > 0.5 else None,
            "left_turn": self.left_turn,
            "right_turn": self.right_turn,
        }


class UdpSource:
    """Receives JSON snapshots on a UDP port in a background thread."""

    def __init__(self, port):
        self.values = {"speed": 0, "rpm": 0, "fuel_pct": 0, "coolant_temp": COOLANT_MIN,
                       "gear": None, "left_turn": False, "right_turn": False,
                       "economy": None}
        self.lock = threading.Lock()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", port))
        self.sock.settimeout(0.2)
        self.running = True
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        while self.running:
            try:
                data, _ = self.sock.recvfrom(1024)
                packet = json.loads(data.decode())
            except socket.timeout:
                continue
            except (ValueError, OSError) as e:
                print(f"UDP error: {e}")
                continue
            with self.lock:
                for key in self.values:
                    if key in packet:
                        self.values[key] = packet[key]

    def update(self, dt):
        pass

    def snapshot(self):
        with self.lock:
            return dict(self.values)

    def close(self):
        self.running = False
        self.sock.close()


class Smoothed:
    def __init__(self, value=0.0, rate=10.0):
        self.value = value
        self.rate = rate

    def update(self, target, dt):
        self.value += (target - self.value) * min(1.0, dt * self.rate)
        return self.value


class E24Cluster:
    def __init__(self, size, fullscreen, source):
        pygame.init()
        pygame.display.set_caption("E24 Cluster")
        self.windowed_size = size
        if fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            pygame.mouse.set_visible(False)
        else:
            self.screen = pygame.display.set_mode(size)
        self.face_src = pygame.image.load(FACE_FILE).convert()
        self.source = source
        self.clock = pygame.time.Clock()
        self.blink_time = 0.0

        self.speed = Smoothed()
        self.rpm = Smoothed()
        self.economy = Smoothed(35.0, rate=3.0)
        self.coolant = Smoothed(100.0, rate=2.0)
        self.fuel = Smoothed(0.0, rate=2.0)
        self._fit_to_screen()

    def _fit_to_screen(self):
        """Scale the artwork to the screen, trimming the empty space above
        and below the gauges on wide screens."""
        w, h = self.screen.get_size()
        view_h = min(FACE_H, max(CONTENT_MIN_H, FACE_W * h / w))
        top = max(0, min(FACE_H - view_h, CONTENT_CENTER_Y - view_h / 2))
        s = min(w / FACE_W, h / view_h)
        crop = self.face_src.subsurface(pygame.Rect(0, round(top), FACE_W, round(view_h)))
        self.face = pygame.transform.smoothscale(crop, (round(FACE_W * s), round(view_h * s)))
        self.s = s
        self.face_pos = ((w - self.face.get_width()) / 2, (h - self.face.get_height()) / 2)
        # Maps artwork coordinates to screen coordinates
        self.ox = self.face_pos[0]
        self.oy = self.face_pos[1] - top * s

    def to_screen(self, x, y):
        return self.ox + x * self.s, self.oy + y * self.s

    # ------------------------------------------------------------ drawing

    def polygon(self, points, color):
        pts = [tuple(round(c) for c in self.to_screen(x, y)) for x, y in points]
        pygame.gfxdraw.filled_polygon(self.screen, pts, color)
        pygame.gfxdraw.aapolygon(self.screen, pts, color)

    def needle(self, pivot, angle, r_from, r_to, w_from, w_to, color=NEEDLE_COLOR):
        """Tapered needle along `angle`, from radius r_from (negative = tail
        behind the pivot) to r_to, width w_from at the base and w_to at the tip."""
        cx, cy = pivot
        a = math.radians(angle)
        dx, dy = math.cos(a), -math.sin(a)
        px, py = -dy, dx   # perpendicular
        bx, by = cx + dx * r_from, cy + dy * r_from
        tx, ty = cx + dx * r_to, cy + dy * r_to
        self.polygon([
            (bx + px * w_from / 2, by + py * w_from / 2),
            (tx + px * w_to / 2, ty + py * w_to / 2),
            (tx - px * w_to / 2, ty - py * w_to / 2),
            (bx - px * w_from / 2, by - py * w_from / 2),
        ], color)

    def hub(self, pivot):
        x, y = self.to_screen(*pivot)
        r = round(HUB_RADIUS * self.s)
        pygame.gfxdraw.filled_circle(self.screen, round(x), round(y), r, HUB_COLOR)
        pygame.gfxdraw.aacircle(self.screen, round(x), round(y), r, HUB_COLOR)

    def turn_arrow(self, center, direction):
        cx, cy = center
        d, w, h = direction, 110, 80
        self.polygon([
            (cx + d * w / 2, cy),
            (cx, cy - h / 2), (cx, cy - h / 5),
            (cx - d * w / 2, cy - h / 5), (cx - d * w / 2, cy + h / 5),
            (cx, cy + h / 5), (cx, cy + h / 2),
        ], TURN_COLOR)

    def draw(self, data, dt):
        speed = self.speed.update(float(data.get("speed") or 0), dt)
        rpm = self.rpm.update(float(data.get("rpm") or 0), dt)
        econ_target = data.get("economy")
        if econ_target is None:
            econ_target = estimate_economy(speed, rpm)
        economy = self.economy.update(float(econ_target), dt)
        coolant = self.coolant.update(float(data.get("coolant_temp") or 100), dt)
        fuel = self.fuel.update(float(data.get("fuel_pct") or 0), dt)

        self.screen.fill(HUB_COLOR)
        self.screen.blit(self.face, self.face_pos)

        self.needle(COOLANT_PIVOT, interp(COOLANT_SCALE, coolant), 400, 548, 14, 7)
        self.needle(FUEL_PIVOT, interp(FUEL_SCALE, fuel), 400, 548, 14, 7)
        self.needle(TACH_PIVOT, interp(ECONOMY_SCALE, economy), 560, 735, 12, 7)

        self.needle(SPEED_PIVOT, interp(SPEED_SCALE, speed), -150, 705, 26, 8)
        self.hub(SPEED_PIVOT)
        self.needle(TACH_PIVOT, interp(RPM_SCALE, rpm), -150, 705, 26, 8)
        self.hub(TACH_PIVOT)

        self.blink_time = (self.blink_time + dt) % 0.66
        if self.blink_time < 0.33:
            if data.get("left_turn"):
                self.turn_arrow(TURN_LEFT, -1)
            if data.get("right_turn"):
                self.turn_arrow(TURN_RIGHT, 1)

    # ------------------------------------------------------------ main loop

    def run(self, max_frames=None, screenshot=None):
        frames = 0
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            if max_frames is not None:
                dt = 1 / 60  # deterministic stepping for headless runs
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_f:
                        self._toggle_fullscreen()

            self.source.update(dt)
            self.draw(self.source.snapshot(), dt)
            pygame.display.flip()

            frames += 1
            if max_frames is not None and frames >= max_frames:
                running = False

        if screenshot:
            pygame.image.save(self.screen, screenshot)
            print(f"Saved {screenshot}")
        pygame.quit()

    def _toggle_fullscreen(self):
        if self.screen.get_flags() & pygame.FULLSCREEN:
            self.screen = pygame.display.set_mode(self.windowed_size)
            pygame.mouse.set_visible(True)
        else:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            pygame.mouse.set_visible(False)
        self._fit_to_screen()


def parse_size(text):
    w, h = text.lower().split("x")
    return int(w), int(h)


def main():
    parser = argparse.ArgumentParser(description="E24-style gauge cluster")
    parser.add_argument("--size", type=parse_size, default=(1366, 800),
                        help="window size, e.g. 1366x800, 1024x600 or 1280x480")
    parser.add_argument("--fullscreen", action="store_true", help="fill the whole screen")
    parser.add_argument("--source", choices=["sim", "udp"], default="sim",
                        help="sim = built-in fake drive, udp = JSON packets on --port")
    parser.add_argument("--port", type=int, default=5005, help="UDP port for --source udp")
    parser.add_argument("--frames", type=int, help="render this many frames then exit (testing)")
    parser.add_argument("--screenshot", help="save the last frame to this PNG on exit")
    args = parser.parse_args()

    source = SimulatedCar() if args.source == "sim" else UdpSource(args.port)
    try:
        E24Cluster(args.size, args.fullscreen, source).run(args.frames, args.screenshot)
    finally:
        if isinstance(source, UdpSource):
            source.close()


if __name__ == "__main__":
    main()
