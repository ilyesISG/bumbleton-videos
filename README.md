# Bumbleton videos

Render engine and episode scripts for the Bumbleton kids' channel (@bumbletontales).

- `engine/` draws each episode in code (cairo) and voices it with Kokoro (free for commercial use).
- `eps/done/` episodes already published or queued. `eps/queue/` is where new episode JSON goes.
- Adding a file to `eps/queue/` runs the GitHub Actions job, which renders the MP4 and attaches it to a
  public Release named after the episode id. The download link has the form
  `https://github.com/ilyesISG/bumbleton-videos/releases/download/<id>/<id>.mp4`.
- `ledger/` holds the status record of every video.
