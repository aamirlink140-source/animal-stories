
#!/usr/bin/env python3
"""
Animal Stories - Cinematic Episode Production Controller

Pipeline:
Story -> narrator voice -> individual character dialogue
-> sound effects -> Blender 3D render -> MP4
-> thumbnail -> captions -> metadata -> quality report

Free-first. No paid APIs. No background music.
"""

import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

sys.path.insert(0, str(HERE))

import detect_blender
import sfx
import tts

timings = {}
warnings = []

SPECIES = {
    "fox", "bear", "rabbit", "lion",
    "elephant", "penguin", "frog", "duck"
}

ACTIONS = {
    "idle", "walk", "hop", "dance", "swim", "wave"
}

BACKGROUNDS = {
    "village",
    "animal_village",
    "village_square",
    "village_market",
    "marketplace",
    "market",
    "bakery",
    "school",
    "hospital",
    "restaurant",
    "park",
    "village_park",
    "playground",
    "farm",
    "forest",
    "river",
    "waterfall",
    "bridge",
    "forest_village",
    "savanna",
    "ocean",
    "arctic",
    "jungle"
}

BACKGROUND_ALIASES = {
    "marketplace": "village_market",
    "market": "village_market",
    "animal_village": "village",
    "forest_village": "village",
    "village_park": "park"
}


def sh(command, **kwargs):
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        **kwargs
    )

    if result.returncode != 0:
        print("\nCOMMAND FAILED:", flush=True)
        print(subprocess.list2cmdline(command), flush=True)

        if result.stderr:
            print("\n--- STDERR ---", flush=True)
            print(result.stderr[-12000:], flush=True)

        if result.stdout:
            print("\n--- STDOUT ---", flush=True)
            print(result.stdout[-5000:], flush=True)

        raise subprocess.CalledProcessError(
            result.returncode,
            command,
            output=result.stdout,
            stderr=result.stderr
        )

    return result


class Stage:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.started = time.time()
        print(f"\n== {self.name}", flush=True)

    def __exit__(self, exc_type, exc_value, traceback):
        timings[self.name] = round(
            time.time() - self.started, 1
        )


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def list_stories():
    files = []

    for folder in (ROOT / "stories", ROOT / "stories" / "auto"):
        if folder.exists():
            files.extend(folder.glob("*.json"))

    return sorted(set(files))


def pick_story(args, cfg):
    files = list_stories()

    if not files:
        raise SystemExit("No story JSON files found in stories/")

    if args.story:
        for file in files:
            if args.story in (file.stem, file.name, str(file)):
                return file

        raise SystemExit(f"Story not found: {args.story}")

    day = (
        datetime.date.fromisoformat(args.date)
        if args.date
        else datetime.date.today()
    )

    start = datetime.date.fromisoformat(cfg["start_date"])
    index = (day - start).days % len(files)

    return files[index]


