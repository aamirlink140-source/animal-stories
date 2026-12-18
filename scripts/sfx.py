
"""Synthetic animal-village sound effects.
Generated locally with NumPy. Free, license-safe, no downloads, no paid APIs.
NO BACKGROUND MUSIC.
"""
import wave
import numpy as np

SR = 44100


def _t(d):
    return np.linspace(0, d, max(1, int(SR * d)), endpoint=False)


def _lp(x, k=12):
    k = max(1, min(int(k), len(x)))
    return np.convolve(x, np.ones(k, dtype=np.float32) / k, mode="same")


def _noise(rng, d):
    return rng.uniform(-1, 1, max(1, int(SR * d))).astype(np.float32)


def _env(n, a=0.01, r=0.1):
    e = np.ones(n, dtype=np.float32)
    na = min(n, max(1, int(SR * a)))
    nr = min(n, max(1, int(SR * r)))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _tone(freqs, harm=(1, .5, .25)):
    freqs = np.asarray(freqs)
    phase = 2 * np.pi * np.cumsum(freqs) / SR
    return sum(a * np.sin((i + 1) * phase) for i, a in enumerate(harm))


def _place(buf, sig, at):
    i = max(0, int(at * SR))
    if i >= len(buf):
        return
    count = min(len(sig), len(buf) - i)
    buf[i:i + count] += sig[:count]


def _soft_clip(x):
    return np.tanh(x).astype(np.float32)


# ---------------------------------------------------------
# ORIGINAL ANIMAL SOUNDS
# ---------------------------------------------------------

def splash(rng):
    t = _t(1.0)
    return _lp(_noise(rng, 1.0), 6) * np.exp(-t * 4) * 1.5


def chirp(rng):
    out = np.zeros(int(SR * 1.2))
    for k in range(3):
        t = _t(.12)
        f = np.linspace(2600, 3900, len(t)) + 150 * np.sin(2 * np.pi * 40 * t)
        _place(out, _tone(f, (1,)) * _env(len(t), .01, .05), .05 + k * .28)
    return out


def birds(rng):
    out = np.zeros(int(SR * 3.0))
    for k in range(9):
        duration = rng.uniform(.08, .18)
        t = _t(duration)
        start = rng.uniform(0, 2.7)
        base = rng.uniform(1800, 3400)
        end = base + rng.uniform(-500, 900)
        f = np.linspace(base, end, len(t))
        sig = _tone(f, (1, .2)) * _env(len(t), .01, .04)
        _place(out, sig * .55, start)
    return out


def roar(rng, low=70):
    t = _t(1.4)
    f = low + 25 * np.sin(2 * np.pi * 3 * t)
    sig = _tone(f, (1, .8, .6, .5, .4))
    sig *= 0.6 + 0.4 * np.sin(2 * np.pi * 22 * t)
    sig += .5 * _lp(_noise(rng, 1.4), 4)
    return _lp(sig, 8) * _env(len(t), .1, .5)


def growl(rng):
    return roar(rng, 55) * .7


def trumpet(rng):
    t = _t(1.3)
    f = 380 + 140 * np.sin(np.pi * t / 1.3) + 10 * np.sin(2 * np.pi * 7 * t)
    return _tone(f, (1, .7, .5, .35, .2)) * _env(len(t), .08, .3) * .6


def quack(rng):
    out = np.zeros(int(SR * .9))
    for k in range(2):
        t = _t(.16)
        f = np.linspace(380, 290, len(t))
        sig = _tone(f, (1, .8, .6, .5, .4))
        _place(out, sig * _env(len(t), .01, .06) * .6, .05 + k * .3)
    return out


def ribbit(rng):
    out = np.zeros(int(SR * .9))
    for k in range(2):
        t = _t(.2)
        sig = _tone(np.full(len(t), 170), (1, .6, .4))
        sig *= .5 + .5 * np.sin(2 * np.pi * 45 * t)
        _place(out, sig * _env(len(t), .02, .08), .05 + k * .35)
    return out


def elephant_trumpet(rng):
    t = _t(1.5)
    f = 300 + 350 * np.sin(np.pi * t / 1.5) + 40 * np.sin(2 * np.pi * 5 * t)
    return _tone(f, (1, .6, .4, .2)) * _env(len(t), .08, .4)


# ---------------------------------------------------------
# MOVEMENT AND VILLAGE LIFE
# ---------------------------------------------------------

