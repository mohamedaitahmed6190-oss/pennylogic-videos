"""Penny Logic Short renderer.

Usage:
    python3 tools/render.py specs/<name>.json out/<name>.mp4

Needs: ffmpeg, cairocffi, numpy, piper-tts, and the Piper voice in voices/
(run tools/setup.sh once per machine).

Spec format (JSON):
{
  "scenes": [
    {
      "voice": "Text the narrator says in this scene.",
      "elements": [
        {"text": "Saving $10,000", "size": 110, "y": 780, "color": "white", "at": 0.0},
        {"text": "10 months", "size": 150, "y": 1120, "color": "lime", "at": 2.5, "pop": true},
        {"count": [0, 800], "fmt": "${:,.0f}", "size": 230, "y": 1060, "color": "lime", "at": 1.8, "pop": true}
      ]
    }
  ]
}
- "at" = seconds after the scene starts when the element appears.
- "count" animates a number from a to b (shown with "fmt").
- colors: white, lime, soft. y is the text baseline (frame is 1080x1920).
- Scene length = narration length + 0.5 s (at least "min" seconds, default 2.5).
- The last scene should be the outro (follow call to action).
- "format": "landscape" makes a 1920x1080 long-form video (y values then use a 1080-high frame;
  use the w_* clips in broll/ for landscape).
- Optional real footage: "broll": "<name>" on a scene (a file in broll/, without .mp4).
  A green tint is laid over the clip so the text stays readable. Credits for the clips used
  are written next to the output as <out>.credits.txt -- paste them in the YouTube description.
"""
import json, os, subprocess, sys, tempfile, wave
import numpy as np
import cairocffi as cairo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICE = os.path.join(ROOT, "voices", "en_US-ryan-high.onnx")
W, H, FPS = 1080, 1920, 30
COLORS = {"white": (1, 1, 1), "lime": (0xC8/255, 0xF1/255, 0x69/255),
          "soft": (0xD6/255, 0xE2/255, 0xDA/255)}
BG = (0x12/255, 0x35/255, 0x2B/255)
SR = 44100


def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3


