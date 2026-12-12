"""Bumbleton Studio engine: episode JSON -> narrated, captioned vertical video.

Usage:
  python3 engine.py build eps/ep02.json      # audio + parallel render + mux -> out/<id>/<id>.mp4
  python3 engine.py still eps/ep02.json 3 12 # stills for checking
"""
import json, math, os, random, re, subprocess, sys
import numpy as np
import cairo
from lib_part import *   # primitives, world, avatar, confetti, HORIZON

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get('KOKORO_DIR', '/home/claude/models')

# ------------------------------------------------------------------ cast
CAST = {
    'pip':   dict(name='Pip',   shirt=(0.2, 0.6, 1.0),   pants=(0.2, 0.2, 0.4),    hat='cap'),
    'mia':   dict(name='Mia',   shirt=(0.95, 0.5, 0.7),  pants=(0.3, 0.25, 0.5),   hat='beanie'),
    'baker': dict(name='Baker', shirt=(0.97, 0.97, 0.97), pants=(0.45, 0.3, 0.2),  hat='chef'),
    'mayor': dict(name='Mayor Block', shirt=(0.15, 0.15, 0.2), pants=(0.15, 0.15, 0.2), hat='top'),
    'zed':   dict(name='Zed',   shirt=(0.55, 0.25, 0.85), pants=(0.15, 0.15, 0.25), hat=None, skin=(0.95, 0.78, 0.6)),
    'leo':   dict(name='Leo',   shirt=(0.3, 0.7, 0.45),  pants=(0.25, 0.25, 0.45), hat='cap'),
    'sam':   dict(name='Sam',   shirt=(0.9, 0.7, 0.2),   pants=(0.3, 0.25, 0.4),   hat=None),
    'ana':   dict(name='Ana',   shirt=(0.4, 0.8, 0.9),   pants=(0.3, 0.25, 0.4),   hat='beanie'),
    'wren':  dict(name='Wren',  shirt=(0.35, 0.55, 0.55), pants=(0.2, 0.2, 0.25),  hat='beanie', skin=(0.85, 0.7, 0.55)),
}

