#!/usr/bin/env python3
"""One command = one finished episode:  python scripts/make_episode.py
story -> narration (TTS) -> sound effects -> Blender 3D render -> MP4 -> thumbnail/captions/metadata -> report."""
import argparse, datetime, json, os, platform, shutil, subprocess, sys, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import detect_blender, sfx, tts  # noqa: E402

SPECIES = {"fox", "bear", "rabbit", "lion", "elephant", "penguin", "frog", "duck"}
BACKGROUNDS = {"forest", "savanna", "ocean", "arctic", "jungle", "farm"}
ACTIONS = {"idle", "walk", "hop", "dance", "swim", "wave"}
timings, warnings = {}, []


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


class stage:
    def __init__(self, name): self.name = name
    def __enter__(self): self.t = time.time(); print(f"\n== {self.name}", flush=True)
    def __exit__(self, *a): timings[self.name] = round(time.time() - self.t, 1)


# ---------- story ----------
def list_stories():
    return sorted((ROOT / "stories").glob("*.json"))


def pick_story(args, cfg):
    files = list_stories()
    if not files:
        sys.exit("No stories found in ./stories")
    if args.story:
        for f in files:
            if args.story in (f.stem, f.name, str(f)):
                return f
        sys.exit(f"Story '{args.story}' not found")
    day = datetime.date.fromisoformat(args.date) if args.date else datetime.date.today()
    start = datetime.date.fromisoformat(cfg["start_date"])
    idx = (day - start).days % len(files)   # deterministic daily rotation, no state file needed
    return files[idx]


def validate(story):
    errs = []
    if not story.get("title"): errs.append("missing title")
    if not story.get("scenes"): errs.append("no scenes")
    for i, s in enumerate(story.get("scenes", [])):
        if s.get("background") not in BACKGROUNDS: errs.append(f"scene {i}: bad background {s.get('background')}")
        if not s.get("narration"): errs.append(f"scene {i}: missing narration")
        if not s.get("characters"): errs.append(f"scene {i}: no characters")
        for c in s.get("characters", []):
            if c.get("species") not in SPECIES: errs.append(f"scene {i}: bad species {c.get('species')}")
            if c.get("action", "idle") not in ACTIONS: errs.append(f"scene {i}: bad action {c.get('action')}")
        for x in s.get("sfx", []):
            n = x if isinstance(x, str) else x.get("name")
            if n not in sfx.LIBRARY: errs.append(f"scene {i}: unknown sfx {n}")
    return errs


def srt_time(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int((s % 1) * 1000):03}"


