"""
E24-style gauge cluster: your dashboard artwork (e24_face.png) with live
needles drawn on top.

    python e24_cluster.py                  # drive it yourself with the control panel
    python e24_cluster.py --source sim     # watch a built-in demo drive
    python e24_cluster.py --source udp     # real data on UDP port 5005
    python e24_cluster.py --fullscreen     # on the Pi's screen

Needles: speedometer (mph), tachometer, fuel economy (L/100km, bottom of
the tach), coolant temperature and fuel level. The rolling odometer and trip
meter sit in the speedometer below the hub (odometer.py), the turn signal
arrows light up in the empty box in the middle, and the warning lamps sit
along the bottom of the middle panel.

In the default "drive" mode a control panel (controls.py) sits under the
cluster: the pedals drive the engine model, whose data goes through the
simulated ECU and CAN bus before it reaches the needles (see drive.py).

Every needle position comes from tick angles measured on the artwork, so
the needles line up with the printed scales. If you change the artwork,
re-measure the constants in the GEOMETRY section.

Keys: ESC or Q quits, F toggles fullscreen. The control panel's keys are
listed in controls.py.
"""

import argparse
import json
import math
import os
import socket
import threading

import pygame
import pygame.gfxdraw

from controls import PANEL_H, WARNINGS, ControlPanel
from odometer import RollingCounter


HERE = os.path.dirname(os.path.abspath(__file__))
FACE_FILE = os.path.join(HERE, "e24_face.png")
ODOMETER_FILE = os.path.join(HERE, "odometer.txt")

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

# Rolling odometer and trip meter, in the speedometer below the needle hub
# like the real E24 (artwork pixels)
ODO_CENTER = (762, 1292)
TRIP_CENTER = (762, 1404)
ODO_DIGIT_W, ODO_DIGIT_H = 56, 84

# Row of warning lamps under the fuel gauge (middle panel spans x 1643-2421)
LAMP_ROW_Y = 1756
LAMP_X0, LAMP_X1 = 1643, 2421
LAMP_SIZE = 86
LAMP_ICONS = {"battery": "battery.png", "oil": "tank.png",
              "fog_lights": "fog_lights.png", "high_beams": "high_beams.png"}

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
        self.values.update({key: False for key, _, _ in WARNINGS})
        self.trip_reset = False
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
                if packet.get("trip_reset"):
                    self.trip_reset = True

    def update(self, dt):
        pass

    def snapshot(self):
        with self.lock:
            snap = dict(self.values)
            snap["trip_reset"], self.trip_reset = self.trip_reset, False
            return snap

    def close(self):
        self.running = False
        self.sock.close()


class DriveSource:
    """You drive: the control panel's pedals feed the engine model, and its
    data reaches the cluster through the simulated ECU and CAN bus."""

    def __init__(self):
        from drive import DrivePipeline, display_packet, panel_readout
        self._packet, self._readout = display_packet, panel_readout
        self.panel = ControlPanel()
        self.pipeline = DrivePipeline()
        self.packet = {}

    def update(self, dt):
        self.pipeline.step(dt, self.panel.throttle, self.panel.brake)
        self.packet = self._packet(self.pipeline.decoded, self.panel)
        self.panel.readout = self._readout(self.packet)

    def snapshot(self):
        snap = dict(self.packet)
        snap["trip_reset"] = self.panel.consume_trip_reset()
        return snap

    def close(self):
        self.pipeline.close()


class Smoothed:
    def __init__(self, value=0.0, rate=10.0):
        self.value = value
        self.rate = rate

    def update(self, target, dt):
        self.value += (target - self.value) * min(1.0, dt * self.rate)
        return self.value