# ------------------------------------------------------------------ park world
def world_park(c, T, night=False):
    X0, X1 = -1800, 4200
    c.rectangle(X0, HORIZON, X1 - X0, 2200); c.set_source_rgb(*((0.08, 0.22, 0.15) if night else (0.42, 0.8, 0.36))); c.fill()
    c.rectangle(X0, 1110, X1 - X0, 230); c.set_source_rgb(*((0.3, 0.27, 0.24) if night else (0.9, 0.82, 0.6))); c.fill()
    for x, w, h, col in ((-600, 500, 150, (0.55, 0.78, 0.55)), (-100, 600, 110, (0.5, 0.74, 0.5)), (700, 700, 170, (0.55, 0.78, 0.55)),
                         (1700, 600, 120, (0.5, 0.74, 0.5)), (2400, 800, 150, (0.55, 0.78, 0.55))):
        if night: col = (col[0] * 0.2, col[1] * 0.3, col[2] * 0.3)
        box(c, x, HORIZON - h + 20, w, h, 40, col)
    # pond
    c.save(); c.translate(1750, 1068); c.scale(1, 0.15); circle(c, 0, 0, 380, (0.1, 0.2, 0.4) if night else (0.3, 0.6, 0.9)); c.restore()
    for i in range(4):
        rx = 1550 + i * 120 + 14 * math.sin(T * 2 + i)
        c.move_to(rx - 40, 1068 + (i % 2) * 14); c.line_to(rx + 40, 1068 + (i % 2) * 14)
        c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(4); c.stroke()
    # swings
    sx = 330
    for dx in (-150, 150):
        c.move_to(sx + dx, HORIZON + 50); c.line_to(sx + dx * 0.4, HORIZON - 190)
        c.set_source_rgb(0.45, 0.3, 0.2); c.set_line_width(14); c.stroke()
    box(c, sx - 80, HORIZON - 205, 160, 24, 8, (0.5, 0.33, 0.22))
    for i, dx in enumerate((-45, 45)):
        a = 0.35 * math.sin(T * 2.2 + i * 1.5)
        c.save(); c.translate(sx + dx, HORIZON - 190); c.rotate(a)
        c.move_to(0, 0); c.line_to(0, 170); c.set_source_rgb(0.3, 0.3, 0.3); c.set_line_width(5); c.stroke()
        box(c, -34, 165, 68, 18, 6, (0.9, 0.35, 0.3)); c.restore()
    for x in range(-200, 3300, 260):
        tree(c, x + (x // 260 % 3) * 25, HORIZON + 60, 0.8 + 0.25 * ((x // 260) % 3 == 0))
    # bunting
    pts = [(560, 640), (1500, 760), (2500, 640)]
    c.move_to(*pts[0]); c.curve_to(900, 840, 1150, 840, pts[1][0], pts[1][1]); c.curve_to(1850, 840, 2150, 840, *pts[2])
    c.set_source_rgb(0.3, 0.2, 0.15); c.set_line_width(5); c.stroke()
    cols = [(1, 0.3, 0.3), (1, 0.85, 0.2), (0.3, 0.8, 1), (0.5, 1, 0.4), (1, 0.5, 0.9)]
    for i in range(18):
        t = i / 17.0
        if t < 0.5:
            u = t * 2; bx = (1 - u) ** 3 * 560 + 3 * (1 - u) ** 2 * u * 900 + 3 * (1 - u) * u ** 2 * 1150 + u ** 3 * 1500
            by = (1 - u) ** 3 * 640 + 3 * (1 - u) ** 2 * u * 840 + 3 * (1 - u) * u ** 2 * 840 + u ** 3 * 760
        else:
            u = (t - 0.5) * 2; bx = (1 - u) ** 3 * 1500 + 3 * (1 - u) ** 2 * u * 1850 + 3 * (1 - u) * u ** 2 * 2150 + u ** 3 * 2500
            by = (1 - u) ** 3 * 760 + 3 * (1 - u) ** 2 * u * 840 + 3 * (1 - u) * u ** 2 * 840 + u ** 3 * 640
        c.move_to(bx - 22, by); c.line_to(bx + 22, by); c.line_to(bx, by + 46); c.close_path()
        col = cols[i % 5]
        if night: col = (col[0] * 0.5, col[1] * 0.5, col[2] * 0.5)
        c.set_source_rgb(*col); c.fill()
    # bench
    box(c, 1080, 1130, 220, 22, 6, (0.5, 0.33, 0.2)); box(c, 1090, 1080, 200, 18, 6, (0.5, 0.33, 0.2))
    for dx in (1100, 1270): box(c, dx, 1150, 14, 40, 3, (0.3, 0.2, 0.12))


def world_any(c, T, kind, night):
    if kind == 'park': world_park(c, T, night)
    else: world(c, T, night)


# ------------------------------------------------------------------ props
def draw_prop(c, T, p, lt, dur, pr):
    t = pr.get('t', [0, 1])
    if p < t[0] or p > t[1]: return
    k = pr['k']; ap = pop((p - t[0]) * dur / 0.35) if pr.get('pop', 1) else 1.0
    px, py = pr['x'], pr['y']
    if 'to' in pr:
        mv = pr.get('mv', t); kk = smooth((p - mv[0]) / max(1e-6, mv[1] - mv[0])); px = lerp(px, pr['to'][0], kk); py = lerp(py, pr['to'][1], kk)
    y = py - pr.get('rise', 0) * lt + pr.get('bob', 0) * math.sin(T * 3)
    c.save(); c.translate(px, y); c.rotate(pr.get('r', 0)); sc = pr.get('s', 1.0) * ap; c.scale(sc, sc)
    col = pr.get('col', (1, 0.4, 0.4))
    if STYLE == 'blox':
        import blox
        if k in blox.BLOCK_PROPS:
            blox.prop(c, T, k, pr, col); c.restore(); return
    if k == 'plate':
        c.save(); c.scale(1, 0.3); circle(c, 0, 0, 90, (0.96, 0.96, 0.98)); circle(c, 0, 0, 70, (0.88, 0.9, 0.95)); c.restore()
    elif k == 'cookies':
        c.save(); c.scale(1, 0.3); circle(c, 0, 0, 90, (0.96, 0.96, 0.98)); c.restore()
        for dx, dy in ((-40, -14), (0, -24), (40, -14), (-18, -42), (22, -44)):
            circle(c, dx, dy, 26, (0.78, 0.52, 0.25), 1)
            for cx_, cy_ in ((-8, -6), (8, 4), (0, 10)): circle(c, dx + cx_, dy + cy_, 4, (0.3, 0.17, 0.08))
    elif k == 'crumbs':
        for i in range(pr.get('n', 8)): circle(c, i * 46, (i % 2) * 9, 7, (0.7, 0.45, 0.2))
    elif k == 'kite':
        def half(sgn, rot, shift):
            c.save(); c.translate(shift, 0); c.rotate(rot)
            c.move_to(0, -90); c.line_to(sgn * 60, 0); c.line_to(0, 110); c.close_path()
            c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(0.3, 0.1, 0.1); c.set_line_width(4); c.stroke(); c.restore()
        if pr.get('broken'):
            half(-1, -0.45, -34); half(1, 0.45, 34)
        else:
            half(-1, 0, 0); half(1, 0, 0)
            c.move_to(0, -90); c.line_to(0, 110); c.set_source_rgb(0.3, 0.1, 0.1); c.set_line_width(4); c.stroke()
            c.move_to(-60, 0); c.line_to(60, 0); c.stroke()
            for i in range(6):
                circle(c, 18 * math.sin(i * 1.2 + T * 4), 130 + i * 30, 9, (1, 0.85, 0.2) if i % 2 else (0.3, 0.8, 1))
    elif k == 'lantern':
        for r, a in ((110, 0.08), (80, 0.14), (55, 0.22)): circle(c, 0, 0, r, (1, 0.8, 0.4), a)
        box(c, -34, -44, 68, 88, 14, (1, 0.62, 0.2), 1, (0.55, 0.3, 0.05), 4)
        box(c, -20, -30, 40, 60, 10, (1, 0.9, 0.5))
        box(c, -38, -54, 76, 14, 5, (0.4, 0.2, 0.08)); box(c, -38, 40, 76, 14, 5, (0.4, 0.2, 0.08))
    elif k == 'trophy':
        box(c, -42, -100, 84, 78, 20, (1, 0.8, 0.2), 1, (0.6, 0.4, 0.05), 4)
        box(c, -10, -26, 20, 44, 3, (1, 0.8, 0.2)); box(c, -48, 14, 96, 24, 6, (0.6, 0.4, 0.1))
        for sg in (-1, 1):
            c.arc(sg * 48, -64, 22, -math.pi / 2 if sg > 0 else math.pi / 2, math.pi / 2 if sg > 0 else 1.5 * math.pi)
            c.set_source_rgb(1, 0.8, 0.2); c.set_line_width(9); c.stroke()
    elif k == 'heart':
        circle(c, -26, -12, 32, col); circle(c, 26, -12, 32, col)
        c.move_to(-56, 0); c.line_to(0, 62); c.line_to(56, 0); c.close_path(); c.set_source_rgb(*col); c.fill()
    elif k == 'gift':
        box(c, -50, -50, 100, 100, 8, col, 1, (0.2, 0.1, 0.1), 4); box(c, -8, -50, 16, 100, 0, (1, 0.9, 0.3)); box(c, -50, -8, 100, 16, 0, (1, 0.9, 0.3))
        circle(c, -14, -62, 16, (1, 0.9, 0.3)); circle(c, 14, -62, 16, (1, 0.9, 0.3))
    elif k == 'hat':
        box(c, -92, -22, 184, 22, 8, (0.08, 0.08, 0.1)); box(c, -58, -142, 116, 130, 12, (0.1, 0.1, 0.12)); box(c, -58, -52, 116, 26, 2, (0.8, 0.15, 0.2))
    elif k == 'bread':
        box(c, -80, -34, 160, 68, 32, (0.85, 0.58, 0.28), 1, (0.5, 0.3, 0.12), 4)
        for dx in (-40, 0, 40): c.move_to(dx - 8, -20); c.line_to(dx + 8, 8); c.set_source_rgb(0.5, 0.3, 0.12); c.set_line_width(5); c.stroke()
    elif k == 'flour':
        box(c, -52, -76, 104, 130, 14, (0.95, 0.93, 0.85), 1, (0.5, 0.45, 0.35), 4); text(c, 'FLOUR', 0, -10, 28, (0.45, 0.35, 0.25))
    elif k == 'puppy':
        wag = 0.5 * math.sin(T * 14)
        c.save(); c.translate(-62, -40); c.rotate(-0.6 + wag); box(c, -8, -50, 16, 56, 8, (0.8, 0.58, 0.32)); c.restore()
        c.save(); c.scale(1, 0.62); circle(c, 0, 0, 72, (0.85, 0.62, 0.35)); circle(c, 8, 18, 50, (0.95, 0.82, 0.6)); c.restore()
        for dx in (-34, 30): box(c, dx - 11, -4, 22, 44, 8, (0.8, 0.58, 0.32))
        circle(c, 62, -42, 38, (0.85, 0.62, 0.35)); box(c, 44, -84, 20, 44, 10, (0.55, 0.36, 0.18)); box(c, 78, -80, 20, 40, 10, (0.55, 0.36, 0.18))
        circle(c, 74, -46, 5, (0.1, 0.1, 0.1)); circle(c, 100, -36, 8, (0.1, 0.1, 0.1))
    elif k == 'purse':
        box(c, -46, -40, 92, 70, 22, (0.55, 0.35, 0.18), 1, (0.3, 0.18, 0.08), 4); box(c, -30, -58, 60, 24, 10, (0.45, 0.28, 0.14))
        for dx, dy in ((-60, 18), (-84, 30), (66, 24)): circle(c, dx, dy, 14, (1, 0.82, 0.2), 1)
    elif k == 'cake':
        if pr.get('fallen'):
            box(c, -80, -26, 160, 40, 16, (0.95, 0.75, 0.8), 1, (0.5, 0.25, 0.3), 4); circle(c, 40, -34, 18, (0.9, 0.2, 0.3))
        else:
            box(c, -80, -30, 160, 50, 10, (0.85, 0.6, 0.35), 1, (0.4, 0.2, 0.1), 4); box(c, -58, -76, 116, 48, 10, (0.95, 0.75, 0.8), 1, (0.5, 0.25, 0.3), 4)
            circle(c, 0, -90, 14, (0.9, 0.2, 0.3)); box(c, -3, -122, 6, 22, 2, (1, 0.9, 0.5))
    elif k == 'sparkle':
        r = 30 + 8 * math.sin(T * 8); star4(c, 0, 0, r, (1, 1, 0.7), 1)
    elif k == 'note':
        box(c, -60, -76, 120, 150, 6, (0.98, 0.97, 0.9), 1, (0.3, 0.25, 0.2), 4)
        for i in range(5): c.move_to(-44, -46 + i * 28); c.line_to(44, -46 + i * 28); c.set_source_rgb(0.7, 0.75, 0.9); c.set_line_width(3); c.stroke()
    elif k == 'ladder':
        for dx in (-40, 40): box(c, dx - 7, -pr.get('h', 300), 14, pr.get('h', 300), 4, (0.55, 0.38, 0.2))
        for i in range(1, 6): box(c, -40, -i * pr.get('h', 300) / 6, 80, 10, 3, (0.55, 0.38, 0.2))
    c.restore()


# ------------------------------------------------------------------ episode state
EP = None; TL = None; EV = None; BEATS = []; TOTAL = 0; VOICE_LEN = 0; CHUNKS = []

def idle(T, ph=0.0): return 4 + 4 * math.sin(T * 3 + ph)
def talk(T, on, ph=0.0): return (0.5 + 0.5 * math.sin(T * 14 + ph)) if on else 0.0


def draw_actor(c, T, a, lt, dur, p, idx):
    ch = CAST[a['c']]
    xs = a['x'] if isinstance(a['x'], list) else [a['x'], a['x']]
    m0, m1 = a.get('mv', [0.0, 1.0])
    k = smooth((p - m0) / max(1e-6, m1 - m0))
    x = lerp(xs[0], xs[1], k)
    moving = abs(xs[1] - xs[0]) > 1 and 0.001 < k < 0.999
    ph = idx * 1.3 + 0.7
    emo = a.get('emo', 'idle')
    kw = dict(bob=idle(T, ph), mouth=0.0, grin=0.0, arms=(0.0, 0.0), lean=0.0, squint=0.0, angry=0.0, frown=0.0)
    tw = a.get('talk_t', [0.0, 0.9])
    if emo == 'talk': kw['mouth'] = talk(T, tw[0] <= p <= tw[1], ph) * 0.8
    elif emo == 'cheer': kw.update(arms=(2.5, 2.5), bob=abs(math.sin(T * 6 + ph)) * 60, mouth=0.7)
    elif emo == 'sad': kw.update(frown=1.0, lean=0.1, bob=0.0, arms=(0.1, 0.1))
    elif emo == 'angry': kw.update(angry=1.0)
    elif emo == 'evil': kw.update(angry=1.0, grin=1.0)
    elif emo == 'shock': kw.update(mouth=0.9, arms=(1.8, 1.8), bob=idle(T, ph) + 6 * math.sin(T * 30))
    elif emo == 'point': kw.update(arms=(0, 1.7), mouth=talk(T, tw[0] <= p <= tw[1], ph) * 0.7)
    elif emo == 'pointl': kw.update(arms=(1.7, 0), mouth=talk(T, tw[0] <= p <= tw[1], ph) * 0.7)
    elif emo == 'wave': kw.update(arms=(0, 2.2 + 0.5 * math.sin(T * 9)), grin=0.6)
    elif emo == 'grin': kw.update(grin=0.8)
    elif emo == 'think': kw.update(squint=1.0, arms=(0, 0.9))
    elif emo == 'hold': kw.update(arms=(0.9, 0.9), grin=0.3)
    elif emo == 'jump': kw.update(bob=abs(math.sin(T * 6 + ph)) * 60, grin=0.8)
    for key in ('arms', 'mouth', 'grin', 'lean', 'look', 'squint', 'angry', 'frown', 'bob'):
        if key in a: kw[key] = tuple(a[key]) if key == 'arms' else a[key]
    tag = a.get('tag', 'white'); glow = a.get('glow', 0.0); te = -1e9
    ta = a.get('tag_at')
    if ta and p >= ta[0]: tag = ta[1]; te = (p - ta[0]) * dur
    if tag == 'glow': tag = 'white'; glow = 1.0
    ts = 1.0 + (0.28 * max(0, 1 - te * 3) if te > -1e8 else 0)
    shake = max(0, 1 - te * 2.5) if (te > -1e8 and tag == 'red') else 0
    name = a.get('name', ch['name'])
    yy = a.get('y', 1240)
    if isinstance(yy, list): yy = lerp(yy[0], yy[1], smooth((p - a.get('ymv', [0, 1])[0]) / max(1e-6, a.get('ymv', [0, 1])[1] - a.get('ymv', [0, 1])[0])))
    avatar(c, x, yy, s=a.get('s', 1.0), shirt=ch['shirt'], pants=ch['pants'], skin=ch.get('skin', (1.0, 0.82, 0.62)),
           hat=a.get('hat', ch['hat']), name=name, tagcol=tag, glow=glow, walk=(T * 9 if moving else 0.0), T=T,
           tagscale=ts * a.get('ts', 1.0), shake=shake, hidetag=a.get('notag', False), look=kw.get('look', 0.0),
           arms=kw['arms'], mouth=kw['mouth'], grin=kw['grin'], lean=kw['lean'], squint=kw['squint'], angry=kw['angry'],
           frown=kw['frown'], bob=(0 if moving else kw['bob']))


def draw_beat(c, T, b, lt, dur, p):
    bg = b.get('bg', 'day'); night = bg == 'night'
    tod = b.get('tod', {'day': 1.0, 'dusk': 0.05}.get(bg, 1.0))
    cam0 = b.get('cam', [540, 1.0, 540, 1.0])
    cx = lerp(cam0[0], cam0[2], smooth(p)); z = lerp(cam0[1], cam0[3], smooth(p))
    sky(c, T, night=night, tod=tod, cx=cx)
    c.save(); cam(c, cx, b.get('cy', 960), z)
    world_any(c, T, b.get('world', EP.get('world', 'town')), night)
    if night: night_overlay(c, b.get('dark', 0.5))
    for pr in b.get('props', []):
        if not pr.get('front'): draw_prop(c, T, p, lt, dur, pr)
    for i, a in enumerate(b.get('actors', [])): draw_actor(c, T, a, lt, dur, p, i)
    for pr in b.get('props', []):
        if pr.get('front'): draw_prop(c, T, p, lt, dur, pr)
    for bb in b.get('bubbles', []):
        t0, t1 = bb['t']
        if t0 <= p <= t1:
            al = smooth((p - t0) * dur * 6) * smooth((t1 - p) * dur * 6)
            bubble(c, bb['x'], bb['y'], bb['s'], bb.get('size', 40), a=al, tailx=bb.get('tail', bb['x']), italic=bool(bb.get('ital', 0)))
    if b.get('confetti') is not None:
        cf = b['confetti']; tt = (p - cf[0]) * dur
        if tt > 0: confetti(c, tt, cf[1], 300)
    c.restore()
    if b.get('dim'):
        c.rectangle(0, 0, W, H); c.set_source_rgba(0.03, 0.05, 0.2, b['dim']); c.fill()
    for cd in b.get('cards', []):
        tt = (p - cd['t']) * dur
        if tt < 0: continue
        sc = pop(tt / 0.4)
        c.save(); c.translate(W / 2, cd.get('y', 760)); c.scale(sc, sc)
        gold = cd.get('style', 'gold') == 'gold'
        lines = cd['lines']; hh = 70 + 95 * len(lines)
        box(c, -460, -hh / 2, 920, hh, 60, (1, 0.85, 0.2) if gold else (1, 1, 1), 1, (0.55, 0.4, 0.05) if gold else (0.55, 0.6, 0.7), 8)
        for i, (ln, sz) in enumerate(lines):
            text(c, ln, 0, -hh / 2 + 35 + 47 + i * 95 + (95 - 1 - 95) * 0 - 0, sz, (0.2, 0.12, 0.02) if gold else (0.15, 0.17, 0.25))
        c.restore()
    if b.get('flash'):
        fa, fc = b['flash']; ft = (p - fa) * dur
        if ft > 0:
            col = {'red': (1, 0.1, 0.1), 'gold': (1, 0.9, 0.3), 'white': (1, 1, 1), 'green': (0.3, 1, 0.4)}[fc]
            c.rectangle(0, 0, W, H); c.set_source_rgba(col[0], col[1], col[2], 0.32 * math.exp(-ft * 5)); c.fill()
    if b.get('vignette'):
        g = cairo.RadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 1250); g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0.5, 0, 0, 0.7 * smooth(p * 2)); c.rectangle(0, 0, W, H); c.set_source(g); c.fill()


