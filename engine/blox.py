"""Roblox-style look for Bumbleton: lit 3D blocks, studded baseplate, haze, bigger camera.
Used by engine.py when an episode JSON has "style": "blox"."""
import math, random, cairo
import lib_part as L
from lib_part import W, H, HORIZON, circle, text, twidth, box, rr, lerp, clamp, smooth

ZOOM = 1.42   # extra camera zoom for this style (characters fill the frame)
CY = 1015


def sh(col, k):
    return (min(1, col[0] * k), min(1, col[1] * k), min(1, col[2] * k))


def cube(c, x, y, w, h, d, col, r=8, a=1.0, ox=0.5, oy=0.36, edge=True):
    """Lit block: x,y = top-left of the front face; d = depth drawn up-right."""
    dx, dy = d * ox, d * oy
    if d > 0:
        c.move_to(x + w, y); c.line_to(x + w + dx, y - dy); c.line_to(x + w + dx, y + h - dy); c.line_to(x + w, y + h); c.close_path()
        c.set_source_rgba(*sh(col, 0.62), a); c.fill()
        c.move_to(x, y); c.line_to(x + dx, y - dy); c.line_to(x + w + dx, y - dy); c.line_to(x + w, y); c.close_path()
        c.set_source_rgba(*sh(col, 1.22), a); c.fill()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, *sh(col, 1.10), a); g.add_color_stop_rgba(1, *sh(col, 0.84), a)
    rr(c, x, y, w, h, r); c.set_source(g); c.fill()
    if edge and h > 14 and w > 14:
        rr(c, x + 2, y + 2, w - 4, h - 4, max(1, r - 2)); c.set_source_rgba(1, 1, 1, 0.10 * a); c.set_line_width(3); c.stroke()


def prism_roof(c, x, base, w, rise, d, col, over=26):
    """Gable roof: front triangle + sloped top face."""
    dx, dy = d * 0.5, d * 0.36
    x0, x1, xm = x - over, x + w + over, x + w / 2
    c.move_to(x1, base); c.line_to(xm, base - rise); c.line_to(xm + dx, base - rise - dy); c.line_to(x1 + dx, base - dy); c.close_path()
    c.set_source_rgb(*sh(col, 0.7)); c.fill()
    c.move_to(x0, base); c.line_to(xm, base - rise); c.line_to(x1, base); c.close_path()
    g = cairo.LinearGradient(0, base - rise, 0, base); g.add_color_stop_rgb(0, *sh(col, 1.15)); g.add_color_stop_rgb(1, *sh(col, 0.9))
    c.set_source(g); c.fill()
    c.move_to(x0, base); c.line_to(xm, base - rise); c.line_to(xm + dx, base - rise - dy); c.line_to(x0 + dx, base - dy); c.close_path()
    c.set_source_rgb(*sh(col, 1.3)); c.fill()
    c.rectangle(x0, base - 8, x1 - x0, 12); c.set_source_rgb(*sh(col, 0.6)); c.fill()