def footsteps(rng):
    out = np.zeros(int(SR * 2.2))
    for k in range(6):
        t = _t(.15)
        thump = np.sin(2 * np.pi * 90 * t) * np.exp(-t * 30)
        thump += .3 * _lp(_noise(rng, .15), 10) * np.exp(-t * 40)
        _place(out, thump, .1 + k * .35)
    return out


def footsteps_stone(rng):
    out = np.zeros(int(SR * 2.0))
    for k in range(5):
        t = _t(.12)
        hit = _tone(np.full(len(t), 115), (1, .25))
        hit += _lp(_noise(rng, .12), 5) * .25
        _place(out, hit * np.exp(-t * 32), .1 + k * .36)
    return out


def footsteps_wood(rng):
    out = np.zeros(int(SR * 2.0))
    for k in range(5):
        t = _t(.14)
        hit = _tone(np.full(len(t), 160), (1, .4, .15))
        hit += _noise(rng, .14) * .12
        _place(out, hit * np.exp(-t * 27), .1 + k * .36)
    return out


def footsteps_grass(rng):
    out = np.zeros(int(SR * 2.0))
    for k in range(5):
        t = _t(.2)
        rustle = _lp(_noise(rng, .2), 15)
        hit = np.sin(2 * np.pi * 65 * t) * np.exp(-t * 24)
        _place(out, (rustle * .5 + hit * .5) * _env(len(t), .005, .15), .1 + k * .36)
    return out


def door_open(rng):
    t = _t(.8)
    creak = _tone(180 + 45 * np.sin(2 * np.pi * 2 * t), (1, .25))
    creak *= np.sin(np.pi * t / .8) ** 2
    return creak * .45 + _lp(_noise(rng, .8), 30) * .12 * np.sin(np.pi * t / .8)


def door_close(rng):
    out = np.zeros(int(SR * .55))
    t = _t(.18)
    thump = _tone(np.full(len(t), 75), (1, .3)) * np.exp(-t * 25)
    _place(out, thump, .12)
    t2 = _t(.07)
    click = _lp(_noise(rng, .07), 3) * np.exp(-t2 * 45)
    _place(out, click * .7, .31)
    return out


def knock(rng):
    out = np.zeros(int(SR * .9))
    for k in range(3):
        t = _t(.1)
        hit = _tone(np.full(len(t), 130), (1, .3))
        hit += _lp(_noise(rng, .1), 4) * .3
        _place(out, hit * np.exp(-t * 35), .05 + k * .25)
    return out


def bell(rng):
    out = np.zeros(int(SR * 1.8))
    for k, f in enumerate([880, 1320, 1760]):
        t = _t(1.3)
        sig = np.sin(2 * np.pi * f * t) * np.exp(-t * 3)
        _place(out, sig * .45, k * .12)
    return out


def market_chatter(rng):
    # Abstract distant crowd ambience, not intelligible speech.
    t = _t(3.0)
    noise = _lp(_noise(rng, 3.0), 90)
    voices = np.zeros(len(t))
    for k in range(7):
        start = rng.uniform(0, 2.4)
        duration = rng.uniform(.25, .7)
        tt = _t(duration)
        f = rng.uniform(150, 330) + 18 * np.sin(2 * np.pi * 4 * tt)
        voice = _tone(f, (1, .35, .12))
        voice *= _env(len(tt), .06, .12) * rng.uniform(.08, .18)
        _place(voices, voice, start)
    return noise * .5 + voices


def cart_wheels(rng):
    t = _t(2.0)
    rattle = _lp(_noise(rng, 2.0), 5)
    rhythm = .5 + .5 * np.sin(2 * np.pi * 5 * t)
    return rattle * rhythm * _env(len(t), .1, .2)


# ---------------------------------------------------------
# WEATHER AND NATURAL ENVIRONMENTS
# ---------------------------------------------------------

def wind(rng):
    t = _t(2.5)
    return _lp(_noise(rng, 2.5), 60) * (0.6 + 0.4 * np.sin(2 * np.pi * .7 * t)) * 6 * _env(len(t), .5, .6)


def river(rng):
    t = _t(3.0)
    flowing = _lp(_noise(rng, 3.0), 18)
    bubbles = _lp(_noise(rng, 3.0), 4) * .2
    swell = .7 + .3 * np.sin(2 * np.pi * .4 * t)
    return (flowing + bubbles) * swell * 3


def waterfall(rng):
    t = _t(3.0)
    roar_noise = _lp(_noise(rng, 3.0), 8)
    low_rumble = _lp(_noise(rng, 3.0), 80) * .5
    return (roar_noise + low_rumble) * (1 + .08 * np.sin(2 * np.pi * .6 * t)) * 3