# ------------------------------------------------------------------ captions
KEY = {}
def build_chunks():
    ch = []
    for b in BEATS:
        cur = []
        for i, w in enumerate(b['words']):
            cur.append(w)
            end = w['w'][-1] in '.,!?' or len(cur) >= 3 or (len(cur) >= 2 and sum(len(x['w']) for x in cur) > 12)
            nxt = b['words'][i + 1]['w'] if i + 1 < len(b['words']) else ''
            if len(cur) == 2 and len(nxt) <= 3 and nxt and not (w['w'][-1] in '.,!?'): end = False
            if end or i == len(b['words']) - 1:
                ch.append(dict(words=cur, start=cur[0]['start'])); cur = []
    for i, k in enumerate(ch):
        k['end'] = ch[i + 1]['start'] if i + 1 < len(ch) and ch[i + 1]['start'] - k['words'][-1]['end'] < 0.5 else k['words'][-1]['end'] + 0.25
    return ch


def captions(c, T):
    k = None
    for q in CHUNKS:
        if q['start'] - 0.02 <= T < q['end']: k = q; break
    if not k: return
    s = ' '.join(w['w'] for w in k['words']).upper()
    for ch_ in ',.!?;:"': s = s.replace(ch_, '')
    words = s.split(); size = 108
    while (sum(twidth(c, w, size) for w in words) + size * 0.30 * (len(words) - 1)) > W - 110 and size > 60: size -= 4
    sc = pop((T - k['start']) / 0.12) * 0.25 + 0.75 if T - k['start'] < 0.12 else 1.0
    c.save(); c.translate(W / 2, 1560 if STYLE == 'blox' else 1420); c.scale(sc, sc)
    total = sum(twidth(c, w, size) for w in words) + size * 0.30 * (len(words) - 1); x = -total / 2
    for w in words:
        lw = twidth(c, w, size); col = KEY.get(w.lower(), (1, 1, 1))
        text(c, w, x + lw / 2, 0, size, col, stroke=(0.05, 0.05, 0.08), sw=size * 0.16)
        x += lw + size * 0.30
    c.restore()