def make_lamp_icon(key, size):
    """White icon for a warning lamp, `size` pixels square. Uses the PNG icons
    where the repo has one and draws the rest."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    if key in LAMP_ICONS:
        try:
            img = pygame.image.load(os.path.join(HERE, LAMP_ICONS[key])).convert_alpha()
        except (pygame.error, FileNotFoundError):
            img = None
        if img:
            w, h = img.get_size()
            k = size * 0.9 / max(w, h)
            img = pygame.transform.smoothscale(img, (max(1, round(w * k)), max(1, round(h * k))))
            surf.blit(img, img.get_rect(center=(size / 2, size / 2)))
            return surf
    white = (255, 255, 255)
    c = size // 2
    r = round(size * 0.30)
    line = max(1, round(size * 0.07))
    pygame.draw.circle(surf, white, (c, c), r, line)
    # Brackets either side of the ring, as on real brake lamps
    arc_box = pygame.Rect(0, 0, round(size * 0.86), round(size * 0.86))
    arc_box.center = (c, c)
    pygame.draw.arc(surf, white, arc_box, math.radians(120), math.radians(240), line)
    pygame.draw.arc(surf, white, arc_box, math.radians(-60), math.radians(60), line)
    label = {"brake": "!", "park_brake": "P", "anti_lock": "ABS"}.get(key)
    if label:
        font = pygame.font.Font(None, max(8, round(size * (0.32 if len(label) > 1 else 0.5))))
        text = font.render(label, True, white)
        surf.blit(text, text.get_rect(center=(c, c + 1)))
    else:  # brake lining: dashed ring
        for i in range(0, 360, 45):
            a = math.radians(i)
            pygame.draw.circle(surf, white, (c + math.cos(a) * r * 0.55, c + math.sin(a) * r * 0.55),
                               max(1, line // 2 + 1))
    return surf


def tint(surface, color, alpha=255):
    out = surface.copy()
    out.fill((*color, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return out


class E24Cluster:
    def __init__(self, size, fullscreen, source, save_odometer=False):
        pygame.init()
        pygame.display.set_caption("E24 Cluster")
        self.windowed_size = size
        self.source = source
        self.panel = getattr(source, "panel", None)
        if fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            pygame.mouse.set_visible(self.panel is not None)
        else:
            self.screen = pygame.display.set_mode(size)
        self.face_src = pygame.image.load(FACE_FILE).convert()
        self.clock = pygame.time.Clock()
        self.blink_time = 0.0

        self.speed = Smoothed()
        self.rpm = Smoothed()
        self.economy = Smoothed(35.0, rate=3.0)
        self.coolant = Smoothed(100.0, rate=2.0)
        self.fuel = Smoothed(0.0, rate=2.0)

        self.save_odometer = save_odometer
        self.odometer = self._load_odometer()
        self.trip = 0.0
        self.odo_digits = RollingCounter(6, value=self.odometer)
        self.trip_digits = RollingCounter(4, tenths=True)
        self.since_save = 0.0
        self._fit_to_screen()

    # ------------------------------------------------------------ odometer

    def _load_odometer(self):
        try:
            with open(ODOMETER_FILE) as f:
                return float(f.read().strip())
        except (OSError, ValueError):
            return 0.0

    def _store_odometer(self):
        if not self.save_odometer:
            return
        try:
            with open(ODOMETER_FILE, "w") as f:
                f.write(f"{self.odometer:.1f}")
        except OSError as e:
            print(f"Could not save odometer: {e}")

    # ------------------------------------------------------------ layout

    def _fit_to_screen(self):
        """Scale the artwork to the screen (above the control panel, if there
        is one), trimming the empty space above and below the gauges."""
        sw, sh = self.screen.get_size()
        panel_h = PANEL_H if self.panel else 0
        self.panel_rect = pygame.Rect(0, sh - panel_h, sw, panel_h)
        w, h = sw, sh - panel_h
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

        lamp_px = max(8, round(LAMP_SIZE * s))
        self.lamps = {}
        for key, _, color in WARNINGS:
            icon = make_lamp_icon(key, lamp_px)
            self.lamps[key] = (tint(icon, color), tint(icon, (90, 90, 95), 70))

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
        self.draw_odometer(data, dt)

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

        self.draw_lamps(data)

    def draw_odometer(self, data, dt):
        if data.get("trip_reset"):
            self.trip = 0.0
        miles = max(0.0, float(data.get("speed") or 0)) * dt / 3600
        self.odometer += miles
        self.trip = (self.trip + miles) % 1000
        self.since_save += dt
        if self.since_save > 30:
            self._store_odometer()
            self.since_save = 0.0

        self.odo_digits.set_value(self.odometer % 1000000)
        self.trip_digits.set_value(self.trip)
        self.odo_digits.update(dt)
        self.trip_digits.update(dt)
        w, h = round(ODO_DIGIT_W * self.s), round(ODO_DIGIT_H * self.s)
        self.odo_digits.draw(self.screen, self.to_screen(*ODO_CENTER), w, h)
        self.trip_digits.draw(self.screen, self.to_screen(*TRIP_CENTER), w, h)

    def draw_lamps(self, data):
        step = (LAMP_X1 - LAMP_X0) / len(WARNINGS)
        for i, (key, _, _) in enumerate(WARNINGS):
            lit, unlit = self.lamps[key]
            icon = lit if data.get(key) else unlit
            center = self.to_screen(LAMP_X0 + step * (i + 0.5), LAMP_ROW_Y)
            self.screen.blit(icon, icon.get_rect(center=center))

    # ------------------------------------------------------------ main loop

    def run(self, max_frames=None, screenshot=None):
        frames = 0
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            if max_frames is not None:
                dt = 1 / 60  # deterministic stepping for headless runs
            for event in pygame.event.get():
                if self.panel and self.panel.handle_event(event):
                    continue
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_f:
                        self._toggle_fullscreen()

            self.source.update(dt)
            self.draw(self.source.snapshot(), dt)
            if self.panel:
                self.panel.draw(self.screen, self.panel_rect, dt)
            pygame.display.flip()

            frames += 1
            if max_frames is not None and frames >= max_frames:
                running = False

        if screenshot:
            pygame.image.save(self.screen, screenshot)
            print(f"Saved {screenshot}")
        self._store_odometer()
        pygame.quit()

    def _toggle_fullscreen(self):
        if self.screen.get_flags() & pygame.FULLSCREEN:
            self.screen = pygame.display.set_mode(self.windowed_size)
            pygame.mouse.set_visible(True)
        else:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            pygame.mouse.set_visible(self.panel is not None)
        self._fit_to_screen()


def parse_size(text):
    w, h = text.lower().split("x")
    return int(w), int(h)


def main():
    parser = argparse.ArgumentParser(description="E24-style gauge cluster")
    parser.add_argument("--size", type=parse_size,
                        help="window size, e.g. 1280x760, 1366x800 or 1024x600 "
                             "(default 1280x760 with the control panel, 1366x800 without)")
    parser.add_argument("--fullscreen", action="store_true", help="fill the whole screen")
    parser.add_argument("--source", choices=["drive", "sim", "udp"], default="drive",
                        help="drive = you drive with the control panel (default), "
                             "sim = built-in demo drive, udp = JSON packets on --port")
    parser.add_argument("--port", type=int, default=5005, help="UDP port for --source udp")
    parser.add_argument("--frames", type=int, help="render this many frames then exit (testing)")
    parser.add_argument("--screenshot", help="save the last frame to this PNG on exit")
    args = parser.parse_args()

    if args.source == "drive":
        source = DriveSource()
    elif args.source == "sim":
        source = SimulatedCar()
    else:
        source = UdpSource(args.port)
    size = args.size or ((1280, 760) if args.source == "drive" else (1366, 800))
    try:
        # Only real data (UDP from the car) moves the saved odometer
        E24Cluster(size, args.fullscreen, source,
                   save_odometer=args.source == "udp").run(args.frames, args.screenshot)
    finally:
        if hasattr(source, "close"):
            source.close()


if __name__ == "__main__":
    main()
