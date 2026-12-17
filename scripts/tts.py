"""Children's narration. Free backends only: edge-tts (free Microsoft voices, no key) -> espeak-ng (offline)."""
import asyncio, shutil, subprocess, wave
from pathlib import Path


def _run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def to_wav(src, dst):
    _run(["ffmpeg", "-y", "-i", str(src), "-ar", "44100", "-ac", "1", str(dst)])


def wav_duration(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def _edge(text, out_wav, cfg):
    import edge_tts
    mp3 = Path(out_wav).with_suffix(".mp3")

    async def go():
        comm = edge_tts.Communicate(text, cfg["edge_voice"], rate=cfg["edge_rate"], pitch=cfg["edge_pitch"])
        await asyncio.wait_for(comm.save(str(mp3)), timeout=90)

    last = None
    for _ in range(3):
        try:
            asyncio.run(go())
            to_wav(mp3, out_wav)
            return
        except Exception as e:  # network hiccup -> retry
            last = e
    raise RuntimeError(f"edge-tts failed: {last}")


def _espeak(text, out_wav, cfg):
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise RuntimeError("espeak-ng not installed")
    raw = Path(out_wav).with_suffix(".raw.wav")
    _run([exe, "-v", cfg["espeak_voice"], "-s", str(cfg["espeak_speed"]), "-p", str(cfg["espeak_pitch"]), "-w", str(raw), text])
    to_wav(raw, out_wav)


BACKENDS = {"edge": _edge, "espeak": _espeak}


def synthesize(text, out_wav, cfg, backend="auto"):
    order = ["edge", "espeak"] if backend == "auto" else [backend]
    errors = []
    for name in order:
        try:
            BACKENDS[name](text, out_wav, cfg)
            return name
        except Exception as e:
            errors.append(f"{name}: {e}")
    raise RuntimeError("No TTS backend worked -> " + " | ".join(errors))