def hook_lines(txt):
    w = txt.upper().split()
    if len(w) <= 3: return [' '.join(w)]
    h = (len(w) + 1) // 2
    return [' '.join(w[:h]), ' '.join(w[h:])]


def banner(c, txt, y, a=1.0, k=1.0, hl=(), size=118):
    lines = hook_lines(txt)
    c.save(); c.translate(W / 2, y); c.scale(k, k)
    for i, ln in enumerate(lines):
        sz = size
        while twidth(c, ln, sz) > W - 120 and sz > 56: sz -= 4
        words = ln.split(); gap = sz * 0.30
        tw = sum(twidth(c, w, sz) for w in words) + gap * (len(words) - 1); x = -tw / 2
        for w in words:
            lw = twidth(c, w, sz); col = (1, .85, .2) if w.strip('?!.,').lower() in hl else (1, 1, 1)
            text(c, w, x + lw / 2, i * size * 1.08, sz, col, a=a, stroke=(0.05, 0.05, 0.08), sw=sz * 0.17); x += lw + gap
    c.restore()


def draw_hook(c, T, hk):
    """Cold open: a frozen glimpse of the payoff scene with the hook text over it."""
    ids = [q['id'] for q in BEATS]; bi = ids.index(hk['peek']) if hk.get('peek') in ids else len(BEATS) - 2
    b = BEATS[bi]; tb = TL['beats'][bi]; dur = tb['seg_end'] - tb['start']; p = hk.get('peek_at', 0.6)
    c.set_source_rgb(0, 0, 0); c.paint()
    c.save(); c.translate(W / 2, H / 2); z = 1 + 0.03 * min(T, 3.0); c.scale(z, z); c.translate(-W / 2, -H / 2)
    draw_beat(c, 0.0, b, p * dur, dur, p)
    c.restore()
    g = cairo.LinearGradient(0, 0, 0, H * 0.55); g.add_color_stop_rgba(0, 0, 0, 0, 0.55); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.rectangle(0, 0, W, H * 0.55); c.set_source(g); c.fill()
    k = 1.0 + (0.06 * math.sin((T - 0.1) * 18) * max(0, 1 - (T - 0.1) / 0.5) if T > 0.1 else 0)
    banner(c, hk['text'], 370, 1.0, k, tuple(x.lower() for x in hk.get('hl', [])))


