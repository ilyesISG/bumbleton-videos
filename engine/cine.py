"""Cinematic 3D episode renderer for Bumbleton ('cine' style).

Usage:
  python3 cine.py build eps/queue/ep18_x.json      # audio + parallel render + mux -> out/<id>/<id>.mp4
  python3 cine.py still eps/queue/ep18_x.json 1 5  # PNG stills at those seconds (for checking)
  python3 cine.py audio eps/queue/ep18_x.json      # audio only (prints duration)
  python3 cine.py check eps/queue/ep18_x.json      # validates, prints the shot timeline
"""
import json, math, os, re, subprocess, sys
import numpy as np
import cairo
from r3d import Camera, draw_soups, W, H, norm, rot_y
import cine_world as cw
import cine_sets as cs
import cine_crowd as cc
import gi as gimod
import zlib
from r3d import draw_soups_v2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_part import text, twidth, circle, star4, clamp, lerp, smooth, pop   # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get('KOKORO_DIR', '/home/claude/models')
FPS = 30
SR = 24000

TAGS = {'blue': (0.25, 0.55, 1.0), 'green': (0.25, 0.9, 0.4), 'gold': (1.0, 0.82, 0.2), 'red': (1.0, 0.25, 0.25),
        'purple': (0.7, 0.4, 1.0), 'white': (1.0, 1.0, 1.0), 'orange': (1.0, 0.6, 0.2), 'pink': (1.0, 0.5, 0.8), 'grey': (0.6, 0.6, 0.65),
        'cyan': (0.3, 0.9, 1.0), 'none': None}

DEFAULT_VOICES = {
    'narrator': dict(voice='am_adam', speed=1.10, pitch=1.04, fx='narr'),
    'pip': dict(voice='am_puck', speed=0.95, pitch=1.16),
    'mia': dict(voice='af_heart', speed=0.97, pitch=1.06),
    'leo': dict(voice='am_michael', speed=0.95, pitch=1.14),
    'sam': dict(voice='am_echo', speed=0.95, pitch=1.14),
    'ana': dict(voice='af_bella', speed=0.97, pitch=1.08),
    'zed': dict(voice='am_onyx', speed=0.92, pitch=1.0),
    'wren': dict(voice='af_sky', speed=0.95, pitch=1.05),
    'mayor': dict(voice='bm_george', speed=0.88, pitch=1.0),
    'teacher': dict(voice='bf_emma', speed=0.92, pitch=1.0),
    'baker': dict(voice='bm_lewis', speed=0.92, pitch=1.0),
}

DEFAULT_CAST = {
    'pip':   dict(name='Pip', shirt=(0.2, 0.55, 1.0), pants=(0.2, 0.22, 0.4), hair=(0.35, 0.2, 0.1), hairstyle='spiky', skin=(1.0, 0.82, 0.65), tie=(0.95, 0.3, 0.3), accent=(1, 1, 1)),
    'mia':   dict(name='Mia', shirt=(0.95, 0.5, 0.7), pants=(0.3, 0.25, 0.5), hair=(0.15, 0.1, 0.1), hairstyle='long', skin=(0.87, 0.66, 0.5), accent=(1, 1, 1)),
    'leo':   dict(name='Leo', shirt=(0.3, 0.7, 0.45), pants=(0.25, 0.25, 0.45), hair=(0.12, 0.1, 0.1), hairstyle='curly', skin=(0.65, 0.45, 0.32), tie=(1, 0.85, 0.2)),
    'sam':   dict(name='Sam', shirt=(0.9, 0.7, 0.2), pants=(0.3, 0.25, 0.4), hair=(0.75, 0.25, 0.12), hairstyle='short', skin=(1.0, 0.82, 0.65), hat='cap', hatcol=(0.25, 0.45, 0.9)),
    'ana':   dict(name='Ana', shirt=(0.4, 0.8, 0.9), pants=(0.3, 0.25, 0.4), hair=(0.95, 0.85, 0.4), hairstyle='bun', skin=(0.97, 0.78, 0.6), accent=(1, 1, 1)),
    'zed':   dict(name='Zed', shirt=(0.55, 0.25, 0.85), pants=(0.15, 0.15, 0.25), hair=(0.1, 0.1, 0.15), hairstyle='spiky', skin=(0.95, 0.78, 0.6), accent=(0.9, 0.9, 1)),
    'wren':  dict(name='Wren', shirt=(0.35, 0.55, 0.55), pants=(0.2, 0.2, 0.25), hair=(0.6, 0.6, 0.65), hairstyle='long', skin=(0.85, 0.7, 0.55), scarf=(0.9, 0.5, 0.3)),
    'mayor': dict(name='Mayor Block', shirt=(0.15, 0.15, 0.2), pants=(0.15, 0.15, 0.2), hair=(0.8, 0.8, 0.82), hairstyle='short', hat='top', skin=(1.0, 0.82, 0.65), tie=(0.8, 0.15, 0.15), scale=1.12),
    'teacher': dict(name='Teacher', shirt=(0.6, 0.35, 0.8), pants=(0.25, 0.2, 0.35), hair=(0.8, 0.7, 0.9), hairstyle='bun', skin=(0.97, 0.78, 0.6), accent=(1, 1, 1), scale=1.1),
    'baker': dict(name='Baker', shirt=(0.97, 0.97, 0.97), pants=(0.45, 0.3, 0.2), hair=(0.3, 0.2, 0.1), hairstyle='short', skin=(0.87, 0.66, 0.5), scale=1.08),
}


# ------------------------------------------------------------------ episode loading
def load_ep(path):
    ep = json.load(open(path))
    cw.V2 = (ep.get('look', 'v2') != 'classic')
    ep.setdefault('bpm', 78)
    voices = {k: dict(v) for k, v in DEFAULT_VOICES.items()}
    for k, v in ep.get('voices', {}).items():
        voices.setdefault(k, dict(voice='am_adam', speed=0.95, pitch=1.0)).update(v)
    ep['voices'] = voices
    cast = {k: dict(v) for k, v in DEFAULT_CAST.items()}
    for k, v in ep.get('cast', {}).items():
        cast.setdefault(k, {}).update(v)
    ep['cast'] = cast
    return ep


def to_rgb(v):
    if v is None:
        return None
    if isinstance(v, str):
        return TAGS.get(v.lower())
    return tuple(v)


# ------------------------------------------------------------------ audio
def tts_clip(k, text_, spec):
    pitch = float(spec.get('pitch', 1.0)); speed = float(spec.get('speed', 0.95))
    s, sr = k.create(text_, voice=spec['voice'], speed=max(0.5, min(2.0, speed / pitch)), lang=spec.get('lang', 'en-us'))
    assert sr == SR
    if abs(pitch - 1.0) > 0.01:
        from scipy.signal import resample_poly
        from fractions import Fraction
        fr = Fraction(pitch).limit_denominator(50)
        s = resample_poly(s, fr.denominator, fr.numerator).astype(np.float32)   # shorter + higher
    idx = np.where(np.abs(s) > 0.01)[0]
    if len(idx):
        s = s[max(idx[0] - int(0.03 * SR), 0): idx[-1] + int(0.09 * SR)]
    return s.astype(np.float32)


def voice_fx(s, kind='char'):
    """Studio-style chain: high-pass, presence, soft compression, short room reverb."""
    from scipy.signal import butter, lfilter, fftconvolve
    b, a = butter(2, 75 / (SR / 2), btype='high'); s = lfilter(b, a, s).astype(np.float32)
    b, a = butter(2, [2200 / (SR / 2), 5200 / (SR / 2)], btype='band')
    s = s + 0.30 * lfilter(b, a, s).astype(np.float32)                 # presence / clarity
    if kind == 'narr':
        b, a = butter(2, 260 / (SR / 2), btype='low'); s = s + 0.08 * lfilter(b, a, s).astype(np.float32)   # warmth
    rms = np.sqrt(np.mean(s ** 2) + 1e-9); s = s / rms * 0.11                  # level
    s = np.tanh(s * 2.2) / 2.2 * 2.0                                            # soft compression
    wet, T = (0.16, 0.55) if kind == 'narr' else (0.08, 0.30)
    n = int(SR * T); rng = np.random.RandomState(7)
    ir = rng.randn(n).astype(np.float32) * np.exp(-np.arange(n) / SR * (6.0 / T)); ir[:int(0.012 * SR)] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    r = fftconvolve(s, ir)[:len(s)].astype(np.float32)
    out = s + wet * r * 3.0
    m = np.max(np.abs(out)); return (out / m * 0.9).astype(np.float32) if m > 0 else out