def say(text, path):
    subprocess.run([sys.executable, "-m", "piper", "-m", VOICE, "-f", path, "--length-scale", "0.95"],
                   input=text.encode(), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def draw_text(ctx, s, size, y, color, bold=True, alpha=1.0, dy=0.0):
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, ya = ctx.text_extents(s)
    if w > W - 80:  # shrink to fit
        size = size * (W - 80) / w
        ctx.set_font_size(size)
        xb, yb, w, h, xa, ya = ctx.text_extents(s)
    x0 = (W - w) / 2 - xb
    ctx.set_source_rgba(0, 0, 0, 0.45 * alpha)
    ctx.move_to(x0 + 4, y + dy + 5); ctx.show_text(s)
    ctx.set_source_rgba(*COLORS.get(color, COLORS["white"]), alpha)
    ctx.move_to(x0, y + dy)
    ctx.show_text(s)


def music(dur, pops, path):
    """Original procedural soft track (no samples, no copyright)."""
    N = int(SR * dur); t = np.arange(N) / SR
    rng = np.random.default_rng(7)
    beat = 60 / 108; bar = 4 * beat
    midi = lambda n: 440.0 * 2 ** ((n - 69) / 12)
    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]
    mix = np.zeros(N)
    pad = np.zeros(N)
    for ci in range(int(dur / bar) + 1):
        ch = chords[ci % 4]
        s, e = int(ci * bar * SR), min(N, int((ci + 1) * bar * SR))
        if s >= N: break
        tt = t[s:e] - ci * bar
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.3 + 0.05)
        seg = np.zeros(e - s)
        for n in ch:
            for d in (-0.15, 0.15):
                for hh in range(1, 5):
                    seg += np.sin(2 * np.pi * midi(n) * (1 + d / 100) * hh * tt) / (hh * 1.6)
        pad[s:e] += seg * env
    mix += 0.16 * pad / (np.max(np.abs(pad)) + 1e-9)
    arp = np.zeros(N); step = beat / 2; pattern = [0, 1, 2, 1, 0, 2, 1, 2]
    for k in range(int(dur / step)):
        ch = chords[int(k * step / bar) % 4]; f = midi(ch[pattern[k % 8]] + 12)
        s = int(k * step * SR); e = min(N, s + int(0.35 * SR)); tt = np.arange(e - s) / SR
        arp[s:e] += (np.sin(2*np.pi*f*tt) + 0.35*np.sin(4*np.pi*f*tt) + 0.15*np.sin(6*np.pi*f*tt)) * np.exp(-tt * 9)
    mix += 0.11 * arp / (np.max(np.abs(arp)) + 1e-9)
    bass = np.zeros(N)
    for k in range(int(dur / beat)):
        f = midi(chords[int(k * beat / bar) % 4][0] - 12)
        s = int(k * beat * SR); e = min(N, s + int(beat * SR)); tt = np.arange(e - s) / SR
        bass[s:e] += (np.sin(2*np.pi*f*tt) + 0.3*np.sin(4*np.pi*f*tt)) * np.exp(-tt * 3.5)
    mix += 0.22 * bass / (np.max(np.abs(bass)) + 1e-9)
    drums = np.zeros(N)
    for k in range(4, int(dur / beat)):
        s = int(k * beat * SR)
        if s >= N: break
        if k % 2 == 0:
            L = min(N - s, int(0.3 * SR)); tt = np.arange(L) / SR
            f = 120 * np.exp(-tt * 18) + 45
            drums[s:s+L] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
        else:
            L = min(N - s, int(0.18 * SR)); tt = np.arange(L) / SR
            nz = rng.standard_normal(L); nz = nz - np.concatenate([[0], nz[:-1]]) * 0.6
            drums[s:s+L] += 0.45 * nz * np.exp(-tt * 22) + 0.25 * np.sin(2*np.pi*190*tt) * np.exp(-tt * 30)
        for off in (0, 0.5):
            hs = int((k + off) * beat * SR); L = min(N - hs, int(0.05 * SR))
            if L <= 0: continue
            nz = rng.standard_normal(L); nz = nz - np.concatenate([[0], nz[:-1]])
            drums[hs:hs+L] += 0.12 * nz * np.exp(-np.arange(L) / SR * 80)
    mix = mix + 0.18 * drums / (np.max(np.abs(drums)) + 1e-9)
    for p in pops:
        s = int(p * SR); L = min(N - s, int(0.14 * SR))
        if L <= 0: continue
        tt = np.arange(L) / SR; f = 600 + 1400 * tt / 0.14
        mix[s:s+L] += 0.18 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 25)
    fi, fo = int(0.05 * SR), int(1.2 * SR)
    mix[:fi] *= np.linspace(0, 1, fi); mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.tanh(mix * 1.3); mix *= 0.89 / np.max(np.abs(mix))
    pcm = (np.stack([mix, mix], axis=1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main(spec_path, out_path):
    global W, H
    spec = json.load(open(spec_path))
    if spec.get("format") == "landscape":
        W, H = 1920, 1080
    tmp = tempfile.mkdtemp()
    scenes, start, pops, voices = [], 0.0, [], []
    for i, sc in enumerate(spec["scenes"]):
        vpath = os.path.join(tmp, f"v{i}.wav")
        vdur = say(sc["voice"], vpath)
        length = max(sc.get("min", 2.5), vdur + 0.5)
        scenes.append((start, start + length, sc))
        voices.append((vpath, start + 0.15))
        for el in sc["elements"]:
            if el.get("pop"):
                pops.append(start + el.get("at", 0))
        start += length
    dur = start

    video = os.path.join(tmp, "video.mp4")
    use_broll = any("broll" in sc for _, _, sc in scenes)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    credits = []
    if use_broll:
        clips, fc = [], []
        cred = {c["file"]: c for c in json.load(open(os.path.join(ROOT, "broll", "credits.json")))}
        last = None
        for i, (s0, e0, sc) in enumerate(scenes):
            name = sc.get("broll", last) or "money_counting_1"
            last = name
            cmd += ["-stream_loop", "-1", "-i", os.path.join(ROOT, "broll", name + ".mp4")]
            fc.append(f"[{i+1}:v]trim=duration={e0-s0:.3f},setpts=PTS-STARTPTS,"
                      f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1[b{i}]")
            c = cred.get(name + ".mp4")
            if c and c not in credits:
                credits.append(c)
        fc.append("".join(f"[b{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=1:a=0[bg]")
        fc.append("[bg][0:v]overlay=format=auto,format=yuv420p[v]")
        cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-t", f"{dur:.3f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", video]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(int(dur * FPS)):
        t = f / FPS
        if use_broll:
            ctx.set_operator(cairo.OPERATOR_CLEAR); ctx.paint(); ctx.set_operator(cairo.OPERATOR_OVER)
            ctx.set_source_rgba(*BG, 0.62); ctx.paint()
        else:
            ctx.set_source_rgb(*BG); ctx.paint()
        ctx.set_source_rgba(*COLORS["lime"], 0.9); ctx.rectangle(0, 0, W * t / dur, 14); ctx.fill()
        draw_text(ctx, "PENNY LOGIC", 40 if H > W else 30, int(H * 0.885) if H > W else H - 45, "soft", alpha=0.7)
        for s, e, sc in scenes:
            if s <= t < e:
                lt = t - s
                for el in sc["elements"]:
                    a = ease((lt - el.get("at", 0)) / 0.4)
                    if a <= 0: continue
                    if "count" in el:
                        c0, c1 = el["count"]
                        v = c0 + (c1 - c0) * ease((lt - el.get("at", 0)) / 1.2)
                        txt = el.get("fmt", "{:,.0f}").format(v)
                    else:
                        txt = el["text"]
                    draw_text(ctx, txt, el.get("size", 90), el["y"], el.get("color", "white"),
                              bold=el.get("bold", True), alpha=a, dy=(1 - a) * 40)
                break
        surf.flush(); ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close(); ff.wait()

    mpath = os.path.join(tmp, "music.wav")
    music(dur, pops, mpath)
    inputs = ["-i", video, "-i", mpath]
    chains, labels = [], []
    for i, (vp, at) in enumerate(voices):
        inputs += ["-i", vp]
        ms = int(at * 1000)
        chains.append(f"[{i+2}:a]adelay={ms}|{ms}[a{i}]"); labels.append(f"[a{i}]")
    fc = ";".join(chains) + ";" + "".join(labels) + \
        f"amix=inputs={len(labels)}:normalize=0,aformat=channel_layouts=stereo,volume=1.6,asplit=2[vo][sc];" \
        "[1:a]volume=0.36[mus];[mus][sc]sidechaincompress=threshold=0.05:ratio=2.5:attack=30:release=400[duck];" \
        "[duck][vo]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "0:v",
                    "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}",
                    "-movflags", "+faststart", out_path], check=True)
    if credits:
        with open(os.path.splitext(out_path)[0] + ".credits.txt", "w") as fh:
            fh.write("Stock footage (Pexels / Pixabay): " + "; ".join(
                f"{c['photographer']} ({c['source']})" for c in credits) + "\n")
    print(f"done {out_path} {dur:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
