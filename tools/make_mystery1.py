"""Generates eps/test/mystery1.json - 'Lantern Town: The Bright Door' (first mystery-style episode)."""
import json

Y = [0.97, 0.80, 0.25]
cast = {
    'kai': dict(name='Kai', skin=Y, shirt=[0.55, 0.30, 0.70], pants=[0.2, 0.2, 0.3], hair=[0.2, 0.15, 0.1], hairstyle='short', hat='cap', hatcol=[0.9, 0.7, 0.2], tally=True),
    'theo': dict(name='Theo', skin=Y, shirt=[0.25, 0.55, 0.9], pants=[0.25, 0.25, 0.35], hair=[0.5, 0.25, 0.1], hairstyle='spiky'),
    'mira': dict(name='Mira', skin=Y, shirt=[0.9, 0.4, 0.55], pants=[0.3, 0.25, 0.4], hair=[0.15, 0.1, 0.1], hairstyle='long'),
    'mom': dict(name='Mom', skin=Y, shirt=[0.35, 0.7, 0.55], pants=[0.3, 0.3, 0.4], hair=[0.45, 0.25, 0.15], hairstyle='bun'),
    'stu1': dict(name='S1', skin=Y, shirt=[0.9, 0.5, 0.2], pants=[0.25, 0.25, 0.4], hair=[0.1, 0.1, 0.1], hairstyle='curly'),
    'stu2': dict(name='S2', skin=Y, shirt=[0.3, 0.7, 0.4], pants=[0.25, 0.25, 0.4], hair=[0.7, 0.5, 0.2], hairstyle='short'),
    'stu3': dict(name='S3', skin=Y, shirt=[0.8, 0.3, 0.3], pants=[0.25, 0.25, 0.4], hair=[0.2, 0.1, 0.1], hairstyle='spiky'),
}
voices = {
    'narrator': dict(voice='am_onyx', speed=1.07, pitch=0.96),
    'theo': dict(voice='am_michael', speed=0.80, pitch=0.93),
    'mira': dict(voice='af_heart', speed=0.82, pitch=0.98),
}


def A(c, x, z, **k):
    d = dict(c=c, pos=[x, z], yaw=180); d.update(k); return d


shots = []


def S(text, hl, cam, actors, **k):
    d = dict(who=k.pop('who', 'narrator'), text=text, hl=hl, cam=cam, actors=actors); d.update(k); shots.append(d)


GOLD = dict(tag='gold', glow=True)
S('In Lantern Town, there are two giant doors.', ['two', 'giant'], dict(shot='aerial'), [], set='plaza', time='day', mood='dark')
S('One glows bright green. The other is pitch black.', ['green', 'black'],
  dict(a=dict(eye=[0, 2.5, 22], tgt=[0, 12, 49], fov=62), b=dict(eye=[0, 3.5, 32], tgt=[0, 12, 49], fov=60)), [])
S('When you turn thirteen, you must walk in and choose.', ['thirteen', 'choose'], dict(shot='full', on='theo', move='push'),
  [A('theo', 0, 8, to=[0, 14], emo='smile')])
S('Everyone picks the bright door.', ['bright'], dict(shot='drone', x=0), [A('theo', 0, 14)], sfx=[dict(kind='whoosh', at=0.0)])
S('And everyone comes back wearing a golden medal.', ['golden', 'medal'], dict(shot='medium', on='mira', move='push'),
  [A('mira', 0, 6, anim='stiff', emo='creepy', **GOLD)], sfx=[dict(kind='shimmer', at=2.4)])
S('Everything is wonderful.', ['wonderful'], dict(shot='close', on='mira', move='push'), [A('mira', 0, 6, anim='stiff', emo='creepy', **GOLD)], who='mira')
S("I'm Kai, and I count everything.", ['count'], dict(shot='medium', on='kai', side=25, move='push'),
  [A('kai', -6, 5, anim='count', emo='smile')], set='bedroom', time='night', mood='dark')
S('Steps to school: four hundred and twelve. Streetlights: thirty-one.', ['four', 'thirty-one'], dict(shot='wide', on='kai', move='pull'),
  [A('kai', -2, 4, to=[2, 14], emo='smile')], set='plaza', time='day', walk=True)
