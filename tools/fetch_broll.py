"""Fetch NEW stock clips from Pixabay for every scene of a spec, never reusing a clip.

Usage:
    python3 tools/fetch_broll.py specs/<name>.json

For each scene that has "broll_query" (1-2 literal words that must be in the clip's tags, e.g.
"money", "calculator", "coffee", "laptop", "shopping"), this searches
Pixabay videos, skips every clip already listed in broll/used.json, picks the first one with the
right orientation (portrait for Shorts, landscape when the spec has "format": "landscape"),
downloads and normalizes it into broll/px_<id>.mp4, sets the scene's "broll" to it, records it in
broll/used.json and broll/credits.json, and saves the spec.

API key: read from the PIXABAY_KEY environment variable, or from the first line of
../pennylogic-secrets/pixabay_key.txt (a PRIVATE repo next to this one). Never commit the key here.
Pixabay content license: free for commercial use, no attribution required (we credit anyway).
"""
import json, os, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BROLL = os.path.join(ROOT, "broll")
UA = "Mozilla/5.0 (PennyLogic video tools)"  # Pixabay refuses Python's default user agent


def api_key():
    k = os.environ.get("PIXABAY_KEY", "").strip()
    if not k:
        p = os.path.join(os.path.dirname(ROOT), "pennylogic-secrets", "pixabay_key.txt")
        if os.path.exists(p):
            k = open(p).readline().strip()
    if not k:
        sys.exit("No Pixabay key: set PIXABAY_KEY or add pennylogic-secrets/pixabay_key.txt")
    return k


def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def search(key, q, page=1):
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": q, "per_page": 50, "page": page, "safesearch": "true", "video_type": "film",
         "order": "popular"})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("hits", [])


def pick_file(hit, portrait, strict=True):
    """Best file up to 4K. strict: orientation must match; else any file at least 1920 px wide/tall."""
    vids = hit.get("videos", {})
    for size in ("large", "medium"):
        v = vids.get(size) or {}
        if not v.get("url"):
            continue
        w, h = v.get("width", 0), v.get("height", 0)
        if max(w, h) > 3840:
            continue
        if strict and ((portrait and h <= w) or (not portrait and w <= h)):
            return None
        if not strict and max(w, h) < 1920:
            continue
        return v
    return None


STOP = {"a", "an", "the", "of", "on", "in", "at", "and", "with", "for", "to", "up"}


def relevant(hit, q):
    """Every main word of the query must appear in the clip's tags (Pixabay search is loose)."""
    tags = hit.get("tags", "").lower()
    words = [w for w in q.lower().split() if w not in STOP]
    return all(w.rstrip("s") in tags for w in words)


def main(spec_path):
    key = api_key()
    spec = json.load(open(spec_path))
    portrait = spec.get("format") != "landscape"
    W, H = (1080, 1920) if portrait else (1920, 1080)
    used_path = os.path.join(BROLL, "used.json")
    used = set(load(used_path, []))
    credits = load(os.path.join(BROLL, "credits.json"), [])
    taken_now = set()
    for sc in spec["scenes"]:
        q = sc.get("broll_query")
        if not q:
            continue
        chosen, fallback = None, None
        for page in (1, 2, 3):
            try:
                hits = search(key, q, page)
            except Exception as e:
                print("search failed:", q, e); break
            for hit in hits:
                hid = str(hit["id"])
                if hid in used or hid in taken_now or hit.get("duration", 0) < 5 or not relevant(hit, q):
                    continue
                f = pick_file(hit, portrait)
                if f:
                    chosen = (hid, f, hit); break
                if fallback is None:
                    f2 = pick_file(hit, portrait, strict=False)
                    if f2:
                        fallback = (hid, f2, hit)
            if chosen or not hits:
                break
        chosen = chosen or fallback
        if not chosen:
            print(f"no new clip for '{q}', keeping {sc.get('broll')}")
            continue
        hid, f, hit = chosen
        name = f"px_{hid}"
        raw = os.path.join("/tmp", name + "_raw.mp4")
        req = urllib.request.Request(f["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r, open(raw, "wb") as fh:
            fh.write(r.read())
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", raw, "-t", "15", "-an", "-vf",
                        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
                        os.path.join(BROLL, name + ".mp4")], check=True)
        sc["broll"] = name
        taken_now.add(hid); used.add(hid)
        credits.append({"file": name + ".mp4", "photographer": hit.get("user", "Pixabay"),
                        "source": hit.get("pageURL", ""), "license": "Pixabay Content License"})
        print(f"{q!r} -> {name} ({f['width']}x{f['height']}) by {hit.get('user')}")
    json.dump(sorted(used), open(used_path, "w"), indent=1)
    json.dump(credits, open(os.path.join(BROLL, "credits.json"), "w"), indent=1)
    json.dump(spec, open(spec_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
