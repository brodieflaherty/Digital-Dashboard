"""
Rolling odometer and trip meter digits for the E24 cluster, ported from the
Tkinter dashboard (display.py).

Each digit is a wheel. When its value changes it rolls upward to the new
number, the way a mechanical odometer does, and it always rolls forward: a
trip reset spins each wheel round to 0.
"""

import pygame

ROLL_SPEED = 9.0        # digits per second, same pace as display.py

WHEEL_BG = (12, 12, 12)
WHEEL_EDGE = (68, 68, 68)
WHEEL_TEXT = (235, 235, 235)
TENTHS_BG = (235, 235, 235)
TENTHS_TEXT = (12, 12, 12)


class DigitWheel:
    def __init__(self, value=0):
        self.position = float(value % 10)   # 0.0 to <10.0, fraction = mid-roll
        self.target = value % 10

    def set_value(self, value):
        self.target = value % 10

    def update(self, dt):
        distance = (self.target - self.position) % 10
        if distance < 1e-6:
            self.position = float(self.target)
            return
        self.position = (self.position + min(distance, ROLL_SPEED * dt)) % 10


class RollingCounter:
    """A row of digit wheels. With `tenths=True` the last wheel shows tenths
    (white wheel, decimal point before it), as on the trip meter."""

    def __init__(self, num_digits, tenths=False, value=0.0):
        self.tenths = tenths
        self.max_count = 10 ** num_digits - 1
        self.wheels = [DigitWheel() for _ in range(num_digits)]
        self.set_value(value, snap=True)
        self._glyphs = {}

    def set_value(self, value, snap=False):
        count = int(value * 10) if self.tenths else int(value)
        count = max(0, min(count, self.max_count))
        for wheel in reversed(self.wheels):
            wheel.set_value(count % 10)
            if snap:
                wheel.position = float(count % 10)
            count //= 10

    def update(self, dt):
        for wheel in self.wheels:
            wheel.update(dt)

    def _glyph_set(self, height, color):
        key = (height, color)
        if key not in self._glyphs:
            font = pygame.font.SysFont("couriernew,courier,dejavusansmono,monospace",
                                       max(6, round(height * 0.78)), bold=True)
            self._glyphs[key] = [font.render(str(d), True, color) for d in range(10)]
        return self._glyphs[key]

    def draw(self, surface, center, digit_w, digit_h):
        n = len(self.wheels)
        gap = round(digit_w * 0.5) if self.tenths else 0
        total = n * digit_w + gap
        left = round(center[0] - total / 2)
        top = round(center[1] - digit_h / 2)
        edge = max(1, round(digit_h / 30))

        for i, wheel in enumerate(self.wheels):
            is_tenths = self.tenths and i == n - 1
            x = left + i * digit_w + (gap if is_tenths else 0)
            window = pygame.Rect(x, top, digit_w, digit_h)
            pygame.draw.rect(surface, TENTHS_BG if is_tenths else WHEEL_BG, window)

            glyphs = self._glyph_set(digit_h, TENTHS_TEXT if is_tenths else WHEEL_TEXT)
            current = int(wheel.position) % 10
            frac = wheel.position - int(wheel.position)
            shift = frac * digit_h
            old_clip = surface.get_clip()
            surface.set_clip(window.clip(old_clip) if old_clip else window)
            # Current digit slides up and out, the next one rolls in from below
            for digit, cy in ((current, window.centery - shift),
                              ((current + 1) % 10, window.centery + digit_h - shift)):
                glyph = glyphs[digit]
                surface.blit(glyph, glyph.get_rect(center=(window.centerx, round(cy))))
            surface.set_clip(old_clip)
            pygame.draw.rect(surface, WHEEL_EDGE, window, edge)

        if self.tenths:
            r = max(1, round(digit_h * 0.06))
            dot_x = left + (n - 1) * digit_w + gap / 2
            pygame.draw.circle(surface, WHEEL_TEXT, (round(dot_x), top + digit_h - 3 * r), r)