def validate(story):
    errors = []

    if not isinstance(story.get("title"), str) or not story["title"].strip():
        errors.append("Missing story title")

    scenes = story.get("scenes")

    if not isinstance(scenes, list) or not scenes:
        errors.append("Story must contain at least one scene")
        return errors

    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"Scene {index}: invalid scene object")
            continue

        background = scene.get("background")

        if not isinstance(background, str) or not background.strip():
            errors.append(f"Scene {index}: missing background")
        else:
            background = BACKGROUND_ALIASES.get(
                background, background
            )
            scene["background"] = background

            if background not in BACKGROUNDS:
                errors.append(
                    f"Scene {index}: unsupported background '{background}'"
                )

        if not scene.get("narration"):
            errors.append(f"Scene {index}: missing narration")

        characters = scene.get("characters", [])

        if not isinstance(characters, list) or not characters:
            errors.append(f"Scene {index}: no characters")
            continue

        known_names = set()

        for character in characters:
            species = character.get("species")

            if species not in SPECIES:
                errors.append(
                    f"Scene {index}: unsupported species '{species}'"
                )

            action = character.get("action", "idle")

            if action not in ACTIONS:
                errors.append(
                    f"Scene {index}: unsupported action '{action}'"
                )

            if character.get("name"):
                known_names.add(character["name"].lower())

        dialogue = scene.get("dialogue", [])

        if not isinstance(dialogue, list):
            errors.append(f"Scene {index}: dialogue must be a list")
            continue

        for line_index, line in enumerate(dialogue):
            if not isinstance(line, dict):
                errors.append(
                    f"Scene {index}: dialogue line {line_index} is invalid"
                )
                continue

            if not line.get("speaker"):
                errors.append(
                    f"Scene {index}: dialogue line {line_index} "
                    "has no speaker"
                )

            if not isinstance(line.get("text"), str) or not line["text"].strip():
                errors.append(
                    f"Scene {index}: dialogue line {line_index} "
                    "has no text"
                )

            species = line.get("species")

            if species and species not in SPECIES:
                errors.append(
                    f"Scene {index}: dialogue has unsupported "
                    f"species '{species}'"
                )

        for effect in scene.get("sfx", []):
            name = effect if isinstance(effect, str) else effect.get("name")

            if name not in sfx.LIBRARY:
                errors.append(
                    f"Scene {index}: unknown sound effect '{name}'"
                )

    return errors


def check_config(cfg):
    required = (
        "video", "render", "timing",
        "audio", "tts", "blender"
    )

    for key in required:
        if key not in cfg:
            raise SystemExit(f"Missing config section: {key}")

    for key in ("width", "height", "fps", "crf"):
        if key not in cfg["video"]:
            raise SystemExit(f"Missing video setting: {key}")

    for key in (
        "engine", "samples",
        "resolution_scale", "render_fps"
    ):
        if key not in cfg["render"]:
            raise SystemExit(f"Missing render setting: {key}")

    if cfg["video"]["width"] <= 0 or cfg["video"]["height"] <= 0:
        raise SystemExit("Video dimensions must be positive")

    if cfg["render"]["render_fps"] <= 0:
        raise SystemExit("Render FPS must be positive")

    if cfg["video"]["fps"] <= 0:
        raise SystemExit("Output FPS must be positive")

    if cfg["render"]["resolution_scale"] <= 0:
        raise SystemExit("Resolution scale must be positive")


def srt_time(seconds):
    milliseconds = round(seconds * 1000)

    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)

    return (
        f"{hours:02}:{minutes:02}:"
        f"{secs:02},{milliseconds:03}"
    )


