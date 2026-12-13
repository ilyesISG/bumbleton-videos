"""Extra sets and props for mystery-style episodes: plaza with giant doors, chamber, bank, bakery,
bedroom, night street with lit windows, crowd, suitcase, cake, calendar, countdown board."""
import math
import numpy as np
from r3d import Soup, rot_y
import cine_world as cw
from cine_world import house, lamp, tree, dark

STONE = (0.40, 0.43, 0.40)
SEG = {'0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg', '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}


def digits(s, oid, text, cx, cy, cz, h=2.0, col=(1.0, 0.25, 0.2), glow=0.9):
    """Seven-segment digits on a wall facing -z, centred at (cx, cy, cz). Non-digits are skipped (spaces advance)."""
    w = h * 0.55; gap = h * 0.25; t = h * 0.12
    n = len(text); total = n * w + (n - 1) * gap; x0 = cx + total / 2 - w / 2     # camera looks +z, so screen-right is -x
    for i, ch in enumerate(text):
        x = x0 - i * (w + gap)
        for sg in SEG.get(ch, ''):
            if sg == 'a': c, sz = (x, cy + h / 2), (w, t)
            elif sg == 'g': c, sz = (x, cy), (w, t)
            elif sg == 'd': c, sz = (x, cy - h / 2), (w, t)
            elif sg == 'b': c, sz = (x - w / 2, cy + h / 4), (t, h / 2)
            elif sg == 'c': c, sz = (x - w / 2, cy - h / 4), (t, h / 2)
            elif sg == 'f': c, sz = (x + w / 2, cy + h / 4), (t, h / 2)
            else: c, sz = (x + w / 2, cy - h / 4), (t, h / 2)
            s.box(oid, (c[0], c[1], cz), (sz[0], sz[1], 0.12), col, glow=glow, bias=0.3)


def person(s, x, z, shirt, pants=(0.2, 0.2, 0.3), skin=(0.97, 0.80, 0.25), yaw=math.pi, k=1.0, hair=(0.2, 0.15, 0.1)):
    """Cheap background person (about 40 quads)."""
    o = s.new_obj((x, 2.0 * k, z))
    s.box(o, (x, 0.6 * k, z), (0.8 * k, 1.2 * k, 0.55 * k), pants)
    s.box(o, (x, 1.8 * k, z), (1.1 * k, 1.2 * k, 0.6 * k), shirt)
    s.box(o, (x - 0.72 * k, 1.8 * k, z), (0.35 * k, 1.2 * k, 0.4 * k), shirt)
    s.box(o, (x + 0.72 * k, 1.8 * k, z), (0.35 * k, 1.2 * k, 0.4 * k), shirt)
    s.box(o, (x, 2.9 * k, z), (0.85 * k, 0.85 * k, 0.85 * k), skin)
    s.box(o, (x, 3.4 * k, z), (0.9 * k, 0.2 * k, 0.9 * k), hair)


CROWD_COLS = [(0.85, 0.3, 0.3), (0.3, 0.55, 0.9), (0.95, 0.8, 0.3), (0.4, 0.75, 0.45), (0.7, 0.45, 0.85), (0.9, 0.55, 0.3), (0.5, 0.5, 0.55)]


def crowd(s, x0, x1, z0, z1, n, seed=3):
    r = np.random.RandomState(seed)
    for i in range(n):
        x = r.uniform(x0, x1); z = r.uniform(z0, z1)
        person(s, x, z, CROWD_COLS[i % len(CROWD_COLS)], skin=[(0.97, 0.80, 0.25), (0.85, 0.65, 0.45), (0.6, 0.42, 0.3)][i % 3], k=r.uniform(0.9, 1.1))


def ground(s, zmax=52, col=(0.74, 0.69, 0.60), tile=1.5, half=10):
    g = s.new_obj((0, 0, 0), far=True)
    for ix in range(-half, half):
        for iz in range(-8, int(zmax / tile) + 1):
            jit = 0.035 * (((ix * 7 + iz * 13 + ix * iz * 3) % 7) - 3)
            c = tuple(min(1, max(0, b + jit)) for b in col)
            s.quad(g, [(ix * tile, 0, iz * tile), ((ix + 1) * tile, 0, iz * tile), ((ix + 1) * tile, 0, (iz + 1) * tile), (ix * tile, 0, (iz + 1) * tile)], c, center=(ix * tile + 1, -3, iz * tile + 1))
    return g


def building_row(s, zs, i0=0):
    for i, z in enumerate(zs):
        house(s, -19.0, z + (i % 2), 1, i + i0)
        house(s, 19.0, z + 4 + (i % 2), -1, i + i0 + 2)


# ------------------------------------------------------------------ plaza with the two giant doors
def build_plaza(tod='day'):
    s = Soup()
    ground(s, zmax=50, half=11)
    gcol = (0.35, 0.60, 0.3)
    g2 = s.new_obj((0, 0, 0), far=True)
    for sx in (-1, 1):
        s.quad(g2, [(sx * 16.5, -0.01, -30), (sx * 120, -0.01, -30), (sx * 120, -0.01, 50), (sx * 16.5, -0.01, 50)], gcol, center=(sx * 60, -4, 10))
    building_row(s, list(range(-16, 44, 10)))
    # rock wall + doors
    wl = s.new_obj((0, 22, 58))
    s.box(wl, (0, 22, 58), (200, 46, 16), (0.32, 0.36, 0.32))
    for i, (wx, wy, ww, wh) in enumerate(((-34, 38, 30, 12), (-8, 44, 40, 10), (30, 40, 36, 14), (60, 34, 30, 14), (-62, 36, 34, 12))):
        o = s.new_obj((wx, wy, 49))
        s.box(o, (wx, wy, 49.2), (ww, wh, 2.4), tuple(c * (0.9 + 0.08 * (i % 3)) for c in (0.34, 0.38, 0.34)))
    for dx, col, gl in ((-6.2, (0.12, 0.85, 0.35), 0.75), (6.2, (0.015, 0.015, 0.02), 0.0)):
        fr = s.new_obj((dx, 12, 49.5))
        s.box(fr, (dx, 12.5, 49.6), (10.4, 25.0, 1.8), (0.55, 0.57, 0.55))
        d = s.new_obj((dx, 12, 48.5))
        s.box(d, (dx, 11.5, 48.6), (8.2, 23.0, 0.6), col, glow=gl, bias=0.5)
    # barriers + crowd
    for bx in range(-14, 16, 3):
        o = s.new_obj((bx, 1, 40))
        s.box(o, (bx, 1.2, 40), (0.3, 2.4, 0.3), (0.85, 0.2, 0.2)); s.box(o, (bx + 1.5, 2.0, 40), (3.0, 0.2, 0.2), (0.95, 0.95, 0.95))
    crowd(s, -16, 16, 41.5, 46.5, 22, seed=5)
    for z in (-6, 6, 18, 30):
        lamp(s, -12.5, z, lit=(tod in ('night', 'dusk'))); lamp(s, 12.5, z + 3, lit=(tod in ('night', 'dusk')))
    return s.finalize()


# ------------------------------------------------------------------ the chamber between the doors
def build_chamber(tod='dread'):
    s = Soup()
    f = s.new_obj((0, 0, 0), far=True)
    for ix in range(-6, 6):
        for iz in range(-10, 10):
            c = (0.30, 0.33, 0.35) if (ix + iz) % 2 else (0.25, 0.28, 0.30)
            s.quad(f, [(ix * 2, 0, iz * 2), ((ix + 1) * 2, 0, iz * 2), ((ix + 1) * 2, 0, (iz + 1) * 2), (ix * 2, 0, (iz + 1) * 2)], c, center=(ix * 2 + 1, -3, iz * 2 + 1))
    w = s.new_obj((0, 6, 22))
    s.box(w, (0, 7, 18.4), (24, 14, 0.8), (0.34, 0.37, 0.40))
    for sx in (-1, 1):
        o = s.new_obj((sx * 12, 7, 4))
        s.box(o, (sx * 12.4, 7, 2), (0.8, 14, 44), (0.30, 0.33, 0.36))
    # doors: green left, void right
    for dx, col, gl in ((-6.2, (0.12, 0.95, 0.4), 1.0), (6.2, (0.0, 0.0, 0.0), 0.0)):
        fr = s.new_obj((dx, 6, 17.5))
        s.box(fr, (dx, 6.0, 17.5), (6.2, 12.4, 0.9), (0.5, 0.52, 0.5))
        d = s.new_obj((dx, 6, 17.0))
        s.box(d, (dx, 5.8, 17.0), (5.0, 11.4, 0.5), col, glow=gl, bias=0.5)
    # ceiling lights
    for z in (-4, 6, 14):
        for sx in (-1, 1):
            o = s.new_obj((sx * 8, 13.8, z)); s.box(o, (sx * 8, 13.8, z), (2.4, 0.2, 2.4), (0.8, 1.0, 0.9), glow=0.8)
    return s.finalize()


def room_shell(s, wall=(0.86, 0.80, 0.70), floor_a=(0.66, 0.48, 0.32), floor_b=(0.60, 0.42, 0.28), h=11.0, back=12.5):
    f = s.new_obj((0, 0, 0), far=True)
    for ix in range(-10, 10):
        for iz in range(-12, 7):
            c = floor_a if (ix + iz) % 2 else floor_b
            s.quad(f, [(ix * 2, 0, iz * 2), ((ix + 1) * 2, 0, iz * 2), ((ix + 1) * 2, 0, (iz + 1) * 2), (ix * 2, 0, (iz + 1) * 2)], c, center=(ix * 2 + 1, -3, iz * 2 + 1))
    w = s.new_obj((0, h / 2, back))
    s.box(w, (0, h / 2, back + 0.3), (44, h, 0.6), wall)
    s.box(w, (0, 0.35, back - 0.1), (44, 0.7, 0.3), dark(wall, 0.6), bias=0.2)
    for sx in (-1, 1):
        o = s.new_obj((sx * 20, h / 2, 0))
        s.box(o, (sx * 20.3, h / 2, -6), (0.6, h, 40), wall)


def window(s, x, y, z, w=4.5, h=5.5, glowc=(0.65, 0.78, 1.0), glow=0.9):
    o = s.new_obj((x, y, z))
    s.quad(o, [(x - w / 2, y - h / 2, z - 0.05), (x + w / 2, y - h / 2, z - 0.05), (x + w / 2, y + h / 2, z - 0.05), (x - w / 2, y + h / 2, z - 0.05)], glowc, glow=glow, bias=0.3)
    fr = (0.45, 0.32, 0.22)
    s.box(o, (x, y, z - 0.12), (w + 0.5, 0.28, 0.2), fr, bias=0.4); s.box(o, (x, y, z - 0.12), (0.22, h, 0.2), fr, bias=0.4)
    s.box(o, (x, y + h / 2, z - 0.12), (w + 0.5, 0.3, 0.2), fr, bias=0.4); s.box(o, (x, y - h / 2, z - 0.12), (w + 0.5, 0.3, 0.2), fr, bias=0.4)


def build_bank(tod='indoor'):
    s = Soup()
    room_shell(s, wall=(0.88, 0.86, 0.80), floor_a=(0.85, 0.83, 0.78), floor_b=(0.55, 0.57, 0.60))
    c = s.new_obj((0, 1.5, 9))
    s.box(c, (0, 1.6, 9.2), (30, 3.2, 1.6), (0.45, 0.30, 0.2)); s.box(c, (0, 3.3, 9.2), (30.4, 0.3, 2.0), (0.80, 0.72, 0.55))
    for x in (-10, 0, 10):
        o = s.new_obj((x, 6.0, 9.6))
        s.box(o, (x, 5.5, 9.9), (4.2, 3.4, 0.2), (0.75, 0.9, 0.95), bias=0.1)
        s.box(o, (x, 3.5, 9.8), (1.2, 0.5, 0.2), (1.0, 0.82, 0.3), bias=0.1)
    v = s.new_obj((0, 7, 12))
    s.cylinder(v, (0, 3.0, 11.9), 3.2, 0.5, (0.65, 0.68, 0.72), sides=16)
    s.box(v, (0, 6.5, 11.5), (0.5, 5.0, 0.2), (0.3, 0.3, 0.33), bias=0.3); s.box(v, (0, 6.5, 11.5), (5.0, 0.5, 0.2), (0.3, 0.3, 0.33), bias=0.3)
    for x in (-15, 15):
        o = s.new_obj((x, 2, 4)); s.cylinder(o, (x, 0, 4), 1.1, 1.4, (0.55, 0.38, 0.25), sides=8)
        for k in range(5):
            s.box(o, (x + math.cos(k) * 0.5, 2.3 + (k % 2) * 0.4, 4 + math.sin(k) * 0.5), (0.9, 1.3, 0.9), (0.3, 0.65, 0.35))
    # rope queue posts
    for i in range(6):
        o = s.new_obj((-6 + i * 2.4, 1, 0.5)); s.box(o, (-6 + i * 2.4, 1.0, 0.5), (0.25, 2.0, 0.25), (0.8, 0.65, 0.2))
        if i < 5: s.box(o, (-4.8 + i * 2.4, 1.7, 0.5), (2.4, 0.12, 0.12), (0.75, 0.15, 0.2))
    return s.finalize()


def build_bakery(tod='indoor'):
    s = Soup()
    room_shell(s, wall=(0.97, 0.88, 0.76), floor_a=(0.95, 0.80, 0.70), floor_b=(0.90, 0.72, 0.62))
    window(s, -9, 6.0, 12.4, w=5.5, h=5.5, glowc=(1.0, 0.95, 0.8)); window(s, 9, 6.0, 12.4, w=5.5, h=5.5, glowc=(1.0, 0.95, 0.8))
    cn = s.new_obj((0, 1.3, 8.5))
    s.box(cn, (0, 1.2, 8.5), (34, 2.4, 2.4), (0.38, 0.25, 0.17)); s.box(cn, (0, 2.5, 8.5), (34.4, 0.25, 2.8), (0.95, 0.9, 0.82))
    for i in range(-7, 8):
        o = s.new_obj((i * 2.1, 3.2, 8.5))
        s.cylinder(o, (i * 2.1, 2.62, 8.5), 0.85, 0.65, (1.0, 0.72, 0.8), sides=10)
        s.cylinder(o, (i * 2.1, 3.27, 8.5), 0.86, 0.14, (0.35, 0.9, 0.45), sides=10)      # green frosting
        s.box(o, (i * 2.1, 3.62, 8.5), (0.22, 0.22, 0.22), (0.9, 0.1, 0.15))
    for sx in (-1, 1):
        o = s.new_obj((sx * 16, 5, 11))
        s.box(o, (sx * 16, 4.5, 11.6), (5.5, 9.0, 1.0), (0.55, 0.38, 0.25))
        for j in range(4):
            for k in range(3):
                s.box(o, (sx * 16 + (k - 1) * 1.5, 1.3 + j * 2.1, 10.95), (1.1, 0.6, 0.5), (0.95, 0.7, 0.4) if (j + k) % 2 else (0.35, 0.85, 0.45), bias=0.2)
    for x in (-8, 0, 8):
        o = s.new_obj((x, 10, 6)); s.box(o, (x, 9.8, 6), (1.2, 0.6, 1.2), (1.0, 0.9, 0.5), glow=0.9)
    return s.finalize()


def build_bedroom(tod='dim'):
    s = Soup()
    room_shell(s, wall=(0.52, 0.58, 0.70), floor_a=(0.46, 0.34, 0.24), floor_b=(0.42, 0.30, 0.21), h=10.0)
    window(s, 5.0, 6.4, 12.3, w=6.0, h=6.0, glowc=(0.10, 0.14, 0.38), glow=0.5)
    m = s.new_obj((5.0, 7.5, 12.2)); s.cylinder(m, (7.0, 8.6, 12.15), 0.6, 0.1, (0.95, 0.95, 0.85), sides=10, cap=True)
    b = s.new_obj((-11, 1.5, 7.5))
    s.box(b, (-11, 1.0, 8.0), (7.0, 1.4, 9.0), (0.45, 0.30, 0.20)); s.box(b, (-11, 1.9, 8.4), (6.6, 0.9, 8.0), (0.3, 0.45, 0.8))
    s.box(b, (-11, 2.5, 4.4), (4.0, 0.5, 1.4), (0.95, 0.95, 0.95))
    d = s.new_obj((12, 2.0, 9))
    s.box(d, (12, 2.6, 9.5), (8.0, 0.4, 3.2), (0.55, 0.4, 0.28))
    for dx, dz in ((-3.6, -1.3), (3.6, -1.3), (-3.6, 1.3), (3.6, 1.3)):
        s.box(d, (12 + dx, 1.2, 9.5 + dz), (0.4, 2.4, 0.4), (0.4, 0.28, 0.2))
    s.box(d, (11, 2.95, 9.0), (1.8, 0.1, 2.2), (0.95, 0.95, 0.9)); s.box(d, (14.2, 3.4, 10.2), (0.6, 0.8, 0.6), (1.0, 0.9, 0.6), glow=0.9)
    cal = s.new_obj((-4, 6.5, 12.2))
    s.box(cal, (-4.5, 6.5, 12.1), (6.0, 5.2, 0.15), (0.97, 0.97, 0.95), bias=0.1)
    for r in range(5):
        for c in range(7):
            x = -6.9 + c * 0.8; y = 8.3 - r * 0.8
            s.box(cal, (x, y, 12.0), (0.62, 0.62, 0.05), (0.9, 0.9, 0.88), bias=0.2)
            if r * 7 + c < 19:
                s.box(cal, (x, y, 11.97), (0.5, 0.12, 0.04), (0.9, 0.15, 0.15), bias=0.3)
                s.box(cal, (x, y, 11.97), (0.12, 0.5, 0.04), (0.9, 0.15, 0.15), bias=0.3)
    return s.finalize()


def build_nightstreet(tod='night'):
    s = Soup()
    g = s.new_obj((0, 0, 0), far=True)
    s.quad(g, [(-200, -0.02, -40), (200, -0.02, -40), (200, -0.02, 120), (-200, -0.02, 120)], (0.07, 0.09, 0.12), center=(0, -6, 20))
    s.quad(g, [(-60, 0.0, -10), (60, 0.0, -10), (60, 0.0, 12), (-60, 0.0, 12)], (0.13, 0.14, 0.18), center=(0, -3, 0))
    r = np.random.RandomState(11)
    k = 0
    for row, (z, hts) in enumerate(((16, 12), (34, 16))):
        for x in range(-56, 64, 9):
            o = s.new_obj((x, hts / 2, z))
            cols = [(0.30, 0.32, 0.40), (0.34, 0.30, 0.36), (0.28, 0.34, 0.36)]
            s.box(o, (x, hts / 2, z), (8.0, hts, 6.0), cols[(x // 9 + row) % 3])
            s.prism_roof(o, (x, hts, z), (8.6, 2.5, 6.6), (0.28, 0.16, 0.14), yaw=math.pi / 2)
            for wy in ((3.6, 8.2) if row == 0 else (4.0, 9.0, 13.0)):
                for wx in (-2.0, 2.0):
                    lit = r.rand() < 0.85
                    zc = z - 3.05
                    col = (1.0, 0.82, 0.45) if lit else (0.08, 0.1, 0.16)
                    s.quad(o, [(x + wx - 1.1, wy - 1.3, zc), (x + wx + 1.1, wy - 1.3, zc), (x + wx + 1.1, wy + 1.3, zc), (x + wx - 1.1, wy + 1.3, zc)], col, glow=0.95 if lit else 0.0, bias=0.4)
                    if lit and row == 0:
                        s.box(o, (x + wx, wy - 0.3, zc + 0.05), (0.7, 1.1, 0.12), (0.05, 0.04, 0.07), bias=0.8)
                        s.box(o, (x + wx, wy + 0.5, zc + 0.05), (0.5, 0.5, 0.12), (0.05, 0.04, 0.07), bias=0.8)
                    k += 1
    for z in (4,):
        for x in range(-40, 44, 20):
            lamp(s, x, z, lit=True)
    return s.finalize()


SETS = {'plaza': build_plaza, 'chamber': build_chamber, 'bank': build_bank, 'bakery': build_bakery, 'bedroom': build_bedroom, 'nightstreet': build_nightstreet}
SET_LIGHT = {'hall': 'indoor', 'bank': 'indoor', 'bakery': 'indoor', 'bedroom': 'dim', 'chamber': 'dread', 'nightstreet': 'night', 'plaza': None}
INDOOR = {'hall', 'bank', 'bakery', 'bedroom', 'chamber'}


# ------------------------------------------------------------------ props (dynamic, per shot)
def build_prop(p, t):
    s = Soup(); k = p['k']; x, z = p.get('pos', [0, 0]); y = p.get('y', 0.0)
    yaw = math.radians(p.get('yaw', 0.0)); R = rot_y(yaw)
    o = s.new_obj((x, y + 1.0, z))
    if k == 'suitcase':
        s.box(o, (x, y + 0.65, z), (1.7, 1.3, 0.55), (0.78, 0.80, 0.84), R=R)
        s.box(o, (x, y + 1.38, z), (0.7, 0.14, 0.2), (0.25, 0.25, 0.28), R=R)
        s.box(o, (x, y + 0.65, z - 0.29), (1.5, 0.12, 0.05), (0.55, 0.57, 0.6), R=R, bias=0.2)
    elif k == 'cake':
        s.cylinder(o, (x, y, z), 1.1, 0.8, (1.0, 0.72, 0.8), sides=12)
        s.cylinder(o, (x, y + 0.8, z), 1.12, 0.2, p.get('frosting', (0.35, 0.9, 0.45)), sides=12)
        for i in range(3):
            s.box(o, (x + math.cos(i * 2.1) * 0.5, y + 1.15, z + math.sin(i * 2.1) * 0.5), (0.12, 0.4, 0.12), (1, 0.9, 0.3))
    elif k == 'door':
        col = tuple(p.get('col', (0.15, 0.9, 0.4)))
        s.box(o, (x, y + 5.0, z), (4.6, 10.4, 0.8), (0.5, 0.52, 0.5), R=R)
        s.box(o, (x, y + 4.8, z - 0.1), (3.8, 9.6, 0.5), col, R=R, glow=p.get('glow', 0.9), bias=0.5)
    elif k == 'notebook':
        s.box(o, (x, y + 0.1, z), (1.0, 0.12, 1.4), (0.2, 0.3, 0.6), R=R)
    elif k == 'countdown':
        w = s.new_obj((x, y, z))
        s.box(w, (x, y, z + 0.1), (p.get('w', 9.0), p.get('h', 2.2) * 1.65, 0.3), (0.08, 0.08, 0.1))
        digits(s, w, p.get('text', '00'), x, y, z - 0.1, h=p.get('h', 2.2), col=tuple(p.get('col', (1.0, 0.25, 0.2))))
    elif k == 'cakes':
        for i in range(p.get('n', 6)):
            xx = x + i * 2.2
            s.cylinder(o, (xx, y, z), 0.9, 0.7, (1.0, 0.72, 0.8), sides=10)
            s.cylinder(o, (xx, y + 0.7, z), 0.92, 0.16, (0.35, 0.9, 0.45), sides=10)
    return s.finalize()
