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
