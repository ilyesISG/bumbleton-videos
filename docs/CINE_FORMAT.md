# Cine episode format (3D blocky style, "style":"cine")

Rendered by `engine/cine.py` (software 3D, Kokoro multi-voice). Reference episode: `eps/test/cine_test.json`.
Target: 60-80 s, 9:16, 15-22 shots, one shot = one line of speech (cuts every 2-5 s), cliffhanger ending.

## Top level
`id`, `title`, `style:"cine"`, `bpm` (music tempo, 70-90), `hook{text:"LINE1|LINE2", secs, hl:[words]}`,
`cast{}` (override looks, e.g. `"pip":{"scarf":[r,g,b]}`), `voices{}` (override voices), `end{big, small, tail_line, tail}`, `shots[]`.

## Cast (ready-made): pip, mia, leo, sam, ana, zed, wren, mayor, teacher, baker; `narrator` speaks only (voice am_liam).
New characters: add to `cast` with `name, shirt, pants, hair, hairstyle(short|spiky|long|bun|curly), skin, hat(cap|beanie|top|wizard|crown), hatcol, scarf, tie, accent, scale` (RGB 0-1) and a voice in `voices`.

## Shot keys
- `who` (narrator or cast id) + `text` (spoken, shown as caption) + `hl` (words shown in yellow). `dur`/`min`/`pause` tweak timing.
- `set`: `town` | `hall`; `time`: `day|dusk|night|storm` (sticky until changed); `mood`: music colour (`magic`, `calm`, `tense`...).
- `cam`: `{shot: close|medium|wide|low|full|high|ots|establish, on: id|[ids], side: degrees, move: push|pull|static|orbit|pan|rise, shake:{at,amp}}` or explicit `{a:{eye,tgt,fov}, b:{...}}`.
- `actors[]`: `{c, pos:[x,z], to:[x,z], yaw (180 = facing camera) | toward:id, anim, emo, emo_to, emo_at, tag, tag_to, tag_at, glow, glow_at, scale, hide}`.
  Actors persist between shots in the same set. When you set `yaw`, the old `toward` is dropped. Always set `yaw` when a character should face the camera again.
  - anim: idle walk run cheer point shock sad hide wave power. emo: happy smile sad worry shock determined.
  - tag colours: blue green gold red purple white orange pink grey cyan none.
- `fx[]`: rain, sparkle{at,r,n,col}, drops, orb{a,b,from_u,to_u,size}, beam, flash{at,a}, shake, darken. `sfx[]`: whoosh hit chime shimmer boom riser gasp step rain ding with `at` seconds. `rain`, `riser`, `walk` flags.

## Layout tips
- Up to 4 characters per shot: x spread about 3 apart, z 5-6. Use `close` for the speaker, `wide` for reactions.
- Keep the street in front of the castle: the camera looks toward +z.

## Kid-safe rules (Made for Kids channel)
No violence, weapons, bullying, scary monsters, death, romance, or real brands. Conflicts are about feelings, kindness, honesty, courage. Original characters only, never copy someone else's story or characters. Name Tag Town / Name Tag Academy is the shared world.

## Story recipe
Hook (cold open, a question or a strange fact) -> normal world in 2 shots -> a problem -> a "BUT THEN" twist about 60% in -> a big reveal -> end on an unanswered question and "TO BE CONTINUED... Part 2 next".

## Check and render
`python3 tools/cine_validate.py eps/queue/<id>.json` must pass (length, voices, hook, kid-safe words, cliffhanger). Push the JSON to `eps/queue/` and the "Render episode" workflow renders it.