def chrome(c, T):
    box(c, 40, 190, 230, 58, 29, (0, 0, 0), 0.45); text(c, EP['badge'], 155, 219, 30, (1, 1, 1))
    text(c, '@bumbletontales', 880, 219, 28, (1, 1, 1), a=0.75, stroke=(0, 0, 0), sw=5)


def hook_frame(c, T):
    draw_hook(c, T, EP['hook']); chrome(c, T)


def draw_frame(c, T):
    hk = EP.get('hook')
    if hk and T < hk.get('secs', 1.8):
        hook_frame(c, T); captions(c, T); return
    bi = 0
    for i, q in enumerate(TL['beats']):
        if q['start'] <= T: bi = i
    tb = TL['beats'][bi]; b = BEATS[bi]
    lt = T - tb['start']; dur = tb['seg_end'] - tb['start']; p = clamp(lt / dur)
    c.set_source_rgb(0, 0, 0); c.paint()
    rh = b.get('rehook'); c.save()
    if rh and 0 <= lt < 0.5:
        k = 1 + 0.09 * (1 - lt / 0.5) ** 2; c.translate(W / 2, H / 2); c.scale(k, k); c.translate(-W / 2, -H / 2)
    draw_beat(c, T, b, lt, dur, p)
    c.restore()
    chrome(c, T)
    if rh and 0.05 <= lt < 1.5:
        a = smooth((lt - 0.05) / 0.15) * (1 - smooth((lt - 1.2) / 0.3))
        banner(c, rh, 470, a, 0.85 + 0.15 * pop((lt - 0.05) / 0.25), (), 100)
    captions(c, T)
    vl = VOICE_LEN
    en = EP['end']
    if en.get('loop') and EP.get('hook'):
        # loop ending: the last frame becomes the first frame, so the Short replays seamlessly
        a = smooth((T - (vl + 0.1)) / 0.7)
        if a > 0:
            c.push_group(); hook_frame(c, 0.0); c.pop_group_to_source(); c.paint_with_alpha(a)
            if T > vl + 0.5:
                text(c, en['small'], W / 2, 1640, 52, (1, 1, 1), a=smooth((T - vl - 0.5) / 0.4), stroke=(0, 0, 0), sw=8)
                text(c, en['tail'], W / 2, 1730, 44, (1, .85, .2), a=smooth((T - vl - 0.8) / 0.4), stroke=(0, 0, 0), sw=8)
    elif T > vl - 0.4:
        a = smooth((T - (vl - 0.4)) / 0.9)
        c.rectangle(0, 0, W, H); c.set_source_rgba(0.02, 0.02, 0.06, 0.88 * a); c.fill()
        k = pop((T - vl) / 0.6)
        if a > 0.3:
            c.save(); c.translate(W / 2, 880); c.scale(k, k); bs = en.get('bigsize', 170)
            while twidth(c, en['big'], bs) > 880 and bs > 60: bs -= 6
            text(c, en['big'], 0, 0, bs, (1, 0.82, 0.2), stroke=(0.1, 0.05, 0), sw=bs * 0.13); c.restore()
            text(c, en['small'], W / 2, 1060, 58, (1, 1, 1), a=smooth((T - vl - 0.3) / 0.5))
            text(c, en['tail'], W / 2, 1160, 38, (0.8, 0.85, 1), a=smooth((T - vl - 0.6) / 0.5))


