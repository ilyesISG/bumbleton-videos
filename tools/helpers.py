"""Small helpers for writing episode JSON by hand (same shapes the engine reads)."""
import json


def A(c, x, **k): d = dict(c=c, x=x); d.update(k); return d
def E(**k): return dict(at=k['at'], kind=k['kind'])


def B(id, text, mood='bright', bg='day', cam=(560, 1.0, 560, 1.1), actors=(), props=(), events=(), pause=.45, **kw):
    d = dict(id=id, text=text, mood=mood, bg=bg, cam=list(cam), actors=list(actors), props=list(props), events=list(events), pause=pause)
    d.update(kw); return d


def END(big, tail, small='Follow @bumbletontales', loop=True):
    return dict(big=big, small=small, tail=tail, bigsize=150, loop=loop)


def save(ep, folder='eps/queue'):
    path = f"{folder}/{ep['id']}.json"; json.dump(ep, open(path, 'w'), indent=1); print('wrote', path)