## Mystery format (narrator-led, 90-115 s) - see eps/test/mystery1.json and tools/make_mystery1.py
Top level extras: `"music":"ambient"` (dark drone instead of arpeggio), `"pause":0.12`, narrator voice override `{"voice":"am_onyx","speed":1.07,"pitch":0.96}`, first-person narrator ("I'm Kai...").
Extra sets (`set`): `plaza` (two giant doors, wall, crowd, barriers), `chamber` (two doors, dark corridor), `bank`, `bakery`, `bedroom` (bed, window, calendar with crossed days), `nightstreet` (lit windows with silhouettes), `hall` (classroom), `town`.
Cameras: `aerial` (high flyover), `drone` (sweep), plus `az` (absolute azimuth degrees; `180` = camera behind a character with `yaw:0`, looking toward the doors/windows).
Anims: stiff, stare, count, handshake, carry. Emotions: creepy (wide eyes, huge grin), blank. Actor keys: `hold` (`notebook`/`suitcase`), `tally` (tally sheet on the chest), `tag:"gold"`+`glow:true` = a glowing medal.
Props (shot key `props`): `{k:"cake",pos:[x,z],y,frosting}`, `{k:"countdown",pos:[x,z],y,text:"10",w,h}`, `suitcase`, `door`, `notebook`, `cakes`.
SFX: click, creak, scratch, wind, tick, heartbeat, hum (four-note hum), plus whoosh/hit/boom/riser/shimmer.
Story recipe: hook rule -> normal life -> the rule everyone follows -> a friend changes -> clues counted by the hero -> the secret reveal at 60% -> the plan -> climax at the doors -> cliffhanger. Keep it a gentle mystery for kids: nobody is hurt; the "scary" part is people who stopped laughing.
Beware: wall objects are sorted by their centre; give back walls a centre behind everything in front of them.


## Look v2 (default since 2027-01-01) - set `"look":"classic"` on an episode to get the old flat look
The renderer is still a flat-shaded quad rasteriser (cairo), so these effects are *approximations* of the real techniques:
- **Beveled edges**: screen-space chamfer rims (light on lit edges, dark on the others) on blocks bigger than ~16 px.
- **Modular buildings** (`engine/cine_kit.py`): houses are assembled from modules (plinth, door bay, shop bay with striped awning and hanging sign, upper floors with shutters, flower boxes and curtains, timber bands, jetty, gable/hip/mansard roofs, dormers, chimneys), seeded per house. Windows are lit at blue hour and night.
- **Face rig with eyeline**: sclera, iris, pupil, catchlight, upper eyelids (mood + blink), brows that lift while talking. Actors look at the talker, the talker looks at the nearest listener, plus micro-saccades; the head leads and the eyes finish the turn. Override per actor per shot with `"look": "<cast id>" | "cam" | [x, z]`; `"address":"cam"` on a talker makes them look at the lens near the end of the line.
- **Clearcoat plastic + roughness map**: per-face material (roughness, clearcoat, bevel). A glossy highlight travels across faces as the camera moves, broken up by a scuff/scratch roughness texture, plus a fresnel rim.
- **Blue hour**: `"time":"bluehour"`. In v2 `"dusk"` is rendered as blue hour (cool key, warm lamps and windows, glowing light pools on the ground, cool/warm grade). `"warm_dusk": true` on the episode keeps the old orange dusk.
- **Global illumination (baked)**: ray-baked ambient occlusion and one-bounce colour bleeding for static sets (`engine/gi.py`, cached in `engine/out/_gi`), hemisphere ambient for moving objects, soft contact shadows under every character.
- **Crowd simulation** (`engine/cine_crowd.py`): steering agents (seek/arrival, separation, avoidance of the cast and the fountain). Default: 10 townsfolk wandering in `town` and `plaza`. Episode or shot key `"crowd": {"n": 24, "mode": "wander|stream|gather|cheer|watch", "focus": [x, z], "area": [x0, z0, x1, z1], "speed": 1.0, "dir": 1}`; `"crowd": false` turns it off (use it for an empty street). A spec stays active until the next one or a set change.
- **Crane shot**: `"cam": {"shot": "crane", "on": [...], "dir": "up" | "down", "sweep": 42, "dist": 9, "h0": 6, "h1": 44, "fov0": 46, "fov1": 54}` rides a jib arc around the subject while rising or sinking and lengthening the arm.

### Producer checklist for Look v2 (use these so episodes look varied, not templated)
- Use ONE `crane` shot per episode where it fits (opening establish of the set, or the big reveal), not in every episode.
- In town/plaza scenes, set a `crowd` spec that matches the story beat: `gather` + `focus` when something is discovered, `cheer` at a happy payoff, `watch` during a contest, `stream` for a parade or race; use `"crowd": false` for an empty or hushed street.
- Use per-shot `"look"` eyeline targets on key beats (a character glancing at a clue, at a friend, or `"cam"` for a joke); `"address":"cam"` for a line spoken to the audience.
- Vary `time` between `day`, `bluehour` and `night` across consecutive episodes; avoid repeating the same time of day as the previous episode when the story allows.
- Do not use `"look":"classic"` unless a render problem forces it. Keep all content kid-safe: crowds are cheerful townsfolk only.