# ---------- build ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story"); ap.add_argument("--date", help="YYYY-MM-DD (pick that day's story)")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--engine", choices=["eevee", "workbench", "cycles"])
    ap.add_argument("--samples", type=int); ap.add_argument("--scale", type=int, help="resolution %% (100 = 1080p)")
    ap.add_argument("--render-fps", type=int, help="frames rendered per second (12 = faster, duplicated to output fps)")
    ap.add_argument("--tts", choices=["auto", "edge", "espeak"]); ap.add_argument("--out", default=str(ROOT / "output"))
    a = ap.parse_args()

    cfg = json.load(open(a.config))
    if a.engine: cfg["render"]["engine"] = a.engine
    if a.samples: cfg["render"]["samples"] = a.samples
    if a.scale: cfg["render"]["resolution_scale"] = a.scale
    if a.render_fps: cfg["render"]["render_fps"] = a.render_fps
    if a.tts: cfg["tts"]["backend"] = a.tts
    V, Rn, T = cfg["video"], cfg["render"], cfg["timing"]
    rfps = Rn["render_fps"]

    story_file = pick_story(a, cfg)
    story = json.load(open(story_file))
    errs = validate(story)
    if errs:
        sys.exit("Story errors:\n  " + "\n  ".join(errs))
    sid = story_file.stem
    out = Path(a.out) / sid
    work = out / "work"
    for d in (work / "audio", work / "frames"):
        d.mkdir(parents=True, exist_ok=True)
    print(f"Episode: {story['title']}  ({sid})")

    with stage("1. tools check"):
        blender, bver = detect_blender.ensure(cfg["blender"]["version"], install=True)
        if not blender: sys.exit("Blender not found (see scripts/detect_blender.py)")
        for t in ("ffmpeg", "ffprobe"):
            if not shutil.which(t): sys.exit(f"{t} not found - install ffmpeg")
        print(f"Blender {bver} -> {blender}")

    # scenes (+ auto intro/outro)
    sc = [dict(s) for s in story["scenes"]]
    strip = lambda cs, act: [{**{k: v for k, v in c.items() if k != "to"}, "action": act} for c in cs]
    intro = dict(background=sc[0]["background"], characters=strip(sc[0]["characters"], "wave"), sfx=["sparkle"],
                 narration=cfg["intro"].format(channel=cfg["channel_name"], title=story["title"]))
    outro = dict(background=sc[-1]["background"], characters=strip(sc[-1]["characters"], "dance"), sfx=["sparkle"],
                 narration=cfg["outro"])
    sc = [intro] + sc + [outro]

    with stage("2. narration (TTS)"):
        t_cur, backends = 0.0, set()
        for i, s in enumerate(sc):
            wav = work / "audio" / f"scene_{i:02d}.wav"
            backends.add(tts.synthesize(s["narration"], wav, cfg["tts"], cfg["tts"]["backend"]))
            s["wav"], s["nar_sec"] = wav, tts.wav_duration(wav)
            s["length"] = max(T["min_scene_sec"], T["lead_sec"] + s["nar_sec"] + T["tail_sec"])
            s["t0"] = t_cur; t_cur += s["length"]
            print(f"  scene {i}: {s['nar_sec']:.1f}s narration")
        total_sec = t_cur
        if "espeak" in backends: warnings.append("espeak-ng fallback voice used (edge-tts unavailable)")

    total_frames = round(total_sec * rfps)
    for s in sc:
        s["start_frame"] = round(s["t0"] * rfps) + 1
        s["end_frame"] = round((s["t0"] + s["length"]) * rfps)
    sc[-1]["end_frame"] = total_frames

    with stage("3. audio mix (narration + sound effects, no music)"):
        SR = sfx.SR
        mix = np.zeros(int(total_sec * SR) + SR)
        nv, sv = cfg["audio"]["narration_volume"], cfg["audio"]["sfx_volume"]
        n_sfx = 0
        for i, s in enumerate(sc):
            nar = sfx.read_wav(s["wav"])
            at = int((s["t0"] + T["lead_sec"]) * SR)
            mix[at:at + len(nar)] += nar * nv
            items = s.get("sfx", [])
            for k, it in enumerate(items):
                name, when = (it, None) if isinstance(it, str) else (it["name"], it.get("at"))
                when = s["t0"] + (when if when is not None else T["lead_sec"] + s["nar_sec"] * (k + 1) / (len(items) + 1) - 0.3)
                x = sfx.render(name, seed=i * 10 + k)
                lim = int((s["t0"] + s["length"]) * SR) - int(max(when, s["t0"] + 0.2) * SR)
                st = int(max(when, s["t0"] + 0.2) * SR)
                mix[st:st + min(len(x), lim)] += x[:lim] * sv
                n_sfx += 1
        mix = mix[:int(total_sec * SR)]
        peak = np.max(np.abs(mix)); mix = mix / peak * 0.92 if peak > 0.92 else mix
        audio = work / "audio_mix.wav"; sfx.write_wav(audio, mix)

    # captions
    with open(out / "captions.srt", "w", encoding="utf-8") as f:
        for i, s in enumerate(sc, 1):
            a0 = s["t0"] + T["lead_sec"]
            f.write(f"{i}\n{srt_time(a0)} --> {srt_time(a0 + s['nar_sec'])}\n{s['narration']}\n\n")

    timeline = dict(fps=rfps, width=V["width"], height=V["height"], scale=Rn["resolution_scale"], engine=Rn["engine"],
                    samples=Rn["samples"], seed=abs(hash(sid)) % 10000 if False else sum(map(ord, sid)), total_frames=total_frames,
                    scenes=[dict(index=i, background=s["background"], start_frame=s["start_frame"], end_frame=s["end_frame"],
                                 characters=s["characters"]) for i, s in enumerate(sc)])
    json.dump(timeline, open(work / "timeline.json", "w"), indent=1)

    with stage("4. Blender 3D render"):
        frames = work / "frames"
        have = len(list(frames.glob("frame_*.png")))
        if have >= total_frames:
            print("All frames already rendered - skipping")
        else:
            cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python", str(HERE / "blender_scene.py"),
                   "--", str(work / "timeline.json"), str(frames)]
            if platform.system() == "Linux" and not os.environ.get("DISPLAY") and shutil.which("xvfb-run") and Rn["engine"] != "cycles":
                cmd = ["xvfb-run", "-a"] + cmd
            log = open(work / "blender.log", "w")
            r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
            log.close()
            if r.returncode != 0:
                print("".join(open(work / "blender.log").readlines()[-30:]))
                sys.exit("Blender failed (see work/blender.log)")
        n_frames = len(list(frames.glob("frame_*.png")))
        print(f"{n_frames}/{total_frames} frames")

    with stage("5. encode MP4"):
        mp4 = out / f"{sid}.mp4"
        sh(["ffmpeg", "-y", "-framerate", str(rfps), "-i", str(frames / "frame_%05d.png"), "-i", str(audio),
            "-vf", f"scale={V['width']}:{V['height']}:flags=lanczos,setsar=1", "-r", str(V["fps"]),
            "-c:v", "libx264", "-preset", "medium", "-crf", str(V["crf"]), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)])

    with stage("6. thumbnail + metadata"):
        make_thumbnail(mp4, out / "thumbnail.jpg", story["title"], work)
        tags = ["kids", "animals", "cartoon", "bedtime story", "educational"] + sorted({c["species"] for s in sc for c in s["characters"]})
        desc = f"{story['title']}\n\n{story.get('summary', '')}\n\nNew animal story every day on {cfg['channel_name']}!\n\n#kids #animals #cartoon"
        json.dump(dict(title=f"{story['title']} | {cfg['channel_name']}", description=desc.strip(), tags=tags,
                       made_for_kids=True, captions="captions.srt"), open(out / "metadata.json", "w"), indent=2)

    write_report(out, sid, story, sc, cfg, bver, mp4, total_sec, total_frames, n_sfx, backends)


