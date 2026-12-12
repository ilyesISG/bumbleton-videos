"""Hook score (out of 10) for an episode JSON. Pass mark is 7. Rubric is Bumbleton's own design."""
import json, os, re, sys

GREET = re.compile(r"^\s*(hi|hello|hey|welcome|today|once upon|in this video|good morning)\b", re.I)


def first_sentence(t): return re.split(r"(?<=[.!?])\s", t.strip())[0]
def nwords(t): return len(re.findall(r"[A-Za-z0-9']+", t))


def score(path):
    ep = json.load(open(path)); beats = ep['beats']; hk = ep.get('hook') or {}; res = []
    tl = os.path.join(os.path.dirname(path), '..', '..', 'engine', 'out', ep['id'], 'timeline.json')
    # estimated start of each beat: 0.38 s per word plus the pause (real timeline is used when it exists)
    starts = []; t = 0.0
    for b in beats: starts.append(t); t += nwords(b['text']) * 0.38 + b.get('pause', .45)
    total = t + ep['end'].get('tail_secs', 2.4)
    if os.path.exists(tl):
        T = json.load(open(tl)); starts = [b['start'] for b in T['beats']]; total = T['total']
    ids = [b['id'] for b in beats]; peek = beats[ids.index(hk['peek'])] if hk.get('peek') in ids else None
    ok = bool(peek and (peek.get('actors') or peek.get('props')) and hk.get('text'))
    res.append((2, ok, 'Stakes visible in the first frame (cold-open glimpse with on-screen hook)'))
    fs = first_sentence(beats[0]['text']); sp = nwords(fs)
    res.append((2, sp <= 10 and hk.get('secs', 99) <= 3, f'Spoken hook starts at once, {sp} words (max 10), cold open lasts {hk.get("secs", "none")} s (max 3)'))
    q = '?' in fs or '?' in hk.get('text', '')
    res.append((2, q, 'A question or conflict inside the first 3 s'))
    z = beats[0]['cam'][1]; z2 = beats[0]['cam'][3]
    res.append((1, not GREET.match(beats[0]['text']) and max(z, z2) >= 1.2, 'No greeting and no wide establishing shot'))
    loops = sum(1 for b, s in zip(beats, starts) if b.get('open_loop') and s < 15)
    res.append((1, loops >= 2, f'Two open loops before 15 s (found {loops})'))
    pay = [s for b, s in zip(beats, starts) if b.get('payoff')]
    res.append((1, bool(pay) and pay[0] >= .8 * total - 0.5, f'Payoff not before 80% of the runtime (payoff at {pay[0]/total:.0%})' if pay else 'Payoff beat is marked'))
    e = ep['end']
    res.append((1, bool(e.get('loop')) and 'tomorrow' in e.get('tail', '').lower() and bool(hk), 'End tease present and the last frame matches the first'))
    words = nwords(hk.get('text', ''))
    notes = [] if 3 <= words <= 7 else [f'on-screen hook has {words} words (aim for 3 to 7)']
    got = sum(p for p, ok, _ in res if ok)
    return got, res, notes


if __name__ == '__main__':
    for path in sys.argv[1:]:
        got, res, notes = score(path)
        print(f'{path}: {got}/10 {"PASS" if got >= 7 else "SEND BACK TO WRITER"}')
        for p, ok, label in res: print(f'  [{"x" if ok else " "}] {p} pt  {label}')
        for n in notes: print('  note:', n)
