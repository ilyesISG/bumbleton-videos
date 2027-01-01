"""Modular building kit for 'look v2'.

Every house is assembled from small modules (plinth, ground bays, upper floors, jetty bands, windows with shutters and
flower boxes, shop awnings, doors, dormers, chimneys, roofs) chosen by a seeded RNG, so each house is different but the
street stays one family. All parts use plastic-like materials (roughness, clearcoat, bevel).
"""
import math
import numpy as np
from r3d import Soup

WALLS = [(0.97, 0.91, 0.78), (0.82, 0.91, 0.97), (0.97, 0.80, 0.78), (0.85, 0.95, 0.82), (0.95, 0.85, 0.93), (0.98, 0.88, 0.62)]
ROOFC = [(0.78, 0.25, 0.22), (0.25, 0.38, 0.72), (0.55, 0.30, 0.20), (0.22, 0.52, 0.42), (0.45, 0.30, 0.6)]
SHUT = [(0.2, 0.5, 0.45), (0.75, 0.3, 0.3), (0.25, 0.4, 0.7), (0.9, 0.7, 0.25)]
AWN = [((0.9, 0.25, 0.25), (1, 1, 1)), ((0.2, 0.5, 0.85), (1, 1, 1)), ((0.25, 0.7, 0.4), (1, 0.95, 0.8)), ((0.95, 0.65, 0.2), (1, 1, 1))]
STONE = (0.62, 0.60, 0.58)
TIMB = (0.33, 0.21, 0.14)
TRIM = (0.98, 0.96, 0.92)
WARM = (1.0, 0.80, 0.46)

M_WALL = (0.62, 0.12, 0.05)
M_TRIM = (0.42, 0.35, 0.035)
M_ROOF = (0.48, 0.40, 0.06)
M_GLASS = (0.07, 1.0, 0.0)
M_SOFT = (0.85, 0.05, 0.03)


def _dk(c, k):
    return tuple(max(0.0, min(1.0, x * k)) for x in c)