def noise_band(n, lo, hi, rng):
    x = rng.randn(n).astype(np.float32)
    from scipy.signal import butter, lfilter
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype='band')
    return lfilter(b, a, x).astype(np.float32)


def sfx(kind, dur=None):
    rng = np.random.RandomState(abs(hash(kind)) % 9999)
    if kind == 'whoosh':
        n = int(SR * 0.7); x = noise_band(n, 300, 5000, rng); env = np.sin(np.linspace(0, np.pi, n)) ** 2; return x * env * 0.5
    if kind == 'hit':
        n = int(SR * 1.4); t = np.arange(n) / SR
        return (np.sin(2 * np.pi * (60 - 20 * t) * t) * np.exp(-t * 3.2) * 0.9 + noise_band(n, 80, 600, rng) * np.exp(-t * 9) * 0.5).astype(np.float32)
    if kind == 'chime':
        n = int(SR * 1.8); t = np.arange(n) / SR
        return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) * a for f, d, a in ((880, 2.2, .35), (1318, 2.8, .25), (1760, 3.5, .18), (2637, 4.5, .1))).astype(np.float32)
    if kind == 'shimmer':
        n = int(SR * 1.6); t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * (1500 + 400 * i) * t + i) * np.exp(-t * (2 + i)) for i in range(6)) * 0.12
        return (x * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * t))).astype(np.float32)
    if kind == 'boom':
        n = int(SR * 2.2); t = np.arange(n) / SR
        return (np.sin(2 * np.pi * (48 - 8 * t) * t) * np.exp(-t * 1.6) * 0.9 + noise_band(n, 40, 400, rng) * np.exp(-t * 3) * 0.6).astype(np.float32)
    if kind == 'riser':
        n = int(SR * (dur or 2.0)); t = np.arange(n) / SR
        x = noise_band(n, 400, 7000, rng) * (t / t[-1]) ** 2.2 * 0.45
        x += np.sin(2 * np.pi * (200 + 700 * (t / t[-1]) ** 2) * t) * (t / t[-1]) ** 2 * 0.15
        return x.astype(np.float32)
    if kind == 'gasp':
        n = int(SR * 0.45); x = noise_band(n, 1200, 5000, rng); return (x * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * 0.3).astype(np.float32)
    if kind == 'step':
        n = int(SR * 0.12); t = np.arange(n) / SR; return (np.sin(2 * np.pi * 90 * t) * np.exp(-t * 40) * 0.5).astype(np.float32)
    if kind == 'rain':
        n = int(SR * (dur or 4.0)); x = noise_band(n, 1500, 9000, rng) * 0.10
        return x
    if kind == 'click':
        n = int(SR * 0.5); t = np.arange(n) / SR
        return (np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 90) * 0.5 + np.sin(2 * np.pi * 420 * t) * np.exp(-t * 30) * 0.5 + noise_band(n, 800, 6000, rng) * np.exp(-t * 120) * 0.3).astype(np.float32)
    if kind == 'creak':
        n = int(SR * 1.3); t = np.arange(n) / SR
        f = 180 + 60 * np.sin(2 * np.pi * 2.2 * t) + 40 * t
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.18 * np.sin(np.pi * t / t[-1]) + noise_band(n, 300, 1800, rng) * 0.12 * np.sin(np.pi * t / t[-1])).astype(np.float32)
    if kind == 'scratch':
        n = int(SR * 0.7); t = np.arange(n) / SR
        return (noise_band(n, 2000, 7000, rng) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t)) ** 2 * np.sin(np.pi * t / t[-1]) * 0.4).astype(np.float32)
    if kind == 'wind':
        n = int(SR * (dur or 4.0)); t = np.arange(n) / SR
        return (noise_band(n, 150, 900, rng) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.35 * t)) * 0.22).astype(np.float32)
    if kind == 'tick':
        n = int(SR * 0.08); t = np.arange(n) / SR
        return (np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 90) * 0.4).astype(np.float32)
    if kind == 'heartbeat':
        n = int(SR * 1.0); t = np.arange(n) / SR
        b = lambda t0: np.where(t > t0, np.sin(2 * np.pi * 55 * (t - t0)) * np.exp(-(t - t0) * 14), 0)
        return ((b(0.0) + 0.7 * b(0.22)) * 0.8).astype(np.float32)
    if kind == 'hum':
        n = int(SR * 4.0); t = np.arange(n) / SR
        seq = [261.6, 329.6, 392.0, 329.6]; x = np.zeros(n)
        for i in range(8):
            f = seq[i % 4] * 0.5; a = int(i * 0.5 * SR); L = min(int(0.62 * SR), n - a)
            if L > 0:
                q = np.arange(L) / SR
                x[a:a + L] += (np.sin(2 * np.pi * f * q + 0.5 * np.sin(2 * np.pi * 5 * q)) + 0.4 * np.sin(2 * np.pi * 2 * f * q)) * np.sin(np.pi * q / q[-1]) ** 0.7 * 0.22
        return x.astype(np.float32)
    if kind == 'pop':
        n = int(SR * 0.16); t = np.arange(n) / SR; return (np.sin(2 * np.pi * (520 + 1400 * t) * t) * np.exp(-t * 28) * 0.45).astype(np.float32)
    if kind == 'ding':
        n = int(SR * 0.9); t = np.arange(n) / SR; return (np.sin(2 * np.pi * 1568 * t) * np.exp(-t * 6) * 0.35).astype(np.float32)
    return np.zeros(int(SR * 0.1), dtype=np.float32)


CH = {
    'bright': [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)],
    'warm':   [(53, 57, 60), (60, 64, 67), (50, 53, 57), (58, 62, 65)],
    'tense':  [(57, 60, 64), (52, 56, 59), (57, 60, 64), (53, 56, 60)],
    'magic':  [(60, 64, 67), (64, 67, 71), (53, 57, 60), (55, 59, 62)],
    'dark':   [(57, 60, 64), (53, 57, 60), (50, 53, 57), (52, 56, 59)],
}


