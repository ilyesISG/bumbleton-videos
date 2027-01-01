"""Blocky 3D sets, characters and effects for the cinematic ('cine') episode style."""
import math
import numpy as np
import cairo
from r3d import Soup, Camera, Light, draw_soups, rot_x, rot_y, rot_z, W, H, norm

rng = np.random.RandomState(7)
V2 = True            # 'look v2' (bevels, modular buildings, clearcoat, GI, eye rig...). Set per episode from ep['look'].
BUILD_TOD = 'day'    # set by the renderer before a static set is built (lit windows at night / blue hour)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def dark(c, k):
    return tuple(max(0.0, min(1.0, x * k)) for x in c)


# ------------------------------------------------------------------ time of day
TOD = {
    'day':   dict(sky=((0.36, 0.64, 0.96), (0.80, 0.92, 1.0)), light=dict(direction=(0.45, 0.8, -0.35), amb=0.60, dif=0.55, tint=(1.0, 1.0, 0.98), fog=(0.80, 0.90, 1.0), fog_near=55.0, fog_far=240.0)),
    'dusk':  dict(sky=((0.32, 0.30, 0.62), (1.0, 0.66, 0.45)), light=dict(direction=(0.7, 0.35, -0.3), amb=0.50, dif=0.60, tint=(1.0, 0.86, 0.78), fog=(0.95, 0.72, 0.62), fog_near=50.0, fog_far=220.0)),
    'bluehour': dict(sky=((0.04, 0.08, 0.28), (0.95, 0.58, 0.56)), light=dict(direction=(0.55, 0.30, -0.35), amb=0.62, dif=0.46, tint=(0.76, 0.80, 1.0), fog=(0.34, 0.40, 0.66), fog_near=45.0, fog_far=200.0)),
    'night': dict(sky=((0.03, 0.04, 0.15), (0.15, 0.18, 0.38)), light=dict(direction=(0.3, 0.8, -0.4), amb=0.42, dif=0.32, tint=(0.62, 0.70, 1.0), fog=(0.10, 0.13, 0.28), fog_near=40.0, fog_far=180.0)),
    'storm': dict(sky=((0.22, 0.26, 0.34), (0.50, 0.56, 0.64)), light=dict(direction=(0.3, 0.9, -0.2), amb=0.52, dif=0.28, tint=(0.82, 0.88, 0.98), fog=(0.45, 0.52, 0.60), fog_near=35.0, fog_far=150.0)),
    'dim': dict(sky=((0.04, 0.05, 0.14), (0.12, 0.14, 0.30)), light=dict(direction=(0.2, 0.9, -0.4), amb=0.50, dif=0.30, tint=(1.0, 0.88, 0.74), fog=(0.08, 0.09, 0.14), fog_near=45.0, fog_far=170.0)),
    'dread': dict(sky=((0.02, 0.05, 0.05), (0.06, 0.12, 0.10)), light=dict(direction=(0.1, 0.9, -0.3), amb=0.62, dif=0.34, tint=(0.85, 1.0, 0.92), fog=(0.03, 0.07, 0.06), fog_near=70.0, fog_far=260.0)),
    'indoor': dict(sky=((0.5, 0.7, 0.95), (0.85, 0.93, 1.0)), light=dict(direction=(0.35, 0.8, -0.45), amb=0.64, dif=0.40, tint=(1.0, 0.97, 0.9), fog=(0.9, 0.88, 0.8), fog_near=60.0, fog_far=200.0)),
}


def make_light(tod, power=0.0):
    d = TOD[tod]['light']
    L = Light(**d)
    top, bot = TOD[tod]['sky']
    L.sky_top = top
    L.sky_k = {'bluehour': 0.55, 'night': 0.5, 'dim': 0.4, 'dread': 0.4, 'storm': 0.4, 'dusk': 0.4}.get(tod, 0.3)
    L.sky_hor = tuple(0.5 * (a + b) for a, b in zip(top, bot)) if tod == 'bluehour' else bot
    L.ground = {'day': (0.62, 0.56, 0.42), 'dusk': (0.55, 0.42, 0.36), 'night': (0.22, 0.26, 0.36), 'bluehour': (0.30, 0.32, 0.44),
                'storm': (0.35, 0.38, 0.42)}.get(tod, (0.55, 0.5, 0.42))
    return L