def house_kit(s, x, z, face, i, night=False):
    rng = np.random.RandomState(900 + i * 13)
    nb = 2 + (i % 2) + (1 if rng.rand() < 0.25 else 0)          # bays along the street (z)
    bw = 2.75
    d = nb * bw
    w = 6.4                                                     # depth (x)
    nf = 2 + int((i * 5 + 1) % 3 == 0) + int(rng.rand() < 0.2)    # floors
    gh, fh = 3.2, 2.75
    H = gh + (nf - 1) * fh
    wall = WALLS[(i + int(rng.rand() * 3)) % len(WALLS)]
    roof = ROOFC[(i * 2 + int(rng.rand() * 2)) % len(ROOFC)]
    shut = SHUT[(i + 1) % len(SHUT)]
    oid = s.new_obj((x, H / 2, z))
    xf = x + face * (w / 2)                                     # facade plane
    jet = 0.0 if nf < 3 else 0.32                               # jetty overhang for upper floors

    def F(dz, y, dx=0.0):
        return (xf + face * dx, y, z + dz)

    # --- plinth and body
    s.cur_mat = M_WALL
    s.box(oid, (x, 0.3, z), (w + 0.25, 0.6, d + 0.25), STONE, mat=(0.85, 0.05, 0.05))
    s.box(oid, (x, gh / 2 + 0.3, z), (w, gh - 0.6, d), wall, mat=M_WALL)
    for f in range(1, nf):
        y0 = gh + (f - 1) * fh
        ov = jet if f >= 2 else 0.0
        s.box(oid, (x + face * ov / 2, y0 + fh / 2, z), (w + ov, fh, d + 0.04 * f), wall, mat=M_WALL)
        # timber string course under each upper floor
        s.box(oid, (x + face * (w / 2 + ov + 0.04 - 0.0), y0 - 0.04, z), (0.2, 0.34, d + 0.3), TIMB, mat=M_TRIM)
    s.box(oid, (x + face * (w / 2 + (jet if nf >= 3 else 0) + 0.04), H - 0.08, z), (0.24, 0.3, d + 0.3), TIMB, mat=M_TRIM)
    # corner posts
    for sz in (-1, 1):
        s.box(oid, (xf + face * 0.07, H / 2, z + sz * (d / 2 - 0.08)), (0.24, H, 0.3), TIMB, mat=M_TRIM)
        if rng.rand() < 0.5:    # quoins
            for q in range(int(H / 0.9)):
                if q % 2 == 0:
                    s.box(oid, (xf + face * 0.02, 0.5 + q * 0.9, z + sz * (d / 2 - 0.05)), (0.18, 0.44, 0.5), STONE, mat=M_TRIM, occ=False)
    # --- ground floor bays
    door_bay = int(rng.randint(0, nb))
    for b in range(nb):
        u = -d / 2 + bw * (b + 0.5)
        if b == door_bay:
            _door(s, oid, F, u, face, rng, night, z)
        else:
            _shopwin(s, oid, F, u, face, rng, night, b, z)
    # --- upper floors
    for f in range(1, nf):
        y0 = gh + (f - 1) * fh
        ov = jet if f >= 2 else 0.0
        for b in range(nb):
            u = -d / 2 + bw * (b + 0.5)
            _window(s, oid, xf, face, z, u, y0 + fh * 0.5, ov, shut, night, rng, flower=(f == 1 and rng.rand() < 0.6))
    # --- side windows (visible between houses)
    for sz in (-1, 1):
        for f in range(nf):
            yy = (gh * 0.62 if f == 0 else gh + (f - 1) * fh + fh * 0.5)
            lit = night and rng.rand() < 0.6
            _glass(s, oid, (x - face * 0.4, yy, z + sz * (d / 2 + 0.03 + 0.02 * f)), 'z', sz, 0.9, 1.2, lit, rng)
    # --- roof
    _roof(s, oid, x, z, w, d, H, face, roof, wall, rng, i, xf, night)
    return oid


def _glass(s, oid, c, axis, sign, w, h, lit, rng, frame=True):
    """A window on a face: axis 'x' = faces +/-x (sign), 'z' = faces +/-z."""
    x, y, z = c
    col = WARM if lit else (0.30, 0.42, 0.58)
    if lit:
        col = tuple(min(1, max(0, v + (rng.rand() - 0.5) * 0.12)) for v in WARM)
    if axis == 'x':
        pts = [(x, y - h / 2, z - w / 2), (x, y - h / 2, z + w / 2), (x, y + h / 2, z + w / 2), (x, y + h / 2, z - w / 2)]
    else:
        pts = [(x - w / 2, y - h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z), (x - w / 2, y + h / 2, z)]
    s.quad(oid, pts, col, bias=0.5, glow=0.88 if lit else 0.0, center=(x - (sign if axis == 'x' else 0) * 2, y, z - (sign if axis == 'z' else 0) * 2), mat=M_GLASS)
    if lit:
        s.add_emitter((x + (sign * 0.6 if axis == 'x' else 0), y, z + (sign * 0.6 if axis == 'z' else 0)), (1.0, 0.72, 0.38), r=max(w, h) * 1.35, kind='window', pool=False)


