# Writing a Bumbleton episode

An episode is one JSON file in `eps/queue/`. Copy the shape of `eps/queue/ep16_secret.json`
(written by `tools/make_ep16.py` with the helpers in `tools/helpers.py`). Pushing it to `main`
starts the GitHub Actions render and attaches `<id>.mp4` to a public Release named `<id>`.

## Rules for every new episode
- `"style": "blox"` (the blocky 3D look). The world is always the town; the `world` key is ignored.
- Length: aim for 28 to 36 seconds of narration, about 70 to 95 words in total across 8 to 11 beats.
- Hook first. Required top-level `hook`: `{"text": "3-7 words", "secs": 2.0, "peek": "<beat id of the payoff-ish moment, e.g. tag turning red>", "peek_at": 0.75, "hl": ["keyword"]}`.
  The first beat's first sentence is the spoken hook: 10 words or fewer, a question or conflict, no greeting.
- Beat 0 `cam` must have zoom 1.2 or more (no wide establishing shot).
- Mark two beats before about 15 s with `"open_loop": true` (lines that promise something to come).
- Mark exactly one beat `"payoff": true`, placed in the last 20 percent of the story (the tag turning green).
- One beat in the middle gets `"rehook": "BUT THEN..."` (or similar, 2 to 3 words).
- `end`: `{"big": "Moral!", "small": "Follow @bumbletontales", "tail": "Tomorrow: <next story title>", "bigsize": 150, "loop": true}`. Whatever the tail promises must be the next episode.
- Run `python3 tools/hook_score.py eps/queue/<id>.json`. Below 7 out of 10: rewrite and retry.
- Child safety: tease curiosity, never fear; no urgency such as "don't swipe"; no violence; every promise is kept.

## Vocabulary the engine knows
- Characters (`actors[].c`): pip, mia, baker, mayor, zed, leo, sam, ana, wren.
- Emotions (`emo`): idle, talk, cheer, sad, angry, shock, point, pointl, wave, grin, think, hold, jump.
- Name tag: `"tag": "white"`, and `"tag_at": [0.55, "green"]` changes the colour at that fraction of the beat (white, red, green, gold).
- Props (`props[].k`): bread, cake, cookies, crumbs, flour, gift, hat, heart, kite, ladder, lantern, note, plate, puppy, purse, sparkle.
- Sound events (`events[].kind`): boing, buzz, chime, ding, pop, sad, tada, whoosh. `flash`: `[at, "red"|"green"|"white"|"gold"]`. `confetti`: `[at, x]`.
- Beat fields: id, text, mood (bright, warm, dark, tense, magic), bg (day, dusk, night), cam `[x0, zoom0, x1, zoom1]`, cy, actors, props, events, bubbles, pause.
- Positions: x runs about 250 to 1200 on screen at the camera used in ep16.

## Naming
`id` is `epNN_shortword`, badge is `EP NN`. Take NN from `ledger/videos.json` (highest plus one).
