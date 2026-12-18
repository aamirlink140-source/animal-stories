
#!/usr/bin/env python3
"""
Animal Stories - Voice Production System

Features:
- Free Microsoft Edge TTS voices (no API key).
- Offline espeak-ng fallback.
- Different voice settings for recurring characters.
- Narrator and character dialogue support.
- WAV output compatible with the production controller.
- No background music.
"""

import asyncio
import shutil
import subprocess
import wave

from pathlib import Path


SAMPLE_RATE = 44100

BACKENDS = {
    "edge": "_edge",
    "espeak": "_espeak"
}


def _run(command, timeout=120):
    subprocess.run(
        command,
        check=True,
        capture_output=True,
        timeout=timeout
    )


def to_wav(source, destination):
    """Convert audio to standard mono 44.1 kHz WAV."""

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    _run([
        "ffmpeg",
        "-y",
        "-i", str(source),
        "-vn",
        "-ar", str(SAMPLE_RATE),
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(destination)
    ])


def wav_duration(path):
    """Return WAV duration in seconds."""

    with wave.open(str(path), "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def _edge(text, out_wav, cfg):
    """Generate speech using free Edge TTS voices."""

    import edge_tts

    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    mp3 = out_wav.with_suffix(".mp3")

    voice = cfg.get("edge_voice", "en-US-AnaNeural")
    rate = cfg.get("edge_rate", "-5%")
    pitch = cfg.get("edge_pitch", "+0Hz")

    async def generate():
        communication = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch
        )

        await asyncio.wait_for(
            communication.save(str(mp3)),
            timeout=120
        )

    last_error = None

    for attempt in range(3):
        try:
            try:
                asyncio.run(generate())
            except RuntimeError:
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(generate())
                finally:
                    loop.close()

            if not mp3.exists() or mp3.stat().st_size == 0:
                raise RuntimeError("Edge TTS created an empty audio file")

            to_wav(mp3, out_wav)
            return

        except Exception as error:
            last_error = error

            if mp3.exists():
                mp3.unlink()

    raise RuntimeError(
        f"Edge TTS failed after three attempts: {last_error}"
    )


def _espeak(text, out_wav, cfg):
    """Generate speech offline with espeak-ng."""

    executable = (
        shutil.which("espeak-ng")
        or shutil.which("espeak")
    )

    if not executable:
        raise RuntimeError("espeak-ng is not installed")

    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    raw_wav = out_wav.with_suffix(".raw.wav")

    voice = cfg.get("espeak_voice", "en+f3")
    speed = int(cfg.get("espeak_speed", 140))
    pitch = int(cfg.get("espeak_pitch", 70))

    _run([
        executable,
        "-v", voice,
        "-s", str(speed),
        "-p", str(pitch),
        "-a", "170",
        "-w", str(raw_wav),
        text
    ])

    to_wav(raw_wav, out_wav)

    if raw_wav.exists():
        raw_wav.unlink()


def _voice_config(cfg, voice_settings=None):
    """Combine default voice settings with optional character settings."""

    result = dict(cfg or {})

    if voice_settings:
        result.update(voice_settings)

    return result


