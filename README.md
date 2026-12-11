# Penny Logic videos

Tools and specs for the Penny Logic YouTube channel (@pennylogicmath): English money-math Shorts.

## Make a Short

```sh
sh tools/setup.sh                                  # once per machine
python3 tools/render.py specs/ep01_15_per_hour.json out/ep01.mp4
```

Each Short is described by a JSON file in `specs/` (scenes, narration, on-screen text). See the top of
`tools/render.py` for the format. Output: 1080x1920 MP4, free Piper voice (Ryan, en_US), original
procedurally generated music (no samples, no copyright), loudness -14 LUFS.

## Real footage (B-roll)

`broll/` holds free Pexels clips (Pexels License, commercial use allowed), already cut to 1080x1920.
Set `"broll": "<name>"` on each scene; the renderer lays a green tint over the clip and writes
`out/<name>.credits.txt` -- paste that line at the end of the YouTube description to credit the
photographers. `broll/credits.json` lists every clip and its source. Pick clips that match the
scene (money, calculator, work/laptop, gold coins) and vary them between scenes.

## Fresh clips for every video (Pixabay)

Mohamed wants NEW footage in every video. Give each scene a `"broll_query"` of 1-2 literal words
(they must appear in the clip's tags: "money", "coffee", "laptop", "piggy bank"...), then run
`python3 tools/fetch_broll.py specs/<name>.json` before rendering. It never reuses a clip
(`broll/used.json`). The key comes from the PRIVATE repo `pennylogic-secrets/pixabay_key.txt`
(clone it next to this repo). Pixabay search is loose: ALWAYS make a contact sheet of the chosen
clips and replace any that don't fit (fire, animals, landscapes for money topics...) by changing the
query or using a Pexels clip from `broll/`.

## Publish

1. Copy the MP4 into `uploads/` and push to `main`.
2. Import it into vidIQ with its raw URL:
   `https://raw.githubusercontent.com/mohamedaitahmed6190-oss/pennylogic-videos/main/uploads/<file>.mp4`
3. Draft a YouTube post (private, publishAt = upload day + 2 at 16:00 UTC) and publish the draft.

## Style rules

- 20–30 s, the striking number on screen in the first 2 seconds.
- Every number in a title or on screen is checked; the spec keeps the arithmetic in `math_check`.
- Titles carry a number and `#shorts`; end with "Follow @PennyLogicMath".