def make_audio(epath, outdir):
    ep = load_ep(epath)
    from kokoro_onnx import Kokoro
    k = Kokoro(f'{MODELS}/kokoro-v1.0.onnx', f'{MODELS}/voices-v1.0.bin')
    t = 0.0; chunks = []; shots = []
    for sh in ep['shots']:
        pause = sh.get('pause', ep.get('pause', 0.22))
        if sh.get('text'):
            who = sh.get('who', 'narrator'); spec = ep['voices'].get(who) or ep['voices']['narrator']
            s = voice_fx(tts_clip(k, sh['text'], spec), spec.get('fx', 'char')); dur = len(s) / SR
        else:
            s = np.zeros(0, dtype=np.float32); dur = float(sh.get('dur', 1.5))
        words = sh['text'].split() if sh.get('text') else []
        wts = [len(re.sub(r'\W', '', w)) + (3 if w[-1] in '.,!?' else 0) + 1 for w in words]
        tot = max(sum(wts), 1); acc = 0; ws = []
        for w, wt in zip(words, wts):
            ws.append(dict(w=w, start=t + dur * acc / tot, end=t + dur * (acc + wt) / tot)); acc += wt
        total_len = max(dur + pause, float(sh.get('min', 0)))
        shots.append(dict(start=t, speech_end=t + dur, end=t + total_len, words=ws))
        pad = np.zeros(int(SR * total_len) - len(s), dtype=np.float32)
        chunks.append(np.concatenate([s, pad])); t += total_len
    end = ep.get('end', {})
    tail = float(end.get('tail', 2.4))
    voice = np.concatenate(chunks + [np.zeros(int(SR * tail), dtype=np.float32)])
    total = len(voice) / SR
    shots[-1]['end'] = total
    json.dump(dict(shots=shots, total=total), open(f'{outdir}/timeline.json', 'w'), indent=1)
    N = len(voice); tt = np.arange(N) / SR
    note = lambda f: 440 * 2 ** ((f - 69) / 12)
    music = np.zeros(N, dtype=np.float32)
    bpm = ep['bpm']; beat = 60 / bpm; bar = beat * 4

    def mood_at(sec):
        m = ep['shots'][0].get('mood', 'bright')
        for sh, ti in zip(ep['shots'], shots):
            if ti['start'] <= sec:
                m = sh.get('mood', m)
        return m

    def chord_at(sec):
        return CH.get(mood_at(sec), CH['bright'])[int(sec / bar) % 4]

    for sec in np.arange(0, total, bar):
        ch = chord_at(sec); n = int(SR * bar * 1.15); a = int(sec * SR); L = min(n, N - a)
        if L <= 0:
            break
        ar = np.arange(L) / SR
        pad = np.zeros(L)
        for m in ch:
            for det in (-0.4, 0.0, 0.4):
                pad += np.sin(2 * np.pi * note(m - 12 + det * 0.05) * ar) * 0.33
        w = np.minimum(ar / 0.9, 1) * np.minimum((L / SR - ar) / 0.9, 1)
        music[a:a + L] += (pad * w * 0.12).astype(np.float32)
        bn = int(SR * bar); b = np.sin(2 * np.pi * note(ch[0] - 24) * (np.arange(min(bn, N - a)) / SR)) * 0.25
        music[a:a + len(b)] += (b * np.minimum(np.arange(len(b)) / (0.4 * SR), 1) * np.exp(-np.arange(len(b)) / SR * 0.5)).astype(np.float32)
    ambient = ep.get('music') == 'ambient'
    if ambient:
        # cinematic dark bed that is audible on phone speakers: mid-register pad, slow swells, glass tones, heartbeat pulse
        for sec in np.arange(0, total, bar * 2):
            ch = chord_at(sec); a = int(sec * SR); L = min(int(SR * bar * 2.4), N - a)
            if L <= 0:
                break
            ar = np.arange(L) / SR
            lfo = 0.8 + 0.2 * np.sin(2 * np.pi * 0.17 * ar + sec)
            pad = np.zeros(L)
            for m in (ch[0], ch[1], ch[2], ch[0] + 12, ch[1] + 12):
                f0 = note(m)
                for det in (-0.6, 0.0, 0.6):
                    fd = f0 * 2 ** (det / 1200 * 8)
                    pad += (np.sin(2 * np.pi * fd * ar) + 0.5 * np.sin(2 * np.pi * 2 * fd * ar) + 0.25 * np.sin(2 * np.pi * 3 * fd * ar)) * 0.06
            pad += np.sin(2 * np.pi * note(ch[0] - 12) * ar) * 0.14      # low body
            w = np.minimum(ar / 2.2, 1) * np.minimum((L / SR - ar) / 2.2, 1)
            music[a:a + L] += (pad * lfo * w * 0.9).astype(np.float32)
        for sec in np.arange(0, total - 1.0, bar):          # soft heartbeat pulse every bar
            hb = sfx('heartbeat'); a = int(sec * SR); L = min(len(hb), N - a)
            music[a:a + L] += hb[:L] * 0.16
        for sec in np.arange(bar * 1.5, total - 1.0, bar * 2):   # high glass tone
            ch = chord_at(sec); n = int(SR * 2.4); ar = np.arange(n) / SR; a = int(sec * SR); L = min(n, N - a)
            if L > 0:
                g = (np.sin(2 * np.pi * note(ch[2] + 24) * ar) + 0.3 * np.sin(2 * np.pi * note(ch[2] + 31) * ar)) * np.exp(-ar * 1.6) * 0.13
                music[a:a + L] += g[:L].astype(np.float32)
    step = beat / 2
    for i in range(int(total / step) + 2):
        if ambient:
            break
        st = i * step
        if st >= total - 0.3:
            break
        if mood_at(st) in ('tense', 'dark') and i % 2:
            continue
        ch = chord_at(st); m = ch[[0, 1, 2, 1, 2, 1][i % 6]] + 12
        n = int(SR * 0.9); ar = np.arange(n) / SR; f = note(m)
        x = (np.sin(2 * np.pi * f * ar) * np.exp(-ar * 4.5) * 0.5 + np.sin(2 * np.pi * f * 2 * ar) * np.exp(-ar * 7) * 0.12)
        a = int(st * SR); L = min(n, N - a)
        if L > 0:
            music[a:a + L] += (x[:L] * 0.30).astype(np.float32)
    fade = np.minimum(np.minimum(tt / 0.8, 1), np.minimum((total - tt) / 1.6, 1))
    music = music * fade; mx = np.max(np.abs(music)); music = music / mx * 0.22 if mx > 0 else music
    sf = np.zeros(N, dtype=np.float32)
    # sfx events: shot['sfx'] = [{"kind": "whoosh", "at": 0.2}] (seconds from shot start)
    def put(kind, ts, gain=1.0, dur=None):
        s_ = sfx(kind, dur) * gain; a = int(ts * SR)
        if a < 0 or a >= N:
            return
        L = min(len(s_), N - a); sf[a:a + L] += s_[:L]
    if ep.get('hook'):
        put('hit', 0.02, 0.9)
    for sh, ti in zip(ep['shots'], shots):
        if ti['start'] > 0.5 and not any(e['kind'] == 'whoosh' for e in sh.get('sfx', [])):
            put('whoosh', max(0.0, ti['start'] - 0.12), 0.30)
        hl = {re.sub(r'\W', '', h).lower() for h in sh.get('hl', [])}
        for w in ti['words']:
            if re.sub(r'\W', '', w['w']).lower() in hl:
                put('pop', w['start'], 0.55)
    for sh, ti in zip(ep['shots'], shots):
        for e in sh.get('sfx', []):
            put(e['kind'], ti['start'] + e.get('at', 0.0), e.get('gain', 1.0), e.get('dur'))
        if sh.get('rain'):
            put('rain', ti['start'], 1.0, ti['end'] - ti['start'] + 0.2)
        if sh.get('riser'):
            d = float(sh['riser']) if not isinstance(sh['riser'], bool) else 2.0
            put('riser', max(0.0, ti['speech_end'] - d), 1.0, d)
        if sh.get('walk'):
            for q in np.arange(0.2, ti['end'] - ti['start'] - 0.1, 0.38):
                put('step', ti['start'] + q, 0.7)
    put('hit', total - tail - 0.05, 1.0) if end.get('hit', True) and end else None
    # cinematic pulse under tense / magic parts, then duck the music under the voice
    for sec in np.arange(0, total - 1.0, bar):
        if mood_at(sec) in ('magic', 'tense', 'dark'):
            hb = sfx('boom'); a = int(sec * SR); L = min(len(hb), N - a, int(SR * 1.2)); music[a:a + L] += hb[:L] * 0.10
    from scipy.signal import butter, filtfilt
    env = np.abs(voice); b, a_ = butter(2, 6 / (SR / 2)); env = filtfilt(b, a_, env)
    duck = 1.0 - (0.42 if ambient else 0.62) * np.clip(env / 0.07, 0, 1)
    music = music * (2.1 if ambient else 1.5) * duck.astype(np.float32)
    mix = voice * 0.97 + music + sf * 0.9
    import scipy.io.wavfile as _wf; _wf.write(f'{outdir}/music_stem.wav', SR, (np.clip(music, -1, 1) * 32767).astype(np.int16))
    mix = 0.89 * np.tanh(1.05 * mix / 0.89)   # loudness lift + soft limiter, peak below -1 dBFS
    import scipy.io.wavfile as wf
    wf.write(f'{outdir}/mix.wav', SR, (mix * 32767).astype(np.int16))
    return total