def synthesize(
    text,
    out_wav,
    cfg,
    backend="auto",
    voice_settings=None
):
    """
    Generate one speech recording.

    Existing calls remain compatible:
        synthesize(text, wav, cfg, "auto")

    Optional character voice:
        synthesize(
            text,
            wav,
            cfg,
            "auto",
            voice_settings={"edge_voice": "en-US-GuyNeural"}
        )
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Speech text cannot be empty")

    settings = _voice_config(cfg, voice_settings)

    if backend == "auto":
        order = ["edge", "espeak"]
    elif backend in ("edge", "espeak"):
        order = [backend]
    else:
        raise ValueError(f"Unknown TTS backend: {backend}")

    errors = []

    for name in order:
        try:
            if name == "edge":
                _edge(text.strip(), out_wav, settings)

            elif name == "espeak":
                _espeak(text.strip(), out_wav, settings)

            if not Path(out_wav).exists():
                raise RuntimeError("Speech output file was not created")

            if wav_duration(out_wav) <= 0:
                raise RuntimeError("Speech output contains no audio")

            return name

        except Exception as error:
            errors.append(f"{name}: {error}")

    raise RuntimeError(
        "No TTS backend worked: " + " | ".join(errors)
    )


# -------------------------------------------------
# CHARACTER VOICE SYSTEM
# -------------------------------------------------

DEFAULT_CHARACTER_VOICES = {
    "narrator": {
        "edge_voice": "en-US-AnaNeural",
        "edge_rate": "-5%",
        "edge_pitch": "+0Hz",
        "espeak_voice": "en+f3",
        "espeak_speed": 140,
        "espeak_pitch": 70
    },

    "fox": {
        "edge_voice": "en-US-GuyNeural",
        "edge_rate": "+0%",
        "edge_pitch": "+2Hz",
        "espeak_voice": "en+m3",
        "espeak_speed": 155,
        "espeak_pitch": 65
    },

    "rabbit": {
        "edge_voice": "en-US-JennyNeural",
        "edge_rate": "+8%",
        "edge_pitch": "+5Hz",
        "espeak_voice": "en+f2",
        "espeak_speed": 165,
        "espeak_pitch": 80
    },

    "bear": {
        "edge_voice": "en-US-DavisNeural",
        "edge_rate": "-12%",
        "edge_pitch": "-4Hz",
        "espeak_voice": "en+m2",
        "espeak_speed": 125,
        "espeak_pitch": 55
    },

    "lion": {
        "edge_voice": "en-US-ChristopherNeural",
        "edge_rate": "-8%",
        "edge_pitch": "-5Hz",
        "espeak_voice": "en+m3",
        "espeak_speed": 130,
        "espeak_pitch": 55
    },

    "elephant": {
        "edge_voice": "en-US-EricNeural",
        "edge_rate": "-10%",
        "edge_pitch": "-3Hz",
        "espeak_voice": "en+m2",
        "espeak_speed": 130,
        "espeak_pitch": 60
    },

    "penguin": {
        "edge_voice": "en-US-AnaNeural",
        "edge_rate": "+3%",
        "edge_pitch": "+4Hz",
        "espeak_voice": "en+f3",
        "espeak_speed": 155,
        "espeak_pitch": 78
    },

    "frog": {
        "edge_voice": "en-US-GuyNeural",
        "edge_rate": "+5%",
        "edge_pitch": "+3Hz",
        "espeak_voice": "en+m1",
        "espeak_speed": 155,
        "espeak_pitch": 75
    },

    "duck": {
        "edge_voice": "en-US-JennyNeural",
        "edge_rate": "+8%",
        "edge_pitch": "+7Hz",
        "espeak_voice": "en+f2",
        "espeak_speed": 165,
        "espeak_pitch": 85
    }
}


def get_character_voice(character, cfg):
    """
    Select a character's configured voice.

    Character example:
        {"name": "Rusty", "species": "fox"}
    """

    species = character.get("species", "narrator").lower()

    configured = cfg.get(
        "character_voices",
        {}
    )

    result = dict(
        DEFAULT_CHARACTER_VOICES.get(
            species,
            DEFAULT_CHARACTER_VOICES["narrator"]
        )
    )

    result.update(configured.get(species, {}))

    name = character.get("name")

    if name:
        result.update(
            configured.get(name, {})
        )

    return result


def synthesize_character(
    text,
    out_wav,
    character,
    cfg,
    backend="auto"
):
    """Create speech using the selected animal character voice."""

    voice = get_character_voice(character, cfg)

    return synthesize(
        text,
        out_wav,
        cfg,
        backend,
        voice_settings=voice
    )


def synthesize_dialogue(
    dialogue,
    output_folder,
    cfg,
    backend="auto"
):
    """
    Generate separate WAV recordings for dialogue lines.

    Example dialogue:
    [
        {
            "character": {"name": "Rusty", "species": "fox"},
            "text": "Good morning, everyone!"
        },
        {
            "character": {"name": "Bella", "species": "rabbit"},
            "text": "Good morning, Rusty!"
        }
    ]

    Returns a list containing audio file paths and speakers.
    """

    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    results = []

    for index, line in enumerate(dialogue):
        character = line.get(
            "character",
            {"name": "Narrator", "species": "narrator"}
        )

        text = line.get("text", "").strip()

        if not text:
            continue

        output = output_folder / f"dialogue_{index:04d}.wav"

        used_backend = synthesize_character(
            text,
            output,
            character,
            cfg,
            backend
        )

        results.append({
            "character": character.get("name", "Narrator"),
            "species": character.get("species", "narrator"),
            "text": text,
            "audio": str(output),
            "backend": used_backend,
            "duration": wav_duration(output)
        })

    return results


def available_backends():
    """Report installed local speech tools."""

    return {
        "edge_tts": (
            __import__("importlib").util.find_spec("edge_tts")
            is not None
        ),
        "espeak_ng": (
            shutil.which("espeak-ng") is not None
            or shutil.which("espeak") is not None
        ),
        "ffmpeg": shutil.which("ffmpeg") is not None
    }
