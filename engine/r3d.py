"""Tiny software 3D renderer for blocky (Roblox-like) worlds.

Everything is built from convex solids made of quads. Each frame: transform, back-face cull,
flat-shade with fog, sort by object distance then polygon depth, fill with cairo.
"""
import math
import numpy as np
import cairo

W, H = 1080, 1920


def norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Soup:
    """A bag of quads. quads (P,4,3), colors (P,3), oid (P,), bias (P,), glow flag (P,)."""

    def __init__(self):
        self.q = []; self.c = []; self.o = []; self.b = []; self.g = []
        self.centers = []   # per object
        self.sortbias = []  # per object: extra distance added when sorting (ground = huge)
        self.n = 0

    def new_obj(self, center, far=False):
        self.centers.append(np.asarray(center, dtype=np.float64))
        self.sortbias.append(1e6 if far else 0.0)
        return len(self.centers) - 1

    def _add(self, quads, color, oid, bias=0.0, glow=0.0, center=None):
        cen = self.centers[oid] if center is None else center
        for qd in quads:
            qd = np.asarray(qd, dtype=np.float64)
            nrm = np.cross(qd[1] - qd[0], qd[3] - qd[0])
            if np.dot(nrm, qd.mean(0) - cen) < 0:
                qd = qd[::-1]
            self.q.append(qd); self.c.append(color); self.o.append(oid); self.b.append(bias); self.g.append(glow)

    # ---- solids
    def box(self, oid, center, size, color, R=None, colors=None, bias=0.0, glow=0.0):
        """Axis box of size (sx,sy,sz) centred at `center`, rotated by R about its centre."""
        sx, sy, sz = (s / 2 for s in size)
        R = np.eye(3) if R is None else R
        corners = np.array([[x, y, z] for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)])
        P = corners @ R.T + np.asarray(center)
        idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        # faces: -x, +x, -y, +y, -z, +z
        cen = np.asarray(center)
        for k, ix in enumerate(idx):
            col = colors[k] if colors else color
            self._add([P[list(ix)]], col, oid, bias, glow, center=cen)

    def prism_roof(self, oid, center, size, color, yaw=0.0, color2=None):
        """Gable roof: base (w,d) centred at `center` (base level), height h, ridge along local z."""
        w, h, d = size
        R = rot_y(yaw)
        a = [(-w / 2, 0, -d / 2), (w / 2, 0, -d / 2), (w / 2, 0, d / 2), (-w / 2, 0, d / 2)]
        t = [(0, h, -d / 2), (0, h, d / 2)]
        pts = lambda L: [np.asarray(center) + R @ np.array(p) for p in L]
        A = pts(a); T = pts(t)
        cen = np.asarray(center) + np.array([0, h / 3, 0])
        c2 = color2 or color
        self._add([[A[0], A[1], T[0], T[0]]], c2, oid, center=cen)  # front gable (triangle as degenerate quad)
        self._add([[A[3], A[2], T[1], T[1]]], c2, oid, center=cen)
        self._add([[A[0], T[0], T[1], A[3]]], color, oid, center=cen)
        self._add([[A[1], T[0], T[1], A[2]]], color, oid, center=cen)
        self._add([[A[0], A[1], A[2], A[3]]], c2, oid, center=cen)

    def pyramid(self, oid, base_center, radius, height, color, sides=8, yaw=0.0, color2=None):
        apex = np.asarray(base_center) + np.array([0, height, 0])
        ring = [np.asarray(base_center) + np.array([radius * math.cos(yaw + 2 * math.pi * i / sides), 0,
                                                    radius * math.sin(yaw + 2 * math.pi * i / sides)]) for i in range(sides)]
        cen = np.asarray(base_center) + np.array([0, height / 3, 0])
        for i in range(sides):
            col = color if i % 2 == 0 else (color2 or tuple(max(0, x * 0.88) for x in color))
            self._add([[ring[i], ring[(i + 1) % sides], apex, apex]], col, oid, center=cen)

    def cylinder(self, oid, base_center, radius, height, color, sides=10, color2=None, cap=True):
        bc = np.asarray(base_center)
        cen = bc + np.array([0, height / 2, 0])
        lo = [bc + np.array([radius * math.cos(2 * math.pi * i / sides), 0, radius * math.sin(2 * math.pi * i / sides)]) for i in range(sides)]
        hi = [p + np.array([0, height, 0]) for p in lo]
        for i in range(sides):
            j = (i + 1) % sides
            col = color if i % 2 == 0 else (color2 or tuple(max(0, x * 0.93) for x in color))
            self._add([[lo[i], lo[j], hi[j], hi[i]]], col, oid, center=cen)
        if cap:
            for i in range(1, sides - 1):
                self._add([[hi[0], hi[i], hi[i + 1], hi[i + 1]]], color2 or color, oid, center=cen)

    def quad(self, oid, pts, color, bias=0.0, glow=0.0, center=None):
        self._add([pts], color, oid, bias, glow, center=center)

    def finalize(self):
        if not self.q:
            self.Q = np.zeros((0, 4, 3)); self.C = np.zeros((0, 3)); self.O = np.zeros(0, int)
            self.B = np.zeros(0); self.G = np.zeros(0)
        else:
            self.Q = np.array(self.q); self.C = np.array(self.c, dtype=np.float64); self.O = np.array(self.o)
            self.B = np.array(self.b); self.G = np.array(self.g)
        self.CEN = np.array(self.centers) if self.centers else np.zeros((0, 3))
        self.SB = np.array(self.sortbias) if self.sortbias else np.zeros(0)
        return self


