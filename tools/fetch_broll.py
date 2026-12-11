"""Fetch NEW stock clips from Pixabay for every scene of a spec, never reusing a clip.

Usage:
    python3 tools/fetch_broll.py specs/<name>.json

For each scene that has "broll_query" (e.g. "counting cash", "grocery shopping"), this searches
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
        {"key": key, "q": q, "per_page": 50, "page": page, "safesearch": "true", "video_type": "film"})
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r).get("hits", [])


def pick_file(hit, portrait):
    best = None
    for size in ("large", "medium", "small"):
        v = hit.get("videos", {}).get(size) or {}
        if not v.get("url"):
            continue
        w, h = v.get("width", 0), v.get("height", 0)
        if portrait and h <= w:
            return None
        if not portrait and w <= h:
            return None
        if best is None or (size != "large" or w <= 2160):
            best = v
            if size in ("large", "medium") and max(w, h) <= 2160:
                return v
    return best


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
        chosen = None
        for page in (1, 2, 3):
            try:
                hits = search(key, q, page)
            except Exception as e:
                print("search failed:", q, e); break
            for hit in hits:
                hid = str(hit["id"])
                if hid in used or hid in taken_now:
                    continue
                f = pick_file(hit, portrait)
                if f and hit.get("duration", 0) >= 5:
                    chosen = (hid, f, hit); break
            if chosen or not hits:
                break
        if not chosen:
            print(f"no new clip for '{q}', keeping {sc.get('broll')}")
            continue
        hid, f, hit = chosen
        name = f"px_{hid}"
        raw = os.path.join("/tmp", name + "_raw.mp4")
        urllib.request.urlretrieve(f["url"], raw)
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
