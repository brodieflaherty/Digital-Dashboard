"""
Vehicle controls drawn with pygame: gas and brake pedals, a turn signal stalk,
warning lamp switches and a trip reset button.

The panel only holds the driver's inputs. Whoever owns it (the E24 cluster or
vehicle_controls.py) reads them each frame and feeds the engine and display.

Mouse: click and hold a pedal, click the stalk up or down, click a lamp to
toggle it.

Keys:
    Up / Down      hold for gas / brake
    Left / Right   turn signal on, press again to cancel
    1 to 8         toggle the warning lamps
    T              reset the trip meter
"""

import math
import os

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))

PANEL_H = 230

BG = (30, 30, 32)
SECTION_BG = (44, 44, 48)
SECTION_EDGE = (70, 70, 76)
TEXT = (230, 230, 230)
DIM_TEXT = (150, 150, 155)
BUTTON_OFF = (70, 70, 76)
TURN_ON = (40, 220, 90)

# key name, label, colour when lit (same keys the displays read over UDP)
WARNINGS = [
    ("brake", "Brake", (225, 45, 40)),
    ("park_brake", "Park Brake", (225, 45, 40)),
    ("anti_lock", "Anti-Lock", (240, 170, 20)),
    ("brake_lining", "Brake Lining", (240, 170, 20)),
    ("oil", "Oil", (225, 45, 40)),
    ("battery", "Battery", (225, 45, 40)),
    ("fog_lights", "Fog Lights", (40, 200, 80)),
    ("high_beams", "High Beams", (50, 110, 255)),
]
WARNING_COLORS = {key: color for key, _, color in WARNINGS}


def load_image(name):
    try:
        return pygame.image.load(os.path.join(HERE, name)).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print(f"Warning: could not load {name}")
        return None


def scale_to_height(image, height):
    w, h = image.get_size()
    return pygame.transform.smoothscale(image, (round(w * height / h), height))