S('My best friend Theo laughs at everything. Loud, late, and always there.', ['Theo', 'laughs'], dict(shot='medium', on=['kai', 'theo'], move='push'),
  [A('kai', -1.6, 5, anim='handshake', emo='happy'), A('theo', 1.6, 5, anim='handshake', emo='happy')])
S('Last Friday, Theo turned thirteen.', ['Theo', 'thirteen'], dict(shot='wide', on='theo', move='push'), [A('theo', 0, 6, anim='cheer', emo='happy'), A('kai', -3, 6, emo='smile')])
S('He walked through the bright door.', ['bright'], dict(shot='wide', on='theo', move='pull'), [A('theo', 0, 8, to=[0, 28], emo='smile'), A('kai', -3, 6, emo='worry')], walk=True,
  sfx=[dict(kind='creak', at=1.0)])
S('Three hours later, he came out wearing a golden medal.', ['golden', 'medal'], dict(shot='medium', on='theo', move='pull'),
  [A('theo', 0, 24, to=[0, 8], anim='stiff', emo='creepy', **GOLD)], walk=True, sfx=[dict(kind='shimmer', at=2.2)], mood='dark')
S('Everything is wonderful.', ['wonderful'], dict(shot='close', on='theo', move='push'), [A('theo', 0, 7, anim='stiff', emo='creepy', **GOLD)], who='theo')
S('I told him my best joke. He smiled for exactly two seconds. He did not laugh.', ['two', 'not'], dict(shot='medium', on=['kai', 'theo'], move='push'),
  [A('kai', -1.6, 5, anim='idle', emo='shock'), A('theo', 1.6, 5, anim='stiff', emo='creepy', **GOLD)])
S('That night I wrote in my notebook: Theo has stopped laughing.', ['stopped', 'laughing'], dict(shot='close', on='kai', side=-20, move='push'),
  [A('kai', -6, 5, anim='count', emo='worry', hold='notebook')], set='bedroom', time='night')
S('At school, I checked every kid who had come back. Not one laugh. Not one.', ['Not', 'one'], dict(shot='wide', on=['kai', 'stu1', 'stu2', 'stu3'], move='push'),
  [A('kai', -4.5, 4, anim='stare', emo='worry'), A('stu1', -1.5, 6, anim='stiff', emo='creepy', **GOLD), A('stu2', 1.5, 6, anim='stiff', emo='creepy', **GOLD), A('stu3', 4.5, 6, anim='stiff', emo='creepy', **GOLD)],
  set='hall', time='day', props=[dict(k='countdown', pos=[0, 12.0], y=9.0, text='03', w=7.0, h=1.9)])
S('Then, at nine o\'clock that night, I heard it.', ['nine', 'heard'], dict(shot='close', on='kai', side=15, move='push'),
  [A('kai', -6, 5, anim='stare', emo='worry')], set='bedroom', time='night', riser=2.0, sfx=[dict(kind='heartbeat', at=1.2), dict(kind='heartbeat', at=2.2)])
S('A soft hum. Four notes. Over and over.', ['hum', 'Four'], dict(shot='wide', on='kai', az=180, move='push'),
  [A('kai', 0, -2, yaw=0, anim='stare', emo='worry')], set='nightstreet', time='night', sfx=[dict(kind='hum', at=0.1)])
S('I looked outside. Every grown-up in town stood at their window, humming the same tune.', ['Every', 'same'], dict(shot='medium', on='kai', az=180, move='push'),
  [A('kai', 0, 0, yaw=0, anim='stare', emo='shock')], sfx=[dict(kind='hum', at=0.0, gain=0.9)])
S('Not moving. Not blinking. For exactly sixty seconds.', ['sixty'], dict(shot='low', on='kai', az=180, move='pull'),
  [A('kai', 0, 0, yaw=0, anim='stare', emo='worry')], sfx=[dict(kind='hum', at=0.0, gain=0.7)])