# ------------------------------------------------------------------ staging
STATIC = {}


GI_DIR = os.path.join(HERE, 'out', '_gi')


def static_class(tod):
    """Which static build to use: 'night' builds have lit windows and lamps (night, blue hour and, in v2, dusk)."""
    if cw.V2:
        return 'night' if tod in ('night', 'bluehour', 'dusk') else 'day'
    return 'night' if tod == 'night' else 'day'


def resolve_ltod(ep, setname, tod):
    ltod = cs.SET_LIGHT.get(setname) or tod
    if cw.V2 and ltod == 'dusk' and not ep.get('warm_dusk'):
        ltod = 'bluehour'                      # look v2: evening scenes get cool blue-hour light with warm practicals
    return ltod


def get_static(setname, tod):
    key = (setname, tod, cw.V2)
    if key not in STATIC:
        cw.BUILD_TOD = tod
        if setname == 'hall':
            st = cw.build_hall(tod)
        elif setname in cs.SETS:
            st = cs.SETS[setname](tod)
        else:
            st = cw.build_town(tod)
        if cw.V2:
            bake_gi_cached(st, f'{setname}_{tod}')
        STATIC[key] = st
    return STATIC[key]


def bake_gi_cached(st, name):
    """Ray-baked ambient occlusion and colour bounce for a static set (about 10-20 s), cached on disk for the worker processes."""
    os.makedirs(GI_DIR, exist_ok=True)
    f = os.path.join(GI_DIR, name + '.npz')
    if os.path.exists(f):
        try:
            z = np.load(f)
            if len(z['OU']) == len(st.Q):
                st.GI = dict(OU=z['OU'], OH=z['OH'], BG=z['BG'], BC=z['BC']); return
        except Exception:
            pass
    gimod.bake(st)
    if st.GI is not None:
        try:
            tmp = f + f'.{os.getpid()}.tmp.npz'
            np.savez(tmp, **st.GI); os.replace(tmp, f)
        except Exception:
            pass


class Show:
    """Resolved timeline: per-shot actor states (with persistence) and camera keyframes."""

    def __init__(self, ep, tl):
        self.ep = ep; self.tl = tl
        self.shots = []
        state = {}
        prev_set = None
        for sh, ti in zip(ep['shots'], tl['shots']):
            setname = sh.get('set', prev_set or 'town')
            if setname != prev_set:
                state = {}
            prev_set = setname
            if sh.get('clear'):
                state = {}
            acts = {k: dict(v) for k, v in state.items()}
            for a in sh.get('actors', []):
                cur = acts.get(a['c'], dict(c=a['c'], pos=[0, 0], yaw=180, anim='idle', emo='smile', tag=None, glow=None, scale=1.0))
                if 'to' not in a and 'pos' in a:
                    cur.pop('to', None)
                if 'yaw' in a and 'toward' not in a:
                    cur.pop('toward', None)
                cur.update({k: v for k, v in a.items()})
                if a.get('hide'):
                    cur['hide'] = True
                else:
                    cur.pop('hide', None) if 'hide' not in a else None
                acts[a['c']] = cur
            tod = sh.get('time', self.shots[-1]['tod'] if self.shots else 'day')
            rec = dict(sh=sh, ti=ti, set=setname, tod=tod, acts=acts)
            self.shots.append(rec)
            # persisted state for next shot: final positions
            state = {}
            for k, v in acts.items():
                v2 = dict(v)
                if 'to' in v2:
                    v2['pos'] = v2.pop('to')
                v2.pop('anim_once', None)
                state[k] = v2
        for r in self.shots:
            r['cam'] = self.resolve_cam(r)
        self.crowd = cc.CrowdPlan(self) if cw.V2 else None

    def actor_pos(self, a, u):
        p0 = a.get('pos', [0, 0]); p1 = a.get('to', p0)
        k = smooth(u)
        return (lerp(p0[0], p1[0], k), lerp(p0[1], p1[1], k))

    def actor_yaw(self, a, u, cam_eye=None):
        y = a.get('yaw', 180)
        if y == 'cam' and cam_eye is not None:
            px, pz = self.actor_pos(a, u); return math.atan2(cam_eye[0] - px, cam_eye[2] - pz)
        if isinstance(y, str) and y.startswith('to:'):
            tgt = y[3:]
            return None
        if 'to' in a and 'yaw' not in a:
            p0 = a['pos']; p1 = a['to']; return math.atan2(p1[0] - p0[0], p1[1] - p0[1])
        return math.radians(float(y)) if not isinstance(y, str) else math.radians(180)

    def resolve_yaws(self, r):
        # resolve 'toward' targets
        for k, a in r['acts'].items():
            tw = a.get('toward')
            if tw:
                if isinstance(tw, str) and tw in r['acts']:
                    t = r['acts'][tw]; tx, tz = t.get('pos', [0, 0])
                else:
                    tx, tz = tw
                px, pz = a.get('pos', [0, 0])
                a['yaw'] = math.degrees(math.atan2(tx - px, tz - pz))

    def crane_cam(self, r, c, cx, cz, yaw, side, dist, ty):
        """Jib-arm move: the camera rides an arc around the subject while rising (dir 'up') or sinking (dir 'down'),
        the arm lengthens, the lens widens a little. Keys: dir, sweep (deg), dist, h0/h1 (elevation deg), fov0/fov1."""
        up = c.get('dir', 'up') != 'down'
        sweep = math.radians(c.get('sweep', 42)); dd_ = c.get('dist', max(9.0, dist)); R0 = dd_ * 0.82; R1 = dd_ * 1.7
        el0, el1 = math.radians(c.get('h0', 6)), math.radians(c.get('h1', 44))
        f0, f1 = c.get('fov0', 46), c.get('fov1', 54)
        outdoor = r['set'] in ('town', 'plaza')
        pts = []
        n = 9
        for j in range(n):
            t = j / (n - 1); e = smooth(t)
            if not up:
                e = 1 - e
            el = lerp(el0, el1, e); R = lerp(R0, R1, e); az = yaw + side + lerp(-sweep / 2, sweep / 2, t if up else 1 - t)
            hd = R * math.cos(el)
            eye = [cx + math.sin(az) * hd, max(0.9, 0.9 + R * math.sin(el)), cz + math.cos(az) * hd]
            if outdoor:
                eye[0] = max(-10.5, min(10.5, eye[0]))
            tgt = [cx, lerp(3.0, 2.3, e) + (ty - 3.2) * 0.3, cz]
            pts.append(dict(eye=eye, tgt=tgt, fov=lerp(f0, f1, e)))
        return dict(path=pts, a=pts[0], b=pts[-1], shake=c.get('shake'))

    def resolve_cam(self, r):
        sh = r['sh']; self.resolve_yaws(r)
        c = sh.get('cam', {'shot': 'medium'})
        if 'a' in c:       # explicit keyframes
            return dict(a=c['a'], b=c.get('b', c['a']), shake=c.get('shake'))
        shot = c.get('shot', 'medium'); on = c.get('on') or sh.get('who')
        if isinstance(on, str):
            on = [on]
        on = [x for x in (on or []) if x in r['acts']]
        if not on:
            on = list(r['acts'].keys())[:1]
        pts = []
        for k in on:
            a = r['acts'][k]; x, z = a.get('pos', [0, 0]); pts.append((x, z, math.radians(float(a.get('yaw', 180))) if not isinstance(a.get('yaw', 180), str) else math.pi))
        cx = sum(p[0] for p in pts) / len(pts) if pts else 0.0
        cz = sum(p[1] for p in pts) / len(pts) if pts else 0.0
        yaw = pts[0][2] if pts else math.pi
        side = math.radians(c.get('side', 0))
        if 'az' in c:
            yaw = math.radians(c['az']) - 0.0
        spread = 0.0
        if len(pts) > 1:
            spread = max(math.hypot(p[0] - cx, p[1] - cz) for p in pts)
        P = {'close': (6.4, 3.2, 2.7, 46), 'medium': (9.5, 3.6, 2.6, 52), 'wide': (17.0, 5.5, 3.0, 54), 'low': (8.0, 1.3, 3.4, 54),
             'full': (11.0, 4.0, 2.4, 54), 'high': (12.0, 9.5, 1.5, 54), 'ots': (5.2, 3.8, 3.0, 50)}.get(shot, (8.0, 3.6, 2.6, 52))
        dist, ey, ty, fov = P
        if len(pts) > 1:
            dist = max(dist, (2 * spread + 3.0) / 0.52)
        if shot == 'crane':
            return self.crane_cam(r, c, cx, cz, yaw, side, dist, ty)
        if shot in ('aerial', 'drone'):
            x0 = c.get('x', 0)
            if shot == 'aerial':
                ev = dict(eye=[x0, c.get('h', 46), c.get('z', -26)], tgt=[0, 2, 36], fov=58)
                ev2 = dict(eye=[x0, c.get('h', 46) - 14, c.get('z', -26) + 20], tgt=[0, 4, 44], fov=58)
            else:
                ev = dict(eye=[x0 - 14, 16, -10], tgt=[x0, 5, 30], fov=60)
                ev2 = dict(eye=[x0 + 14, 14, 0], tgt=[x0, 5, 34], fov=60)
            return dict(a=ev, b=ev2, shake=c.get('shake'))
        if shot == 'establish':
            ev = dict(eye=[c.get('x', 0), c.get('h', 13), c.get('z', -26)], tgt=[0, 7, 40], fov=58)
            ev2 = dict(eye=[c.get('x', 0), c.get('h', 13) - 3, c.get('z', -26) + 14], tgt=[0, 6, 40], fov=58)
            return dict(a=ev, b=ev2, shake=c.get('shake'))
        mv = c.get('move', 'push')
        f0, f1 = {'push': (1.18, 0.95), 'pull': (0.92, 1.18), 'static': (1, 1), 'orbit': (1.0, 1.0), 'pan': (1.0, 1.0), 'rise': (1.0, 1.0)}.get(mv, (1.1, 0.95))
        ang0 = side; ang1 = side
        if mv == 'orbit':
            ang0 = side - math.radians(14); ang1 = side + math.radians(14)
        lat0 = lat1 = 0.0
        if mv == 'pan':
            lat0, lat1 = -1.5, 1.5
        h0 = h1 = ey
        if mv == 'rise':
            h0, h1 = ey - 1.2, ey + 1.0
        ts = []
        for (d, ang, lat, hh) in ((dist * f0, ang0, lat0, h0), (dist * f1, ang1, lat1, h1)):
            ax, az = math.sin(yaw + ang), math.cos(yaw + ang)
            eye = [cx + ax * d + lat * az, hh, cz + az * d - lat * ax]
            tgt = [cx + lat * az * 0.6, ty, cz - lat * ax * 0.6]
            if shot == 'ots' and len(pts) > 1:
                tgt = [pts[1][0], ty, pts[1][1]]
            ts.append(dict(eye=eye, tgt=tgt, fov=fov))
        return dict(a=ts[0], b=ts[1], shake=c.get('shake'))