# ------------------------------------------------------------------ sky + haze
def sky(c, T, night=False, tod=1.0, cx=540):
    g = cairo.LinearGradient(0, 0, 0, HORIZON)
    if night:
        g.add_color_stop_rgb(0, 0.02, 0.03, 0.12); g.add_color_stop_rgb(1, 0.14, 0.16, 0.36)
    else:
        top = (lerp(0.95, 0.16, tod), lerp(0.5, 0.52, tod), lerp(0.3, 0.95, tod))
        mid = (lerp(1.0, 0.45, tod), lerp(0.7, 0.78, tod), lerp(0.45, 1.0, tod))
        bot = (lerp(1.0, 0.86, tod), lerp(0.85, 0.94, tod), lerp(0.6, 1.0, tod))
        g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(0.6, *mid); g.add_color_stop_rgb(1, *bot)
    c.rectangle(0, 0, W, HORIZON + 60); c.set_source(g); c.fill()
    if night:
        rnd = random.Random(7)
        for i in range(80):
            x = rnd.random() * W; y = rnd.random() * 700; r = 2 + rnd.random() * 3
            circle(c, x, y, r, (1, 1, 0.9), 0.3 + 0.5 * (0.5 + 0.5 * math.sin(T * 2 + i)))
        for r, a in ((190, 0.06), (130, 0.1), (90, 0.15)): circle(c, 860, 330, r, (1, 1, 0.8), a)
        cube(c, 820, 290, 80, 80, 24, (0.98, 0.97, 0.85), r=16)
    else:
        sx = 200 + 560 * tod; sy = lerp(880, 240, smooth(tod))
        for r, a in ((260, 0.10), (190, 0.14), (130, 0.2)): circle(c, sx, sy, r, (1, 0.95, 0.65), a)
        cube(c, sx - 55, sy - 55, 110, 110, 30, (1, 0.9, 0.4), r=20)
    # blocky clouds
    for x0, y0, s in ((100, 360, 1.0), (640, 210, 1.3), (880, 520, 0.8)):
        x = (x0 + T * 10 * s - cx * 0.04) % (W + 500) - 250
        for dx, dy, w, h in ((0, 0, 220, 70), (40, -46, 130, 56), (-50, 30, 150, 50)):
            cube(c, x + dx * s, y0 + dy * s, w * s, h * s, 26 * s, (1.2, 1.2, 1.2) if not night else (0.5, 0.52, 0.66), r=26 * s, a=0.95)


def haze(c, night=False):
    g = cairo.LinearGradient(0, HORIZON - 190, 0, HORIZON + 60)
    col = (0.1, 0.12, 0.28) if night else (0.86, 0.95, 1.0)
    g.add_color_stop_rgba(0, *col, 0); g.add_color_stop_rgba(1, *col, 0.85)
    c.rectangle(-3000, HORIZON - 190, 9000, 250); c.set_source(g); c.fill()


