"""Crowd simulation for 'look v2': background townsfolk driven by simple steering behaviours.

Episode JSON:   "crowd": {"n": 24, "mode": "wander|stream|gather|cheer|watch", "focus": [x, z], "area": [x0, z0, x1, z1], "speed": 1.4}
                or "crowd": false to switch the default crowd off. A shot can carry its own "crowd" to change mode / size;
                a spec stays active until the next one (or until the set changes).
Default:        a light 'wander' crowd in the outdoor sets (town, plaza) so the street feels lived in.

Agents are simulated once with fixed 1/15 s steps (seek + arrival, separation, avoidance of the named cast and of
fixed obstacles such as the fountain) and interpolated per frame, so every render worker sees the same crowd.
"""
import math
import numpy as np
from r3d import Soup, rot_y, rot_x, rot_z

OUTDOOR = {'town': [-9.5, 12.0, 9.5, 44.0], 'plaza': [-13.0, 11.0, 13.0, 37.0]}
FOUNTAIN = {'town': (0.0, 16.0, 4.6)}
SHIRTS = [(0.85, 0.3, 0.3), (0.3, 0.55, 0.9), (0.95, 0.8, 0.3), (0.4, 0.75, 0.45), (0.7, 0.45, 0.85), (0.9, 0.55, 0.3), (0.35, 0.7, 0.75), (0.95, 0.55, 0.7)]
PANTS = [(0.22, 0.25, 0.42), (0.3, 0.26, 0.22), (0.2, 0.3, 0.3), (0.35, 0.3, 0.45)]
SKINS = [(1.0, 0.82, 0.65), (0.87, 0.66, 0.5), (0.65, 0.45, 0.32), (0.97, 0.78, 0.60), (0.5, 0.34, 0.25)]
HAIRS = [(0.15, 0.1, 0.08), (0.4, 0.25, 0.12), (0.85, 0.7, 0.35), (0.6, 0.6, 0.62), (0.7, 0.25, 0.15)]
DT = 1 / 15.0


class Segment:
    def __init__(self, t0, t1, setname, specs):
        self.t0, self.t1, self.set, self.specs = t0, t1, setname, specs   # specs: list of (t_start, spec)
        self.done = False