# ------------------------------------------------------------------ frame
_VIG = None


def vignette(ctx, a=0.35):
    global _VIG
    if _VIG is None:
        g = cairo.RadialGradient(W / 2, H / 2, H * 0.28, W / 2, H / 2, H * 0.72)
        g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 1)
        _VIG = g
    ctx.set_source(_VIG); ctx.paint_with_alpha(a)


def glow_sprite(ctx, x, y, r, col, a=0.8):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, col[0], col[1], col[2], a); g.add_color_stop_rgba(0.35, col[0], col[1], col[2], a * 0.35); g.add_color_stop_rgba(1, col[0], col[1], col[2], 0)
    ctx.save(); ctx.set_operator(cairo.OPERATOR_ADD); ctx.set_source(g); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill(); ctx.restore()


def draw_rain(ctx, t, amt=1.0):
    rs = np.random.RandomState(11)
    n = int(170 * amt)
    xs = rs.uniform(-100, W + 100, n); ys = rs.uniform(0, H, n); sp = rs.uniform(1400, 2300, n); ln = rs.uniform(40, 110, n)
    ctx.set_line_width(2.4); ctx.set_source_rgba(0.85, 0.92, 1.0, 0.38)
    for x, y0, v, l in zip(xs, ys, sp, ln):
        y = (y0 + v * t) % (H + 200) - 100; x2 = x - 0.18 * ((y0 + v * t) % (H + 200))
        ctx.move_to(x2, y); ctx.line_to(x2 - l * 0.18, y + l); ctx.stroke()
    ctx.set_source_rgba(0.1, 0.16, 0.25, 0.10 * amt); ctx.rectangle(0, 0, W, H); ctx.fill()


def draw_sparkles(ctx, cam, t, center, spread, n=26, col=(1, 0.95, 0.6)):
    rs = np.random.RandomState(5)
    for i in range(n):
        off = rs.uniform(-1, 1, 3) * np.array([spread, spread * 0.8, spread])
        ph = rs.uniform(0, 6.28)
        p = np.array(center) + off + np.array([0, 0.25 * math.sin(t * 1.5 + ph), 0])
        sx, sy, z = cam.project(p)
        a = 0.5 + 0.5 * math.sin(t * 4 + ph)
        star4(ctx, float(sx[0]), float(sy[0]), float(cam.focal * 0.12 / z[0]) * (0.5 + a), col, a)


def draw_drops(ctx, cam, t, center, radius, n=70, col=(0.8, 0.9, 1.0)):
    rs = np.random.RandomState(9)
    for i in range(n):
        v = norm(rs.randn(3)) * radius * rs.uniform(0.6, 1.0)
        p = np.array(center) + v
        sx, sy, z = cam.project(p)
        r = float(cam.focal * 0.06 / z[0])
        glow_sprite(ctx, float(sx[0]), float(sy[0]), r * 2.6, col, 0.5)
        circle(ctx, float(sx[0]), float(sy[0]), r, (0.9, 0.96, 1.0), 0.9)


def draw_orb(ctx, cam, a, b, u, col=(1.0, 0.8, 0.3), size=0.9):
    k = smooth(u)
    p = np.array(a) * (1 - k) + np.array(b) * k
    for j in range(8):
        kk = max(0.0, k - j * 0.025)
        pp = np.array(a) * (1 - kk) + np.array(b) * kk
        sx, sy, z = cam.project(pp)
        glow_sprite(ctx, float(sx[0]), float(sy[0]), float(cam.focal * size * 1.6 / z[0]) * (1 - j * 0.09), col, 0.35)
    sx, sy, z = cam.project(p)
    r = float(cam.focal * size * 0.5 / z[0])
    glow_sprite(ctx, float(sx[0]), float(sy[0]), r * 3.2, col, 0.9)
    circle(ctx, float(sx[0]), float(sy[0]), r, (1, 1, 0.9), 1.0)


def _cr(p0, p1, p2, p3, t):
    return [0.5 * ((2 * p1[i]) + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t * t + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t ** 3) for i in range(len(p1))]


def keyframe(c, u):
    if c.get('path'):
        pts = c['path']; n = len(pts) - 1
        f = clamp(u) * n; j = min(int(f), n - 1); t = f - j
        g = lambda k_, key: pts[max(0, min(n, k_))][key]
        eye = _cr(g(j - 1, 'eye'), g(j, 'eye'), g(j + 1, 'eye'), g(j + 2, 'eye'), t)
        tgt = _cr(g(j - 1, 'tgt'), g(j, 'tgt'), g(j + 1, 'tgt'), g(j + 2, 'tgt'), t)
        fov = lerp(pts[j]['fov'], pts[j + 1]['fov'], t)
        return eye, tgt, fov
    k = smooth(u)
    a, b = c['a'], c['b']
    eye = [lerp(a['eye'][i], b['eye'][i], k) for i in range(3)]
    tgt = [lerp(a['tgt'][i], b['tgt'][i], k) for i in range(3)]
    fov = lerp(a.get('fov', 52), b.get('fov', 52), k)
    return eye, tgt, fov


