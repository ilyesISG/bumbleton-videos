import math, random, cairo
W, H, FPS = 1080, 1920, 30
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def smooth(x):
    x = clamp(x); return x * x * (3 - 2 * x)
def pop(x):  # overshoot ease 0..1
    x = clamp(x); return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2

def since(beat, kind, T, nth=0):
    ts = [e['t'] for e in EV if e['beat'] == beat and e['kind'] == kind]
    if nth >= len(ts): return -1e9
    return T - ts[nth]

# ------------------------------------------------------------------ primitives
def rr(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()

def box(c, x, y, w, h, r, col, a=1.0, stroke=None, lw=0):
    rr(c, x, y, w, h, r)
    c.set_source_rgba(col[0], col[1], col[2], a)
    if stroke:
        c.fill_preserve(); c.set_source_rgb(*stroke); c.set_line_width(lw); c.stroke()
    else:
        c.fill()

def text(c, s, x, y, size, col=(1, 1, 1), stroke=None, sw=0, a=1.0, italic=False):
    c.select_font_face('Poppins', cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    e = c.text_extents(s)
    c.move_to(x - e.width / 2 - e.x_bearing, y + size * 0.34)
    c.text_path(s)
    if stroke:
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(stroke[0], stroke[1], stroke[2], a); c.set_line_width(sw); c.stroke_preserve()
    c.set_source_rgba(col[0], col[1], col[2], a); c.fill()
    return e.width

def twidth(c, s, size):
    c.select_font_face('Poppins', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size); e = c.text_extents(s); return max(e.width, e.x_advance) if s.strip() == '' else e.width

def circle(c, x, y, r, col, a=1.0):
    c.arc(x, y, r, 0, 2 * math.pi); c.set_source_rgba(col[0], col[1], col[2], a); c.fill()

def star4(c, x, y, r, col, a=1.0):
    c.move_to(x, y - r)
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.28
        c.line_to(x + rad * math.cos(ang), y + rad * math.sin(ang))
    c.close_path(); c.set_source_rgba(col[0], col[1], col[2], a); c.fill()

KZ = 1.15
def cam(c, cx, cy, z):
    c.translate(W / 2, H / 2 - 10); c.scale(z * KZ, z * KZ); c.translate(-cx, -(cy + 40))

def bubble(c, x, y, s, size=44, a=1.0, tailx=None, italic=False, col=(0.1, 0.1, 0.15)):
    w = twidth(c, s, size) + 56; h = size * 1.7
    if a <= 0: return
    box(c, x - w / 2, y - h / 2, w, h, 26, (1, 1, 1), a, (0.1, 0.1, 0.15), 5)
    tx = tailx if tailx is not None else x
    c.move_to(tx - 16, y + h / 2 - 2); c.line_to(tx + 6, y + h / 2 + 34); c.line_to(tx + 20, y + h / 2 - 2); c.close_path()
    c.set_source_rgba(1, 1, 1, a); c.fill()
    text(c, s, x, y, size, col, a=a, italic=italic)
# ------------------------------------------------------------------ world
HORIZON = 1000
def sky(c, T, night=False, tod=1.0, cx=540):
    g = cairo.LinearGradient(0, 0, 0, HORIZON)
    if night:
        g.add_color_stop_rgb(0, 0.03, 0.04, 0.14); g.add_color_stop_rgb(1, 0.12, 0.14, 0.32)
    else:
        top = (lerp(0.95, 0.30, tod), lerp(0.55, 0.62, tod), lerp(0.35, 0.95, tod))
        bot = (lerp(1.0, 0.72, tod), lerp(0.80, 0.90, tod), lerp(0.55, 1.0, tod))
        g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot)
    c.rectangle(0, 0, W, HORIZON + 40); c.set_source(g); c.fill()
    if night:
        rnd = random.Random(7)
        for i in range(70):
            x = rnd.random() * W; y = rnd.random() * 700; r = 2 + rnd.random() * 3
            tw = 0.5 + 0.5 * math.sin(T * 2 + i)
            circle(c, x, y, r, (1, 1, 0.9), 0.35 + 0.5 * tw)
        for r, a in ((150, 0.07), (110, 0.1), (80, 0.15)):
            circle(c, 860, 330, r, (1, 1, 0.8), a)
        circle(c, 860, 330, 62, (0.98, 0.97, 0.85)); circle(c, 840, 316, 12, (0.88, 0.87, 0.75)); circle(c, 880, 350, 9, (0.88, 0.87, 0.75))
    else:
        sunx = 200 + 560 * tod; suny = lerp(900, 250, smooth(tod))
        for r, a in ((140, 0.12), (100, 0.18)):
            circle(c, sunx, suny, r, (1, 0.95, 0.6), a)
        circle(c, sunx, suny, 70, (1, 0.93, 0.45))
        for i, (x0, y0, s) in enumerate(((120, 330, 1.0), (620, 180, 1.3), (900, 460, 0.8))):
            x = (x0 + T * 9 * s - cx * 0.05) % (W + 400) - 200
            for dx, dy, r in ((0, 0, 55), (60, 14, 45), (-60, 16, 42), (20, -26, 40)):
                circle(c, x + dx * s, y0 + dy * s, r * s, (1, 1, 1), 0.92)

def building(c, x, base, w, h, col, roof, name=None, nwin=(3, 3), door=True, lit=False):
    box(c, x, base - h, w, h, 6, col, 1, (0.2, 0.15, 0.1), 4)
    # roof
    c.move_to(x - 20, base - h + 6); c.line_to(x + w / 2, base - h - 110); c.line_to(x + w + 20, base - h + 6); c.close_path()
    c.set_source_rgb(*roof); c.fill_preserve(); c.set_source_rgb(0.2, 0.12, 0.1); c.set_line_width(4); c.stroke()
    cols, rows = nwin
    ww, wh = 58, 70
    for i in range(cols):
        for j in range(rows):
            wx = x + (i + 1) * w / (cols + 1) - ww / 2
            wy = base - h + 40 + j * (h - 190) / max(rows, 1)
            if j == rows - 1 and door and i == cols // 2: continue
            box(c, wx, wy, ww, wh, 8, (1, 0.9, 0.5) if lit else (0.6, 0.85, 1.0), 1, (0.2, 0.15, 0.1), 3)
    if door:
        dx = x + w / 2 - 38
        box(c, dx, base - 120, 76, 120, 8, (0.45, 0.27, 0.15), 1, (0.2, 0.12, 0.08), 3)
        circle(c, dx + 60, base - 60, 6, (1, 0.85, 0.3))
    if name:
        bw = twidth(c, name, 36) + 40
        box(c, x + w / 2 - bw / 2, base - 175, bw, 54, 12, (0.98, 0.95, 0.85), 1, (0.2, 0.12, 0.08), 4)
        text(c, name, x + w / 2, base - 148, 36, (0.25, 0.15, 0.1))

def tree(c, x, base, s=1.0):
    box(c, x - 18 * s, base - 150 * s, 36 * s, 150 * s, 4, (0.45, 0.28, 0.15))
    for dx, dy, r in ((0, -230, 80), (-50, -180, 62), (50, -180, 62)):
        box(c, x + (dx - r) * s, base + (dy - r) * s, 2 * r * s, 2 * r * s, 22 * s, (0.2, 0.62, 0.25), 1, (0.1, 0.4, 0.15), 4)

def world(c, T, night=False, towers=True):
    X0, X1 = -1800, 4200
    # grass + road
    c.rectangle(X0, HORIZON, X1 - X0, 2200); c.set_source_rgb(*( (0.08, 0.22, 0.15) if night else (0.36, 0.75, 0.32))); c.fill()
    c.rectangle(X0, 1110, X1 - X0, 220); c.set_source_rgb(0.33, 0.35, 0.4); c.fill()
    c.rectangle(X0, 1100, X1 - X0, 14); c.set_source_rgb(0.75, 0.75, 0.72); c.fill()
    c.rectangle(X0, 1328, X1 - X0, 14); c.set_source_rgb(0.75, 0.75, 0.72); c.fill()
    for x in range(X0, X1, 200):
        box(c, x, 1214, 100, 14, 4, (0.95, 0.9, 0.5))
    # background hills (flat blocky)
    for x, w, h, col in ((-600, 500, 150, (0.55, 0.78, 0.55)), (-100, 600, 110, (0.5, 0.74, 0.5)), (700, 700, 170, (0.55, 0.78, 0.55)), (1700, 600, 120, (0.5, 0.74, 0.5)), (2400, 800, 150, (0.55, 0.78, 0.55))):
        if night: col = (col[0] * 0.2, col[1] * 0.3, col[2] * 0.3)
        box(c, x, HORIZON - h + 20, w, h, 40, col)
    # buildings
    building(c, 40, HORIZON + 30, 400, 340, (0.98, 0.85, 0.6), (0.8, 0.25, 0.2), 'BAKERY', (3, 2), lit=night)
    building(c, 540, HORIZON + 30, 260, 300, (0.85, 0.9, 0.98), (0.35, 0.45, 0.7), None, (2, 2), lit=night)
    building(c, 860, HORIZON + 30, 300, 330, (0.95, 0.75, 0.75), (0.55, 0.3, 0.35), 'SCHOOL', (3, 2), lit=night)
    # town hall
    x, base, w, h = 1280, HORIZON + 30, 560, 430
    box(c, x, base - h, w, h, 6, (0.92, 0.9, 0.85), 1, (0.2, 0.15, 0.1), 4)
    c.move_to(x - 30, base - h + 8); c.line_to(x + w / 2, base - h - 150); c.line_to(x + w + 30, base - h + 8); c.close_path()
    c.set_source_rgb(0.25, 0.3, 0.55); c.fill_preserve(); c.set_source_rgb(0.15, 0.15, 0.3); c.set_line_width(4); c.stroke()
    for i in range(4):
        box(c, x + 50 + i * 140, base - h + 90, 46, h - 90, 6, (1, 1, 1), 1, (0.55, 0.55, 0.5), 3)
    box(c, x + w / 2 - 70, base - 190, 140, 190, 10, (0.4, 0.25, 0.15), 1, (0.15, 0.1, 0.08), 4)
    bw = twidth(c, 'TOWN HALL', 38) + 44
    box(c, x + w / 2 - bw / 2, base - h + 20, bw, 58, 12, (0.98, 0.95, 0.85), 1, (0.2, 0.15, 0.1), 4)
    text(c, 'TOWN HALL', x + w / 2, base - h + 49, 38, (0.2, 0.2, 0.3))
    c.move_to(x + w / 2, base - h - 150); c.line_to(x + w / 2, base - h - 270); c.set_source_rgb(0.3, 0.3, 0.3); c.set_line_width(6); c.stroke()
    box(c, x + w / 2, base - h - 270, 90, 56, 4, (0.9, 0.2, 0.2))
    building(c, 1920, HORIZON + 30, 260, 310, (0.8, 0.95, 0.8), (0.3, 0.55, 0.35), None, (2, 2), lit=night)
    # clock tower
    tx, tw, th = 2300, 260, 880
    box(c, tx, base - th, tw, th, 6, (0.62, 0.55, 0.5), 1, (0.2, 0.15, 0.1), 5)
    c.move_to(tx - 24, base - th + 6); c.line_to(tx + tw / 2, base - th - 170); c.line_to(tx + tw + 24, base - th + 6); c.close_path()
    c.set_source_rgb(0.3, 0.2, 0.25); c.fill()
    circle(c, tx + tw / 2, base - th + 190, 92, (0.98, 0.96, 0.9)); c.arc(tx + tw / 2, base - th + 190, 92, 0, 6.3); c.set_source_rgb(0.2, 0.15, 0.1); c.set_line_width(8); c.stroke()
    ang = T * 0.2
    c.move_to(tx + tw / 2, base - th + 190); c.line_to(tx + tw / 2 + 55 * math.cos(ang), base - th + 190 + 55 * math.sin(ang)); c.set_line_width(9); c.stroke()
    c.move_to(tx + tw / 2, base - th + 190); c.line_to(tx + tw / 2, base - th + 190 - 70); c.set_line_width(7); c.stroke()
    box(c, tx + tw / 2 - 50, base - 200, 100, 200, 12, (0.3, 0.2, 0.15), 1, (0.15, 0.1, 0.08), 4)
    for x in (480, 830, 1200, 1860, 2230, 2650, -250, 3000):
        tree(c, x, HORIZON + 60, 0.9)

def night_overlay(c, a=0.5):
    c.rectangle(-3000, -2000, 9000, 6000); c.set_source_rgba(0.03, 0.05, 0.2, a); c.fill()
# ------------------------------------------------------------------ avatar
def avatar(c, x, y, s=1.0, shirt=(0.2, 0.5, 0.9), pants=(0.2, 0.2, 0.4), skin=(1.0, 0.82, 0.62), hat=None,
           name=None, tagcol='white', glow=0.0, walk=0.0, arms=(0.0, 0.0), mouth=0.0, grin=0.0, look=0.0,
           bob=0.0, squint=0.0, angry=0.0, shake=0.0, tagscale=1.0, T=0.0, lean=0.0, hidetag=False, shadow=True, frown=0.0):
    if shadow:
        c.save(); c.translate(x, y + 6); c.scale(1, 0.22); circle(c, 0, 0, 110 * s, (0, 0, 0), 0.28); c.restore()
    c.save()
    c.translate(x, y - bob * s); c.scale(s, s); c.rotate(lean)
    # legs
    for side in (-1, 1):
        c.save(); c.translate(side * 32, -112); c.rotate(math.sin(walk + (0 if side > 0 else math.pi)) * 0.55)
        box(c, -24, 0, 48, 112, 10, pants); box(c, -26, 88, 52, 24, 8, (0.15, 0.15, 0.18)); c.restore()
    # torso
    box(c, -74, -244, 148, 138, 18, shirt)
    for side, a in ((-1, arms[0]), (1, arms[1])):
        sw = math.sin(walk + (math.pi if side < 0 else 0)) * 0.55 if walk else 0
        c.save(); c.translate(side * 98, -226); c.rotate(side * -1 * (a + 0.07) + sw * side)
        box(c, -20, -8, 40, 76, 12, shirt); box(c, -20, 62, 40, 54, 12, skin); c.restore()
    # head
    box(c, -74, -384, 148, 138, 26, skin)
    ex = look * 7
    if squint:
        for sx in (-30, 30):
            c.move_to(sx - 14 + ex, -322); c.line_to(sx + 14 + ex, -322); c.set_source_rgb(0.1, 0.1, 0.1); c.set_line_width(7); c.stroke()
    else:
        for sx in (-30, 30):
            box(c, sx - 10 + ex, -338, 20, 30, 8, (0.1, 0.1, 0.12)); circle(c, sx + 3 + ex, -330, 4, (1, 1, 1))
    if angry:
        for sx, d in ((-30, 1), (30, -1)):
            c.move_to(sx - 24, -356 - 12 * d * angry); c.line_to(sx + 24, -356 + 12 * d * angry)
            c.set_source_rgb(0.1, 0.08, 0.06); c.set_line_width(9); c.stroke()
    if mouth > 0.05:
        c.save(); c.translate(0, -278); c.scale(1, 0.4 + 0.6 * mouth); circle(c, 0, 0, 22, (0.35, 0.08, 0.1)); c.restore()
    elif grin:
        c.arc(0, -300, 40 + 6 * grin, 0.12 * math.pi, 0.88 * math.pi); c.set_source_rgb(0.3, 0.1, 0.1); c.set_line_width(9 + 3 * grin); c.stroke()
        c.arc(0, -300, 40 + 6 * grin, 0.12 * math.pi, 0.88 * math.pi); c.set_source_rgb(1, 1, 1); c.set_line_width(3); c.stroke()
    elif frown:
        c.arc(0, -262, 30, 1.15 * math.pi, 1.85 * math.pi); c.set_source_rgb(0.3, 0.12, 0.1); c.set_line_width(8); c.stroke()
    else:
        c.arc(0, -300, 26, 0.18 * math.pi, 0.82 * math.pi); c.set_source_rgb(0.3, 0.12, 0.1); c.set_line_width(7); c.stroke()
    top = -384
    if hat == 'top':
        box(c, -92, -400, 184, 22, 8, (0.08, 0.08, 0.1)); box(c, -58, -520, 116, 130, 12, (0.1, 0.1, 0.12)); box(c, -58, -430, 116, 26, 2, (0.8, 0.15, 0.2)); top = -520
    elif hat == 'chef':
        box(c, -64, -440, 128, 70, 10, (1, 1, 1), 1, (0.8, 0.8, 0.8), 3)
        for dx in (-50, 0, 50): circle(c, dx, -470, 42, (1, 1, 1))
        top = -520
    elif hat == 'cap':
        box(c, -78, -410, 156, 52, 22, (0.9, 0.25, 0.2)); box(c, -90, -372, 120, 16, 8, (0.75, 0.15, 0.12)); top = -410
    elif hat == 'beanie':
        box(c, -78, -420, 156, 66, 26, (0.3, 0.7, 0.4)); circle(c, 0, -428, 18, (1, 1, 1)); top = -446
    c.restore()
    # tag (screen-aligned)
    if name and not hidetag:
        ty = y - bob * s + (top - 44) * s
        tw = twidth(c, name, 34 * s * tagscale) + 46 * s * tagscale
        th = 62 * s * tagscale
        ox = math.sin(T * 60) * shake * 14 * s if shake else 0
        if tagcol == 'red':
            fill, txt, edge = (0.92, 0.12, 0.14), (1, 1, 1), (0.5, 0.02, 0.05)
            for r, a in ((110, 0.10), (80, 0.16)):
                c.save(); c.translate(x + ox, ty); c.scale(1.9, 0.7); circle(c, 0, 0, r * s * tagscale, (1, 0.1, 0.1), a); c.restore()
        elif tagcol in ('green', 'gold'):
            if tagcol == 'green': fill, txt, edge, hal = (0.18, 0.74, 0.35), (1, 1, 1), (0.05, 0.38, 0.15), (0.4, 1, 0.5)
            else: fill, txt, edge, hal = (1, 0.82, 0.2), (0.25, 0.15, 0.02), (0.6, 0.4, 0.05), (1, 0.9, 0.4)
            for r, a in ((120, 0.10), (85, 0.17)):
                c.save(); c.translate(x + ox, ty); c.scale(1.9, 0.7); circle(c, 0, 0, r * s * tagscale, hal, a); c.restore()
        else:
            fill, txt, edge = (1, 1, 1), (0.15, 0.17, 0.25), (0.55, 0.6, 0.7)
            if glow > 0:
                for r, a in ((130, 0.10), (95, 0.18), (65, 0.25)):
                    c.save(); c.translate(x + ox, ty); c.scale(2.0, 0.8); circle(c, 0, 0, r * s * tagscale * (0.7 + 0.3 * glow), (1, 1, 0.8), a * glow); c.restore()
        box(c, x + ox - tw / 2, ty - th / 2, tw, th, th / 2, fill, 1, edge, 5 * s)
        text(c, name, x + ox, ty, 34 * s * tagscale, txt)
    return top
def idle(T, ph=0.0): return 4 + 4 * math.sin(T * 3 + ph)

def talk(T, on, ph=0.0): return (0.5 + 0.5 * math.sin(T * 14 + ph)) if on else 0.0

def confetti(c, t, x0, y0=300, n=90, seed=3):
    if t < 0: return
    rnd = random.Random(seed)
    cols = [(1, 0.3, 0.3), (1, 0.85, 0.2), (0.3, 0.8, 1), (0.5, 1, 0.4), (1, 0.5, 0.9)]
    for i in range(n):
        vx = rnd.uniform(-420, 420); vy = rnd.uniform(-900, -200); r = rnd.uniform(10, 22)
        x = x0 + vx * t * 0.8; y = y0 + vy * t + 900 * t * t * 0.5 + 400
        if y > 1500: continue
        c.save(); c.translate(x, y); c.rotate(t * rnd.uniform(-9, 9) + i)
        box(c, -r / 2, -r, r, 2 * r, 2, cols[i % 5]); c.restore()