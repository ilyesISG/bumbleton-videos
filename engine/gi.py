"""Baked global-illumination approximation for static soups ('look v2').

For every quad we shoot a small set of cosine-weighted rays against the axis-aligned boxes of the scene and store
  OU  how much of the upper sky the quad sees,
  OH  how much of the horizon band it sees,
  BG  how much bare ground it sees,
  BC  colour bled from the surfaces the occluded rays hit (one diffuse bounce, albedo only).
The renderer turns these into ambient light using the current time-of-day colours, so one bake serves every
lighting mood. Result: contact shadows and ambient occlusion in corners and under eaves, plus coloured bounce.
"""
import numpy as np


def bake(soup, nrays=12, R=8.0, cell=12.0):
    Q = soup.Q
    P = len(Q)
    if P == 0:
        soup.GI = None
        return
    cen = Q.mean(axis=1)
    nrm = np.cross(Q[:, 1] - Q[:, 0], Q[:, 3] - Q[:, 0])
    nl = np.linalg.norm(nrm, axis=1, keepdims=True); nl[nl < 1e-9] = 1.0
    nrm = nrm / nl
    up = np.where((np.abs(nrm[:, 1]) < 0.9)[:, None], np.array([[0.0, 1.0, 0.0]]), np.array([[1.0, 0.0, 0.0]]))
    t1 = np.cross(up, nrm); t1 /= np.maximum(np.linalg.norm(t1, axis=1, keepdims=True), 1e-9)
    t2 = np.cross(nrm, t1)
    i = np.arange(nrays)
    r = np.sqrt((i + 0.5) / nrays); phi = i * 2.399963
    rs = np.random.RandomState(4)
    rot = rs.rand(P) * 2 * np.pi
    ph = phi[None, :] + rot[:, None]                                           # (P,N)
    lx = r[None, :] * np.cos(ph); ly = r[None, :] * np.sin(ph); lz = np.sqrt(np.maximum(1 - r * r, 0.0))[None, :]
    dirs = lx[..., None] * t1[:, None, :] + ly[..., None] * t2[:, None, :] + lz[..., None] * nrm[:, None, :]   # (P,N,3)
    org = cen + nrm * 0.09
    OU = np.zeros(P); OH = np.zeros(P); BG = np.zeros(P); BC = np.zeros((P, 3))
    if not soup.occ:
        OU = np.clip(dirs[..., 1], 0, 1).mean(1); OH = np.where(dirs[..., 1] > 0, 1 - dirs[..., 1], 0).mean(1); BG = (dirs[..., 1] <= 0).mean(1)
        soup.GI = dict(OU=OU, OH=OH, BG=BG, BC=BC); return
    bmin = np.array([o[0] for o in soup.occ], dtype=np.float32); bmax = np.array([o[1] for o in soup.occ], dtype=np.float32)
    bcol = np.array([o[2] for o in soup.occ], dtype=np.float32)
    dy = dirs[..., 1]
    # bucket quads by xz cell to prune boxes
    cx = np.floor(cen[:, 0] / cell).astype(int); cz = np.floor(cen[:, 2] / cell).astype(int)
    big = (np.abs(Q[:, :, 0].max(1) - Q[:, :, 0].min(1)) > 40) | (np.abs(Q[:, :, 2].max(1) - Q[:, :, 2].min(1)) > 40)
    keys = {}
    for q in np.where(~big)[0]:
        keys.setdefault((cx[q], cz[q]), []).append(q)
    for (ix, iz), qs in keys.items():
        qs = np.array(qs)
        x0, x1 = ix * cell - R, (ix + 1) * cell + R; z0, z1 = iz * cell - R, (iz + 1) * cell + R
        cand = np.where((bmax[:, 0] >= x0) & (bmin[:, 0] <= x1) & (bmax[:, 2] >= z0) & (bmin[:, 2] <= z1))[0]
        if len(cand) == 0:
            hit_t = np.full((len(qs), nrays), np.inf, dtype=np.float32); hit_i = np.zeros((len(qs), nrays), dtype=int)
        else:
            bmn = bmin[cand]; bmx = bmax[cand]
            step = max(1, int(6_000_000 / (nrays * len(cand) * 3)))
            hit_t = np.empty((len(qs), nrays), dtype=np.float32); hit_i = np.empty((len(qs), nrays), dtype=int)
            for a in range(0, len(qs), step):
                sl = qs[a:a + step]
                o = org[sl].astype(np.float32)[:, None, None, :]
                d = dirs[sl].astype(np.float32)[:, :, None, :]
                d = np.where(np.abs(d) < 1e-6, 1e-6, d)
                inv = 1.0 / d
                ta = (bmn[None, None] - o) * inv; tb = (bmx[None, None] - o) * inv
                tmin = np.minimum(ta, tb).max(-1); tmax = np.maximum(ta, tb).min(-1)
                ok = (tmax >= tmin) & (tmin > 1e-3) & (tmin < R)
                tt = np.where(ok, tmin, np.inf)
                j = tt.argmin(-1)
                hit_t[a:a + step] = np.take_along_axis(tt, j[..., None], -1)[..., 0]
                hit_i[a:a + step] = cand[j]
        occl = hit_t < R
        d_y = dy[qs]
        free = ~occl
        up = d_y > 0
        OU[qs] = (np.where(free & up, d_y, 0.0)).mean(1)
        OH[qs] = (np.where(free & up, 1 - d_y, 0.0)).mean(1)
        BG[qs] = (free & ~up).mean(1)
        fall = np.clip(1 - hit_t / R, 0, 1)
        col = bcol[hit_i] * (0.55 * fall * occl)[..., None]
        BC[qs] = col.mean(1)
    # huge quads (ground planes): fully open
    bq = np.where(big)[0]
    if len(bq):
        OU[bq] = 0.66; OH[bq] = 0.2; BG[bq] = 0.0
    soup.GI = dict(OU=OU.astype(np.float32), OH=OH.astype(np.float32), BG=BG.astype(np.float32), BC=BC.astype(np.float32))


def hemi(nrm):
    """Cheap stand-in for moving soups (characters, props): hemisphere ambient from the normal only."""
    ny = nrm[:, 1]
    OU = np.clip(0.5 + 0.5 * ny, 0, 1) * 0.72
    OH = 0.30 * (1 - np.abs(ny)) + 0.05
    BG = np.clip(0.5 - 0.5 * ny, 0, 1) * 0.38
    return dict(OU=OU, OH=OH, BG=BG, BC=np.zeros((len(nrm), 3)))
