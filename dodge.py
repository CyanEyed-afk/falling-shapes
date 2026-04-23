#!/usr/bin/env python3
"""
Dodge — minimalist 2D lane-dodge arcade game.
Survive falling shapes as long as possible.

Controls:
    LEFT / RIGHT  — move between lanes (instant snap)
    SPACE         — start / restart
    ESC           — quit
"""

import pygame
import sys
import random

# ─────────────────────────────────────────────────────────────────
# Display setup — portrait window on any device / monitor
# ─────────────────────────────────────────────────────────────────
pygame.init()

_info = pygame.display.Info()
_dw, _dh = _info.current_w, _info.current_h
if _dw <= 0 or _dh <= 0:
    _dw, _dh = 1920, 1080

if _dh > _dw:
    # Portrait screen (phone / tablet) — go full-screen
    SW, SH = _dw, _dh
    screen = pygame.display.set_mode((SW, SH), pygame.FULLSCREEN)
else:
    # Landscape monitor — open a 9:16 portrait window
    SH = int(_dh * 0.92)
    SW = int(SH * 9 / 16)
    screen = pygame.display.set_mode((SW, SH))

pygame.display.set_caption("Dodge")
clock = pygame.time.Clock()
FPS   = 60

# ─────────────────────────────────────────────────────────────────
# Layout constants
# ─────────────────────────────────────────────────────────────────
LANES    = 4
LANE_W   = SW // LANES

SHAPE_W  = int(LANE_W * 0.88)          # ~88 % of lane width
SHAPE_H  = int(SHAPE_W * 0.92)
SX_OFF   = (LANE_W - SHAPE_W) // 2     # x-offset to centre shape in lane

PLAYER_W = int(LANE_W * 0.65)          # ~65 % of lane width
PLAYER_H = int(PLAYER_W * 0.85)
PLAYER_Y = SH - int(SH * 0.11) - PLAYER_H   # rests near bottom

# ─────────────────────────────────────────────────────────────────
# Colour palette
# ─────────────────────────────────────────────────────────────────
C_BG        = (12,  12,  22)
C_LANE      = (20,  20,  36)
C_LANE_LINE = (38,  38,  62)

C_PLAYER    = (130, 220, 255)
C_GLOW      = (60,  130, 195)

C_SQUARE    = (255,  70,  70)
C_CIRCLE    = (255, 205,  45)
C_RECT      = (210,  75, 255)
C_TRI       = ( 70, 255, 145)

C_WHITE     = (240, 240, 255)
C_SCORE     = (160, 210, 255)
C_DIM       = (110, 110, 140)

# ─────────────────────────────────────────────────────────────────
# Difficulty curve
# ─────────────────────────────────────────────────────────────────
BASE_SPEED    = SH * 0.35    # px/s at difficulty 0  (~2.85 s to cross screen)
DIFF_RAMP     = 30.0         # seconds until max difficulty
MAX_SPEED_MUL = 2.5          # speed cap multiplier
SPAWN_START   = 1.9          # initial spawn interval (seconds)
SPAWN_MIN     = 0.45         # minimum spawn interval


def speed_mul(t: float) -> float:
    return 1.0 + (MAX_SPEED_MUL - 1.0) * min(t / DIFF_RAMP, 1.0)


def spawn_interval(t: float) -> float:
    return max(SPAWN_MIN, SPAWN_START - (SPAWN_START - SPAWN_MIN) * min(t / DIFF_RAMP, 1.0))


# ─────────────────────────────────────────────────────────────────
# Fonts
# ─────────────────────────────────────────────────────────────────
f_title  = pygame.font.Font(None, int(SH * 0.10))
f_large  = pygame.font.Font(None, int(SH * 0.065))
f_medium = pygame.font.Font(None, int(SH * 0.045))
f_small  = pygame.font.Font(None, int(SH * 0.030))