def _window(s, oid, xf, face, z, u, y, ov, shut, night, rng, flower=False):
    xx = xf + face * (ov + 0.02)
    lit = night and rng.rand() < 0.72
    ww, hh = 1.25, 1.45
    s.cur_mat = M_TRIM
    fr = TRIM
    s.box(oid, (xx + face * 0.05, y, z + u), (0.16, hh + 0.3, ww + 0.3), fr, mat=M_TRIM, occ=False)
    _glass(s, oid, (xx + face * 0.14, y, z + u), 'x', face, ww, hh, lit, rng)
    s.box(oid, (xx + face * 0.16, y, z + u), (0.07, hh, 0.09), fr, mat=M_TRIM, occ=False)
    s.box(oid, (xx + face * 0.16, y, z + u), (0.07, 0.09, ww), fr, mat=M_TRIM, occ=False)
    s.box(oid, (xx + face * 0.2, y - hh / 2 - 0.2, z + u), (0.42, 0.14, ww + 0.5), fr, mat=M_TRIM, occ=False)     # sill
    for sg in (-1, 1):                                                                                           # shutters
        s.box(oid, (xx + face * 0.12, y, z + u + sg * (ww / 2 + 0.33)), (0.1, hh + 0.2, 0.5), shut, mat=M_TRIM, occ=False)
    if lit:
        cc = (0.98, 0.5, 0.45) if rng.rand() < 0.5 else (0.6, 0.75, 1.0)          # curtains
        s.quad(oid, [(xx + face * 0.17, y + hh / 2, z + u - ww / 2), (xx + face * 0.17, y + hh / 2, z + u - ww / 2 + 0.32),
                     (xx + face * 0.17, y + hh / 2 - 0.85, z + u - ww / 2 + 0.2), (xx + face * 0.17, y + hh / 2 - 0.85, z + u - ww / 2)], cc, bias=0.7, center=(xx - face * 2, y, z + u), mat=M_SOFT)
    if flower:
        s.box(oid, (xx + face * 0.34, y - hh / 2 - 0.42, z + u), (0.42, 0.3, ww + 0.2), (0.45, 0.28, 0.18), mat=M_TRIM, occ=False)
        for k in range(4):
            col = ((1, 0.4, 0.5), (1, 0.85, 0.3), (0.95, 0.6, 0.9), (1, 1, 1))[(k + int(u * 3)) % 4]
            s.box(oid, (xx + face * 0.34, y - hh / 2 - 0.16, z + u - 0.42 + k * 0.28), (0.24, 0.3, 0.24), (0.3, 0.62, 0.3), mat=M_SOFT, occ=False)
            s.box(oid, (xx + face * 0.34, y - hh / 2 + 0.02, z + u - 0.42 + k * 0.28), (0.2, 0.14, 0.2), col, mat=M_SOFT, occ=False)


def _door(s, oid, F, u, face, rng, night, z):
    xx = F(u, 0)[0]
    s.box(oid, (xx + face * 0.18, 0.13, z + u), (0.7, 0.26, 2.0), STONE, mat=(0.8, 0.1, 0.05), occ=False)          # step
    s.box(oid, (xx + face * 0.06, 1.35, z + u), (0.16, 2.7, 1.75), TRIM, mat=M_TRIM, occ=False)                    # frame
    col = [(0.55, 0.32, 0.18), (0.25, 0.42, 0.62), (0.62, 0.22, 0.24)][int(rng.rand() * 3)]
    s.box(oid, (xx + face * 0.12, 1.2, z + u), (0.1, 2.4, 1.4), col, mat=(0.42, 0.5, 0.04), occ=False)
    for k in range(2):                                                                                              # panels
        s.box(oid, (xx + face * 0.19, 0.75 + k * 1.05, z + u), (0.05, 0.75, 1.0), _dk(col, 0.82), mat=M_TRIM, occ=False)
    s.box(oid, (xx + face * 0.22, 1.2, z + u + 0.5), (0.1, 0.14, 0.14), (1.0, 0.85, 0.3), mat=(0.2, 0.9, 0.0), occ=False)   # knob
    s.box(oid, (xx + face * 0.4, 3.0 - 0.15, z + u), (0.55, 0.18, 0.55), (0.18, 0.18, 0.2), mat=M_TRIM, occ=False)
    lit = night or rng.rand() < 0.3
    s.box(oid, (xx + face * 0.4, 2.7, z + u), (0.36, 0.5, 0.36), (1.0, 0.86, 0.5) if lit else (0.85, 0.85, 0.8), glow=0.92 if lit else 0.0, mat=M_GLASS, occ=False)
    if lit:
        s.add_emitter((xx + face * 0.6, 2.7, z + u), (1.0, 0.76, 0.42), r=3.0, kind='lamp', pool=True)