class ControlPanel:
    def __init__(self):
        self.throttle = False
        self.brake = False
        self.turn = 0                      # -1 left, 0 off, 1 right
        self.warnings = {key: False for key, _, _ in WARNINGS}
        self._trip_reset = False

        self._keys_gas = False
        self._keys_brake = False
        self._mouse_on = None              # "gas" or "brake" while held
        self._blink = 0.0
        self.readout = {}

        self.rect = pygame.Rect(0, 0, 0, 0)
        self._layout_for = None
        self._loaded = False

    def _load(self):
        """Fonts and images, loaded on first draw (they need a pygame window)."""
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 18)
        self.big = pygame.font.Font(None, 30)
        self.gas_src = load_image("gas_pedal.png")
        self.brake_src = load_image("brake_pedal.png")
        self.stalk_src = load_image("blinker.png")
        self._loaded = True

    # ------------------------------------------------------------ outputs

    def turn_signals(self):
        return {"left_turn": self.turn == -1, "right_turn": self.turn == 1}

    def consume_trip_reset(self):
        """True once after the trip button is pressed."""
        pressed, self._trip_reset = self._trip_reset, False
        return pressed

    # ------------------------------------------------------------ layout

    def _layout(self, rect):
        if not self._loaded:
            self._load()
        if self._layout_for == tuple(rect):
            return
        self._layout_for = tuple(rect)
        self.rect = pygame.Rect(rect)
        pad = 12
        x, y, w, h = self.rect.x + pad, self.rect.y + pad, self.rect.w - 2 * pad, self.rect.h - 2 * pad

        pedals_w = min(380, int(w * 0.30))
        stalk_w = min(330, int(w * 0.25))
        self.pedal_box = pygame.Rect(x, y, pedals_w, h)
        self.stalk_box = pygame.Rect(self.pedal_box.right + pad, y, stalk_w, h)
        self.warn_box = pygame.Rect(self.stalk_box.right + pad, y, x + w - self.stalk_box.right - pad, h)

        # Pedals on the left of their box, readout on the right
        ph = h - 58
        self.gas_img = scale_to_height(self.gas_src, ph) if self.gas_src else None
        self.brake_img = scale_to_height(self.brake_src, ph) if self.brake_src else None
        pw = self.gas_img.get_width() if self.gas_img else 80
        top = self.pedal_box.y + 30
        self.brake_rect = pygame.Rect(self.pedal_box.x + 14, top, pw, ph)
        self.gas_rect = pygame.Rect(self.brake_rect.right + 16, top, pw, ph)
        self.readout_x = self.gas_rect.right + 20

        # Stalk pivots on the right of its box
        sb = self.stalk_box
        self.stalk_pivot = (sb.right - 44, sb.centery + 22)
        self.stalk_len = min(sb.w - 90, 220)
        if self.stalk_src:
            self.stalk_img = pygame.transform.smoothscale(
                self.stalk_src, (self.stalk_len, max(8, round(self.stalk_len * 43 / 377))))
        else:
            self.stalk_img = None
        self.stalk_hit = sb.inflate(-10, -34).move(0, 12)

        # Warning switches: 4 x 2 grid plus the trip button underneath
        wb = self.warn_box
        cols, rows = 4, 2
        gx, gy = wb.x + 12, wb.y + 32
        bw = (wb.w - 24 - (cols - 1) * 8) // cols
        bh = 44
        self.warn_rects = {}
        for i, (key, _, _) in enumerate(WARNINGS):
            c, r = i % cols, i // cols
            self.warn_rects[key] = pygame.Rect(gx + c * (bw + 8), gy + r * (bh + 8), bw, bh)
        self.trip_rect = pygame.Rect(gx, gy + rows * (bh + 8) + 6, min(220, wb.w - 24), 38)

    # ------------------------------------------------------------ input

    def handle_event(self, event):
        """Returns True if the panel used the event."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self._keys_gas = True
            elif event.key == pygame.K_DOWN:
                self._keys_brake = True
            elif event.key == pygame.K_LEFT:
                self.turn = 0 if self.turn == -1 else -1
            elif event.key == pygame.K_RIGHT:
                self.turn = 0 if self.turn == 1 else 1
            elif pygame.K_1 <= event.key <= pygame.K_8:
                self._toggle(WARNINGS[event.key - pygame.K_1][0])
            elif event.key == pygame.K_t:
                self._trip_reset = True
            else:
                return False
        elif event.type == pygame.KEYUP:
            if event.key == pygame.K_UP:
                self._keys_gas = False
            elif event.key == pygame.K_DOWN:
                self._keys_brake = False
            else:
                return False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._layout_for is None or not self.rect.collidepoint(event.pos):
                return False
            pos = event.pos
            if self.gas_rect.collidepoint(pos):
                self._mouse_on = "gas"
            elif self.brake_rect.collidepoint(pos):
                self._mouse_on = "brake"
            elif self.stalk_hit.collidepoint(pos):
                third = self.stalk_hit.h / 3
                if pos[1] < self.stalk_hit.y + third:
                    self.turn = 0 if self.turn == 1 else 1      # stalk up = right
                elif pos[1] > self.stalk_hit.bottom - third:
                    self.turn = 0 if self.turn == -1 else -1    # stalk down = left
                else:
                    self.turn = 0
            elif self.trip_rect.collidepoint(pos):
                self._trip_reset = True
            else:
                for key, r in self.warn_rects.items():
                    if r.collidepoint(pos):
                        self._toggle(key)
                        break
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self._mouse_on is None:
                return False
            self._mouse_on = None
        elif event.type == pygame.MOUSEMOTION and self._mouse_on:
            # Sliding off a pedal lets go of it, like the old Tk version
            r = self.gas_rect if self._mouse_on == "gas" else self.brake_rect
            if not r.collidepoint(event.pos):
                self._mouse_on = None
        elif event.type == pygame.WINDOWFOCUSLOST:
            self._keys_gas = self._keys_brake = False
            self._mouse_on = None
        else:
            return False
        self._update_pedals()
        return True

    def _toggle(self, key):
        self.warnings[key] = not self.warnings[key]

    def _update_pedals(self):
        self.throttle = self._keys_gas or self._mouse_on == "gas"
        self.brake = self._keys_brake or self._mouse_on == "brake"

    # ------------------------------------------------------------ drawing

    def _section(self, surf, rect, title):
        pygame.draw.rect(surf, SECTION_BG, rect, border_radius=10)
        pygame.draw.rect(surf, SECTION_EDGE, rect, 1, border_radius=10)
        surf.blit(self.font.render(title, True, DIM_TEXT), (rect.x + 12, rect.y + 9))

    def _pedal(self, surf, img, rect, pressed, label, key_hint):
        offset = 5 if pressed else 0
        if pressed:
            glow = rect.inflate(8, 8).move(0, offset)
            pygame.draw.rect(surf, (255, 120, 40), glow, 3, border_radius=8)
        if img:
            surf.blit(img, rect.move(0, offset))
        else:
            pygame.draw.rect(surf, (90, 90, 90), rect.move(0, offset), border_radius=6)
        text = self.small.render(f"{label}  {key_hint}", True, TEXT if pressed else DIM_TEXT)
        surf.blit(text, text.get_rect(midtop=(rect.centerx, rect.bottom + 6)))

    def _arrow(self, surf, center, direction, lit):
        cx, cy = center
        d, w, h = direction, 34, 26
        pts = [(cx + d * w / 2, cy), (cx, cy - h / 2), (cx, cy - h / 5),
               (cx - d * w / 2, cy - h / 5), (cx - d * w / 2, cy + h / 5),
               (cx, cy + h / 5), (cx, cy + h / 2)]
        pygame.draw.polygon(surf, TURN_ON if lit else (75, 75, 80), pts)

    def draw(self, surf, rect, dt):
        self._layout(rect)
        self._blink = (self._blink + dt) % 0.66
        blink_on = self._blink < 0.33

        pygame.draw.rect(surf, BG, self.rect)

        # Pedals and readout
        self._section(surf, self.pedal_box, "PEDALS")
        self._pedal(surf, self.brake_img, self.brake_rect, self.brake, "BRAKE", "[Down]")
        self._pedal(surf, self.gas_img, self.gas_rect, self.throttle, "GAS", "[Up]")
        ry = self.pedal_box.y + 40
        for label, value in self.readout.items():
            surf.blit(self.small.render(label, True, DIM_TEXT), (self.readout_x, ry))
            surf.blit(self.big.render(value, True, TEXT), (self.readout_x, ry + 15))
            ry += 46

        # Turn signal stalk
        self._section(surf, self.stalk_box, "TURN SIGNAL  [Left / Right]")
        px, py = self.stalk_pivot
        angle = {-1: -18, 0: 0, 1: 18}[self.turn]     # degrees, up = right turn
        if self.stalk_img:
            rotated = pygame.transform.rotozoom(self.stalk_img, -angle, 1.0)
            # Keep the stalk's right end on the pivot
            a = math.radians(angle)
            cx = px - math.cos(a) * self.stalk_len / 2
            cy = py - math.sin(a) * self.stalk_len / 2
            surf.blit(rotated, rotated.get_rect(center=(cx, cy)))
        pygame.draw.circle(surf, (20, 20, 22), (px, py), 16)
        pygame.draw.circle(surf, SECTION_EDGE, (px, py), 16, 2)
        ay = self.stalk_box.y + 50
        self._arrow(surf, (self.stalk_box.right - 92, ay), -1, self.turn == -1 and blink_on)
        self._arrow(surf, (self.stalk_box.right - 44, ay), 1, self.turn == 1 and blink_on)
        hint = self.small.render("up = right, down = left", True, DIM_TEXT)
        surf.blit(hint, hint.get_rect(bottomleft=(self.stalk_box.x + 12, self.stalk_box.bottom - 8)))

        # Warning lamp switches
        self._section(surf, self.warn_box, "WARNING LAMPS  [1 to 8]")
        for i, (key, label, color) in enumerate(WARNINGS):
            r = self.warn_rects[key]
            on = self.warnings[key]
            pygame.draw.rect(surf, color if on else BUTTON_OFF, r, border_radius=7)
            text = self.font.render(label, True, (15, 15, 15) if on else TEXT)
            surf.blit(text, text.get_rect(center=(r.centerx, r.centery - 5)))
            hint = self.small.render(str(i + 1), True, (40, 40, 40) if on else DIM_TEXT)
            surf.blit(hint, hint.get_rect(center=(r.centerx, r.bottom - 9)))

        pygame.draw.rect(surf, (210, 140, 40), self.trip_rect, border_radius=7)
        text = self.font.render("Reset Trip  [T]", True, (15, 15, 15))
        surf.blit(text, text.get_rect(center=self.trip_rect.center))