# ─────────────────────────────────────────────────────────────────
# Lane helpers
# ─────────────────────────────────────────────────────────────────
def lane_cx(lane: int) -> int:
    """Pixel x of lane centre."""
    return lane * LANE_W + LANE_W // 2


def lane_lx(lane: int) -> int:
    """Pixel x of shape's left edge (centred in lane)."""
    return lane * LANE_W + SX_OFF


# ─────────────────────────────────────────────────────────────────
# Player
# ─────────────────────────────────────────────────────────────────
class Player:
    def __init__(self):
        self.lane = 1          # start in second lane
        self._sync()

    def _sync(self):
        self.cx = lane_cx(self.lane)
        self.lx = self.cx - PLAYER_W // 2

    def move(self, d: int):
        self.lane = max(0, min(LANES - 1, self.lane + d))
        self._sync()

    def hitbox(self) -> pygame.Rect:
        # Slightly shrunken so near-misses feel fair
        mx = int(PLAYER_W * 0.18)
        my = int(PLAYER_H * 0.28)
        return pygame.Rect(self.lx + mx, PLAYER_Y + my,
                           PLAYER_W - 2 * mx, PLAYER_H - my)

    def draw(self, surf: pygame.Surface):
        cx = self.cx
        # Glow silhouette (slightly wider / taller)
        g = [(cx,            PLAYER_Y - 4),
             (self.lx - 4,   PLAYER_Y + PLAYER_H + 3),
             (self.lx + PLAYER_W + 4, PLAYER_Y + PLAYER_H + 3)]
        pygame.draw.polygon(surf, C_GLOW, g)
        # Body — upward-pointing triangle (ship shape)
        b = [(cx,          PLAYER_Y),
             (self.lx,     PLAYER_Y + PLAYER_H),
             (self.lx + PLAYER_W, PLAYER_Y + PLAYER_H)]
        pygame.draw.polygon(surf, C_PLAYER, b)
        # Cockpit dot
        pygame.draw.circle(surf, (210, 245, 255),
                           (cx, PLAYER_Y + int(PLAYER_H * 0.42)),
                           int(PLAYER_W * 0.10))


# ─────────────────────────────────────────────────────────────────
# Shape base class
# ─────────────────────────────────────────────────────────────────
class Shape:
    def __init__(self, lane: int, smul: float):
        self.lane  = lane
        self.y     = float(-SHAPE_H - 10)
        self.speed = BASE_SPEED * smul
        self.alive = True

    def update(self, dt: float):
        self.y += self.speed * dt
        if self.y > SH + 60:
            self.alive = False

    def hitbox(self) -> pygame.Rect:
        raise NotImplementedError

    def draw(self, surf: pygame.Surface):
        raise NotImplementedError


# ─────────────────────────────────────────────────────────────────
# Square — falls at constant speed
# ─────────────────────────────────────────────────────────────────
class Square(Shape):
    def hitbox(self):
        return pygame.Rect(lane_lx(self.lane), int(self.y), SHAPE_W, SHAPE_H)

    def draw(self, surf):
        r = pygame.Rect(lane_lx(self.lane), int(self.y), SHAPE_W, SHAPE_H)
        pygame.draw.rect(surf, C_SQUARE, r, border_radius=5)
        pygame.draw.rect(surf, (255, 140, 140), r, 2, border_radius=5)