def new_surface(): return cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)


# ------------------------------------------------------------------ audio
CHORDS = {
    'bright': [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)],
    'warm':   [(53, 57, 60), (60, 64, 67), (50, 53, 57), (58, 62, 65)],
    'dark':   [(57, 60, 64), (53, 57, 60), (50, 53, 57), (52, 56, 59)],
    'tense':  [(57, 60, 64), (52, 56, 59), (57, 60, 64), (52, 56, 59)],
    'magic':  [(60, 64, 67), (64, 67, 71), (53, 57, 60), (55, 59, 62)],
}

def sfx(kind, SR):
    x = lambda n: np.arange(n) / SR
    if kind == 'chime':
        n = int(SR * 1.1); t = x(n); return (np.sin(2*np.pi*1318*t) + 0.6*np.sin(2*np.pi*1760*t) + 0.3*np.sin(2*np.pi*2637*t)) * np.exp(-t*4.5) * 0.35
    if kind == 'ding':
        n = int(SR * 0.7); t = x(n); return (np.sin(2*np.pi*1568*t) + 0.4*np.sin(2*np.pi*3136*t)) * np.exp(-t*7) * 0.35
    if kind == 'buzz':
        n = int(SR * 0.5); t = x(n); saw = 2*((t*150) % 1) - 1; sq = np.sign(np.sin(2*np.pi*95*t))
        return (0.5*saw + 0.5*sq) * np.exp(-t*3.5) * np.minimum(t/0.01, 1) * 0.3
    if kind == 'pop':
        n = int(SR * 0.4); t = x(n); return np.sin(2*np.pi*(300 + 900*np.exp(-t*25))*t) * np.exp(-t*14) * 0.5
    if kind == 'whoosh':
        n = int(SR * 0.9); t = x(n); rng = np.random.default_rng(1); lp = np.convolve(rng.standard_normal(n), np.ones(40)/40, 'same')
        return lp * np.sin(np.pi*np.minimum(t/0.9, 1))**2 * 1.2
    if kind == 'sad':
        n = int(SR * 1.2); t = x(n); f = 440 - 120*np.minimum(t/0.9, 1)
        return np.sin(2*np.pi*np.cumsum(f)/SR) * np.exp(-t*2.5) * 0.3
    if kind == 'tada':
        out = np.zeros(int(SR*1.4))
        for i, f in enumerate((523, 659, 784, 1047)):
            n = int(SR*0.9); t = x(n); s = np.sin(2*np.pi*f*t) * np.exp(-t*4) * 0.28; a = int(i*0.11*SR); out[a:a+n] += s[:len(out)-a]
        return out
    if kind == 'sting':
        n = int(SR * 0.7); t = x(n); rng = np.random.default_rng(7)
        thump = np.sin(2*np.pi*(46 + 90*np.exp(-t*10))*t) * np.exp(-t*7) * 0.9
        hit = np.convolve(rng.standard_normal(n), np.ones(6)/6, 'same') * np.exp(-t*30) * 0.5
        rise = np.sin(2*np.pi*np.cumsum(300 + 900*np.minimum(t/0.25, 1))/SR) * np.exp(-t*9) * 0.22
        return thump + hit + rise
    if kind == 'boing':
        n = int(SR * 0.5); t = x(n); return np.sin(2*np.pi*(200 + 250*np.abs(np.sin(t*18)))*t) * np.exp(-t*6) * 0.4
    return np.zeros(10)