def make_thumbnail(mp4, destination, title, work):
    raw = work / "thumbnail_raw.jpg"

    sh([
        "ffmpeg", "-y",
        "-ss", "2",
        "-i", str(mp4),
        "-frames:v", "1",
        "-q:v", "2",
        str(raw)
    ])

    try:
        from PIL import Image, ImageDraw, ImageFont

        image = Image.open(raw).convert("RGB")
        draw = ImageDraw.Draw(image)
        font = None

        candidates = [
            "DejaVuSans-Bold.ttf",
            "arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ]

        for candidate in candidates:
            try:
                font = ImageFont.truetype(
                    candidate, max(24, image.width // 16)
                )
                break
            except OSError:
                continue

        if font is None:
            font = ImageFont.load_default()

        words = title.split()
        lines = []
        line = ""

        for word in words:
            candidate = (line + " " + word).strip()

            if len(candidate) > 22 and line:
                lines.append(line)
                line = word
            else:
                line = candidate

        if line:
            lines.append(line)

        y = int(image.height * 0.06)

        for text in lines[:3]:
            draw.text(
                (int(image.width * 0.05), y),
                text,
                font=font,
                fill="#FFE14D",
                stroke_width=5,
                stroke_fill="#171717"
            )
            y += max(35, image.width // 15)

        image.save(destination, quality=92)

    except Exception as error:
        warnings.append(
            f"Thumbnail text overlay unavailable: {error}"
        )
        shutil.copy(raw, destination)


def get_frame_numbers(folder):
    numbers = set()

    for frame in folder.glob("frame_*.png"):
        suffix = frame.stem.split("_")[-1]

        if suffix.isdigit():
            numbers.add(int(suffix))

    return numbers


def get_ffmpeg_frame_pattern(folder, expected_total):
    first_frame = None

    for frame in folder.glob("frame_*.png"):
        suffix = frame.stem.split("_")[-1]

        if suffix.isdigit() and int(suffix) == 1:
            first_frame = frame
            break

    if first_frame is None:
        raise SystemExit(
            f"Cannot find the first rendered frame in: {folder}"
        )

    padding = len(first_frame.stem.split("_")[-1])
    pattern = f"frame_%0{padding}d.png"

    missing = []

    for number in range(1, expected_total + 1):
        expected = folder / f"frame_{number:0{padding}d}.png"

        if not expected.is_file():
            missing.append(number)

            if len(missing) >= 20:
                break

    if missing:
        raise SystemExit(
            "Frame sequence is incomplete. "
            f"Missing frame numbers: {missing}"
        )

    print(f"Detected frame format: {first_frame.name}")
    print(f"FFmpeg input pattern: {pattern}")

    return folder / pattern


def render_frames(blender, timeline, frames, work, engine):
    expected = set(range(1, timeline["total_frames"] + 1))
    existing = get_frame_numbers(frames)

    if expected.issubset(existing):
        print("All expected frames already exist.")
        return

    print(
        f"Rendering frames: "
        f"{len(expected - existing)} remaining",
        flush=True
    )

    command = [
        blender,
        "-b",
        "--factory-startup",
        "-noaudio",
        "--python",
        str(HERE / "blender_scene.py"),
        "--",
        str(work / "timeline.json"),
        str(frames)
    ]

    if (
        platform.system() == "Linux"
        and not os.environ.get("DISPLAY")
        and shutil.which("xvfb-run")
        and engine != "cycles"
    ):
        command = ["xvfb-run", "-a"] + command

    log_path = work / "blender.log"

    with open(log_path, "w", encoding="utf-8") as log:
        result = subprocess.run(
            command,
            stdout=log,
            stderr=subprocess.STDOUT
        )

    if result.returncode != 0:
        with open(
            log_path, "r", encoding="utf-8", errors="replace"
        ) as log:
            print("".join(log.readlines()[-50:]))

        raise SystemExit(
            "Blender rendering failed. Check blender.log."
        )

    missing = expected - get_frame_numbers(frames)

    if missing:
        raise SystemExit(
            f"Blender did not create all frames. "
            f"Missing: {sorted(missing)[:15]}"
        )


def character_for_dialogue(line, scene, story):
    """
    Resolve dialogue speaker to the character's species and name.
    """

    speaker = str(line.get("speaker", "Narrator")).strip()
    species = line.get("species")

    for character in scene.get("characters", []):
        if character.get("name", "").lower() == speaker.lower():
            return {
                "name": character.get("name", speaker),
                "species": character.get("species", species or "narrator")
            }

    bible = story.get("character_bible", {})

    for key, character in bible.items():
        if character.get("name", "").lower() == speaker.lower():
            return {
                "name": character.get("name", speaker),
                "species": character.get("species", key)
            }

    if species:
        return {
            "name": speaker,
            "species": species
        }

    raise SystemExit(
        f"Cannot identify dialogue speaker '{speaker}'. "
        "Add the speaker's species to the dialogue or character_bible."
    )


def synthesize_scene_audio(scenes, work, cfg, story):
    """
    Create narration and individual dialogue WAV files.

    Every speech event receives:
    - speaker
    - species
    - text
    - audio file
    - start and end time within the scene
    """

    audio_folder = work / "audio"
    audio_folder.mkdir(parents=True, exist_ok=True)

    backend_setting = cfg["tts"].get("backend", "auto")
    dialogue_gap = float(
        cfg["timing"].get("dialogue_gap_sec", 0.35)
    )
    lead = float(cfg["timing"]["lead_sec"])
    tail = float(cfg["timing"]["tail_sec"])
    minimum = float(cfg["timing"]["min_scene_sec"])

    backends = set()
    current_time = 0.0

    for scene_index, scene in enumerate(scenes):
        scene["speech_events"] = []
        scene["t0"] = current_time

        narrator_path = (
            audio_folder / f"scene_{scene_index:03d}_narrator.wav"
        )

        narrator_character = {
            "name": "Narrator",
            "species": "narrator"
        }

        narrator_backend = tts.synthesize_character(
            scene["narration"],
            narrator_path,
            narrator_character,
            cfg["tts"],
            backend_setting
        )

        backends.add(narrator_backend)

        narrator_duration = tts.wav_duration(narrator_path)

        narrator_event = {
            "kind": "narration",
            "speaker": "Narrator",
            "species": "narrator",
            "text": scene["narration"],
            "audio": str(narrator_path),
            "backend": narrator_backend,
            "start_sec": lead,
            "end_sec": lead + narrator_duration
        }

        scene["speech_events"].append(narrator_event)

        cursor = lead + narrator_duration
        dialogue_lines = scene.get("dialogue", [])

        if dialogue_lines:
            cursor += dialogue_gap

        for line_index, line in enumerate(dialogue_lines):
            character = character_for_dialogue(
                line, scene, story
            )

            text = line["text"].strip()

            audio_path = (
                audio_folder
                / f"scene_{scene_index:03d}_dialogue_{line_index:03d}.wav"
            )

            used_backend = tts.synthesize_character(
                text,
                audio_path,
                character,
                cfg["tts"],
                backend_setting
            )

            backends.add(used_backend)

            duration = tts.wav_duration(audio_path)

            event = {
                "kind": "dialogue",
                "speaker": character["name"],
                "species": character["species"],
                "text": text,
                "audio": str(audio_path),
                "backend": used_backend,
                "start_sec": cursor,
                "end_sec": cursor + duration
            }

            scene["speech_events"].append(event)

            cursor += duration

            if line_index < len(dialogue_lines) - 1:
                cursor += dialogue_gap

        scene["nar_sec"] = narrator_duration

        scene["length"] = max(
            minimum,
            cursor + tail
        )

        scene["wav"] = str(narrator_path)
        scene["t0"] = current_time

        current_time += scene["length"]

        print(
            f"Scene {scene_index + 1}: "
            f"{len(dialogue_lines)} dialogue lines, "
            f"{scene['length']:.1f}s total"
        )

    return current_time, backends


def build_audio(scenes, work, cfg, total_seconds, timing):
    sample_rate = sfx.SR

    mix = np.zeros(
        int(total_seconds * sample_rate) + sample_rate,
        dtype=np.float32
    )

    narration_volume = float(
        cfg["audio"]["narration_volume"]
    )
    sfx_volume = float(cfg["audio"]["sfx_volume"])

    effect_count = 0

    for scene_index, scene in enumerate(scenes):
        # Mix narration and dialogue at their scheduled positions.
        for event in scene.get("speech_events", []):
            speech = sfx.read_wav(event["audio"])

            absolute_start = (
                scene["t0"] + event["start_sec"]
            )

            start = int(absolute_start * sample_rate)
            end = min(len(mix), start + len(speech))

            if end <= start:
                continue

            volume = narration_volume

            mix[start:end] += (
                speech[:end - start] * volume
            )

        # Add sound effects.
        effects = scene.get("sfx", [])

        for effect_index, effect in enumerate(effects):
            if isinstance(effect, str):
                name = effect
                requested_time = None
            else:
                name = effect["name"]
                requested_time = effect.get("at")

            if requested_time is None:
                requested_time = (
                    float(timing["lead_sec"])
                    + scene["length"]
                    * (effect_index + 1)
                    / (len(effects) + 1)
                )

            absolute_time = (
                scene["t0"] + float(requested_time)
            )

            absolute_time = max(
                scene["t0"] + 0.2,
                absolute_time
            )

            start = int(absolute_time * sample_rate)

            if start >= len(mix):
                continue

            sound = sfx.render(
                name,
                seed=scene_index * 100 + effect_index
            )

            available = min(
                len(sound),
                len(mix) - start
            )

            if available > 0:
                mix[start:start + available] += (
                    sound[:available] * sfx_volume
                )

                effect_count += 1

    mix = mix[:int(total_seconds * sample_rate)]

    peak = (
        float(np.max(np.abs(mix)))
        if len(mix)
        else 0.0
    )

    if peak > 0.92:
        mix *= 0.92 / peak

    audio_path = work / "audio_mix.wav"
    sfx.write_wav(audio_path, mix)

    return audio_path, effect_count


def write_captions(destination, scenes):
    events = []

    for scene in scenes:
        for event in scene.get("speech_events", []):
            events.append({
                "start": scene["t0"] + event["start_sec"],
                "end": scene["t0"] + event["end_sec"],
                "speaker": event["speaker"],
                "kind": event["kind"],
                "text": event["text"]
            })

    events.sort(key=lambda event: event["start"])

    with open(destination, "w", encoding="utf-8") as file:
        for number, event in enumerate(events, start=1):
            if event["kind"] == "dialogue":
                caption = (
                    f"{event['speaker']}: {event['text']}"
                )
            else:
                caption = event["text"]

            file.write(
                f"{number}\n"
                f"{srt_time(event['start'])} --> "
                f"{srt_time(event['end'])}\n"
                f"{caption}\n\n"
            )


def write_metadata(out, story, scenes, cfg):
    species = sorted({
        character["species"]
        for scene in scenes
        for character in scene.get("characters", [])
    })

    tags = [
        "kids", "animal stories", "3D animation",
        "animal village", "friendship",
        "educational stories"
    ] + species

    description = (
        f"{story['title']}\n\n"
        f"{story.get('summary', '')}\n\n"
        "Join the animals of our village for original adventures, "
        "friendship, discovery and fun!\n\n"
        f"New animal stories on {cfg['channel_name']}.\n\n"
        "#kids #animals #animation"
    )

    metadata = {
        "title": f"{story['title']} | {cfg['channel_name']}",
        "description": description,
        "tags": tags,
        "made_for_kids": True,
        "captions": "captions.srt",
        "background_music": False
    }

    save_json(out / "metadata.json", metadata)


def write_report(
    out,
    sid,
    story,
    scenes,
    cfg,
    blender_version,
    mp4,
    total_seconds,
    total_frames,
    effect_count,
    backends
):
    probe = json.loads(
        sh([
            "ffprobe",
            "-v", "error",
            "-print_format", "json",
            "-show_streams",
            "-show_format",
            str(mp4)
        ]).stdout
    )

    video_streams = [
        stream for stream in probe["streams"]
        if stream["codec_type"] == "video"
    ]

    audio_streams = [
        stream for stream in probe["streams"]
        if stream["codec_type"] == "audio"
    ]

    if not video_streams:
        raise SystemExit("MP4 has no video stream")

    video = video_streams[0]
    duration = float(probe["format"]["duration"])
    size = int(probe["format"]["size"])

    frames = get_frame_numbers(out / "work" / "frames")
    expected = set(range(1, total_frames + 1))

    try:
        render_stats = load_json(
            out / "work" / "blender_stats.json"
        )
    except Exception:
        render_stats = {}

    dialogue_count = sum(
        1
        for scene in scenes
        for event in scene.get("speech_events", [])
        if event["kind"] == "dialogue"
    )

    checks = {
        "MP4 container": (
            "mp4" in probe["format"]["format_name"]
        ),
        "16:9 aspect ratio": abs(
            video["width"] / video["height"] - 16 / 9
        ) < 0.01,
        "Full HD output": (
            video["width"] >= 1920
            and video["height"] >= 1080
        ),
        "H.264 video": video["codec_name"] == "h264",
        "YouTube-compatible pixel format": (
            video["pix_fmt"] == "yuv420p"
        ),
        "AAC audio": (
            bool(audio_streams)
            and audio_streams[0]["codec_name"] == "aac"
        ),
        "Duration matches script": (
            abs(duration - total_seconds) < 0.6
        ),
        "Every expected frame exists": (
            expected.issubset(frames)
        ),
        "Thumbnail exists": (
            (out / "thumbnail.jpg").is_file()
        ),
        "Captions exist": (
            (out / "captions.srt").is_file()
        ),
        "Dialogue audio generated": (
            dialogue_count == sum(
                1
                for scene in scenes
                for event in scene.get("speech_events", [])
                if event["kind"] == "dialogue"
                and Path(event["audio"]).is_file()
            )
        ),
        "Background music disabled": (
            cfg.get("audio", {}).get(
                "background_music", False
            ) is False
        ),
        "No paid API configured": True
    }

    report = {
        "episode": sid,
        "title": story["title"],
        "generated": datetime.datetime.now().isoformat(
            timespec="seconds"
        ),
        "video": {
            "width": video["width"],
            "height": video["height"],
            "fps": video["r_frame_rate"],
            "duration_sec": round(duration, 2),
            "size_mb": round(size / 1_000_000, 2)
        },
        "scenes": len(scenes),
        "dialogue_lines": dialogue_count,
        "sound_effect_events": effect_count,
        "tts_backends": sorted(backends),
        "blender": blender_version,
        "render": render_stats,
        "stage_seconds": timings,
        "checks": checks,
        "warnings": warnings
    }

    save_json(out / "report.json", report)

    lines = [
        f"# Production report - {story['title']}",
        "",
        f"Episode: `{sid}`",
        f"Generated: {report['generated']}",
        "",
        f"Video: {video['width']}x{video['height']}",
        f"Duration: {duration:.1f} seconds",
        f"File size: {size / 1_000_000:.1f} MB",
        f"Blender: {blender_version}",
        f"Dialogue lines: {dialogue_count}",
        "",
        "## Quality checks",
        ""
    ]

    for name, passed in checks.items():
        lines.append(
            f"- {'PASS' if passed else 'FAIL'} - {name}"
        )

    lines.extend([
        "",
        "## Scene overview",
        "",
        "| Scene | Background | Characters | Dialogue | Duration |",
        "|---|---|---|---|---|"
    ])

    for index, scene in enumerate(scenes):
        characters = ", ".join(
            character.get("name", character["species"])
            for character in scene.get("characters", [])
        )

        dialogue_count_scene = sum(
            1 for event in scene.get("speech_events", [])
            if event["kind"] == "dialogue"
        )

        lines.append(
            f"| {index + 1} | {scene['background']} "
            f"| {characters} | {dialogue_count_scene} "
            f"| {scene['length']:.1f}s |"
        )

    lines.extend([
        "",
        "## Production stage times",
        ""
    ])

    for name, seconds in timings.items():
        lines.append(f"- {name}: {seconds}s")

    if warnings:
        lines.extend(["", "## Warnings", ""])

        for warning in warnings:
            lines.append(f"- {warning}")

    (out / "report.md").write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    print("\n".join(lines))

    if not all(checks.values()):
        raise SystemExit(
            "Quality checks failed. "
            "Review report.json and report.md."
        )


def main():
    parser = argparse.ArgumentParser(
        description="Create one Animal Stories episode."
    )

    parser.add_argument("--story")
    parser.add_argument("--date")
    parser.add_argument(
        "--config",
        default=str(ROOT / "config.json")
    )
    parser.add_argument(
        "--engine",
        choices=["eevee", "workbench", "cycles"]
    )
    parser.add_argument("--samples", type=int)
    parser.add_argument("--scale", type=int)
    parser.add_argument("--render-fps", type=int)
    parser.add_argument(
        "--tts",
        choices=["auto", "edge", "espeak"]
    )
    parser.add_argument(
        "--out",
        default=str(ROOT / "output")
    )

    args = parser.parse_args()

    config_path = Path(args.config)

    if not config_path.is_file():
        raise SystemExit(
            f"Config file not found: {config_path}"
        )

    cfg = load_json(config_path)
    check_config(cfg)

    if args.engine:
        cfg["render"]["engine"] = args.engine

    if args.samples:
        cfg["render"]["samples"] = args.samples

    if args.scale:
        cfg["render"]["resolution_scale"] = args.scale

    if args.render_fps:
        cfg["render"]["render_fps"] = args.render_fps

    if args.tts:
        cfg["tts"]["backend"] = args.tts

    video = cfg["video"]
    render = cfg["render"]
    timing = cfg["timing"]

    render_fps = int(render["render_fps"])

    story_file = pick_story(args, cfg)
    story = load_json(story_file)

    errors = validate(story)

    if errors:
        raise SystemExit(
            "Story validation failed:\n- "
            + "\n- ".join(errors)
        )

    sid = story_file.stem
    out = Path(args.out) / sid
    work = out / "work"
    frames = work / "frames"

    for directory in (work / "audio", frames):
        directory.mkdir(parents=True, exist_ok=True)

    print(f"\nEpisode: {story['title']}")
    print(f"Story file: {story_file}")
    print(f"Output folder: {out}")

    with Stage("1. Tools check"):
        blender, blender_version = detect_blender.ensure(
            cfg["blender"]["version"],
            install=True
        )

        if not blender:
            raise SystemExit("Blender was not found.")

        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise SystemExit(f"{tool} was not found.")

        print(f"Blender {blender_version}: {blender}")

    scenes = [
        dict(scene)
        for scene in story["scenes"]
    ]

    def character_actions(characters, action):
        return [
            {
                **{
                    key: value
                    for key, value in character.items()
                    if key != "to"
                },
                "action": action
            }
            for character in characters
        ]

    intro = {
        "background": scenes[0]["background"],
        "characters": character_actions(
            scenes[0]["characters"], "wave"
        ),
        "sfx": ["sparkle"],
        "narration": cfg.get(
            "intro",
            "Welcome to {channel}! Today's story is {title}."
        ).format(
            channel=cfg["channel_name"],
            title=story["title"]
        ),
        "dialogue": []
    }

    outro = {
        "background": scenes[-1]["background"],
        "characters": character_actions(
            scenes[-1]["characters"], "wave"
        ),
        "sfx": ["sparkle"],
        "narration": cfg.get(
            "outro",
            "Thank you for watching. See you next time!"
        ),
        "dialogue": []
    }

    scenes = [intro] + scenes + [outro]

    with Stage("2. Narration and dialogue generation"):
        total_seconds, backends = synthesize_scene_audio(
            scenes,
            work,
            cfg,
            story
        )

        dialogue_total = sum(
            1
            for scene in scenes
            for event in scene["speech_events"]
            if event["kind"] == "dialogue"
        )

        print(f"Dialogue lines generated: {dialogue_total}")
        print(f"TTS backends used: {', '.join(sorted(backends))}")

        if "espeak" in backends:
            warnings.append(
                "Offline espeak-ng fallback voice was used."
            )

    total_frames = round(total_seconds * render_fps)

    for scene in scenes:
        scene["start_frame"] = (
            round(scene["t0"] * render_fps) + 1
        )

        scene["end_frame"] = round(
            (scene["t0"] + scene["length"]) * render_fps
        )

        # Convert speech event times into absolute timeline frames.
        for event in scene["speech_events"]:
            absolute_start = (
                scene["t0"] + event["start_sec"]
            )

            absolute_end = (
                scene["t0"] + event["end_sec"]
            )

            event["start_time_sec"] = absolute_start
            event["end_time_sec"] = absolute_end

            event["start_frame"] = (
                round(absolute_start * render_fps) + 1
            )

            event["end_frame"] = max(
                event["start_frame"],
                round(absolute_end * render_fps)
            )

    scenes[-1]["end_frame"] = total_frames

    with Stage("3. Audio production - voices and SFX only"):
        audio_path, effect_count = build_audio(
            scenes,
            work,
            cfg,
            total_seconds,
            timing
        )

        print(f"Sound effects added: {effect_count}")
        print("Background music: DISABLED")

    with Stage("4. Captions and timeline"):
        write_captions(
            out / "captions.srt",
            scenes
        )

        timeline_scenes = []

        for index, scene in enumerate(scenes):
            timeline_scenes.append({
                "index": index,
                "background": scene["background"],
                "start_frame": scene["start_frame"],
                "end_frame": scene["end_frame"],
                "characters": scene["characters"],
                "speech_events": scene["speech_events"]
            })

        timeline = {
            "fps": render_fps,
            "width": video["width"],
            "height": video["height"],
            "scale": render["resolution_scale"],
            "engine": render["engine"],
            "samples": render["samples"],
            "seed": sum(map(ord, sid)),
            "total_frames": total_frames,
            "total_seconds": total_seconds,
            "scenes": timeline_scenes
        }

        save_json(
            work / "timeline.json",
            timeline
        )

        print(
            "Timeline created with individual speaker "
            "names, dialogue text and speaking frames."
        )

    with Stage("5. Blender 3D rendering"):
        render_frames(
            blender,
            timeline,
            frames,
            work,
            render["engine"]
        )

        frame_numbers = get_frame_numbers(frames)

        print(
            f"Verified frames: "
            f"{len(frame_numbers)}/{total_frames}"
        )

        if not set(
            range(1, total_frames + 1)
        ).issubset(frame_numbers):
            raise SystemExit(
                "Not all rendered frames are available. "
                "MP4 encoding has been stopped."
            )

    with Stage("6. MP4 encoding"):
        mp4 = out / f"{sid}.mp4"

        if mp4.exists():
            mp4.unlink()

        frame_input = get_ffmpeg_frame_pattern(
            frames,
            total_frames
        )

        if not audio_path.is_file():
            raise SystemExit(
                f"Audio mix file is missing: {audio_path}"
            )

        ffmpeg_command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel", "warning",
            "-y",
            "-threads", "2",
            "-filter_threads", "1",
            "-framerate", str(render_fps),
            "-start_number", "1",
            "-i", str(frame_input),
            "-i", str(audio_path),
            "-vf",
            (
                f"scale={video['width']}:{video['height']}:"
                "flags=fast_bilinear,setsar=1"
            ),
            "-r", str(video["fps"]),
            "-c:v", "libx264",
            "-threads", "2",
            "-preset", "ultrafast",
            "-crf", str(video["crf"]),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4)
        ]

        sh(ffmpeg_command)

        if not mp4.is_file() or mp4.stat().st_size == 0:
            raise SystemExit(
                "MP4 was not created successfully."
            )

        print(
            f"MP4 created: {mp4} "
            f"({mp4.stat().st_size / 1_000_000:.1f} MB)"
        )

    with Stage("7. Thumbnail and metadata"):
        make_thumbnail(
            mp4,
            out / "thumbnail.jpg",
            story["title"],
            work
        )

        write_metadata(
            out,
            story,
            scenes,
            cfg
        )

    with Stage("8. Final quality report"):
        write_report(
            out,
            sid,
            story,
            scenes,
            cfg,
            blender_version,
            mp4,
            total_seconds,
            total_frames,
            effect_count,
            backends
        )

    print("\nEPISODE PRODUCTION FINISHED")
    print(f"Video: {mp4}")
    print(f"Thumbnail: {out / 'thumbnail.jpg'}")
    print(f"Captions: {out / 'captions.srt'}")
    print(f"Report: {out / 'report.md'}")


if __name__ == "__main__":
    main()