# ─────────────────────────────────────────────────────────────────
# Circle — drifts slowly, pauses, then slams fast
# ─────────────────────────────────────────────────────────────────
class Circle(Shape):
    SLOW_MUL  = 0.40
    FAST_MUL  = 3.50
    PAUSE_DUR = 0.55    # seconds held at pause point

    def __init__(self, lane: int, smul: float):
        super().__init__(lane, smul)
        self.rad      = SHAPE_W // 2
        self.slow_spd = BASE_SPEED * smul * self.SLOW_MUL
        self.fast_spd = BASE_SPEED * smul * self.FAST_MUL
        self.pause_at = SH * 0.38          # y where it stops to charge
        self.phase    = 'slow'             # slow → pause → fast
        self.pause_t  = 0.0

    def update(self, dt: float):
        if self.phase == 'slow':
            self.y += self.slow_spd * dt
            if self.y + self.rad >= self.pause_at:
                self.phase   = 'pause'
                self.pause_t = self.PAUSE_DUR
        elif self.phase == 'pause':
            self.pause_t -= dt
            if self.pause_t <= 0:
                self.phase = 'fast'
        else:
            self.y += self.fast_spd * dt
        if self.y > SH + 60:
            self.alive = False

    def hitbox(self):
        r  = int(self.rad * 0.78)
        cx = lane_cx(self.lane)
        cy = int(self.y) + self.rad
        return pygame.Rect(cx - r, cy - r, r * 2, r * 2)

    def draw(self, surf):
        cx = lane_cx(self.lane)
        cy = int(self.y) + self.rad
        pygame.draw.circle(surf, C_CIRCLE, (cx, cy), self.rad)
        pygame.draw.circle(surf, (255, 235, 120), (cx, cy), self.rad, 2)
        if self.phase == 'pause':
            # Growing orange core signals the slam is loading
            charge = 1.0 - self.pause_t / self.PAUSE_DUR
            ir = int(self.rad * 0.55 * charge)
            if ir > 1:
                pygame.draw.circle(surf, (255, 110, 30), (cx, cy), ir)
        elif self.phase == 'fast':
            # Bright ring when slamming
            pygame.draw.circle(surf, (255, 190, 60), (cx, cy), self.rad, 3)


# ─────────────────────────────────────────────────────────────────
# Rectangle — enters fast, brakes hard near the player
# ─────────────────────────────────────────────────────────────────
class Rectangle(Shape):
    FAST_MUL = 2.8
    SLOW_MUL = 0.50

    def __init__(self, lane: int, smul: float):
        super().__init__(lane, smul)
        self.rh       = int(SHAPE_H * 0.52)     # wide plank silhouette
        self.fast_spd = BASE_SPEED * smul * self.FAST_MUL
        self.slow_spd = BASE_SPEED * smul * self.SLOW_MUL
        self.brake_y  = SH * 0.55               # braking begins here

    def update(self, dt: float):
        if self.y < self.brake_y:
            self.y += self.fast_spd * dt
        else:
            # Lerp from fast to slow over the lower 35 % of screen
            p = min((self.y - self.brake_y) / (SH * 0.35), 1.0)
            self.y += (self.fast_spd + (self.slow_spd - self.fast_spd) * p) * dt
        if self.y > SH + 60:
            self.alive = False

    def hitbox(self):
        return pygame.Rect(lane_lx(self.lane), int(self.y), SHAPE_W, self.rh)

    def draw(self, surf):
        r = pygame.Rect(lane_lx(self.lane), int(self.y), SHAPE_W, self.rh)
        pygame.draw.rect(surf, C_RECT, r, border_radius=4)
        pygame.draw.rect(surf, (230, 150, 255), r, 2, border_radius=4)