def draw_sky(c, cam, tod, t):
    top, bot = TOD[tod]['sky']
    # horizon in screen space
    far = cam.eye + norm(np.array([cam.f[0], 0, cam.f[2]]) + 1e-9) * 500
    _, hy, _ = cam.project(far)
    hy = float(hy[0])
    hy = max(-200.0, min(H + 600.0, hy))
    g = cairo.LinearGradient(0, min(hy, 0) - 400, 0, max(hy, 200))
    g.add_color_stop_rgb(0, *top)
    if tod == 'bluehour':
        g.add_color_stop_rgb(0.55, 0.16, 0.24, 0.58)
        g.add_color_stop_rgb(0.82, 0.52, 0.42, 0.66)
    g.add_color_stop_rgb(1, *bot)
    c.rectangle(0, 0, W, H)
    c.set_source(g); c.fill()
    if tod == 'bluehour':
        rs = np.random.RandomState(8)
        for i in range(34):
            x, y = rs.uniform(0, W), rs.uniform(0, max(100, hy - 600))
            c.arc(x, y, rs.uniform(0.9, 2.0), 0, 2 * math.pi); c.set_source_rgba(1, 1, 0.95, 0.25 + 0.3 * math.sin(t * 1.7 + i) ** 2); c.fill()
    # clouds
    if tod in ('day', 'dusk', 'storm', 'bluehour'):
        yaw = math.atan2(cam.f[0], cam.f[2])
        for i in range(7):
            cx = ((i * 331 + 90) - yaw * 600 + t * (6 + i)) % (W + 600) - 300
            cy = hy - 380 - (i % 4) * 120
            col = (1, 1, 1) if tod == 'day' else ((0.45, 0.48, 0.55) if tod == 'storm' else ((0.55, 0.52, 0.78) if tod == 'bluehour' else (1.0, 0.8, 0.7)))
            for k, (dx, dy, r) in enumerate(((0, 0, 70), (70, 14, 55), (-70, 16, 52), (30, -26, 56))):
                c.save(); c.translate(cx + dx, cy + dy); c.scale(1.5, 0.8); c.arc(0, 0, r, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(col[0], col[1], col[2], 0.85 if tod != 'storm' else 0.9); c.fill()
    if tod == 'night':
        rs = np.random.RandomState(3)
        for i in range(60):
            x, y = rs.uniform(0, W), rs.uniform(0, max(100, hy - 50))
            c.arc(x, y, rs.uniform(1.0, 2.6), 0, 2 * math.pi); c.set_source_rgba(1, 1, 0.9, 0.5 + 0.5 * math.sin(t * 2 + i)); c.fill()
        c.arc(820, hy - 700, 70, 0, 2 * math.pi); c.set_source_rgba(1, 1, 0.9, 0.95); c.fill()


# ------------------------------------------------------------------ town
PASTELS = [(0.96, 0.90, 0.78), (0.83, 0.90, 0.96), (0.96, 0.82, 0.80), (0.86, 0.94, 0.82), (0.94, 0.86, 0.92)]
ROOFS = [(0.78, 0.25, 0.22), (0.25, 0.38, 0.72), (0.55, 0.30, 0.20), (0.22, 0.52, 0.42)]
TIMBER = (0.32, 0.20, 0.13)


def house_classic(s, x, z, face, i):
    """face: +1 means the front looks towards +x, -1 towards -x."""
    oid = s.new_obj((x, 2.6, z))
    col = PASTELS[i % len(PASTELS)]; rcol = ROOFS[i % len(ROOFS)]
    w, h, d = 6.4, 5.0 + (i % 3) * 0.8, 6.0 + (i % 2) * 1.5
    s.box(oid, (x, h / 2, z), (w, h, d), col)
    # front is the face toward the street (x direction)
    fx = x + face * (w / 2 + 0.03)
    # timber beams
    for dz in (-d / 2 + 0.2, d / 2 - 0.2):
        s.box(oid, (x + face * (w / 2 + 0.05), h / 2, z + dz), (0.25, h, 0.3), TIMBER)
    s.box(oid, (x + face * (w / 2 + 0.05), h * 0.55, z), (0.25, 0.28, d), TIMBER)
    s.box(oid, (x + face * (w / 2 + 0.05), h - 0.15, z), (0.25, 0.28, d), TIMBER)
    # windows
    for wz in (-d / 4, d / 4):
        for wy in (h * 0.78, ):
            s.quad(oid, [(fx + face * 0.02, wy - 0.7, z + wz - 0.6), (fx + face * 0.02, wy - 0.7, z + wz + 0.6),
                         (fx + face * 0.02, wy + 0.7, z + wz + 0.6), (fx + face * 0.02, wy + 0.7, z + wz - 0.6)], (0.35, 0.55, 0.75), bias=0.4)
            s.box(oid, (fx + face * 0.08, wy - 0.78, z + wz), (0.3, 0.2, 1.5), (0.7, 0.3, 0.3), bias=0.3)
    # door
    s.quad(oid, [(fx + face * 0.02, 0, z - 0.7 + 0.0), (fx + face * 0.02, 0, z + 0.7), (fx + face * 0.02, 2.4, z + 0.7), (fx + face * 0.02, 2.4, z - 0.7)],
           (0.45, 0.28, 0.17), bias=0.4)
    # roof
    s.prism_roof(oid, (x, h, z), (w + 0.8, 2.8, d + 0.8), rcol, yaw=0.0 if i % 2 == 0 else math.pi / 2, color2=dark(col, 0.95))
    s.box(oid, (x - face * 1.2, h + 2.4, z + 1.2), (0.8, 1.6, 0.8), (0.5, 0.35, 0.3))


def tree(s, x, z, k=1.0):
    oid = s.new_obj((x, 2.5 * k, z))
    s.box(oid, (x, 1.0 * k, z), (0.8 * k, 2.0 * k, 0.8 * k), (0.42, 0.27, 0.16))
    for j, (sz, y) in enumerate(((3.4, 2.6), (2.6, 3.9), (1.7, 4.9))):
        s.box(oid, (x, y * k, z), (sz * k, 1.3 * k, sz * k), (0.30 + 0.05 * j, 0.62 + 0.05 * j, 0.28))


def lamp_classic(s, x, z, lit=False):
    oid = s.new_obj((x, 2.5, z))
    s.box(oid, (x, 2.0, z), (0.18, 4.0, 0.18), (0.15, 0.15, 0.18))
    s.box(oid, (x, 4.3, z), (0.6, 0.8, 0.6), (1.0, 0.92, 0.55) if lit else (0.9, 0.9, 0.8), glow=0.9 if lit else 0.0)
    s.box(oid, (x, 4.85, z), (0.8, 0.2, 0.8), (0.15, 0.15, 0.18))


def house(s, x, z, face, i):
    if V2:
        import cine_kit
        return cine_kit.house_kit(s, x, z, face, i, night=(BUILD_TOD in ('night', 'bluehour')))
    return house_classic(s, x, z, face, i)


def lamp(s, x, z, lit=False):
    if V2:
        import cine_kit
        return cine_kit.lamp_kit(s, x, z, lit)
    return lamp_classic(s, x, z, lit)


def ground_mat():
    """Street tiles: slightly polished cobbles after dark so the sky and lamps can glint on them."""
    return (0.55, 0.32, 0.0) if BUILD_TOD in ('night', 'bluehour') else (0.80, 0.10, 0.0)


def _castle_windows(s, cz, tod):
    night = BUILD_TOD in ('night', 'bluehour')
    o = s.new_obj((0, 9, cz - 5.7))
    s.cur_mat = (0.06, 1.0, 0.0)
    for k, x in enumerate((-5.5, -2.75, 2.75, 5.5)):
        for y in (5.0, 10.5):
            lit = night and (k + int(y)) % 3 != 0
            s.quad(o, [(x - 0.55, y - 0.9, cz - 5.56), (x + 0.55, y - 0.9, cz - 5.56), (x + 0.55, y + 0.9, cz - 5.56), (x - 0.55, y + 0.9, cz - 5.56)],
                   (1.0, 0.82, 0.48) if lit else (0.35, 0.45, 0.62), glow=0.9 if lit else 0.0, bias=0.4, center=(x, y, cz))
            if lit:
                s.add_emitter((x, y, cz - 6.2), (1.0, 0.74, 0.4), r=2.6, kind='window', pool=False)


def build_town(tod='day'):
    s = Soup()
    s.cur_mat = (0.95, 0.0, 0.0)
    g = s.new_obj((0, 0, 0), far=True)
    gc = (0.40, 0.72, 0.32) if tod != 'night' else (0.3, 0.55, 0.3)
    s.quad(g, [(-300, -0.02, -120), (300, -0.02, -120), (300, -0.02, 300), (-300, -0.02, 300)], gc, center=(0, -5, 0))
    # street tiles
    s.cur_mat = ground_mat()
    TS = 1.5
    for ix in range(-8, 8):
        for iz in range(-8, 34):
            jit = 0.035 * (((ix * 7 + iz * 13 + ix * iz * 3) % 7) - 3)
            base = (0.76, 0.70, 0.60)
            col = tuple(min(1, max(0, b + jit)) for b in base)
            s.quad(g, [(ix * TS, 0, iz * TS), ((ix + 1) * TS, 0, iz * TS), ((ix + 1) * TS, 0, (iz + 1) * TS), (ix * TS, 0, (iz + 1) * TS)], col, center=(ix * TS + 1, -3, iz * TS + 1))
    # sidewalk strips
    s.cur_mat = (0.85, 0.08, 0.0)
    for sx in (-1, 1):
        s.quad(g, [(sx * 12, 0.02, -24), (sx * 15, 0.02, -24), (sx * 15, 0.02, 60), (sx * 12, 0.02, 60)], (0.66, 0.6, 0.52), center=(sx * 13, -3, 18))
    for i, z in enumerate(range(-14, 40, 9)):
        house(s, -17.0, z + (i % 2), -1 * -1, i)       # left side faces +x
        house(s, 17.0, z + 4 + (i % 2), -1, i + 2)     # right side faces -x
    # castle
    s.cur_mat = (0.5, 0.35, 0.05) if V2 else (0.85, 0.0, 0.0)
    cz = 62.0
    k = s.new_obj((0, 9, cz))
    s.box(k, (0, 8, cz), (16, 16, 11), (0.95, 0.95, 0.98))
    s.box(k, (0, 3.2, cz - 5.6), (4.0, 6.4, 0.3), (0.32, 0.42, 0.78), bias=0.3)
    for dx in (-10, 10):
        for dz in (-3, 3):
            t = s.new_obj((dx, 12, cz + dz))
            s.cylinder(t, (dx, 0, cz + dz), 2.6, 22, (0.93, 0.93, 0.98), sides=10)
            s.pyramid(t, (dx, 22, cz + dz), 3.3, 8.5, (0.25, 0.38, 0.85), sides=10)
    t = s.new_obj((0, 20, cz))
    s.cylinder(t, (0, 16, cz), 3.0, 7, (0.95, 0.95, 0.98), sides=10)
    s.pyramid(t, (0, 23, cz), 3.8, 10, (0.25, 0.38, 0.85), sides=10)
    for i in range(-7, 8, 2):
        s.box(k, (i, 16.6, cz - 5.2), (1.0, 1.0, 1.0), (0.9, 0.9, 0.95))
    if V2:
        _castle_windows(s, cz, tod)
    # fountain
    s.cur_mat = (0.35, 0.7, 0.05)
    f = s.new_obj((0, 1, 16))
    s.cylinder(f, (0, 0, 16), 3.6, 1.0, (0.72, 0.72, 0.76), sides=12)
    s.cylinder(f, (0, 1.0, 16), 3.1, 0.05, (0.35, 0.65, 0.95), sides=12, cap=True)
    s.cylinder(f, (0, 0.5, 16), 0.5, 3.2, (0.78, 0.78, 0.82), sides=8)
    s.cylinder(f, (0, 3.5, 16), 1.2, 0.35, (0.72, 0.72, 0.76), sides=10)
    lit_lamps = (tod in ('night', 'dusk', 'bluehour'))
    for z in (-6, 4, 14, 24, 34, 44):
        lamp(s, -10.5, z, lit=lit_lamps)
        lamp(s, 10.5, z + 3, lit=lit_lamps)
    s.cur_mat = (0.9, 0.0, 0.08) if V2 else (0.85, 0.0, 0.0)
    for x, z in ((-24, 6), (-26, 22), (24, 14), (27, 30), (-23, 44), (23, 46), (-30, -4), (30, -2)):
        tree(s, x, z, 1.1)
    # bunting
    s.cur_mat = (0.85, 0.05, 0.0)
    for z0 in (2.0, 20.0, 34.0):
        o = s.new_obj((0, 6, z0))
        for j in range(14):
            x = -9 + j * (18 / 13)
            y = 7.2 - 0.9 * math.sin(math.pi * j / 13)
            col = ((1, 0.35, 0.35), (1, 0.85, 0.2), (0.3, 0.8, 1), (0.5, 1, 0.5), (1, 0.55, 0.9))[j % 5]
            s.quad(o, [(x - 0.4, y, z0), (x + 0.4, y, z0), (x, y - 0.9, z0), (x, y - 0.9, z0)], col, center=(x, y - 0.4, z0 - 1))
    # far hills
    s.cur_mat = (0.95, 0.0, 0.0)
    for i, (hx, hh) in enumerate(((-90, 26), (-40, 18), (30, 30), (95, 22))):
        h = s.new_obj((hx, hh / 2, 150), far=True)
        s.box(h, (hx, hh / 2, 150), (60, hh, 40), (0.48, 0.68, 0.5) if tod != 'night' else (0.2, 0.3, 0.3))
    return s.finalize()


# ------------------------------------------------------------------ classroom
def build_hall(tod='indoor'):
    s = Soup()
    f = s.new_obj((0, 0, 0), far=True)
    for ix in range(-8, 8):
        for iz in range(-6, 12):
            col = (0.72, 0.52, 0.34) if (ix + iz) % 2 else (0.66, 0.46, 0.30)
            s.quad(f, [(ix * 2, 0, iz * 2), ((ix + 1) * 2, 0, iz * 2), ((ix + 1) * 2, 0, (iz + 1) * 2), (ix * 2, 0, (iz + 1) * 2)], col, center=(ix * 2 + 1, -3, iz * 2 + 1))
    wl = s.new_obj((0, 5, 11), far=False)
    s.box(wl, (0, 5, 12.5), (36, 10, 0.6), (0.93, 0.88, 0.78))
    s.box(wl, (-18.3, 5, 3), (0.6, 10, 30), (0.90, 0.85, 0.75))
    s.box(wl, (18.3, 5, 3), (0.6, 10, 30), (0.90, 0.85, 0.75))
    s.box(wl, (0, 0.35, 12.1), (36, 0.7, 0.3), (0.45, 0.3, 0.2), bias=0.2)
    # chalkboard
    b = s.new_obj((0, 5, 12))
    s.box(b, (0, 5.2, 12.0), (13, 5.6, 0.3), (0.45, 0.30, 0.18))
    s.box(b, (0, 5.2, 11.82), (12.2, 4.8, 0.2), (0.10, 0.27, 0.22))
    for j in range(6):
        w = 6.5 - (j % 3) * 1.4
        s.box(b, (-2.2 + (6.5 - w) / 2 * 0.0, 6.8 - j * 0.65, 11.68), (w, 0.1, 0.05), (0.9, 0.92, 0.9), bias=0.1)
    # windows with light
    for sx in (-1, 1):
        for zz in (-2, 6):
            o = s.new_obj((sx * 17.9, 5.5, zz))
            s.quad(o, [(sx * 17.9, 2.5, zz - 2), (sx * 17.9, 2.5, zz + 2), (sx * 17.9, 8.5, zz + 2), (sx * 17.9, 8.5, zz - 2)], (0.75, 0.90, 1.0), glow=0.8, bias=0.3)
            s.box(o, (sx * 17.7, 5.5, zz), (0.3, 0.3, 4.2), (0.5, 0.35, 0.25), bias=0.2)
            s.box(o, (sx * 17.7, 5.5, zz), (0.3, 6.2, 0.3), (0.5, 0.35, 0.25), bias=0.2)
    # desks
    for r in range(3):
        for cidx in range(-3, 4):
            if cidx == 0:
                continue
            x, z = cidx * 4.2, 2.0 + r * 3.8
            o = s.new_obj((x, 1.2, z))
            s.box(o, (x, 1.7, z), (2.6, 0.2, 1.6), (0.65, 0.45, 0.28))
            for dx in (-1.1, 1.1):
                for dz in (-0.6, 0.6):
                    s.box(o, (x + dx, 0.85, z + dz), (0.2, 1.7, 0.2), (0.38, 0.26, 0.18))
            s.box(o, (x, 1.9, z), (0.9, 0.12, 0.7), (0.85, 0.3, 0.3) if (cidx + r) % 2 else (0.3, 0.5, 0.85))
    # bookshelf + banner
    o = s.new_obj((-15, 3, 10))
    s.box(o, (-15.8, 3.2, 11), (3.0, 6.4, 1.2), (0.5, 0.33, 0.2))
    for j in range(5):
        for k in range(6):
            s.box(o, (-16.8 + k * 0.55, 1.0 + j * 1.2, 10.35), (0.45, 0.9, 0.3), ((0.8, 0.3, 0.3), (0.3, 0.5, 0.8), (0.85, 0.7, 0.25), (0.35, 0.65, 0.4))[(j + k) % 4], bias=0.2)
    for i, col in enumerate(((0.9, 0.35, 0.35), (0.3, 0.7, 0.4), (0.3, 0.5, 0.9), (0.95, 0.8, 0.25))):
        o2 = s.new_obj((-10 + i * 6.6, 8.6, 12))
        s.quad(o2, [(-11.5 + i * 6.6, 7.0, 11.9), (-8.5 + i * 6.6, 7.0, 11.9), (-8.5 + i * 6.6, 9.4, 11.9), (-11.5 + i * 6.6, 9.4, 11.9)], col, bias=0.3)
    return s.finalize()


# ------------------------------------------------------------------ characters
EMOS = ('happy', 'sad', 'shock', 'worry', 'determined', 'smile')


def pose_for(anim, t, speed=1.0):
    p = dict(la=(0, 0), ra=(0, 0), ll=0.0, rl=0.0, hp=0.0, hy=0.0, bob=0.0, lean=0.0)
    s = math.sin(t * 2.0 * math.pi * 1.0 * speed)
    if anim == 'walk':
        a = math.sin(t * 7.5)
        p.update(la=(0.6 * a, 0.05), ra=(-0.6 * a, 0.05), ll=-0.65 * a, rl=0.65 * a, bob=0.07 * abs(math.cos(t * 7.5)), lean=0.05)
    elif anim == 'run':
        a = math.sin(t * 11)
        p.update(la=(0.9 * a, 0.05), ra=(-0.9 * a, 0.05), ll=-0.9 * a, rl=0.9 * a, bob=0.12 * abs(math.cos(t * 11)), lean=0.2)
    elif anim == 'cheer':
        p.update(la=(math.pi - 0.3 + 0.15 * math.sin(t * 9), 0.3), ra=(math.pi - 0.3 + 0.15 * math.sin(t * 9 + 1), 0.3), bob=0.12 * abs(math.sin(t * 6)), hp=-0.15)
    elif anim == 'point':
        p.update(ra=(math.pi / 2 - 0.1, 0.1), la=(0.08, 0.1), hp=-0.04)
    elif anim == 'shock':
        p.update(la=(0.35, 0.9), ra=(0.35, 0.9), hp=-0.2, lean=-0.12, bob=0.03 * math.sin(t * 30))
    elif anim == 'sad':
        p.update(hp=0.45, la=(0.05, 0.05), ra=(0.05, 0.05), lean=0.1)
    elif anim == 'hide':
        p.update(la=(1.2, 0.25), ra=(1.2, 0.25), hp=0.2, lean=0.1)
    elif anim == 'wave':
        p.update(ra=(math.pi - 0.5, 0.3 + 0.3 * math.sin(t * 8)), la=(0.05, 0.05))
    elif anim == 'stiff':      # frozen, arms straight, no bob
        p.update(la=(0.0, 0.02), ra=(0.0, 0.02))
    elif anim == 'stare':      # frozen, head up slightly
        p.update(la=(0.0, 0.02), ra=(0.0, 0.02), hp=-0.08)
    elif anim == 'count':      # hand to chin, thinking
        p.update(ra=(1.9, 0.15), la=(0.05, 0.05), hp=0.12, bob=0.02 * s)
    elif anim == 'handshake':  # pumping hand forward
        p.update(ra=(1.35 + 0.35 * math.sin(t * 9), 0.05), la=(0.05, 0.05), bob=0.02 * s)
    elif anim == 'carry':      # one arm slightly out for a suitcase, calm walk
        a = math.sin(t * 6.5)
        p.update(la=(0.5 * a, 0.05), ra=(0.0, 0.08), ll=-0.55 * a, rl=0.55 * a, bob=0.05 * abs(math.cos(t * 6.5)))
    elif anim == 'power':      # arms spread
        p.update(la=(0.3, 1.2), ra=(0.3, 1.2), hp=-0.25, bob=0.05 * math.sin(t * 4))
    else:  # idle
        p.update(la=(0.04 * s, 0.06), ra=(-0.04 * s, 0.06), bob=0.02 * s)
    return p


def eyes_quads(emo, openness):
    """returns eye half-height scale."""
    return openness


class Actor:
    SKINS = [(1.0, 0.82, 0.65), (0.87, 0.66, 0.5), (0.65, 0.45, 0.32), (0.97, 0.78, 0.60), (0.45, 0.3, 0.22)]

    def __init__(self, look):
        self.look = look


def build_actor(look, pos, yaw, anim, t, talking, emo, tag, glow, scale=1.0, blink_seed=0.0, sink=0.0, opts=None, gaze=(0.0, 0.0), head=(0.0, 0.0)):
    opts = opts or {}
    """returns (Soup, [fxpoints]). yaw in radians, 0 faces +z."""
    s = Soup()
    px, pz = pos
    skin = tuple(look.get('skin', (1.0, 0.82, 0.65)))
    shirt = tuple(look.get('shirt', (0.3, 0.5, 0.9)))
    pants = tuple(look.get('pants', (0.2, 0.2, 0.35)))
    hair = tuple(look.get('hair', (0.25, 0.16, 0.1)))
    style = look.get('hairstyle', 'short')
    hat = look.get('hat')
    accent = tuple(look.get('accent', (0.9, 0.9, 0.95)))
    sc = scale * look.get('scale', 1.0)
    P = pose_for(anim, t)
    oid = s.new_obj((px, 1.6 * sc, pz))
    fx = []
    Rr = rot_y(yaw)
    root = np.array([px, P['bob'] * sc - sink, pz])
    lean = rot_x(P['lean'])

    def Wd(local):                       # local (leaned frame, unscaled) -> world
        return root + Rr @ (lean @ np.asarray(local) * sc)

    def W0(local):                       # local (no lean) -> world
        return root + Rr @ (np.asarray(local) * sc)

    RL = Rr @ lean
    P['hy'] += head[0]; P['hp'] += head[1]
    M_SHIRT = (0.36, 0.85, 0.055); M_SKIN = (0.42, 0.78, 0.05); M_HAIR = (0.5, 0.55, 0.05); M_PANT = (0.42, 0.7, 0.05); M_GEAR = (0.3, 0.9, 0.05)
    s.cur_mat = M_SHIRT
    # torso
    tc = np.array([0, 1.85, 0])
    s.box(oid, Wd(tc), (1.3 * sc, 1.3 * sc, 0.72 * sc), shirt, R=RL)
    s.box(oid, Wd(tc + np.array([0, 0.62, 0])), (1.34 * sc, 0.1 * sc, 0.76 * sc), accent, R=RL)
    if look.get('tie'):
        s.box(oid, Wd(tc + np.array([0, 0.1, 0.38])), (0.22 * sc, 0.8 * sc, 0.06 * sc), tuple(look['tie']), R=RL, bias=0.2)
    if tag:
        tcol = tuple(tag)
        tp = tc + np.array([0.33, 0.28, 0.375])
        s.box(oid, Wd(tp), (0.5 * sc, 0.34 * sc, 0.05 * sc), (1, 1, 1), R=RL, bias=0.5)
        s.box(oid, Wd(tp + np.array([0, 0, 0.03])), (0.42 * sc, 0.26 * sc, 0.04 * sc), tcol, R=RL, bias=0.6, glow=0.8 if glow else 0.15)
        if glow:
            fx.append((Wd(tp + np.array([0, 0, 0.1])), tcol, 0.9 * sc))
    # legs
    s.cur_mat = M_PANT
    for sign, ang in ((-1, P['ll']), (1, P['rl'])):
        hip = np.array([sign * 0.34, 1.2, 0])
        Rp = rot_x(ang)
        s.box(oid, W0(hip + Rp @ np.array([0, -0.6, 0])), (0.6 * sc, 1.2 * sc, 0.62 * sc), pants, R=Rr @ Rp)
        s.cur_mat = M_GEAR
        s.box(oid, W0(hip + Rp @ np.array([0, -1.1, 0.08])), (0.64 * sc, 0.22 * sc, 0.78 * sc), look.get('shoes', (0.18, 0.15, 0.15)), R=Rr @ Rp)
        s.cur_mat = M_PANT
    # arms
    for sign, (pitch, spread) in ((-1, P['la']), (1, P['ra'])):
        sh_ = np.array([sign * 0.93, 2.35, 0])
        Rp = rot_z(sign * spread) @ rot_x(-pitch)
        s.cur_mat = M_SHIRT
        s.box(oid, Wd(sh_ + Rp @ np.array([0, -0.38, 0])), (0.52 * sc, 0.76 * sc, 0.56 * sc), shirt, R=RL @ Rp)
        s.cur_mat = M_SKIN
        s.box(oid, Wd(sh_ + Rp @ np.array([0, -0.98, 0])), (0.48 * sc, 0.48 * sc, 0.52 * sc), skin, R=RL @ Rp)
    if look.get('tally') or opts.get('tally'):
        s.box(oid, Wd(tc + np.array([-0.05, 0.05, 0.385])), (0.85, 1.0, 0.04), (0.98, 0.98, 0.96), R=RL, bias=0.5)
        for j in range(5):
            s.box(oid, Wd(tc + np.array([-0.05, 0.38 - j * 0.19, 0.41])), (0.65, 0.04, 0.02), (0.15, 0.15, 0.2), R=RL, bias=0.7)
    hold = opts.get('hold') or look.get('hold')
    if hold == 'suitcase':
        s.box(oid, Wd(np.array([1.12, 0.95, 0.15])), (0.4, 1.0, 1.4), (0.78, 0.80, 0.84), R=RL, bias=0.1)
        s.box(oid, Wd(np.array([1.12, 1.55, 0.15])), (0.2, 0.15, 0.6), (0.25, 0.25, 0.28), R=RL, bias=0.1)
    elif hold == 'notebook':
        s.box(oid, Wd(np.array([0.95, 1.4, 0.45])), (0.7, 0.15, 0.9), (0.2, 0.3, 0.6), R=RL)
    # head
    neck = np.array([0, 2.5, 0])
    Rh = rot_y(P['hy']) @ rot_x(P['hp'])
    RHW = RL @ Rh

    def HP(p):                           # head-centre-relative point -> world
        return Wd(neck + Rh @ (np.asarray(p, dtype=float) + np.array([0, 0.5, 0])))

    s.collect_occ = False
    s.cur_mat = M_SKIN
    s.box(oid, HP((0, 0, 0)), (1.0 * sc, 1.0 * sc, 1.0 * sc), skin, R=RHW)
    FACE_MAT = (0.5, 0.0, 0.0)

    def Fq(cx, cy, w, h, col, zoff=0.507, bias=1.0, glw=0.0, tilt=0.0):
        t_ = tilt * w / 2
        pts = [HP((cx - w / 2, cy - h / 2 - t_, zoff)), HP((cx + w / 2, cy - h / 2 + t_, zoff)), HP((cx + w / 2, cy + h / 2 + t_, zoff)), HP((cx - w / 2, cy + h / 2 - t_, zoff))]
        s.quad(oid, pts, col, bias=bias, glow=glw, center=HP((0, 0, 0)), mat=FACE_MAT)

    def hb(off, size, col, R2=None, mat=None):
        s.cur_mat = mat or s.cur_mat
        s.box(oid, HP(off), (size[0] * sc, size[1] * sc, size[2] * sc), col, R=RHW @ (np.eye(3) if R2 is None else R2))

    blink = ((t + blink_seed) % 3.3) > 3.18 and emo not in ('creepy', 'blank')
    ey = 0.06
    ecol = tuple(look.get('eyes', (0.08, 0.08, 0.1)))
    iris = tuple(look.get('iris', ecol if sum(ecol) > 0.4 else (0.22, 0.14, 0.08)))
    glow_eyes = (glow == 'eyes')
    # eye rig: sclera + iris + pupil + catchlight that follow the gaze, and upper lids that react to emotion and blinks
    lid = {'sad': 0.34, 'worry': 0.22, 'determined': 0.30, 'shock': 0.0, 'happy': 0.10, 'smile': 0.08}.get(emo, 0.10)
    if blink:
        lid = 1.0
    openh = 0.27 * (1.3 if emo == 'shock' else 1.0)
    gx, gy = max(-1.0, min(1.0, gaze[0])), max(-1.0, min(1.0, gaze[1]))
    for ex in (-0.22, 0.22):
        if glow_eyes:
            gc = tuple(look.get('glow', (1.0, 0.9, 0.3)))
            Fq(ex, ey, 0.22, 0.24, (1, 1, 1), bias=1.0, glw=1.0)
            Fq(ex, ey, 0.14, 0.17, gc, bias=1.2, glw=1.0)
            fx.append((HP((ex, ey, 0.55)), gc, 0.55 * sc))
        elif emo in ('creepy', 'blank'):
            Fq(ex, ey, 0.24, 0.30, (1, 1, 1), bias=1.0)
            Fq(ex, ey, 0.10, 0.12, ecol, bias=1.2)
        else:
            sw_, sh2 = 0.205, openh
            Fq(ex, ey, sw_ + 0.03, sh2 + 0.03, dark(skin, 0.62), bias=0.95)                      # socket shadow
            Fq(ex, ey, sw_, sh2, (0.99, 0.99, 1.0), bias=1.0, glw=0.6)                           # sclera
            ix = ex + gx * 0.052; iy = ey + gy * 0.05 - 0.01
            iw, ih = 0.122, min(0.165, sh2 * 0.92)
            Fq(ix, iy, iw, ih, iris, bias=1.2)                                                    # iris
            Fq(ix, iy - 0.004, iw * 0.52, ih * 0.58, (0.02, 0.02, 0.03), bias=1.3)                # pupil
            Fq(ix - 0.025, iy + ih * 0.22, 0.04, 0.05, (1, 1, 1), zoff=0.509, bias=1.5)           # catchlight
            if lid > 0.02:                                                                        # upper eyelid
                lh = sh2 * min(1.0, lid) + 0.012
                Fq(ex, ey + sh2 / 2 - lh / 2 + 0.014, sw_ + 0.05, lh, dark(skin, 0.88), bias=1.6)
            if emo in ('happy', 'smile') and not blink:                                           # cheek squint
                Fq(ex, ey - sh2 / 2 - 0.005, sw_ + 0.03, 0.05, dark(skin, 0.92), bias=1.4)
    brow = dark(hair, 0.85)
    lift = 0.028 * talking
    bw_ = 0.25
    if emo in ('worry', 'sad'):
        for sx_ in (-1, 1):
            Fq(sx_ * 0.2, 0.31 + lift, bw_, 0.055, brow, bias=1.7, tilt=-sx_ * 0.5)
    elif emo == 'determined':
        for sx_ in (-1, 1):
            Fq(sx_ * 0.2, 0.27 + lift, bw_, 0.065, brow, bias=1.7, tilt=sx_ * 0.6)
    elif emo == 'shock':
        for sx_ in (-1, 1):
            Fq(sx_ * 0.22, 0.42 + lift, bw_, 0.055, brow, bias=1.7)
    else:
        for sx_ in (-1, 1):
            Fq(sx_ * 0.2, 0.33 + lift + (0.02 if emo in ('happy', 'smile') else 0.0), bw_ * 0.9, 0.05, brow, bias=1.7, tilt=-sx_ * 0.08)
    mcol = (0.35, 0.12, 0.12)
    if talking > 0.05:
        Fq(0, -0.26, 0.26, 0.05 + 0.17 * talking, mcol, bias=1.0)
    elif emo in ('sad', 'worry'):
        Fq(0, -0.30, 0.22, 0.05, mcol); Fq(-0.12, -0.33, 0.06, 0.05, mcol); Fq(0.12, -0.33, 0.06, 0.05, mcol)
    elif emo == 'creepy':
        Fq(0, -0.22, 0.74, 0.10, (0.15, 0.05, 0.05), bias=1.0); Fq(0, -0.20, 0.64, 0.05, (1, 1, 1), bias=1.2)
        Fq(-0.40, -0.16, 0.08, 0.12, (0.15, 0.05, 0.05)); Fq(0.40, -0.16, 0.08, 0.12, (0.15, 0.05, 0.05))
    elif emo == 'blank':
        Fq(0, -0.28, 0.3, 0.04, mcol)
    elif emo == 'shock':
        Fq(0, -0.27, 0.16, 0.2, mcol)
    elif emo == 'determined':
        Fq(0, -0.27, 0.22, 0.045, mcol)
    else:
        Fq(0, -0.29, 0.2, 0.05, mcol); Fq(-0.13, -0.25, 0.06, 0.05, mcol); Fq(0.13, -0.25, 0.06, 0.05, mcol)
    # hair / hats (offsets relative to head centre; head spans y -0.5..0.5)
    hc_ = tuple(look.get('hatcol', (0.9, 0.3, 0.3)))
    s.cur_mat = M_HAIR
    if hat == 'cap':
        hb((0, 0.55, 0), (1.08, 0.3, 1.08), hc_); hb((0, 0.46, 0.7), (1.0, 0.1, 0.55), hc_)
    elif hat == 'beanie':
        hb((0, 0.56, 0), (1.1, 0.34, 1.1), hc_); hb((0, 0.81, 0), (0.3, 0.2, 0.3), hc_)
    elif hat == 'top':
        hb((0, 0.53, 0), (1.25, 0.12, 1.25), (0.1, 0.1, 0.13)); hb((0, 0.93, 0), (0.85, 0.75, 0.85), (0.1, 0.1, 0.13))
    elif hat == 'wizard':
        hb((0, 0.5, 0), (1.5, 0.1, 1.5), hc_); hb((0, 0.83, 0), (0.95, 0.6, 0.95), hc_); hb((0, 1.33, 0), (0.55, 0.5, 0.55), hc_)
    elif hat == 'crown':
        hb((0, 0.55, 0), (1.05, 0.2, 1.05), (1.0, 0.82, 0.2))
        for dx in (-0.35, 0, 0.35):
            hb((dx, 0.72, 0.35), (0.18, 0.22, 0.18), (1.0, 0.82, 0.2))
    elif style == 'short':
        hb((0, 0.52, -0.02), (1.06, 0.28, 1.06), hair); hb((0, 0.05, -0.46), (1.06, 0.9, 0.16), hair); hb((0, 0.4, 0.5), (1.0, 0.2, 0.1), hair)
    elif style == 'spiky':
        hb((0, 0.52, 0), (1.04, 0.22, 1.04), hair)
        for dx, dz, ang in ((-0.3, 0.2, 0.3), (0.1, 0.25, -0.1), (0.35, 0.0, -0.35), (-0.1, -0.25, 0.15), (0.0, 0.0, 0.0)):
            hb((dx, 0.8, dz), (0.3, 0.55, 0.3), hair, R2=rot_z(ang))
        hb((0, 0.05, -0.46), (1.06, 0.9, 0.16), hair)
    elif style == 'long':
        hb((0, 0.52, 0), (1.08, 0.28, 1.08), hair); hb((0, -0.4, -0.5), (1.08, 1.6, 0.2), hair)
        hb((-0.52, -0.05, 0), (0.16, 1.1, 1.0), hair); hb((0.52, -0.05, 0), (0.16, 1.1, 1.0), hair); hb((0, 0.4, 0.5), (1.0, 0.2, 0.1), hair)
    elif style == 'bun':
        hb((0, 0.52, 0), (1.06, 0.25, 1.06), hair); hb((0, 0.05, -0.46), (1.06, 0.9, 0.16), hair); hb((0, 0.88, -0.1), (0.5, 0.45, 0.5), hair); hb((0, 0.4, 0.5), (1.0, 0.2, 0.1), hair)
    elif style == 'curly':
        hb((0, 0.6, 0), (1.25, 0.45, 1.25), hair); hb((0, 0.1, -0.5), (1.25, 0.9, 0.3), hair)
    # extras
    s.cur_mat = M_SHIRT
    if look.get('scarf'):
        sc_ = tuple(look['scarf'])
        s.box(oid, Wd(np.array([0, 2.55, 0])), (1.25 * sc, 0.28 * sc, 0.85 * sc), sc_, R=RL)
        s.box(oid, Wd(np.array([0.35, 2.0, 0.42])), (0.35 * sc, 0.9 * sc, 0.1 * sc), sc_, R=RL)
    if look.get('cape'):
        s.box(oid, Wd(np.array([0, 1.75, -0.45])), (1.3 * sc, 1.7 * sc, 0.1 * sc), tuple(look['cape']), R=RL)
    if look.get('backpack'):
        s.box(oid, Wd(np.array([0, 1.9, -0.55])), (0.95 * sc, 1.0 * sc, 0.4 * sc), tuple(look['backpack']), R=RL)
    return s.finalize(), fx
