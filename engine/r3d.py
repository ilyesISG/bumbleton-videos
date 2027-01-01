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
        self.m = []                       # per quad material (roughness, clearcoat, bevel width in world units)
        self.cur_mat = (0.85, 0.0, 0.0)   # material used by the next quads (set by builders)
        self.occ = []                     # occluder AABBs for baked GI: (min3, max3, albedo3, oid)
        self.emit = []                    # light emitters: dict(pos, col, r, kind)
        self.GI = None
        self.collect_occ = True

    def new_obj(self, center, far=False):
        self.centers.append(np.asarray(center, dtype=np.float64))
        self.sortbias.append(1e6 if far else 0.0)
        return len(self.centers) - 1

    def _add(self, quads, color, oid, bias=0.0, glow=0.0, center=None, mat=None):
        cen = self.centers[oid] if center is None else center
        mt = self.cur_mat if mat is None else mat
        for qd in quads:
            qd = np.asarray(qd, dtype=np.float64)
            nrm = np.cross(qd[1] - qd[0], qd[3] - qd[0])
            if np.dot(nrm, qd.mean(0) - cen) < 0:
                qd = qd[::-1]
            self.q.append(qd); self.c.append(color); self.o.append(oid); self.b.append(bias); self.g.append(glow); self.m.append(mt)

    def _occ_aabb(self, pts, color, oid):
        if not self.collect_occ:
            return
        pts = np.asarray(pts, dtype=np.float64)
        lo, hi = pts.min(0), pts.max(0)
        if (hi - lo).max() > 0.3:
            self.occ.append((lo, hi, tuple(color), oid))

    # ---- solids
    def box(self, oid, center, size, color, R=None, colors=None, bias=0.0, glow=0.0, mat=None, occ=True):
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
            self._add([P[list(ix)]], col, oid, bias, glow, center=cen, mat=mat)
        if occ and glow < 0.5:
            self._occ_aabb(P, color if not colors else colors[0], oid)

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
        self._occ_aabb(np.array(A + T), color, oid)

    def pyramid(self, oid, base_center, radius, height, color, sides=8, yaw=0.0, color2=None):
        apex = np.asarray(base_center) + np.array([0, height, 0])
        ring = [np.asarray(base_center) + np.array([radius * math.cos(yaw + 2 * math.pi * i / sides), 0,
                                                    radius * math.sin(yaw + 2 * math.pi * i / sides)]) for i in range(sides)]
        cen = np.asarray(base_center) + np.array([0, height / 3, 0])
        for i in range(sides):
            col = color if i % 2 == 0 else (color2 or tuple(max(0, x * 0.88) for x in color))
            self._add([[ring[i], ring[(i + 1) % sides], apex, apex]], col, oid, center=cen)
        self._occ_aabb(np.array(ring + [apex]), color, oid)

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
        self._occ_aabb(np.array(lo + hi), color, oid)

    def quad(self, oid, pts, color, bias=0.0, glow=0.0, center=None, mat=None):
        self._add([pts], color, oid, bias, glow, center=center, mat=mat)

    def add_emitter(self, pos, col, r=5.0, kind='lamp', pool=True):
        self.emit.append(dict(pos=tuple(pos), col=tuple(col), r=float(r), kind=kind, pool=pool))

    def finalize(self):
        if not self.q:
            self.Q = np.zeros((0, 4, 3)); self.C = np.zeros((0, 3)); self.O = np.zeros(0, int)
            self.B = np.zeros(0); self.G = np.zeros(0); self.M = np.zeros((0, 3))
        else:
            self.Q = np.array(self.q); self.C = np.array(self.c, dtype=np.float64); self.O = np.array(self.o)
            self.B = np.array(self.b); self.G = np.array(self.g); self.M = np.array(self.m, dtype=np.float64)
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
        self.sky_top = (0.5, 0.7, 1.0); self.sky_hor = (0.8, 0.9, 1.0); self.ground = (0.55, 0.50, 0.42)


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


# ====================================================================================== look v2
import gi as _gi

_RMAP = None