S('Then the lights went out, and they all went back to bed.', ['lights', 'out'], dict(shot='wide', on='kai', az=180, move='push'),
  [A('kai', 0, -2, yaw=0, anim='stare', emo='shock')], fx=[dict(k='darken', a=0.35)], sfx=[dict(kind='click', at=1.4)])
S("That's when I understood. The bright door doesn't give you a medal.", ['understood', 'medal'], dict(shot='medium', on='kai', side=-15, move='push'),
  [A('kai', 0, 6, anim='stiff', emo='shock')], set='plaza', time='dusk', mood='dark')
S('It takes something. It takes their laughter.', ['takes', 'laughter'], dict(shot='close', on='kai', move='push'),
  [A('kai', 0, 6, anim='shock', emo='shock')], riser=1.8, sfx=[dict(kind='boom', at=2.2)])
S('My birthday was in forty days. So I made a plan.', ['forty', 'plan'], dict(shot='medium', on='kai', side=40, move='push'),
  [A('kai', -2.5, 5, anim='count', emo='determined')], set='bedroom', time='night')
S('For forty days, I smiled for exactly two seconds, and said the magic words.', ['smiled', 'words'], dict(shot='medium', on=['kai', 'mom'], move='push'),
  [A('kai', -1.6, 5, anim='stiff', emo='creepy'), A('mom', 1.8, 6, anim='stiff', emo='creepy')], set='bakery', time='day')
S("On my birthday, my mom baked me a silver cake. I didn't laugh once.", ['silver', 'once'], dict(shot='medium', on=['kai', 'mom'], move='pull'),
  [A('kai', -1.6, 5, anim='stiff', emo='creepy'), A('mom', 1.8, 6, anim='stiff', emo='creepy')], props=[dict(k='cake', pos=[0, 3.0], y=3.15, frosting=[0.82, 0.85, 0.92])])
S('At sunrise, the whole town walked me to the doors.', ['whole', 'town'], dict(shot='wide', on=['kai', 'mom', 'theo'], move='push'),
  [A('kai', 0, 5, anim='walk', emo='worry', to=[0, 9]), A('mom', -3, 6, anim='stiff', emo='creepy'), A('theo', 3, 6, anim='stiff', emo='creepy', **GOLD)],
  set='plaza', time='dusk', walk=True, mood='dark')
S('The crowd went silent. I stepped inside, and the door locked behind me.', ['silent', 'locked'], dict(shot='medium', on='kai', az=180, move='push'),
  [A('kai', 0, 5, yaw=0, anim='stare', emo='worry')], set='chamber', time='dusk', sfx=[dict(kind='click', at=2.8), dict(kind='boom', at=3.0)])
S('Two doors. One bright. One dark. And a clock counting down from ten.', ['bright', 'dark', 'ten'], dict(shot='wide', on='kai', az=180, move='push'),
  [A('kai', 0, 4, yaw=0, anim='stare', emo='worry')], props=[dict(k='countdown', pos=[0, 16.8], y=9.0, text='10', w=4.6, h=1.7)],
  sfx=[dict(kind='tick', at=1.0), dict(kind='tick', at=2.0), dict(kind='tick', at=3.0), dict(kind='tick', at=4.0)], riser=3.0)
S('I took a breath... and did the one thing nobody in Lantern Town had done in years.', ['one', 'thing'], dict(shot='close', on='kai', move='push'),
  [A('kai', 0, 5, yaw=180, anim='stiff', emo='determined')], props=[dict(k='countdown', pos=[0, 16.8], y=9.0, text='02', w=4.6, h=1.7)], riser=2.5)

ep = dict(id='mystery1', title='The Bright Door (Lantern Town)', style='cine', music='ambient', bpm=66, pause=0.12,
          hook=dict(text='AT THIRTEEN|YOU MUST CHOOSE|A DOOR', secs=2.8, hl=['CHOOSE', 'DOOR']),
          cast=cast, voices=voices, shots=shots,
          end=dict(big='TO BE CONTINUED...', small='What did Kai do?', tail_line='Part 2 next', tail=2.6))
json.dump(ep, open('eps/test/mystery1.json', 'w'), indent=1)
print(len(shots), 'shots')