class CrowdPlan:
    def __init__(self, show):
        self.show = show
        self.segs = []
        ep = show.ep
        epc = ep.get('crowd', None)
        cur_set = None; seg = None; last_spec = None
        for r in show.shots:
            st = r['ti']['start']; en = r['ti']['end']
            sp = r['sh'].get('crowd', None)
            if r['set'] != cur_set:
                if seg: seg.t1 = st
                cur_set = r['set']
                seg = Segment(st, en, cur_set, [])
                self.segs.append(seg)
                last_spec = None
                base = epc if epc is not None else ({'n': 10, 'mode': 'wander'} if cur_set in OUTDOOR else False)
                seg.specs.append((st, base))
                last_spec = base
            if sp is not None and sp != last_spec:
                seg.specs.append((st, sp)); last_spec = sp
            seg.t1 = en
        self.sims = {}

    def _spec_at(self, seg, t):
        sp = seg.specs[0][1]
        for ts, s in seg.specs:
            if ts <= t + 1e-6:
                sp = s
        return sp

    # ------------------------------------------------------------ simulation
    def _cast_obstacles(self, T):
        show = self.show
        idx = 0
        for i, r in enumerate(show.shots):
            if r['ti']['start'] <= T:
                idx = i
        r = show.shots[idx]; ti = r['ti']
        u = max(0.0, min(1.0, (T - ti['start']) / max(ti['end'] - ti['start'], 0.01)))
        out = []
        for k, a in r['acts'].items():
            if a.get('hide'):
                continue
            out.append(show.actor_pos(a, u))
        return out

    def _simulate(self, seg):
        setn = seg.set
        specs = [s for _, s in seg.specs if s]
        if not specs:
            return None
        nmax = max(int(s.get('n', 10)) for s in specs)
        rs = np.random.RandomState(1234 + len(setn))
        area0 = OUTDOOR.get(setn, [-10, 8, 10, 40])
        a0 = np.array(specs[0].get('area', area0), dtype=float)
        N = nmax
        pos = np.stack([rs.uniform(a0[0], a0[2], N), rs.uniform(a0[1], a0[3], N)], 1)
        vel = np.zeros((N, 2))
        speed = rs.uniform(1.15, 1.85, N)
        goal = pos.copy(); pause = rs.uniform(0, 2, N)
        ring_ang = rs.uniform(0, 2 * math.pi, N); ring_r = rs.uniform(5.2, 9.5, N)
        lane = rs.rand(N) < 0.5
        steps = int((seg.t1 - seg.t0) / DT) + 3
        P = np.zeros((steps, N, 2)); V = np.zeros((steps, N, 2)); ARR = np.zeros((steps, N), dtype=bool)
        fo = FOUNTAIN.get(setn)
        cur_sig = None
        for k in range(steps):
            t = seg.t0 + k * DT
            sp = self._spec_at(seg, t)
            if not sp:
                P[k] = pos; V[k] = 0; continue
            mode = sp.get('mode', 'wander'); area = np.array(sp.get('area', area0), dtype=float)
            spd = float(sp.get('speed', 1.0))
            cast = self._cast_obstacles(t)
            focus = np.array(sp.get('focus', (np.mean([c[0] for c in cast]), np.mean([c[1] for c in cast])) if cast else (0.0, 20.0)), dtype=float)
            sig = (mode, tuple(area), tuple(focus))
            if sig != cur_sig:
                cur_sig = sig
                if mode == 'gather' or mode == 'cheer' or mode == 'watch':
                    goal = focus + np.stack([np.cos(ring_ang) * ring_r, np.abs(np.sin(ring_ang)) * ring_r * 0.6 + 2.0], 1)
                    goal[:, 0] = np.clip(goal[:, 0], area[0], area[2]); goal[:, 1] = np.clip(goal[:, 1], area[1], area[3])
            desired = np.zeros((N, 2)); arrived = np.zeros(N, dtype=bool)
            if mode == 'wander':
                d = goal - pos; dist = np.linalg.norm(d, axis=1)
                new = (dist < 1.0) | (np.linalg.norm(vel, axis=1) < 0.05) & (pause <= 0)
                pause = np.where(dist < 1.0, np.maximum(pause, 0) - DT, pause)
                pick = new & (pause <= 0)
                if pick.any():
                    goal[pick] = np.stack([rs.uniform(area[0], area[2], pick.sum()), rs.uniform(area[1], area[3], pick.sum())], 1)
                    pause[pick] = rs.uniform(0.0, 1.5, pick.sum())
                d = goal - pos; dist = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
                desired = d / dist[:, None] * (speed * spd * np.clip(dist / 2.0, 0.0, 1.0))[:, None]
            elif mode == 'stream':
                dirx = float(sp.get('dir', 1.0))
                sgn = np.where(lane, 1.0, -1.0) * dirx
                desired = np.stack([sgn * speed * spd, np.zeros(N)], 1)
                out_r = (pos[:, 0] > area[2] + 1.5) & (sgn > 0); out_l = (pos[:, 0] < area[0] - 1.5) & (sgn < 0)
                pos[out_r, 0] = area[0] - 1.0; pos[out_l, 0] = area[2] + 1.0
                pos[:, 1] = np.clip(pos[:, 1], area[1], area[3])
            else:   # gather / cheer / watch
                d = goal - pos; dist = np.linalg.norm(d, axis=1); arrived = dist < 0.9
                desired = d / np.maximum(dist, 1e-6)[:, None] * (speed * spd * 1.1 * np.clip(dist / 2.5, 0.0, 1.0))[:, None]
            # separation
            dd = pos[:, None, :] - pos[None, :, :]
            dl = np.linalg.norm(dd, axis=2) + np.eye(N) * 9
            sep = (dd / dl[..., None] * np.clip((1.5 - dl) / 1.5, 0, 1)[..., None]).sum(1) * 2.6
            avoid = np.zeros((N, 2))
            for (cx, cz) in cast:
                dv = pos - np.array([cx, cz]); dl2 = np.linalg.norm(dv, axis=1)
                m = dl2 < 3.4
                avoid[m] += dv[m] / np.maximum(dl2[m], 1e-6)[:, None] * ((3.4 - dl2[m]) / 3.4)[:, None] * 5.0
            if fo:
                dv = pos - np.array([fo[0], fo[1]]); dl3 = np.linalg.norm(dv, axis=1); m = dl3 < fo[2] + 1.2
                avoid[m] += dv[m] / np.maximum(dl3[m], 1e-6)[:, None] * ((fo[2] + 1.2 - dl3[m]) / (fo[2] + 1.2))[:, None] * 6.0
            hard = np.zeros((N, 2))
            hard[:, 0] += np.clip(area[0] - pos[:, 0], 0, 3) * 2.0 - np.clip(pos[:, 0] - area[2], 0, 3) * 2.0
            hard[:, 1] += np.clip(area[1] - pos[:, 1], 0, 3) * 2.0 - np.clip(pos[:, 1] - area[3], 0, 3) * 2.0
            steer = desired + sep + avoid + hard
            steer[arrived] *= 0.0
            vel += (steer - vel) * min(1.0, 3.2 * DT)
            vel *= (1.0 - 0.0)
            pos = pos + vel * DT
            P[k] = pos; V[k] = vel; ARR[k] = arrived
        return dict(P=P, V=V, ARR=ARR, nmax=N, seg=seg, rs_seed=1234)

    def _get(self, seg):
        key = id(seg)
        if key not in self.sims:
            self.sims[key] = self._simulate(seg)
        return self.sims[key]

    # ------------------------------------------------------------ per-frame soup
    def soup_at(self, T, cam, shot_idx=None):
        seg = None
        for sg in self.segs:
            if sg.t0 <= T <= sg.t1 + 1e-6:
                seg = sg
        s = Soup(); s.collect_occ = False
        if seg is None:
            return s.finalize(), []
        sp = self._spec_at(seg, T)
        if not sp:
            return s.finalize(), []
        sim = self._get(seg)
        if sim is None:
            return s.finalize(), []
        f = (T - seg.t0) / DT
        k = int(max(0, min(len(sim['P']) - 2, math.floor(f)))); fr = max(0.0, min(1.0, f - k))
        P = sim['P'][k] * (1 - fr) + sim['P'][k + 1] * fr
        V = sim['V'][k] * (1 - fr) + sim['V'][k + 1] * fr
        ARR = sim['ARR'][k]
        n = min(int(sp.get('n', 10)), sim['nmax'])
        mode = sp.get('mode', 'wander')
        focus = None
        if 'focus' in sp:
            focus = np.array(sp['focus'], dtype=float)
        else:
            cast = self._cast_obstacles(T)
            focus = np.array((np.mean([c[0] for c in cast]), np.mean([c[1] for c in cast]))) if cast else np.array((0.0, 20.0))
        marks = []
        for i in range(n):
            x, z = float(P[i, 0]), float(P[i, 1])
            spd = float(np.hypot(V[i, 0], V[i, 1]))
            if ARR[i] or spd < 0.25:
                yaw = math.atan2(focus[0] - x, focus[1] - z) if mode in ('gather', 'cheer', 'watch') else (math.atan2(V[i, 0], V[i, 1]) if spd > 0.05 else math.pi * (1 + (i % 3 - 1) * 0.3))
            else:
                yaw = math.atan2(V[i, 0], V[i, 1])
            anim = 'walk' if spd >= 0.35 else 'idle'
            if mode == 'cheer' and ARR[i]:
                anim = 'cheer'
            d = float(np.linalg.norm(np.array([x, z]) - np.array([cam.eye[0], cam.eye[2]])))
            if d < 2.5 or (cam.project(np.array([x, 1.5, z]))[2][0] < 1.0):
                continue
            build_extra(s, i, x, z, yaw, anim, T, spd, d)
            marks.append((x, z, 1.0))
        return s.finalize(), marks