def rough_map():
    """A8 roughness/scuff mask (tileable): 1 = full highlight, low = scuffed/rough patches and fine scratches."""
    global _RMAP
    if _RMAP is None:
        n = 128
        rs = np.random.RandomState(21)
        base = np.zeros((n, n))
        for o, amp in ((4, 0.5), (8, 0.3), (16, 0.2)):
            g = rs.rand(o, o)
            up = np.kron(g, np.ones((n // o, n // o)))
            # smooth by wrap-around box blur
            for _ in range(2):
                up = (up + np.roll(up, 1, 0) + np.roll(up, -1, 0) + np.roll(up, 1, 1) + np.roll(up, -1, 1)) / 5
            base += amp * up
        base = (base - base.min()) / (np.ptp(base) + 1e-9)
        m = 0.55 + 0.45 * base
        for _ in range(26):                       # scratches
            x, y = rs.randint(0, n), rs.randint(0, n); L = rs.randint(8, 26); ang = rs.rand() * np.pi
            for k in range(L):
                xx = int(x + k * np.cos(ang)) % n; yy = int(y + k * np.sin(ang)) % n
                m[yy, xx] *= 0.35
        a8 = np.ascontiguousarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, n)
        buf = bytearray(stride * n)
        for y in range(n):
            buf[y * stride:y * stride + n] = a8[y].tobytes()
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, n, n, stride)
        pat = cairo.SurfacePattern(surf); pat.set_extend(cairo.EXTEND_REPEAT); pat.set_filter(cairo.FILTER_BILINEAR)
        _RMAP = (surf, buf, pat)
    return _RMAP[2]


def _ambient_inputs(light):
    top = np.array(getattr(light, 'sky_top', (0.5, 0.7, 1.0))); hor = np.array(getattr(light, 'sky_hor', (0.8, 0.9, 1.0)))
    k = float(getattr(light, 'sky_k', 0.32))
    env_top = ((1 - k) + k * top) * 1.02
    env_hor = ((1 - k * 0.8) + k * 0.8 * hor) * 0.94
    env_gnd = np.array(getattr(light, 'ground', (0.55, 0.50, 0.42))) * 0.62
    return env_top, env_hor, env_gnd


def draw_soups_v2(ctx, cam, light, soups, cfg=None, hook=None):
    """Same painter's algorithm as draw_soups, plus baked-GI ambient, clearcoat/roughness highlights,
    fresnel rim, and screen-space bevels. cfg keys: bevel(bool), gloss(bool), lod_px."""
    cfg = cfg or {}
    Qs, Cs, Os, Bs, Gs, Ms, GIs = [], [], [], [], [], [], []
    cens, sbs = [], []
    off = 0
    for s in soups:
        cens.append(s.CEN); sbs.append(s.SB)
        if len(s.Q) == 0:
            off += len(s.CEN); continue
        Qs.append(s.Q); Cs.append(s.C); Os.append(s.O + off); Bs.append(s.B); Gs.append(s.G); Ms.append(s.M)
        nr = np.cross(s.Q[:, 1] - s.Q[:, 0], s.Q[:, 3] - s.Q[:, 0]); nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
        gi = s.GI if s.GI is not None else _gi.hemi(nr)
        GIs.append((gi['OU'], gi['OH'], gi['BG'], gi['BC']))
        off += len(s.CEN)
    if not Qs:
        return 0
    Q = np.concatenate(Qs); C = np.concatenate(Cs); O = np.concatenate(Os); B = np.concatenate(Bs); G = np.concatenate(Gs); M = np.concatenate(Ms)
    OU = np.concatenate([g[0] for g in GIs]); OH = np.concatenate([g[1] for g in GIs]); BG = np.concatenate([g[2] for g in GIs]); BC = np.concatenate([g[3] for g in GIs])
    CEN = np.concatenate(cens); SB = np.concatenate(sbs)
    eye = cam.eye
    d = Q - eye
    zc = d @ cam.f
    ok = (zc > 0.35).all(axis=1)
    cen_p = Q.mean(axis=1)
    nrm = np.cross(Q[:, 1] - Q[:, 0], Q[:, 3] - Q[:, 0])
    nl = np.linalg.norm(nrm, axis=1, keepdims=True); nl[nl < 1e-9] = 1.0
    nrm = nrm / nl
    vdir = eye - cen_p
    vdist = np.linalg.norm(vdir, axis=1, keepdims=True); vdir = vdir / np.maximum(vdist, 1e-9)
    ndv = (nrm * vdir).sum(axis=1)
    ok &= ndv > 0
    xs = d @ cam.r; ys = d @ cam.u
    zsafe = np.maximum(zc, 1e-3)
    sx = W / 2 + cam.focal * xs / zsafe
    sy = H / 2 - cam.focal * ys / zsafe
    ok &= ~((sx < -60).all(axis=1) | (sx > W + 60).all(axis=1) | (sy < -60).all(axis=1) | (sy > H + 60).all(axis=1))
    # ---- lighting
    L = light.d
    ndl = (nrm * L).sum(axis=1)
    wrap = np.clip((ndl + 0.22) / 1.22, 0, 1)
    fill = np.clip((nrm * -L * np.array([1, 0.2, 1])).sum(axis=1), 0, 1) * 0.12
    env_top, env_hor, env_gnd = _ambient_inputs(light)
    amb = (OU[:, None] * env_top + OH[:, None] * env_hor + BG[:, None] * env_gnd) * (light.amb * 1.16)
    bounce = BC * (light.amb * 0.55 + light.dif * 0.6)
    direct = (light.dif * wrap + fill)[:, None] * light.tint
    lum = (direct + amb + bounce * light.tint)
    col = C * lum
    coat = M[:, 1]; rough = M[:, 0]
    rim = (coat * (1 - np.clip(ndv, 0, 1)) ** 3 * 0.42)[:, None]
    col = col + rim * env_hor * 0.9
    depth = zc.mean(axis=1)
    fogt = np.clip((depth - light.fog_near) / (light.fog_far - light.fog_near), 0, 1)[:, None] ** 1.2
    col = col * (1 - fogt) + light.fog * fogt
    glow = G[:, None]
    col = col * (1 - glow) + C * glow
    col = np.clip(col, 0, 1)
    # ---- order
    od = np.linalg.norm(CEN - eye, axis=1) + SB
    key_o = od[O]
    order = np.lexsort((-(depth - B), -key_o))
    idx = [i for i in order if ok[i]]
    # ---- gloss: highlight centre on the quad plane (mirror point of the directional light)
    do_gloss = cfg.get('gloss', True)
    do_bevel = cfg.get('bevel', True)
    R2 = 2 * ndl[:, None] * nrm - L
    nR = (nrm * R2).sum(axis=1)
    denom = np.where(np.abs(nR) < 1e-6, 1e-6, nR)
    sdist = ((nrm * (eye - cen_p)).sum(axis=1)) / denom
    hp = eye - sdist[:, None] * R2                                     # highlight point, world
    hd = hp - eye
    hz = hd @ cam.f; hzs = np.maximum(hz, 1e-3)
    hsx = W / 2 + cam.focal * (hd @ cam.r) / hzs; hsy = H / 2 - cam.focal * (hd @ cam.u) / hzs
    l2x = float(L @ cam.r); l2y = -float(L @ cam.u); ln_ = math.hypot(l2x, l2y) or 1.0; l2x /= ln_; l2y /= ln_
    rmap = rough_map() if do_gloss else None
    tint = tuple(np.clip(light.tint * 0.7 + 0.3, 0, 1))
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(1.0)
    hook_done = hook is None
    gloss_budget = 260
    for i in idx:
        if not hook_done and SB[O[i]] < 1e5:
            hook(ctx, cam); hook_done = True
        px = sx[i]; py = sy[i]
        r_, g_, b_ = col[i]
        ctx.move_to(px[0], py[0]); ctx.line_to(px[1], py[1]); ctx.line_to(px[2], py[2]); ctx.line_to(px[3], py[3]); ctx.close_path()
        ctx.set_source_rgb(r_, g_, b_)
        ctx.fill_preserve(); ctx.stroke()
        bw = M[i, 2]
        cf = coat[i]
        if not (bw > 0 or cf > 0.05):
            continue
        # projected edge lengths
        e0 = math.hypot(px[1] - px[0], py[1] - py[0]); e1 = math.hypot(px[2] - px[1], py[2] - py[1])
        e2 = math.hypot(px[3] - px[2], py[3] - py[2]); e3 = math.hypot(px[0] - px[3], py[0] - py[3])
        small = min(e0, e1, e2, e3)
        zq = zc[i].mean()
        # ---- clearcoat highlight
        if do_gloss and cf > 0.05 and ndl[i] > 0.05 and nR[i] > 0 and gloss_budget > 0 and small > 26 and hz[i] > 0.3:
            rgh = min(0.98, max(0.05, rough[i]))
            sig = (0.45 + 1.7 * rgh) * cam.focal / zq
            hx, hy = float(hsx[i]), float(hsy[i])
            x0, x1 = min(px), max(px); y0, y1 = min(py), max(py)
            if x0 - sig < hx < x1 + sig and y0 - sig < hy < y1 + sig:
                a = float(cf * (1 - rgh) ** 1.2 * 0.95 * min(1.0, ndl[i] * 2.0))
                if a > 0.03:
                    gloss_budget -= 1
                    ctx.save()
                    ctx.move_to(px[0], py[0]); ctx.line_to(px[1], py[1]); ctx.line_to(px[2], py[2]); ctx.line_to(px[3], py[3]); ctx.close_path(); ctx.clip()
                    ctx.push_group()
                    g = cairo.RadialGradient(hx, hy, 0, hx, hy, sig)
                    g.add_color_stop_rgba(0, tint[0], tint[1], tint[2], a)
                    g.add_color_stop_rgba(0.30, tint[0], tint[1], tint[2], a * 0.55)
                    g.add_color_stop_rgba(1, tint[0], tint[1], tint[2], 0)
                    ctx.set_source(g); ctx.paint()
                    grp = ctx.pop_group()
                    if small > 70:           # roughness map: scuffs and scratches break up the highlight
                        ex = np.array([px[1] - px[0], py[1] - py[0]]); ey = np.array([px[3] - px[0], py[3] - py[0]])
                        rep1 = max(0.5, np.linalg.norm(Q[i, 1] - Q[i, 0]) / 1.4); rep2 = max(0.5, np.linalg.norm(Q[i, 3] - Q[i, 0]) / 1.4)
                        mtx = cairo.Matrix(rep1 * ex[0] / 128, rep1 * ex[1] / 128, rep2 * ey[0] / 128, rep2 * ey[1] / 128, px[0], py[0])
                        try:
                            mtx.invert(); rmap.set_matrix(mtx)
                            ctx.set_source(grp); ctx.mask(rmap)
                        except Exception:
                            ctx.set_source(grp); ctx.paint()
                    else:
                        ctx.set_source(grp); ctx.paint()
                    ctx.restore()
        # ---- bevel rim (screen-space chamfer)
        if do_bevel and bw > 0 and small > 16:
            wpx = min(max(bw * cam.focal / zq, 1.3), 15.0)
            if small > wpx * 3:
                cx_ = (px[0] + px[1] + px[2] + px[3]) / 4; cy_ = (py[0] + py[1] + py[2] + py[3]) / 4
                ip = []
                for k in range(4):
                    dxk = cx_ - px[k]; dyk = cy_ - py[k]; dl = math.hypot(dxk, dyk) or 1.0
                    sh_ = min(wpx * 0.55, dl * 0.4)
                    ip.append((px[k] + dxk / dl * sh_, py[k] + dyk / dl * sh_))
                hi = []; lo = []
                for k in range(4):
                    pa, pb = ip[k], ip[(k + 1) % 4]
                    mx = (pa[0] + pb[0]) / 2 - cx_; my = (pa[1] + pb[1]) / 2 - cy_; ml = math.hypot(mx, my) or 1.0
                    lit = (mx * l2x + my * l2y) / ml
                    if lit > 0.25:
                        hi.append((pa, pb))
                    elif lit < -0.25:
                        lo.append((pa, pb))
                ctx.set_line_width(wpx)
                if hi:
                    for pa, pb in hi:
                        ctx.move_to(*pa); ctx.line_to(*pb)
                    ctx.set_source_rgb(min(1, r_ * 1.16 + 0.05), min(1, g_ * 1.16 + 0.05), min(1, b_ * 1.16 + 0.05)); ctx.stroke()
                if lo:
                    for pa, pb in lo:
                        ctx.move_to(*pa); ctx.line_to(*pb)
                    ctx.set_source_rgb(r_ * 0.80, g_ * 0.80, b_ * 0.82); ctx.stroke()
                ctx.set_line_width(1.0)
    if not hook_done:
        hook(ctx, cam)
    return len(idx)
