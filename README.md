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

## Publish

1. Copy the MP4 into `uploads/` and push to `main`.
2. Import it into vidIQ with its raw URL:
   `https://raw.githubusercontent.com/mohamedaitahmed6190-oss/pennylogic-videos/main/uploads/<file>.mp4`
3. Draft a YouTube post (private, publishAt = upload day + 2 at 16:00 UTC) and publish the draft.

## Style rules

- 20–30 s, the striking number on screen in the first 2 seconds.
- Every number in a title or on screen is checked; the spec keeps the arithmetic in `math_check`.
- Titles carry a number and `#shorts`; end with "Follow @PennyLogicMath".