def _shopwin(s, oid, F, u, face, rng, night, b, z):
    xx = F(u, 0)[0]
    lit = night or rng.rand() < 0.15
    s.box(oid, (xx + face * 0.06, 1.55, z + u), (0.16, 1.9, 2.3), TIMB, mat=M_TRIM, occ=False)
    _glass(s, oid, (xx + face * 0.16, 1.55, z + u), 'x', face, 2.0, 1.6, lit, rng)
    s.box(oid, (xx + face * 0.2, 1.55, z + u), (0.06, 1.6, 0.1), TIMB, mat=M_TRIM, occ=False)
    s.box(oid, (xx + face * 0.3, 0.62, z + u), (0.5, 0.14, 2.6), TIMB, mat=M_TRIM, occ=False)                        # shop sill
    if lit:
        s.add_emitter((xx + face * 1.0, 0.05, z + u), (1.0, 0.74, 0.4), r=3.6, kind='shop', pool=True)
    # striped awning
    ca, cb = AWN[(b + int(rng.rand() * 4)) % len(AWN)]
    n = 6; wu = 2.55 / n
    for k in range(n):
        col = ca if k % 2 == 0 else cb
        u0 = u - 1.275 + k * wu
        s.quad(oid, [(xx + face * 0.05, 3.0, z + u0), (xx + face * 0.05, 3.0, z + u0 + wu), (xx + face * 1.05, 2.5, z + u0 + wu), (xx + face * 1.05, 2.5, z + u0)], col,
               center=(xx + face * 0.5, 2.3, z + u), mat=(0.9, 0.05, 0.04))
        s.quad(oid, [(xx + face * 1.05, 2.5, z + u0), (xx + face * 1.05, 2.5, z + u0 + wu), (xx + face * 1.05, 2.22, z + u0 + wu), (xx + face * 1.05, 2.22, z + u0)], col,
               center=(xx - face * 1.0, 2.3, z + u), mat=(0.9, 0.05, 0.04))
    if rng.rand() < 0.5:           # hanging sign
        s.box(oid, (xx + face * 0.7, 3.3, z + u + 1.35), (0.7, 0.1, 0.1), (0.2, 0.2, 0.22), mat=M_TRIM, occ=False)
        s.box(oid, (xx + face * 0.8, 2.95, z + u + 1.35), (0.1, 0.6, 0.7), (0.95, 0.75, 0.3), mat=M_TRIM, occ=False)


def _roof(s, oid, x, z, w, d, H, face, roof, wall, rng, i, xf, night):
    kind = ('gable', 'gable_x', 'hip', 'mansard')[(i + int(rng.rand() * 2)) % 4]
    s.cur_mat = M_ROOF
    rh = 2.6 + rng.rand() * 0.8
    if kind in ('gable', 'gable_x'):
        s.prism_roof(oid, (x, H, z), (w + 1.0, rh, d + 0.8), roof, yaw=0.0 if kind == 'gable' else math.pi / 2, color2=_dk(wall, 0.95))
        ridge_dir = 'z' if kind == 'gable' else 'x'
    elif kind == 'hip':
        hip(s, oid, x, z, w + 1.0, d + 0.9, H, rh, roof)
        ridge_dir = 'z'
    else:   # mansard: slanted lower box + flat top
        hip(s, oid, x, z, w + 1.0, d + 0.9, H, rh * 0.62, roof, flat=0.55)
        ridge_dir = 'z'
    # chimney
    s.box(oid, (x - face * 1.3, H + rh * 0.6 + 0.5, z + d * 0.22), (0.9, 2.3, 0.9), (0.55, 0.32, 0.28), mat=M_WALL)
    s.box(oid, (x - face * 1.3, H + rh * 0.6 + 1.75, z + d * 0.22), (1.15, 0.25, 1.15), (0.35, 0.3, 0.3), mat=M_TRIM, occ=False)
    # dormer on the street side
    if kind in ('gable', 'mansard') and rng.rand() < 0.75:
        dz = (rng.rand() - 0.5) * d * 0.4
        dx = x + face * (w * 0.2)
        s.box(oid, (dx, H + 0.95, z + dz), (1.5, 1.7, 1.5), wall, mat=M_WALL, occ=False)
        s.prism_roof(oid, (dx, H + 1.8, z + dz), (1.9, 0.9, 1.8), roof, yaw=math.pi / 2, color2=_dk(wall, 0.95))
        lit = night and rng.rand() < 0.7
        _glass(s, oid, (dx + face * 0.76, H + 1.0, z + dz), 'x', face, 0.75, 0.85, lit, rng)