def make_audio(epath, outdir):
    ep = json.load(open(epath)); SR = 24000
    from kokoro_onnx import Kokoro
    k = Kokoro(f'{MODELS}/kokoro-v1.0.onnx', f'{MODELS}/voices-v1.0.bin')
    voice_name = ep.get('voice', 'am_liam'); speed = ep.get('speed', 0.95); lang = ep.get('lang', 'en-us')
    t = 0.0; chunks = []; tl = []
    for b in ep['beats']:
        s, sr = k.create(b['text'], voice=voice_name, speed=speed, lang=lang); assert sr == SR
        idx = np.where(np.abs(s) > 0.01)[0]; s = s[max(idx[0] - int(0.03*SR), 0): idx[-1] + int(0.08*SR)]
        dur = len(s) / SR; words = b['text'].split()
        wts = [len(re.sub(r'\W', '', w)) + (3 if w[-1] in '.,' else 0) + 1 for w in words]
        tot = sum(wts); acc = 0; ws = []
        for w, wt in zip(words, wts):
            ws.append(dict(w=w, start=t + dur*acc/tot, end=t + dur*(acc+wt)/tot)); acc += wt
        tl.append(dict(id=b['id'], text=b['text'], start=t, end=t + dur, words=ws, mood=b.get('mood', ep.get('mood', 'bright'))))
        chunks.append(s); chunks.append(np.zeros(int(b.get('pause', 0.45)*SR), dtype=np.float32)); t += dur + b.get('pause', 0.45)
    voice = np.concatenate(chunks).astype(np.float32); voice_len = len(voice) / SR
    tail = ep['end'].get('tail_secs', 2.4 if ep['end'].get('loop') else 3.4); total = voice_len + tail
    voice = np.concatenate([voice, np.zeros(int(tail*SR), dtype=np.float32)]); voice = voice / np.max(np.abs(voice)) * 0.9
    for i, b in enumerate(tl): b['seg_end'] = tl[i+1]['start'] if i + 1 < len(tl) else total
    json.dump(dict(beats=tl, total=total, voice_len=voice_len), open(f'{outdir}/timeline.json', 'w'), indent=1)
    N = len(voice); tt = np.arange(N) / SR; note = lambda f: 440 * 2 ** ((f - 69) / 12)
    music = np.zeros(N, dtype=np.float32); beat = 60 / ep.get('bpm', 104); step = beat / 2
    def mood_at(sec):
        m = tl[0]['mood']
        for b in tl:
            if b['start'] <= sec: m = b['mood']
        return m
    def chord_at(sec): return CHORDS[mood_at(sec)][int(sec / (beat*4)) % 4]
    for i in range(int(total / step) + 4):
        st = i * step
        if st >= total - 0.2: break
        ch = chord_at(st); n = int(SR*0.55); m = ch[[0, 1, 2, 1][i % 4]] + 12; f = note(m); ar = np.arange(n) / SR
        xx = np.sin(2*np.pi*f*ar)*np.exp(-ar*5.0)*0.5 + np.sin(2*np.pi*f*2*ar)*np.exp(-ar*9.0)*0.12
        a = int(st*SR); L = min(n, N-a); music[a:a+L] += xx[:L]*0.5
        if i % 8 == 0:
            nb = int(SR*beat*3.6); fb = note(ch[0]-12); ab = np.arange(nb)/SR; xb = np.sin(2*np.pi*fb*ab)*np.exp(-ab*0.8)*0.6
            L = min(nb, N-a); music[a:a+L] += xb[:L]*0.5
    for sec in np.arange(0, total, beat*4):
        ch = chord_at(sec); n = int(SR*beat*4.2); a = int(sec*SR); L = min(n, N-a)
        pd = sum(np.sin(2*np.pi*note(m)*np.arange(L)/SR) for m in ch)/3
        w = np.minimum(np.arange(L)/(0.4*SR), 1) * np.minimum((L-np.arange(L))/(0.5*SR), 1); music[a:a+L] += (pd*w*0.18).astype(np.float32)
    fade = np.minimum(np.minimum(tt/1.0, 1), np.minimum((total-tt)/1.8, 1)); music = music*fade; music = music/np.max(np.abs(music))*0.20
    sf = np.zeros(N, dtype=np.float32); tb = {x['id']: x for x in tl}; evt = []
    for b in ep['beats']:
        for e in b.get('events', []):
            B = tb[b['id']]; ts = B['start'] + e['at'] * (B['end'] - B['start']); evt.append(dict(t=ts, kind=e['kind']))
            s = sfx(e['kind'], SR).astype(np.float32); a = int(ts*SR); L = min(len(s), N-a); sf[a:a+L] += s[:L]
    stings = ([0.02] if ep.get('hook') else []) + [tb[b['id']]['start'] + 0.02 for b in ep['beats'] if b.get('rehook')]
    for ts in stings:
        s_ = sfx('sting', SR).astype(np.float32); a = int(ts*SR); L = min(len(s_), N-a); sf[a:a+L] += s_[:L]
    mix = voice + music + sf*0.9; mix = mix / max(1.0, np.max(np.abs(mix))/0.95)
    import scipy.io.wavfile as wf
    wf.write(f'{outdir}/mix.wav', SR, (mix*32767).astype(np.int16))
    return voice_len, total