def split_caption_chunks(words, hl):
    chunks = []; cur = []
    for w in words:
        cur.append(w)
        end_punct = w['w'][-1] in '.!?,;:'
        if len(cur) >= 4 or (end_punct and len(cur) >= 2) or (len(cur) >= 3 and sum(len(x['w']) for x in cur) > 14):
            chunks.append(cur); cur = []
    if cur:
        if chunks and len(cur) == 1 and len(chunks[-1]) < 4:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks


def draw_caption(ctx, chunk, t, hl):
    words = [re.sub(r'[,.!?;:"]', '', w['w']).upper() for w in chunk]
    start = chunk[0]['start']
    size = 112
    while (sum(twidth(ctx, w, size) for w in words) + size * 0.3 * (len(words) - 1)) > W - 120 and size > 60:
        size -= 4
    sc = 0.78 + 0.22 * pop((t - start) / 0.12) if t - start < 0.12 else 1.0
    ctx.save(); ctx.translate(W / 2, 1380); ctx.scale(sc, sc)
    total = sum(twidth(ctx, w, size) for w in words) + size * 0.3 * (len(words) - 1); x = -total / 2
    for w, raw in zip(words, chunk):
        lw = twidth(ctx, w, size)
        hot = w.lower() in hl
        text(ctx, w, x + lw / 2, 0, size, (1.0, 0.86, 0.1) if hot else (1, 1, 1), stroke=(0.02, 0.02, 0.05), sw=size * 0.2)
        x += lw + size * 0.3
    ctx.restore()


def draw_hook(ctx, hk, t):
    if not hk or t > hk.get('secs', 2.6):
        return
    k = pop(t / 0.15) if t < 0.15 else 1.0
    a = clamp((hk['secs'] - t) / 0.3)
    lines = hk['text'].upper().split('|')
    hl = {x.upper() for x in hk.get('hl', [])}
    y = 330
    ctx.save(); ctx.translate(W / 2, y); ctx.scale(k, k)
    for ln in lines:
        words = ln.split(); size = 104
        while (sum(twidth(ctx, w, size) for w in words) + size * 0.3 * (len(words) - 1)) > W - 100 and size > 56:
            size -= 4
        total = sum(twidth(ctx, w, size) for w in words) + size * 0.3 * (len(words) - 1); x = -total / 2
        for w in words:
            lw = twidth(ctx, w, size)
            text(ctx, w, x + lw / 2, 0, size, (1.0, 0.86, 0.1) if w.strip(',.!?') in hl else (1, 1, 1), stroke=(0.02, 0.02, 0.05), sw=size * 0.2, a=a)
            x += lw + size * 0.3
        ctx.translate(0, size * 1.15)
    ctx.restore()



# ------------------------------------------------------------------ eyeline (look v2)
def _seed(name):
    return (zlib.crc32(name.encode()) % 1000) / 37.0


def _head_pt(show, r, k, u):
    a = r['acts'][k]; p = show.actor_pos(a, u)
    sc = a.get('scale', 1.0) * show.ep['cast'].get(k, {}).get('scale', 1.0)
    return np.array([p[0], 3.05 * sc, p[1]])


def gaze_target(show, r, k, u, eye):
    """World point an actor looks at: explicit "look" key, else the talker (listeners) or the nearest listener (talker)."""
    a = r['acts'][k]; sh = r['sh']
    acts = {kk: v for kk, v in r['acts'].items() if not v.get('hide')}
    lk = a.get('look')
    if lk is not None:
        if lk == 'cam':
            return np.array(eye, dtype=float)
        if isinstance(lk, str) and lk in acts and lk != k:
            return _head_pt(show, r, lk, u)
        if isinstance(lk, (list, tuple)):
            return np.array([lk[0], 2.6, lk[1]]) if len(lk) == 2 else np.array(lk, dtype=float)
    me = _head_pt(show, r, k, u)
    others = [kk for kk in acts if kk != k]
    near = min(others, key=lambda kk: np.linalg.norm(_head_pt(show, r, kk, u) - me)) if others else None
    talker = sh.get('who') if sh.get('text') else None
    if talker == k:
        if near is None or u > 0.86 and a.get('address') == 'cam':
            return np.array(eye, dtype=float)
        return _head_pt(show, r, near, u)
    if talker in acts:
        return _head_pt(show, r, talker, u)
    if near is not None and np.linalg.norm(_head_pt(show, r, near, u) - me) < 11:
        return _head_pt(show, r, near, u)
    return np.array(eye, dtype=float)


def _angles(hp, tgt, yaw):
    v = tgt - hp
    c, sn = math.cos(yaw), math.sin(yaw)
    lx = v[0] * c - v[2] * sn; lz = v[0] * sn + v[2] * c
    yr = math.atan2(lx, lz); pitch = math.atan2(v[1], math.hypot(lx, lz))
    return max(-2.2, min(2.2, yr)), pitch


def gaze_state(show, idx, k, u, T, yaw, eye, talking, emo):
    """(gx, gy, head_yaw, head_pitch) for actor k: head leads, eyes finish the turn, plus micro-saccades and glances."""
    r = show.shots[idx]
    hp = _head_pt(show, r, k, u)
    tgt = gaze_target(show, r, k, u, eye)
    yr, pitch = _angles(hp, tgt, yaw)
    sd = _seed(k)
    # saccades: a new small offset every ~0.9 s, eased over 0.15 s
    n = math.floor(T / 0.9 + sd); ph = (T / 0.9 + sd) - n
    rr = lambda m: (math.sin(m * 12.9898 + sd * 78.233) * 43758.5453) % 1.0
    e = smooth(clamp(ph / 0.17))
    ox = lerp(rr(n - 1), rr(n), e) - 0.5; oy = lerp(rr(n + 77), rr(n + 78), e) - 0.5
    if emo in ('sad', 'worry') and talking < 0.05:                 # look down / aside when upset and not speaking
        yr += 0.35 * (1 if sd % 2 < 1 else -1); pitch -= 0.35
    hy = max(-0.6, min(0.6, yr * 0.5)); hpch = max(-0.4, min(0.35, -pitch * 0.5))
    gx = (yr - hy) / 0.55 + ox * 0.28; gy = (pitch * 0.5) / 0.3 + oy * 0.22
    hpch += 0.05 * math.sin(T * 7.0 + sd) * talking                # a little nod while speaking
    return max(-1, min(1, gx)), max(-1, min(1, gy)), hy, hpch


# ------------------------------------------------------------------ look v2 extras: contact shadows, light pools, glows, grade
def _ground_poly(cam, x, z, rx, rz, n=16, y=0.03):
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    P = np.stack([x + rx * np.cos(ang), np.full(n, y), z + rz * np.sin(ang)], 1)
    if ((P - cam.eye) @ cam.f).min() < 0.5:
        return None
    sx, sy, _ = cam.project(P)
    return sx, sy