# ─────────────────────────────────────────────────────────────────
# Triangle — falls normally, then jumps one lane at mid-screen
# ─────────────────────────────────────────────────────────────────
class Triangle(Shape):
    def __init__(self, lane: int, smul: float):
        super().__init__(lane, smul)
        # Choose jump direction, clipped to valid lane range
        dirs = ([-1] if lane > 0 else []) + ([1] if lane < LANES - 1 else [])
        self.jdir    = random.choice(dirs) if dirs else 0
        self.jump_at = SH * 0.45      # y at which it jumps
        self.jumped  = False

    def update(self, dt: float):
        self.y += self.speed * dt
        if not self.jumped and self.y >= self.jump_at:
            self.jumped = True
            self.lane   = max(0, min(LANES - 1, self.lane + self.jdir))
        if self.y > SH + 60:
            self.alive = False

    def hitbox(self):
        cx     = lane_cx(self.lane)
        margin = int(SHAPE_W * 0.15)
        return pygame.Rect(cx - SHAPE_W // 2 + margin,
                           int(self.y) + int(SHAPE_H * 0.32),
                           SHAPE_W - 2 * margin,
                           int(SHAPE_H * 0.68))

    def draw(self, surf):
        cx  = lane_cx(self.lane)
        tip = (cx,               int(self.y) + SHAPE_H)   # tip points at player
        bl  = (cx - SHAPE_W // 2, int(self.y))
        br  = (cx + SHAPE_W // 2, int(self.y))
        pygame.draw.polygon(surf, C_TRI, [tip, bl, br])
        pygame.draw.polygon(surf, (150, 255, 195), [tip, bl, br], 2)
        # Arrow hinting the coming lane jump (shown before the jump fires)
        if not self.jumped and self.jdir:
            ay = int(self.y + SHAPE_H * 0.42)
            ax = cx + self.jdir * int(LANE_W * 0.38)
            pygame.draw.line(surf, (180, 255, 210), (cx, ay), (ax, ay), 2)
            head = [(ax, ay),
                    (ax - self.jdir * 9, ay - 5),
                    (ax - self.jdir * 9, ay + 5)]
            pygame.draw.polygon(surf, (180, 255, 210), head)


# ─────────────────────────────────────────────────────────────────
# Spawner — fair shape generation
# ─────────────────────────────────────────────────────────────────
_SHAPE_POOL    = [Square, Circle, Rectangle, Triangle]
_SHAPE_WEIGHTS = [4, 2, 2, 2]


class Spawner:
    def __init__(self):
        self.timer = 0.0

    def update(self, dt: float, shapes: list, t: float, smul: float):
        self.timer += dt
        if self.timer >= spawn_interval(t):
            self.timer = 0.0
            self._try_spawn(shapes, smul)

    @staticmethod
    def _danger_lanes(shapes: list) -> set:
        """Lanes that have a shape already in the lower screen region."""
        return {s.lane for s in shapes if s.y > SH * 0.42}

    @staticmethod
    def _top_lanes(shapes: list) -> set:
        """Lanes occupied near the top — avoid double-stacking on spawn."""
        return {s.lane for s in shapes if s.y < SHAPE_H * 2.5}

    def _try_spawn(self, shapes: list, smul: float):
        # Fairness: always keep at least one lane free in the danger zone
        if len(self._danger_lanes(shapes)) >= LANES - 1:
            return
        free = [l for l in range(LANES) if l not in self._top_lanes(shapes)]
        if not free:
            return
        lane = random.choice(free)
        cls  = random.choices(_SHAPE_POOL, weights=_SHAPE_WEIGHTS, k=1)[0]
        shapes.append(cls(lane, smul))


# ─────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────
def draw_overlay(surf: pygame.Surface, rgba=(0, 0, 0, 160)):
    ov = pygame.Surface((SW, SH), pygame.SRCALPHA)
    ov.fill(rgba)
    surf.blit(ov, (0, 0))


def blit_centred(surf, text_surf, cy):
    surf.blit(text_surf,
              (SW // 2 - text_surf.get_width() // 2, cy))


# ─────────────────────────────────────────────────────────────────
# Game states
# ─────────────────────────────────────────────────────────────────
START = 'start'
PLAY  = 'play'
DEAD  = 'dead'


# ─────────────────────────────────────────────────────────────────
# Main game object
# ─────────────────────────────────────────────────────────────────
class Game:
    def __init__(self):
        self.state   = START
        self.best    = 0.0
        self._init_round()

    def _init_round(self):
        self.player  = Player()
        self.shapes  = []
        self.spawner = Spawner()
        self.time    = 0.0

    # ── update ────────────────────────────────
    def update(self, dt: float):
        if self.state != PLAY:
            return

        self.time += dt
        smul = speed_mul(self.time)

        self.spawner.update(dt, self.shapes, self.time, smul)

        for s in self.shapes:
            s.update(dt)
        self.shapes = [s for s in self.shapes if s.alive]

        ph = self.player.hitbox()
        for s in self.shapes:
            if s.hitbox().colliderect(ph):
                self.best  = max(self.best, self.time)
                self.state = DEAD
                return

    # ── input ─────────────────────────────────
    def key_down(self, key: int) -> bool:
        """Return False to signal quit."""
        if key == pygame.K_ESCAPE:
            return False

        if self.state == START:
            if key == pygame.K_SPACE:
                self._init_round()
                self.state = PLAY

        elif self.state == PLAY:
            if key == pygame.K_LEFT:
                self.player.move(-1)
            elif key == pygame.K_RIGHT:
                self.player.move(1)

        elif self.state == DEAD:
            if key == pygame.K_SPACE:
                self._init_round()
                self.state = PLAY

        return True

    # ── draw ──────────────────────────────────
    def draw(self):
        screen.fill(C_BG)
        self._draw_lanes()
        for s in self.shapes:
            s.draw(screen)
        self.player.draw(screen)
        self._draw_hud()

        if self.state == START:
            self._draw_start()
        elif self.state == DEAD:
            self._draw_dead()

        pygame.display.flip()

    def _draw_lanes(self):
        for i in range(LANES):
            r = pygame.Rect(i * LANE_W + 1, 0, LANE_W - 2, SH)
            pygame.draw.rect(screen, C_LANE, r)
        for i in range(1, LANES):
            pygame.draw.line(screen, C_LANE_LINE,
                             (i * LANE_W, 0), (i * LANE_W, SH), 1)

    def _draw_hud(self):
        t_surf = f_medium.render(f"{self.time:.1f}s", True, C_SCORE)
        screen.blit(t_surf, (8, 8))
        if self.best > 0:
            b_surf = f_small.render(f"best {self.best:.1f}s", True, C_DIM)
            screen.blit(b_surf, (8, 8 + t_surf.get_height() + 2))

    def _draw_start(self):
        draw_overlay(screen, (0, 0, 12, 175))
        cy = SH // 3

        blit_centred(screen, f_title.render("DODGE", True, C_WHITE), cy)
        blit_centred(screen, f_medium.render("← → to move", True, C_DIM),
                     cy + int(SH * 0.13))
        blit_centred(screen, f_medium.render("SPACE  to start", True, C_SCORE),
                     cy + int(SH * 0.20))

        # Mini shape legend
        legend = [
            (C_SQUARE, "Square   – steady fall"),
            (C_CIRCLE, "Circle   – slow, pause, slam"),
            (C_RECT,   "Rect     – fast then brakes"),
            (C_TRI,    "Triangle – hops a lane mid-fall"),
        ]
        ly = SH - int(SH * 0.30)
        for col, label in legend:
            dot_r = int(SH * 0.011)
            lw    = f_small.size(label)[0]
            lx    = SW // 2 - lw // 2
            pygame.draw.circle(screen, col, (lx - dot_r - 6, ly + dot_r), dot_r)
            screen.blit(f_small.render(label, True, (150, 150, 175)), (lx, ly))
            ly += int(SH * 0.055)

    def _draw_dead(self):
        draw_overlay(screen, (18, 0, 0, 175))
        cy = SH // 3

        blit_centred(screen, f_large.render("GAME  OVER", True, (255, 85, 85)), cy)
        blit_centred(screen,
                     f_medium.render(f"Survived  {self.time:.1f} s", True, C_WHITE),
                     cy + int(SH * 0.12))
        blit_centred(screen,
                     f_small.render(f"Best  {self.best:.1f} s", True, C_SCORE),
                     cy + int(SH * 0.19))
        blit_centred(screen,
                     f_small.render("SPACE – restart     ESC – quit", True, C_DIM),
                     cy + int(SH * 0.27))


# ─────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────
def main():
    game = Game()
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)     # clamp: prevents shapes teleporting after window focus loss

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if not game.key_down(event.key):
                    running = False

        game.update(dt)
        game.draw()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