# ------------------------------------------------------------------ render
STYLE = None
def apply_style(st):
    """'blox' = Roblox-style lit blocks. Anything else = original flat look."""
    global STYLE, sky, avatar, world, cam
    STYLE = st
    if st == 'blox':
        import blox, lib_part
        sky, avatar, world = blox.sky, blox.avatar, blox.town
        cam = lambda c, cx, cy, z: lib_part.cam(c, cx, cy - 110, z * 1.2)


def load(epath, outdir):
    global EP, TL, BEATS, VOICE_LEN, TOTAL, CHUNKS, KEY
    EP = json.load(open(epath)); TL = json.load(open(f'{outdir}/timeline.json'))
    apply_style(EP.get('style'))
    BEATS = EP['beats']; VOICE_LEN = TL['voice_len']; TOTAL = TL['total']
    CHUNKS = build_chunks_from_tl()
    KEY = {'lie': (1, .82, .2), 'lies': (1, .82, .2), 'truth': (1, .82, .2), 'red': (1, .3, .3)}
    for kk, v in EP.get('keys', {}).items(): KEY[kk] = tuple(v)

def build_chunks_from_tl():
    global BEATS
    saved = BEATS; BEATS = TL['beats']
    try: return build_chunks()
    finally: BEATS = saved


def worker(a, b, out):
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE); s = new_surface(); c = cairo.Context(s)
    for f in range(a, b):
        c.identity_matrix(); draw_frame(c, f / FPS); s.flush()
        if STYLE == 'blox':
            import blox; fr = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4).copy(); pr.stdin.write(blox.post(fr).tobytes())
        else:
            pr.stdin.write(bytes(s.get_data()))
    pr.stdin.close(); pr.wait()


def main():
    cmd = sys.argv[1]; epath = os.path.abspath(sys.argv[2]); ep = json.load(open(epath))
    outdir = f"{HERE}/out/{ep['id']}"; os.makedirs(outdir, exist_ok=True)
    if cmd == 'audio':
        print(make_audio(epath, outdir))
    elif cmd == 'still':
        load(epath, outdir)
        for t in sys.argv[3:]:
            s = new_surface(); c = cairo.Context(s); draw_frame(c, float(t)); s.write_to_png(f'{outdir}/still_{float(t):05.1f}.png')
    elif cmd == 'part':
        load(epath, outdir); worker(int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif cmd == 'build':
        vl, total = make_audio(epath, outdir); n = int(total * FPS); half = n // 2
        ps = [subprocess.Popen([sys.executable, __file__, 'part', epath, str(a), str(b), f'{outdir}/p{i}.mp4']) for i, (a, b) in enumerate(((0, half), (half, n)))]
        for p_ in ps: p_.wait()
        open(f'{outdir}/list.txt', 'w').write(f"file 'p0.mp4'\nfile 'p1.mp4'\n")
        subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{outdir}/list.txt', '-i', f'{outdir}/mix.wav',
                               '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f"{outdir}/{ep['id']}.mp4"])
        print('built', f"{outdir}/{ep['id']}.mp4", round(total, 1), 's')


if __name__ == '__main__':
    main()