# ------------------------------------------------------------------ ground
def baseplate(c, night, base_col, X0=-1800, X1=4200, y0=HORIZON, y1=1900, stud=(0.0, 0.0, 0.0), road=True):
    ex = c.clip_extents()
    gcol = base_col
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, *sh(gcol, 1.1)); g.add_color_stop_rgb(1, *sh(gcol, 0.8))
    c.rectangle(X0, y0, X1 - X0, y1 - y0 + 2000); c.set_source(g); c.fill()
    # studs: perspective rows
    rows = 26
    for k in range(rows):
        u = (k + 0.5) / rows
        y = y0 + 18 + (u ** 1.7) * (1500 - y0)
        s = 7 + 30 * u            # stud half-size grows with depth
        gap = s * 3.0
        if y - s > ex[3] or y + s < ex[1]: continue
        xs = int(max(X0, ex[0] - gap) // gap) * gap
        x = xs
        while x < min(X1, ex[2] + gap):
            xc = x + (k % 2) * gap * 0.5
            cube(c, xc - s, y - s * 0.5, s * 2, s * 1.0, s * 0.35, sh(gcol, 1.0), r=s * 0.4, a=0.45, edge=False)
            x += gap


def street(c, night, y_top=1118, y_bot=1318):
    c.rectangle(-1800, y_top, 6000, y_bot - y_top); g = cairo.LinearGradient(0, y_top, 0, y_bot)
    g.add_color_stop_rgb(0, 0.28, 0.30, 0.36); g.add_color_stop_rgb(1, 0.2, 0.22, 0.27); c.set_source(g); c.fill()
    cube(c, -1800, y_top - 10, 6000, 16, 14, (0.82, 0.82, 0.8), r=2, edge=False)
    cube(c, -1800, y_bot - 4, 6000, 18, 18, (0.82, 0.82, 0.8), r=2, edge=False)
    ex = c.clip_extents(); x = int(max(-1800, ex[0] - 200) // 200) * 200
    while x < min(4200, ex[2] + 200):
        cube(c, x, 1212, 110, 14, 6, (0.97, 0.9, 0.45), r=3, edge=False); x += 200


# ------------------------------------------------------------------ buildings
def house(c, x, base, w, h, col, roof, name=None, nwin=(3, 2), lit=False, depth=70):
    cube(c, x, base - h, w, h, depth, col, r=6)
    # brick lines
    c.set_source_rgba(0, 0, 0, 0.05); c.set_line_width(2)
    for yy in range(int(base - h + 24), int(base), 30): c.move_to(x + 4, yy); c.line_to(x + w - 4, yy)
    c.stroke()
    prism_roof(c, x, base - h + 4, w, 120, depth, roof)
    cols, rows = nwin
    for i in range(cols):
        for j in range(rows):
            wx = x + (i + 1) * w / (cols + 1) - 32; wy = base - h + 50 + j * (h - 200) / max(rows, 1)
            if j == rows - 1 and i == cols // 2: continue
            cube(c, wx - 6, wy - 6, 76, 86, 0, (0.97, 0.97, 0.97), r=8, edge=False)
            gg = cairo.LinearGradient(0, wy, 0, wy + 74)
            if lit: gg.add_color_stop_rgb(0, 1, 0.95, 0.6); gg.add_color_stop_rgb(1, 1, 0.78, 0.35)
            else: gg.add_color_stop_rgb(0, 0.7, 0.9, 1); gg.add_color_stop_rgb(1, 0.45, 0.72, 0.95)
            rr(c, wx, wy, 64, 74, 5); c.set_source(gg); c.fill()
            c.move_to(wx + 32, wy); c.line_to(wx + 32, wy + 74); c.move_to(wx, wy + 37); c.line_to(wx + 64, wy + 37)
            c.set_source_rgb(0.97, 0.97, 0.97); c.set_line_width(5); c.stroke()
    dx = x + w / 2 - 42
    cube(c, dx - 8, base - 140, 100, 140, 0, (0.95, 0.95, 0.95), r=8, edge=False)
    cube(c, dx, base - 132, 84, 132, 0, (0.5, 0.3, 0.16), r=6)
    circle(c, dx + 66, base - 66, 7, (1, 0.85, 0.3))
    if name:
        bw = twidth(c, name, 36) + 44
        cube(c, x + w / 2 - bw / 2, base - h - 12 + 20, bw, 58, 10, (0.98, 0.95, 0.85), r=12)
        text(c, name, x + w / 2, base - h + 38 + 20 - 12, 36, (0.3, 0.18, 0.1))


def tree(c, x, base, s=1.0):
    cube(c, x - 18 * s, base - 150 * s, 36 * s, 150 * s, 30 * s, (0.5, 0.32, 0.17), r=3)
    for dx, dy, w, h in ((0, -250, 190, 110), (0, -190, 150, 90), (0, -310, 110, 90)):
        cube(c, x + (dx - w / 2) * s, base + dy * s, w * s, h * s, 70 * s, (0.24, 0.66, 0.28), r=18 * s)


def town(c, T, night=False):
    X0, X1 = -1800, 4200
    gcol = (0.1, 0.26, 0.17) if night else (0.38, 0.74, 0.33)
    # far blocky hills
    for x, w, h, col in ((-600, 560, 190, (0.5, 0.74, 0.52)), (-60, 640, 130, (0.46, 0.7, 0.5)), (700, 760, 210, (0.5, 0.74, 0.52)), (1700, 640, 150, (0.46, 0.7, 0.5)), (2400, 860, 190, (0.5, 0.74, 0.52))):
        if night: col = (col[0] * 0.2, col[1] * 0.3, col[2] * 0.35)
        cube(c, x, HORIZON - h + 40, w, h, 90, col, r=30)
    haze(c, night)
    baseplate(c, night, gcol)
    street(c, night)
    base = HORIZON + 30
    house(c, 40, base, 400, 340, (0.98, 0.84, 0.58), (0.82, 0.26, 0.22), 'BAKERY', (3, 2), night)
    house(c, 540, base, 260, 300, (0.84, 0.9, 0.99), (0.34, 0.46, 0.72), None, (2, 2), night)
    house(c, 860, base, 300, 330, (0.96, 0.74, 0.74), (0.55, 0.3, 0.36), 'SCHOOL', (3, 2), night)
    # town hall
    x, w, h = 1280, 560, 430
    cube(c, x, base - h, w, h, 90, (0.93, 0.91, 0.86), r=6)
    prism_roof(c, x, base - h + 4, w, 150, 90, (0.26, 0.32, 0.58), over=30)
    for i in range(4): cube(c, x + 50 + i * 140, base - h + 90, 46, h - 90, 18, (1, 1, 1), r=6)
    cube(c, x + w / 2 - 70, base - 190, 140, 190, 0, (0.42, 0.26, 0.15), r=10)
    bw = twidth(c, 'TOWN HALL', 38) + 48
    cube(c, x + w / 2 - bw / 2, base - h + 20, bw, 60, 10, (0.98, 0.95, 0.85), r=12)
    text(c, 'TOWN HALL', x + w / 2, base - h + 50, 38, (0.2, 0.2, 0.3))
    c.move_to(x + w / 2, base - h - 150); c.line_to(x + w / 2, base - h - 270); c.set_source_rgb(0.3, 0.3, 0.3); c.set_line_width(6); c.stroke()
    cube(c, x + w / 2, base - h - 270, 90, 56, 8, (0.92, 0.22, 0.22), r=3)
    house(c, 1920, base, 260, 310, (0.8, 0.95, 0.8), (0.3, 0.55, 0.35), None, (2, 2), night)
    # clock tower
    tx, tw, th = 2300, 260, 880
    cube(c, tx, base - th, tw, th, 80, (0.64, 0.57, 0.52), r=6)
    prism_roof(c, tx, base - th + 4, tw, 170, 80, (0.34, 0.22, 0.27), over=24)
    cx0, cy0 = tx + tw / 2, base - th + 190
    circle(c, cx0, cy0, 100, (0.35, 0.25, 0.2)); circle(c, cx0, cy0, 88, (0.98, 0.96, 0.9))
    ang = T * 0.2
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(0.2, 0.15, 0.1)
    c.move_to(cx0, cy0); c.line_to(cx0 + 55 * math.cos(ang), cy0 + 55 * math.sin(ang)); c.set_line_width(9); c.stroke()
    c.move_to(cx0, cy0); c.line_to(cx0, cy0 - 70); c.set_line_width(7); c.stroke()
    cube(c, tx + tw / 2 - 50, base - 200, 100, 200, 0, (0.32, 0.2, 0.14), r=12)
    for xx in (480, 830, 1200, 1860, 2230, 2650, -250, 3000):
        tree(c, xx, HORIZON + 62, 0.9)


# ------------------------------------------------------------------ avatar
def avatar(c, x, y, s=1.0, shirt=(0.2, 0.5, 0.9), pants=(0.2, 0.2, 0.4), skin=(1.0, 0.82, 0.62), hat=None,
           name=None, tagcol='white', glow=0.0, walk=0.0, arms=(0.0, 0.0), mouth=0.0, grin=0.0, look=0.0,
           bob=0.0, squint=0.0, angry=0.0, shake=0.0, tagscale=1.0, T=0.0, lean=0.0, hidetag=False, shadow=True, frown=0.0):
    if shadow:
        c.save(); c.translate(x + 14 * s, y + 8); c.scale(1, 0.2)
        g = cairo.RadialGradient(0, 0, 0, 0, 0, 130 * s); g.add_color_stop_rgba(0, 0, 0, 0, 0.5); g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.arc(0, 0, 130 * s, 0, 6.3); c.set_source(g); c.fill(); c.restore()
    c.save(); c.translate(x, y - bob * s); c.scale(s, s); c.rotate(lean)
    # far arm (left) first, then legs, torso, near arm, head
    def arm(side, a):
        sw = math.sin(walk + (math.pi if side < 0 else 0)) * 0.55 if walk else 0
        c.save(); c.translate(side * 104, -228); c.rotate(side * -1 * (a + 0.07) + sw * side)
        cube(c, -24, -10, 48, 80, 34, shirt, r=10); cube(c, -24, 66, 48, 58, 34, skin, r=10); c.restore()
    arm(-1, arms[0])
    for side in (-1, 1):
        c.save(); c.translate(side * 34, -114); c.rotate(math.sin(walk + (0 if side > 0 else math.pi)) * 0.55)
        cube(c, -27, 0, 54, 114, 40, pants, r=9); cube(c, -29, 92, 58, 24, 40, (0.13, 0.13, 0.16), r=8); c.restore()
    cube(c, -78, -250, 156, 142, 56, shirt, r=14)
    arm(1, arms[1])
    # head (slightly rounder cube) + classic Roblox face
    cube(c, -68, -392, 136, 136, 52, skin, r=34)
    ex = look * 7
    if squint:
        for sx in (-28, 28):
            c.move_to(sx - 14 + ex, -326); c.line_to(sx + 14 + ex, -326); c.set_source_rgb(0.1, 0.1, 0.1); c.set_line_width(7); c.stroke()
    else:
        for sx in (-28, 28):
            c.save(); c.translate(sx + ex, -330); c.scale(1, 1.5); circle(c, 0, 0, 12, (0.08, 0.08, 0.1)); circle(c, 3, -3, 3.5, (1, 1, 1)); c.restore()
    if angry:
        for sx, d in ((-28, 1), (28, -1)):
            c.move_to(sx - 24, -362 - 12 * d * angry); c.line_to(sx + 24, -362 + 12 * d * angry)
            c.set_source_rgb(0.1, 0.08, 0.06); c.set_line_width(9); c.stroke()
    if mouth > 0.05:
        c.save(); c.translate(0, -286); c.scale(1, 0.4 + 0.6 * mouth); circle(c, 0, 0, 22, (0.32, 0.07, 0.1)); c.restore()
    elif grin:
        c.arc(0, -308, 38 + 6 * grin, 0.12 * math.pi, 0.88 * math.pi); c.set_source_rgb(0.3, 0.1, 0.1); c.set_line_width(9 + 3 * grin); c.stroke()
        c.arc(0, -308, 38 + 6 * grin, 0.12 * math.pi, 0.88 * math.pi); c.set_source_rgb(1, 1, 1); c.set_line_width(3); c.stroke()
    elif frown:
        c.arc(0, -266, 30, 1.15 * math.pi, 1.85 * math.pi); c.set_source_rgb(0.3, 0.12, 0.1); c.set_line_width(8); c.stroke()
    else:
        c.arc(0, -304, 28, 0.18 * math.pi, 0.82 * math.pi); c.set_source_rgb(0.3, 0.12, 0.1); c.set_line_width(7); c.stroke()
    top = -392
    if hat == 'top':
        cube(c, -92, -408, 184, 24, 60, (0.08, 0.08, 0.1), r=8); cube(c, -58, -528, 116, 130, 44, (0.1, 0.1, 0.12), r=10); cube(c, -58, -436, 116, 26, 0, (0.82, 0.15, 0.2), r=2, edge=False); top = -528
    elif hat == 'chef':
        cube(c, -64, -446, 128, 70, 40, (1, 1, 1), r=10)
        for dx in (-50, 0, 50): cube(c, dx - 36, -520, 72, 72, 30, (1, 1, 1), r=30)
        top = -520
    elif hat == 'cap':
        cube(c, -76, -418, 152, 54, 54, (0.9, 0.25, 0.2), r=22); cube(c, -92, -376, 124, 16, 50, (0.72, 0.14, 0.11), r=6); top = -418
    elif hat == 'beanie':
        cube(c, -76, -428, 152, 68, 54, (0.3, 0.7, 0.4), r=26); circle(c, 0, -436, 18, (1, 1, 1)); top = -454
    c.restore()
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
        box(c, x + ox - tw / 2 + 3, ty - th / 2 + 5, tw, th, th / 2, (0, 0, 0), 0.25)
        box(c, x + ox - tw / 2, ty - th / 2, tw, th, th / 2, fill, 1, edge, 5 * s)
        text(c, name, x + ox, ty, 34 * s * tagscale, txt)
    return top


# ------------------------------------------------------------------ post (numpy/OpenCV on the BGRA frame)
_mask = None
# ------------------------------------------------------------------ props (same placement as lib draw_prop)
BLOCK_PROPS = {'plate', 'cookies', 'crumbs', 'lantern', 'gift', 'hat', 'bread', 'flour', 'puppy', 'purse', 'cake', 'note', 'ladder', 'trophy'}


def shadow(c, w):
    c.save(); c.translate(0, 8); c.scale(1, 0.22); circle(c, 0, 0, w, (0, 0, 0), 0.28); c.restore()


def prop(c, T, k, pr, col):
    """Block-style props. Called with the origin at the prop position (engine already translated/scaled)."""
    if k == 'plate':
        shadow(c, 100); cube(c, -90, -12, 180, 18, 14, (0.96, 0.96, 0.98), r=6)
    elif k == 'cookies':
        shadow(c, 100); cube(c, -90, -12, 180, 18, 14, (0.96, 0.96, 0.98), r=6)
        for dx, dy in ((-52, -42), (0, -52), (52, -42), (-24, -84), (26, -86)):
            cube(c, dx - 26, dy - 20, 52, 38, 12, (0.8, 0.54, 0.26), r=14)
            for cx_, cy_ in ((-10, -8), (8, 0), (-2, 8)): c.rectangle(dx + cx_ - 3, dy + cy_ - 14, 7, 7); c.set_source_rgb(0.3, 0.17, 0.08); c.fill()
    elif k == 'crumbs':
        for i in range(pr.get('n', 8)): cube(c, i * 46, (i % 2) * 9, 12, 12, 6, (0.72, 0.46, 0.2), r=3, edge=False)
    elif k == 'lantern':
        for r_, a in ((120, 0.08), (86, 0.14), (58, 0.22)): circle(c, 0, 0, r_, (1, 0.8, 0.4), a)
        cube(c, -38, -50, 76, 96, 30, (1, 0.62, 0.2), r=10)
        cube(c, -22, -34, 44, 64, 4, (1, 0.92, 0.55), r=8, edge=False)
        cube(c, -44, -66, 88, 18, 34, (0.42, 0.22, 0.09), r=6); cube(c, -44, 44, 88, 18, 34, (0.42, 0.22, 0.09), r=6)
    elif k == 'trophy':
        shadow(c, 70); cube(c, -52, 8, 104, 30, 36, (0.62, 0.42, 0.12), r=6)
        cube(c, -12, -28, 24, 40, 10, (1, 0.8, 0.2), r=4); cube(c, -46, -108, 92, 82, 36, (1, 0.8, 0.2), r=12)
    elif k == 'gift':
        shadow(c, 80); cube(c, -50, -100, 100, 100, 44, col, r=8)
        c.rectangle(-8, -100, 16, 100); c.set_source_rgb(1, 0.9, 0.3); c.fill()
        cube(c, -50, -62, 100, 16, 0, (1, 0.9, 0.3), r=0, edge=False)
        cube(c, -34, -126, 30, 26, 10, (1, 0.9, 0.3), r=8); cube(c, 4, -126, 30, 26, 10, (1, 0.9, 0.3), r=8)
    elif k == 'hat':
        shadow(c, 100); cube(c, -92, -22, 184, 22, 40, (0.1, 0.1, 0.13), r=6); cube(c, -58, -142, 116, 124, 34, (0.12, 0.12, 0.16), r=8)
        cube(c, -58, -56, 116, 26, 34, (0.85, 0.15, 0.2), r=3)
    elif k == 'bread':
        shadow(c, 90); cube(c, -80, -40, 160, 70, 36, (0.88, 0.6, 0.28), r=30)
        for dx in (-40, 0, 40): c.move_to(dx - 8, -26); c.line_to(dx + 8, 4); c.set_source_rgb(0.5, 0.3, 0.12); c.set_line_width(6); c.stroke()
    elif k == 'flour':
        shadow(c, 70); cube(c, -52, -86, 104, 130, 36, (0.95, 0.93, 0.85), r=14); text(c, 'FLOUR', 0, -18, 28, (0.45, 0.35, 0.25))
    elif k == 'puppy':
        wag = 0.5 * math.sin(T * 14); body = (0.88, 0.64, 0.36); dark = (0.6, 0.4, 0.2)
        shadow(c, 100)
        c.save(); c.translate(-72, -44); c.rotate(-0.6 + wag); cube(c, -9, -54, 18, 58, 8, body, r=6); c.restore()
        cube(c, -76, -62, 150, 70, 38, body, r=18)
        for dx in (-62, 22): cube(c, dx, 0, 26, 46, 16, sh(body, 0.9), r=6)
        cube(c, 38, -112, 78, 70, 42, body, r=16)
        cube(c, 22, -116, 22, 50, 10, dark, r=8); cube(c, 112, -112, 22, 46, 10, dark, r=8)
        cube(c, 82, -82, 40, 28, 10, (0.96, 0.84, 0.62), r=10)
        for ex in (60, 94): c.rectangle(ex, -96, 9, 12); c.set_source_rgb(0.08, 0.08, 0.1); c.fill()
        c.rectangle(114, -78, 14, 12); c.set_source_rgb(0.08, 0.08, 0.1); c.fill()
    elif k == 'purse':
        shadow(c, 80); cube(c, -50, -56, 100, 74, 36, (0.58, 0.36, 0.18), r=18)
        cube(c, -34, -76, 68, 24, 30, (0.46, 0.28, 0.14), r=10)
        for dx, dy in ((-66, 6), (-92, 18), (72, 12)): cube(c, dx - 14, dy - 14, 28, 28, 6, (1, 0.82, 0.2), r=14)
    elif k == 'cake':
        shadow(c, 110)
        if pr.get('fallen'):
            cube(c, -84, -30, 168, 44, 44, (0.96, 0.76, 0.82), r=16); cube(c, 24, -52, 36, 28, 14, (0.9, 0.2, 0.3), r=14)
        else:
            cube(c, -84, -34, 168, 58, 56, (0.86, 0.6, 0.35), r=10); cube(c, -60, -84, 120, 52, 44, (0.97, 0.78, 0.84), r=10)
            cube(c, -14, -112, 28, 28, 12, (0.9, 0.2, 0.3), r=14); cube(c, -4, -146, 8, 34, 4, (1, 0.9, 0.5), r=2, edge=False)
            c.save(); c.translate(0, -154); circle(c, 0, 0, 14 + 3 * math.sin(T * 12), (1, 0.75, 0.2), 0.9); c.restore()
    elif k == 'note':
        shadow(c, 70); cube(c, -60, -82, 120, 150, 14, (0.98, 0.97, 0.9), r=6)
        for i in range(5): c.move_to(-44, -52 + i * 28); c.line_to(44, -52 + i * 28); c.set_source_rgb(0.7, 0.75, 0.9); c.set_line_width(3); c.stroke()
    elif k == 'ladder':
        h = pr.get('h', 300)
        for dx in (-40, 40): cube(c, dx - 8, -h, 16, h, 14, (0.58, 0.4, 0.2), r=3)
        for i in range(1, 6): cube(c, -40, -i * h / 6, 80, 12, 10, (0.58, 0.4, 0.2), r=2)


def post(frame):
    """frame: HxWx4 uint8 (BGRA). Adds warm grade, soft bloom and vignette."""
    import cv2, numpy as np
    global _mask
    if _mask is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.47) / (H * 0.7)) ** 2)
        _mask = np.clip(1.08 - 0.42 * d ** 2, 0.55, 1.0)
        _mask = (_mask * 255).astype(np.uint8)[:, :, None].repeat(3, 2)
    bgr = frame[:, :, :3]
    small = cv2.resize(bgr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = cv2.subtract(small, np.full_like(small, 175))
    bloom = cv2.resize(cv2.GaussianBlur(bright, (0, 0), 9), (W, H), interpolation=cv2.INTER_LINEAR)
    out = cv2.add(bgr, cv2.multiply(bloom, np.full_like(bloom, 3)))
    out = cv2.multiply(out, _mask, scale=1 / 255)
    frame[:, :, :3] = out
    return frame