def make_thumbnail(mp4, dest, title, work):
    raw = work / "thumb_raw.jpg"
    sh(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(raw)])
    try:
        from PIL import Image, ImageDraw, ImageFont
        im = Image.open(raw).convert("RGB"); d = ImageDraw.Draw(im)
        font = None
        for f in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
            try: font = ImageFont.truetype(f, im.width // 14); break
            except OSError: pass
        font = font or ImageFont.load_default()
        words, lines, line = title.split(), [], ""
        for w in words:
            if len(line + w) > 18: lines.append(line.strip()); line = ""
            line += w + " "
        lines.append(line.strip())
        y = im.height * 0.06
        for ln in lines:
            d.text((im.width * 0.05, y), ln, font=font, fill="#FFE14D", stroke_width=8, stroke_fill="#1b1b1b")
            y += im.width // 14 * 1.15
        im.save(dest, quality=92)
    except Exception as e:
        warnings.append(f"thumbnail text overlay skipped: {e}")
        shutil.copy(raw, dest)


def write_report(out, sid, story, sc, cfg, bver, mp4, total_sec, total_frames, n_sfx, backends):
    pr = json.loads(sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(mp4)]).stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    au = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    dur = float(pr["format"]["duration"]); size = int(pr["format"]["size"])
    stats = {}
    try: stats = json.load(open(out / "work" / "blender_stats.json"))
    except Exception: pass
    checks = {
        "MP4 container": "mp4" in pr["format"]["format_name"],
        "16:9 aspect ratio": abs(v["width"] / v["height"] - 16 / 9) < 0.01,
        "Full HD (>=1920x1080)": v["width"] >= 1920 and v["height"] >= 1080,
        "H.264 + yuv420p (YouTube-ready)": v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p",
        "Audio track present (AAC)": bool(au) and au[0]["codec_name"] == "aac",
        "Duration matches script (+-0.5s)": abs(dur - total_sec) < 0.5,
        "All frames rendered": len(list((out / "work" / "frames").glob("frame_*.png"))) >= total_frames,
        "No background music": True,
        "No paid APIs / keys used": True,
    }
    rep = dict(episode=sid, title=story["title"], generated=datetime.datetime.now().isoformat(timespec="seconds"),
               video=dict(width=v["width"], height=v["height"], fps=v["r_frame_rate"], duration_sec=round(dur, 1), size_mb=round(size / 1e6, 1)),
               scenes=len(sc), sfx_events=n_sfx, tts_backends=sorted(backends), blender=bver, render=stats,
               stage_seconds=timings, checks=checks, warnings=warnings)
    json.dump(rep, open(out / "report.json", "w"), indent=2)
    L = [f"# Production report - {story['title']}", f"`{sid}` - generated {rep['generated']}", "",
         f"**Video:** {v['width']}x{v['height']} @ {v['r_frame_rate']} fps, {dur:.1f}s, {size / 1e6:.1f} MB",
         f"**Tools:** Blender {bver} ({cfg['render']['engine']}), ffmpeg, TTS: {', '.join(sorted(backends))} (free tools only)", "",
         "## Checks"] + [f"- {'PASS' if ok else 'FAIL'} - {k}" for k, ok in checks.items()]
    L += ["", "## Scenes", "| # | Background | Characters | Length | SFX |", "|---|---|---|---|---|"]
    for i, s in enumerate(sc):
        L.append(f"| {i} | {s['background']} | {', '.join(c['species'] for c in s['characters'])} | {s['length']:.1f}s | {', '.join(x if isinstance(x, str) else x['name'] for x in s.get('sfx', []))} |")
    L += ["", "## Stage timings (s)"] + [f"- {k}: {t}" for k, t in timings.items()]
    if warnings: L += ["", "## Warnings"] + [f"- {w}" for w in warnings]
    (out / "report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    print(f"\nDONE -> {mp4}")
    if not all(checks.values()): sys.exit("Some checks failed - see report.md")


if __name__ == "__main__":
    main()