class Camera:
    def __init__(self, eye, tgt, fovy=52.0, roll=0.0):
        self.eye = np.asarray(eye, dtype=np.float64)
        f = norm(np.asarray(tgt, dtype=np.float64) - self.eye)
        up = np.array([0.0, 1.0, 0.0])
        r = norm(np.cross(f, up)); u = np.cross(r, f)
        if roll:
            cr, sr = math.cos(roll), math.sin(roll)
            r, u = r * cr + u * sr, u * cr - r * sr
        self.f, self.r, self.u = f, r, u
        self.focal = (H / 2) / math.tan(math.radians(fovy) / 2)

    def project(self, P):
        P = np.atleast_2d(P)
        d = P - self.eye
        x = d @ self.r; y = d @ self.u; z = d @ self.f
        z = np.maximum(z, 1e-3)
        return W / 2 + self.focal * x / z, H / 2 - self.focal * y / z, z


class Light:
    def __init__(self, direction=(0.45, 0.8, -0.35), amb=0.58, dif=0.55, tint=(1, 1, 1), fog=(0.78, 0.88, 1.0),
                 fog_near=28.0, fog_far=120.0):
        self.d = norm(direction); self.amb = amb; self.dif = dif; self.tint = np.array(tint)
        self.fog = np.array(fog); self.fog_near = fog_near; self.fog_far = fog_far


def draw_soups(ctx, cam, light, soups):
    """soups: list of finalized Soup. Draws everything sorted back to front."""
    Qs, Cs, Os, Bs, Gs = [], [], [], [], []
    cens, sbs = [], []
    off = 0
    for s in soups:
        if len(s.Q) == 0:
            off += len(s.CEN); cens.append(s.CEN); sbs.append(s.SB); continue
        Qs.append(s.Q); Cs.append(s.C); Os.append(s.O + off); Bs.append(s.B); Gs.append(s.G)
        cens.append(s.CEN); sbs.append(s.SB); off += len(s.CEN)
    if not Qs:
        return 0
    Q = np.concatenate(Qs); C = np.concatenate(Cs); O = np.concatenate(Os); B = np.concatenate(Bs); G = np.concatenate(Gs)
    CEN = np.concatenate(cens); SB = np.concatenate(sbs)
    eye = cam.eye
    # --- view transform
    d = Q - eye                                    # (P,4,3)
    zc = d @ cam.f                                 # (P,4)
    ok = (zc > 0.35).all(axis=1)
    cen_p = Q.mean(axis=1)
    nrm = np.cross(Q[:, 1] - Q[:, 0], Q[:, 3] - Q[:, 0])
    nl = np.linalg.norm(nrm, axis=1, keepdims=True)
    nl[nl < 1e-9] = 1.0
    nrm = nrm / nl
    facing = (nrm * (eye - cen_p)).sum(axis=1) > 0
    ok &= facing
    xs = d @ cam.r; ys = d @ cam.u
    zsafe = np.maximum(zc, 1e-3)
    sx = W / 2 + cam.focal * xs / zsafe
    sy = H / 2 - cam.focal * ys / zsafe
    ok &= ~((sx < -60).all(axis=1) | (sx > W + 60).all(axis=1) | (sy < -60).all(axis=1) | (sy > H + 60).all(axis=1))
    # --- shading
    ndl = np.clip((nrm * light.d).sum(axis=1), 0, 1)
    fill = np.clip((nrm * -light.d * np.array([1, 0.2, 1])).sum(axis=1), 0, 1) * 0.12
    lum = light.amb + light.dif * ndl + fill
    col = C * lum[:, None] * light.tint
    depth = zc.mean(axis=1)
    fogt = np.clip((depth - light.fog_near) / (light.fog_far - light.fog_near), 0, 1)[:, None] ** 1.2
    col = col * (1 - fogt) + light.fog * fogt
    glow = G[:, None]
    col = col * (1 - glow) + C * glow                    # glowing polys ignore lighting
    col = np.clip(col, 0, 1)
    # --- order
    od = np.linalg.norm(CEN - eye, axis=1) + SB
    key_o = od[O]
    order = np.lexsort((-(depth - B), -key_o))
    idx = [i for i in order if ok[i]]
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_width(1.1)
    for i in idx:
        ctx.move_to(sx[i, 0], sy[i, 0])
        ctx.line_to(sx[i, 1], sy[i, 1]); ctx.line_to(sx[i, 2], sy[i, 2]); ctx.line_to(sx[i, 3], sy[i, 3])
        ctx.close_path()
        r, g, b = col[i]
        ctx.set_source_rgb(r, g, b)
        ctx.fill_preserve(); ctx.stroke()
    return len(idx)