def rain(rng):
    out = _lp(_noise(rng, 3.0), 3) * .5
    for k in range(180):
        t = _t(rng.uniform(.01, .04))
        drop = _noise(rng, len(t) / SR) * np.exp(-t * 90)
        _place(out, drop * rng.uniform(.15, .5), rng.uniform(0, 2.95))
    return out


def bubbles(rng):
    out = np.zeros(int(SR * 1.5))
    for k in range(6):
        t = _t(.09)
        f = np.linspace(400, 400 + rng.uniform(300, 700), len(t))
        _place(out, _tone(f, (1,)) * np.exp(-t * 25), rng.uniform(0, 1.2))
    return out


def village_ambience(rng):
    # Gentle wind, distant birds and soft nonverbal market ambience.
    out = np.zeros(int(SR * 4.0))
    _place(out, wind(rng) * .25, 0)
    _place(out, birds(rng) * .5, .3)
    _place(out, market_chatter(rng) * .12, .5)
    return out


def forest_ambience(rng):
    out = np.zeros(int(SR * 4.0))
    _place(out, wind(rng) * .3, 0)
    _place(out, birds(rng) * .8, .4)
    _place(out, chirp(rng) * .5, 1.5)
    return out


# ---------------------------------------------------------
# CARTOON AND STORY EFFECTS
# ---------------------------------------------------------

def sparkle(rng):
    out = np.zeros(int(SR * 1.4))
    for k, f in enumerate([1760, 2349, 2637, 3520]):
        t = _t(.6)
        _place(out, np.sin(2 * np.pi * f * t) * np.exp(-t * 6) * .5, k * .12)
    return out


def boing(rng):
    t = _t(.45)
    f = 220 + 280 * np.sin(np.pi * t / .45) ** 2 + 20 * np.sin(2 * np.pi * 30 * t)
    return _tone(f, (1, .4)) * np.exp(-t * 4) * _env(len(t), .005, .1)


def whoosh(rng):
    t = _t(.7)
    return _lp(_noise(rng, .7), 20) * np.sin(np.pi * t / .7) ** 2 * 5


def pop(rng):
    t = _t(.12)
    return np.sin(2 * np.pi * np.linspace(700, 200, len(t)) * t) * np.exp(-t * 35)


def sparkle_magic(rng):
    return sparkle(rng) * .8


def laugh_effect(rng):
    out = np.zeros(int(SR * 1.0))
    for k in range(3):
        t = _t(.16)
        f = 350 + 80 * np.sin(2 * np.pi * 7 * t)
        sig = _tone(f, (1, .3)) * _env(len(t), .01, .08)
        _place(out, sig * .35, .05 + k * .27)
    return out


# ---------------------------------------------------------
# SOUND EFFECT LIBRARY
# Keep the original names for compatibility with old stories.
# ---------------------------------------------------------

LIBRARY = {
    f.__name__: f for f in [
        splash, chirp, birds, roar, growl, footsteps,
        trumpet, quack, ribbit, wind, bubbles, sparkle,
        boing, whoosh, pop, elephant_trumpet,
        footsteps_stone, footsteps_wood, footsteps_grass,
        door_open, door_close, knock, bell, market_chatter,
        cart_wheels, river, waterfall, rain,
        village_ambience, forest_ambience, sparkle_magic,
        laugh_effect,
    ]
}


def render(name, seed=1):
    """Generate one sound effect as a normalized float32 mono waveform."""
    if name not in LIBRARY:
        raise KeyError(
            f"Unknown sound effect: {name}. "
            f"Available sounds: {', '.join(sorted(LIBRARY))}"
        )

    x = np.asarray(LIBRARY[name](np.random.default_rng(seed)), dtype=np.float32)
    if x.size == 0:
        return np.zeros(1, dtype=np.float32)

    x = np.nan_to_num(x)
    peak = float(np.max(np.abs(x)))
    if peak > 0:
        x = x / peak * .8
    return x.astype(np.float32)


def read_wav(path):
    """Read a PCM16 WAV file and return mono float32 audio."""
    with wave.open(str(path), "rb") as w:
        channels = w.getnchannels()
        sample_width = w.getsampwidth()
        frames = w.readframes(w.getnframes())

    if sample_width != 2:
        raise ValueError("Only 16-bit PCM WAV files are supported.")

    audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0

    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)

    return audio


def write_wav(path, x):
    """Write mono float audio as a 44.1 kHz, 16-bit PCM WAV file."""
    x = np.asarray(x, dtype=np.float32)
    x = np.nan_to_num(x)
    x = np.clip(x, -1, 1)

    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