def hip(s, oid, x, z, w, d, y0, rh, col, flat=0.0):
    """Hip roof (four slopes). flat>0 leaves a flat top of that fraction of each dimension."""
    c = np.array([x, y0 + rh / 3, z])
    a = w / 2; b = d / 2
    ra = a * flat; rb = b * flat
    base = [(x - a, y0, z - b), (x + a, y0, z - b), (x + a, y0, z + b), (x - a, y0, z + b)]
    top = [(x - ra, y0 + rh, z - rb), (x + ra, y0 + rh, z - rb), (x + ra, y0 + rh, z + rb), (x - ra, y0 + rh, z + rb)]
    if flat == 0.0:
        if a >= b:   # ridge along x
            top = [(x - (a - b), y0 + rh, z), (x + (a - b), y0 + rh, z)]
            tops = [top[0], top[1], top[1], top[0]]
        else:
            top = [(x, y0 + rh, z - (b - a)), (x, y0 + rh, z + (b - a))]
            tops = [top[0], top[0], top[1], top[1]]
        top = tops
    for k in range(4):
        j = (k + 1) % 4
        s._add([[base[k], base[j], top[j], top[k]]], col if k % 2 == 0 else _dk(col, 0.9), oid, center=c)
    if flat:
        s._add([[top[0], top[1], top[2], top[3]]], _dk(col, 0.85), oid, center=c)
    s._occ_aabb(np.array(base + top), col, oid)


def lamp_kit(s, x, z, lit=False):
    oid = s.new_obj((x, 2.6, z))
    s.cur_mat = (0.35, 0.8, 0.05)
    dkc = (0.16, 0.17, 0.2)
    s.box(oid, (x, 0.25, z), (0.6, 0.5, 0.6), dkc)
    s.box(oid, (x, 0.7, z), (0.42, 0.4, 0.42), dkc)
    s.box(oid, (x, 2.5, z), (0.2, 3.6, 0.2), dkc)
    s.box(oid, (x, 4.38, z), (0.85, 0.16, 0.85), dkc)
    s.cur_mat = (0.06, 1.0, 0.0)
    s.box(oid, (x, 4.95, z), (0.6, 1.0, 0.6), (1.0, 0.92, 0.55) if lit else (0.92, 0.95, 0.9), glow=0.95 if lit else 0.0, occ=False)
    s.cur_mat = (0.35, 0.8, 0.05)
    for sx in (-1, 1):
        for sz in (-1, 1):
            s.box(oid, (x + sx * 0.3, 4.95, z + sz * 0.3), (0.08, 1.04, 0.08), dkc, occ=False)
    s.box(oid, (x, 5.55, z), (0.95, 0.16, 0.95), dkc, occ=False)
    s.box(oid, (x, 5.78, z), (0.5, 0.3, 0.5), dkc, occ=False)
    if lit:
        s.add_emitter((x, 4.95, z), (1.0, 0.82, 0.45), r=7.0, kind='lamp', pool=True)
