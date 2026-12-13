"""Quick gate for cine episodes: length estimate, voices, hook, cliffhanger, kid-safe words."""
import json, re, sys

BAD = re.compile(r"\b(kill|dead|die|blood|gun|knife|sword|weapon|stupid|idiot|hate you|shoot|murder|fight|punch|kiss|girlfriend|boyfriend|monster)\b", re.I)


def nwords(t): return len(re.findall(r"[A-Za-z0-9']+", t))


def main(path):
    ep = json.load(open(path)); errs = []
    if ep.get('style') != 'cine': errs.append('style must be "cine"')
    shots = ep.get('shots', [])
    secs = ep.get('hook', {}).get('secs', 0)
    for s in shots:
        secs += max(1.8, nwords(s.get("text", "")) / 3.3 + 0.9)
    secs += ep.get('end', {}).get('tail', 2.6)
    voices = {s.get('who') for s in shots if s.get('text')}
    texts = ' '.join(s.get('text', '') for s in shots)
    if not (52 <= secs <= 125): errs.append(f'estimated length {secs:.0f}s, want 55-120')
    if not (14 <= len(shots) <= 40): errs.append(f'{len(shots)} shots, want 14-40')
    if len(voices) < 2: errs.append('need at least 2 speaking voices (narrator + 1 character)')
    if not ep.get('hook', {}).get('text'): errs.append('missing hook text')
    end = ep.get('end', {})
    if not (end.get('big') and end.get('small')): errs.append('missing cliffhanger end card (end.big / end.small)')
    if not any(s.get('time') in ('storm', 'night') or s.get('fx') or s.get('riser') or s.get('sfx') for s in shots): errs.append('no fx or sfx at all')
    m = BAD.findall(texts)
    if m: errs.append('kid-safe words: ' + ', '.join(sorted(set(x.lower() for x in m))))
    for s in shots:
        if s.get('who') != 'narrator' and s.get('who') not in ep.get('cast', {}) and s.get('who') not in ('pip', 'mia', 'leo', 'sam', 'ana', 'zed', 'wren', 'mayor', 'teacher', 'baker'):
            errs.append(f"unknown speaker {s.get('who')}")
    print(f'{ep.get("id")}: ~{secs:.0f}s, {len(shots)} shots, voices={sorted(v for v in voices if v)}')
    if errs:
        print('FAIL'); [print(' -', e) for e in errs]; sys.exit(1)
    print('PASS')


if __name__ == '__main__':
    main(sys.argv[1])