def draw_ground_decals(ctx, cam, static, shadow_pts, crowd_marks, ltod, T):
    """Soft contact shadows under cast and crowd, and warm light pools under lamps and shop windows after dark."""
    for (x, z, sc) in shadow_pts:
        pl = _ground_poly(cam, x, z, 1.25 * sc, 1.05 * sc)
        if pl is None:
            continue
        sx, sy = pl; cx_, cy_ = float(sx.mean()), float(sy.mean()); rad = float(max(sx.max() - sx.min(), sy.max() - sy.min())) / 2
        g = cairo.RadialGradient(cx_, cy_, 0, cx_, cy_, max(rad, 2.0))
        g.add_color_stop_rgba(0, 0, 0, 0.05, 0.46); g.add_color_stop_rgba(0.6, 0, 0, 0.05, 0.26); g.add_color_stop_rgba(1, 0, 0, 0.05, 0.0)
        ctx.move_to(sx[0], sy[0])
        for j in range(1, len(sx)):
            ctx.line_to(sx[j], sy[j])
        ctx.close_path(); ctx.set_source(g); ctx.fill()
    for (x, z, sc) in crowd_marks:
        pl = _ground_poly(cam, x, z, 0.9, 0.75, n=10)
        if pl is None:
            continue
        sx, sy = pl; cx_, cy_ = float(sx.mean()), float(sy.mean()); rad = float(max(sx.max() - sx.min(), sy.max() - sy.min())) / 2
        g = cairo.RadialGradient(cx_, cy_, 0, cx_, cy_, max(rad, 2.0))
        g.add_color_stop_rgba(0, 0, 0, 0.05, 0.34); g.add_color_stop_rgba(1, 0, 0, 0.05, 0.0)
        ctx.move_to(sx[0], sy[0])
        for j in range(1, len(sx)):
            ctx.line_to(sx[j], sy[j])
        ctx.close_path(); ctx.set_source(g); ctx.fill()
    if ltod in ('night', 'bluehour', 'dusk'):
        a_ = 0.30 if ltod == 'bluehour' else 0.36
        ctx.save(); ctx.set_operator(cairo.OPERATOR_ADD)
        for e in static.emit:
            if not e['pool']:
                continue
            x, y, z = e['pos']
            pl = _ground_poly(cam, x, z, e['r'], e['r'] * 0.9, n=18, y=0.04)
            if pl is None:
                continue
            sx, sy = pl
            if sx.max() < -50 or sx.min() > W + 50 or sy.max() < -50 or sy.min() > H + 50:
                continue
            cx_, cy_ = float(sx.mean()), float(sy.mean()); rad = float(max(sx.max() - sx.min(), sy.max() - sy.min())) / 2
            col = e['col']
            g = cairo.RadialGradient(cx_, cy_, 0, cx_, cy_, max(rad, 2.0))
            g.add_color_stop_rgba(0, col[0], col[1], col[2], a_); g.add_color_stop_rgba(0.5, col[0], col[1], col[2], a_ * 0.42); g.add_color_stop_rgba(1, col[0], col[1], col[2], 0)
            ctx.move_to(sx[0], sy[0])
            for j in range(1, len(sx)):
                ctx.line_to(sx[j], sy[j])
            ctx.close_path(); ctx.set_source(g); ctx.fill()
        ctx.restore()


def draw_emitter_glows(ctx, cam, static, ltod, T):
    if ltod not in ('night', 'bluehour', 'dusk') or not static.emit:
        return
    k = 0.55 if ltod == 'bluehour' else 0.7
    for e in static.emit:
        d = np.array(e['pos']) - cam.eye
        z = float(d @ cam.f)
        if z < 1.5 or z > 110:
            continue
        sx, sy, _ = cam.project(np.array(e['pos']))
        x, y = float(sx[0]), float(sy[0])
        if x < -200 or x > W + 200 or y < -200 or y > H + 200:
            continue
        r = float(cam.focal * e['r'] * (0.55 if e['kind'] == 'window' else 0.7) / z)
        flick = 1.0 + (0.04 * math.sin(T * 9 + e['pos'][0]) if e['kind'] == 'lamp' else 0.0)
        glow_sprite(ctx, x, y, r, e['col'], (0.30 if e['kind'] == 'window' else 0.42) * k * flick)


def grade(ctx, ltod):
    """Cheap colour grade with blend modes: cool shadows / warm horizon at blue hour, a touch of contrast elsewhere."""
    ctx.save()
    if ltod == 'bluehour':
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgba(0, 0.30, 0.40, 1.0, 0.34); g.add_color_stop_rgba(0.55, 0.55, 0.55, 0.85, 0.10); g.add_color_stop_rgba(1, 1.0, 0.62, 0.42, 0.22)
        ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT); ctx.set_source(g); ctx.paint()
    elif ltod == 'night':
        ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT); ctx.set_source_rgba(0.35, 0.45, 1.0, 0.22); ctx.paint()
    else:
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgba(0, 0.9, 0.95, 1.0, 0.10); g.add_color_stop_rgba(1, 1.0, 0.9, 0.75, 0.12)
        ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT); ctx.set_source(g); ctx.paint()
    ctx.restore()