def build_extra(s, i, x, z, yaw, anim, t, spd, dist):
    """A cheap townsperson (about 8 boxes) with a walk cycle; face details only when close."""
    rs = np.random.RandomState(500 + i)
    sc = rs.uniform(0.82, 1.08)
    shirt = SHIRTS[i % len(SHIRTS)]; pants = PANTS[(i // 2) % len(PANTS)]; skin = SKINS[(i * 3) % len(SKINS)]; hair = HAIRS[(i * 5) % len(HAIRS)]
    ph = rs.uniform(0, 6.28)
    oid = s.new_obj((x, 1.6 * sc, z))
    Rr = rot_y(yaw)
    root = np.array([x, 0.0, z])
    a = math.sin(t * (5.0 + 2.2 * min(spd, 2.0)) + ph) if anim == 'walk' else 0.0
    cheer = anim == 'cheer'
    bob = 0.06 * abs(a) if anim == 'walk' else (0.10 * abs(math.sin(t * 6 + ph)) if cheer else 0.0)
    root[1] = bob * sc

    def W(p):
        return root + Rr @ (np.asarray(p) * sc)

    s.cur_mat = (0.36, 0.85, 0.05)
    s.box(oid, W((0, 1.85, 0)), (1.3 * sc, 1.3 * sc, 0.72 * sc), shirt, R=Rr)
    s.cur_mat = (0.42, 0.7, 0.05)
    for sg in (-1, 1):
        ang = -0.6 * a * sg if anim == 'walk' else 0.0
        Rp = rot_x(ang)
        s.box(oid, W(np.array([sg * 0.34, 1.2, 0]) + Rp @ np.array([0, -0.6, 0])), (0.6 * sc, 1.2 * sc, 0.62 * sc), pants, R=Rr @ Rp)
    if dist < 42:
        for sg in (-1, 1):
            if cheer:
                Rp = rot_z(sg * 0.5) @ rot_x(-(math.pi - 0.3))
            else:
                Rp = rot_x(0.55 * a * sg if anim == 'walk' else 0.0)
            s.cur_mat = (0.36, 0.85, 0.05)
            s.box(oid, W(np.array([sg * 0.93, 2.35, 0]) + Rp @ np.array([0, -0.55, 0])), (0.5 * sc, 1.1 * sc, 0.54 * sc), shirt, R=Rr @ Rp)
    s.cur_mat = (0.42, 0.78, 0.05)
    s.box(oid, W((0, 3.0, 0)), (1.0 * sc, 1.0 * sc, 1.0 * sc), skin, R=Rr)
    s.cur_mat = (0.5, 0.55, 0.05)
    kind = i % 4
    if kind == 0:
        s.box(oid, W((0, 3.55, -0.02)), (1.06 * sc, 0.28 * sc, 1.06 * sc), hair, R=Rr)
    elif kind == 1:
        s.box(oid, W((0, 3.56, 0)), (1.1 * sc, 0.34 * sc, 1.1 * sc), SHIRTS[(i + 3) % len(SHIRTS)], R=Rr)      # beanie
    elif kind == 2:
        s.box(oid, W((0, 3.55, 0)), (1.06 * sc, 0.26 * sc, 1.06 * sc), hair, R=Rr); s.box(oid, W((0, 3.0, -0.46)), (1.06 * sc, 0.9 * sc, 0.16 * sc), hair, R=Rr)
    else:
        s.box(oid, W((0, 3.55, 0)), (1.06 * sc, 0.26 * sc, 1.06 * sc), hair, R=Rr)
    if dist < 24:
        s.cur_mat = (0.5, 0.0, 0.0)
        for ex in (-0.22, 0.22):
            p = [W((ex - 0.06, 3.0 + 0.0, 0.507 * 1.0)), W((ex + 0.06, 3.0, 0.507)), W((ex + 0.06, 3.2, 0.507)), W((ex - 0.06, 3.2, 0.507))]
            s.quad(oid, p, (0.06, 0.06, 0.08), bias=1.0, center=W((0, 3.0, 0)))