def draw_frame(ctx, T, show, cache):
    ep = show.ep; tl = show.tl
    n = len(show.shots)
    idx = 0
    for i, r in enumerate(show.shots):
        if r['ti']['start'] <= T:
            idx = i
    r = show.shots[idx]; ti = r['ti']; sh = r['sh']
    dur = max(ti['end'] - ti['start'], 0.01)
    lt = T - ti['start']; u = clamp(lt / dur)
    tod = r['tod']
    eye, tgt, fov = keyframe(r['cam'], u)
    shk = (r['cam'].get('shake') or sh.get('shake'))
    if shk:
        at = shk.get('at', 0.0) if isinstance(shk, dict) else 0.0
        amp = (shk.get('amp', 0.3) if isinstance(shk, dict) else 0.3)
        q = lt - at
        if q > 0:
            dec = math.exp(-q * 5.0) * amp
            eye = [eye[0] + dec * math.sin(q * 61), eye[1] + dec * math.cos(q * 47), eye[2]]
            tgt = [tgt[0] + dec * math.sin(q * 53), tgt[1] + dec * math.cos(q * 71), tgt[2]]
    # end-card slow push on the last shot
    cam = Camera(eye, tgt, fov)
    ltod = resolve_ltod(ep, r['set'], tod)
    light = cw.make_light(ltod)
    cw.draw_sky(ctx, cam, ltod, T)
    static = get_static(r['set'], static_class(ltod if r['set'] not in cs.INDOOR else tod))
    soups = [static]; fxp = []; shadow_pts = []
    talker = sh.get('who') if sh.get('text') else None
    speaking = bool(sh.get('text')) and T < ti['speech_end']
    for k, a in r['acts'].items():
        if a.get('hide'):
            continue
        look = ep['cast'].get(a['c'], {})
        pos = show.actor_pos(a, u)
        yaw = show.actor_yaw(a, u, eye)
        if yaw is None:
            yaw = math.pi
        if a.get('yaw') == 'cam':
            yaw = math.atan2(eye[0] - pos[0], eye[2] - pos[1])
        anim = a.get('anim', 'idle')
        if 'to' in a and 'anim' not in a:
            anim = 'walk'
        talking = 0.0
        if speaking and talker == a['c']:
            talking = 0.5 + 0.5 * math.sin(T * 15 + hash(a['c']) % 7)
            talking = max(0.0, talking)
        tag = to_rgb(a.get('tag'))
        if a.get('tag_to') and lt > a.get('tag_at', 0.5) * dur:
            tag = to_rgb(a['tag_to'])
        emo = a.get('emo', 'smile')
        if a.get('emo_to') and lt > a.get('emo_at', 0.5) * dur:
            emo = a['emo_to']
        glw = a.get('glow')
        if glw and a.get('glow_at') is not None and lt < a['glow_at'] * dur:
            glw = None
        gz = (0.0, 0.0); hd = (0.0, 0.0)
        if cw.V2:
            g0 = gaze_state(show, idx, k, u, T, yaw, eye, talking, emo)
            if lt < 0.22 and idx > 0 and show.shots[idx - 1]['set'] == r['set'] and k in show.shots[idx - 1]['acts'] and not show.shots[idx - 1]['acts'][k].get('hide'):
                g1 = gaze_state(show, idx - 1, k, 1.0, T, yaw, eye, 0.0, emo)
                e_ = smooth(clamp(lt / 0.22)); g0 = tuple(lerp(g1[i], g0[i], e_) for i in range(4))
            gz = (g0[0], g0[1]); hd = (g0[2], g0[3])
        sp, fxs = cw.build_actor(look, pos, yaw, anim, T, talking, emo, tag, glw, scale=a.get('scale', 1.0), blink_seed=_seed(a['c']) / 3.0,
                                 sink=a.get('sink', 0.0), opts=dict(hold=a.get('hold'), tally=a.get('tally')), gaze=gz, head=hd)
        soups.append(sp); fxp.extend(fxs)
        shadow_pts.append((pos[0], pos[1], a.get('scale', 1.0) * look.get('scale', 1.0)))
    for pp in sh.get('props', []):
        soups.append(cs.build_prop(pp, T))
    if cw.V2:
        crowd_marks = []
        if show.crowd is not None:
            csoup, crowd_marks = show.crowd.soup_at(T, cam)
            soups.append(csoup)
        hook = lambda c_, cam_: draw_ground_decals(c_, cam_, static, shadow_pts, crowd_marks, ltod, T)
        draw_soups_v2(ctx, cam, light, soups, cfg=dict(bevel=True, gloss=True), hook=hook)
        draw_emitter_glows(ctx, cam, static, ltod, T)
    else:
        draw_soups(ctx, cam, light, soups)
    for (pos, col, rad) in fxp:
        sx, sy, z = cam.project(pos)
        glow_sprite(ctx, float(sx[0]), float(sy[0]), float(cam.focal * rad * 1.5 / z[0]), col, 0.65)
    # effects
    for f in sh.get('fx', []):
        kind = f['k']
        if kind == 'rain':
            draw_rain(ctx, T, f.get('a', 1.0))
        elif kind == 'sparkle':
            draw_sparkles(ctx, cam, T, f.get('at', [0, 3, 0]), f.get('r', 2.5), f.get('n', 26), tuple(f.get('col', (1, 0.95, 0.6))))
        elif kind == 'drops':
            if lt >= f.get('from', 0.0) * dur:
                draw_drops(ctx, cam, T, f.get('at', [0, 3, 0]), f.get('r', 2.4), f.get('n', 70))
        elif kind == 'orb':
            u0, u1 = f.get('from_u', 0.0), f.get('to_u', 1.0)
            if u0 <= u <= u1:
                draw_orb(ctx, cam, f['a'], f['b'], (u - u0) / max(u1 - u0, 1e-3), tuple(f.get('col', (1, 0.8, 0.3))), f.get('size', 0.9))
        elif kind == 'beam':
            sx, sy, z = cam.project(np.array(f.get('at', [0, 3, 0])))
            glow_sprite(ctx, float(sx[0]), float(sy[0]), float(cam.focal * f.get('r', 4) / z[0]), tuple(f.get('col', (1, 0.9, 0.5))), f.get('a', 0.6) * (0.8 + 0.2 * math.sin(T * 6)))
        elif kind == 'flash':
            q = lt - f.get('at', 0.0) * dur
            if 0 < q < 0.6:
                ctx.set_source_rgba(1, 1, 1, (1 - q / 0.6) * f.get('a', 0.8)); ctx.paint()
        elif kind == 'darken':
            ctx.set_source_rgba(0, 0, 0, f.get('a', 0.4)); ctx.paint()
    vignette(ctx, 0.42 if tod in ('night', 'storm') else 0.30)
    if cw.V2:
        grade(ctx, ltod)
    # hook banner (cold open)
    draw_hook(ctx, ep.get('hook'), T)
    # captions
    ch = None
    if sh.get('text') and ti['words']:
        hl = {w.lower() for w in sh.get('hl', [])}
        chunks = split_caption_chunks(ti['words'], hl)
        for chk in chunks:
            if chk[0]['start'] - 0.02 <= T < (chk[-1]['end'] + 0.05):
                ch = chk
        if ch is None:
            for chk in chunks:
                if chk[0]['start'] - 0.02 <= T:
                    ch = chk
            if ch is not None and T > ti['speech_end'] + 0.35:
                ch = None
        if ch:
            draw_caption(ctx, ch, T, hl)
    # watermark
    text(ctx, 'BUMBLETON TALES', W - 250, 70, 34, (1, 1, 1), stroke=(0, 0, 0), sw=6, a=0.55)
    # end card
    end = ep.get('end')
    if end:
        total = tl['total']; start = total - float(end.get('tail', 2.4)) - 0.2
        if T > start:
            k = clamp((T - start) / 0.5)
            ctx.set_source_rgba(0, 0, 0, 0.55 * k); ctx.paint()
            text(ctx, end.get('big', 'TO BE CONTINUED'), W / 2, 860, 86, (1, 0.86, 0.1), stroke=(0, 0, 0), sw=20, a=k)
            if end.get('small'):
                text(ctx, end['small'], W / 2, 1010, 56, (1, 1, 1), stroke=(0, 0, 0), sw=12, a=k)
            if end.get('tail_line'):
                text(ctx, end['tail_line'], W / 2, 1110, 52, (0.9, 0.95, 1), stroke=(0, 0, 0), sw=10, a=k)


# ------------------------------------------------------------------ main
def new_surface():
    return cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)


def setup(epath, outdir):
    ep = load_ep(epath)
    tl = json.load(open(f'{outdir}/timeline.json'))
    return Show(ep, tl)


def worker(show, a, b, out):
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    s = new_surface(); c = cairo.Context(s); cache = {}
    for f in range(a, b):
        c.identity_matrix(); draw_frame(c, f / FPS, show, cache); s.flush()
        pr.stdin.write(bytes(s.get_data()))
    pr.stdin.close(); pr.wait()


def main():
    cmd = sys.argv[1]; epath = os.path.abspath(sys.argv[2]); ep = json.load(open(epath))
    outdir = f"{HERE}/out/{ep['id']}"; os.makedirs(outdir, exist_ok=True)
    if cmd == 'audio':
        print(make_audio(epath, outdir))
    elif cmd == 'check':
        total = make_audio(epath, outdir); tl = json.load(open(f'{outdir}/timeline.json'))
        for i, (sh, ti) in enumerate(zip(ep['shots'], tl['shots'])):
            print(f"{i:2d} {ti['start']:5.1f}-{ti['end']:5.1f}  {sh.get('who', '-'):9s} {sh.get('text', '')[:70]}")
        print('total', round(total, 1), 's')
    elif cmd == 'still':
        if not os.path.exists(f'{outdir}/timeline.json'):
            make_audio(epath, outdir)
        show = setup(epath, outdir)
        for t in sys.argv[3:]:
            s = new_surface(); c = cairo.Context(s); draw_frame(c, float(t), show, {}); s.write_to_png(f'{outdir}/still_{float(t):05.1f}.png')
    elif cmd == 'part':
        show = setup(epath, outdir); worker(show, int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif cmd == 'build':
        total = make_audio(epath, outdir); n = int(total * FPS)
        if cw.V2:    # bake the GI of every static set once, before the workers start (they load it from disk)
            show0 = setup(epath, outdir)
            for r0 in show0.shots:
                lt0 = resolve_ltod(ep, r0['set'], r0['tod'])
                get_static(r0['set'], static_class(lt0 if r0['set'] not in cs.INDOOR else r0['tod']))
        parts = int(os.environ.get('PARTS', '4')); edges = [round(i * n / parts) for i in range(parts + 1)]
        ps = [subprocess.Popen([sys.executable, __file__, 'part', epath, str(edges[i]), str(edges[i + 1]), f'{outdir}/p{i}.mp4']) for i in range(parts)]
        for p_ in ps:
            p_.wait()
        open(f'{outdir}/list.txt', 'w').write(''.join(f"file 'p{i}.mp4'\n" for i in range(parts)))
        subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{outdir}/list.txt', '-i', f'{outdir}/mix.wav',
                               '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f"{outdir}/{ep['id']}.mp4"])
        print('built', f"{outdir}/{ep['id']}.mp4", round(total, 1), 's')


if __name__ == '__main__':
    main()
