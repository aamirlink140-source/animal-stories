"""Synthetic sound effects generated with numpy: free, license-safe, no downloads. No music."""
import wave
import numpy as np

SR = 44100


def _t(d):
    return np.linspace(0, d, int(SR * d), endpoint=False)


def _lp(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


def _noise(rng, d):
    return rng.uniform(-1, 1, int(SR * d))


def _env(n, a=0.01, r=0.1):
    e = np.ones(n)
    na, nr = max(1, int(SR * a)), max(1, int(SR * r))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] = np.minimum(e[-nr:], np.linspace(1, 0, nr))
    return e


def _tone(freqs, harm=(1, .5, .25)):
    ph = 2 * np.pi * np.cumsum(freqs) / SR
    return sum(a * np.sin((i + 1) * ph) for i, a in enumerate(harm))


def _place(buf, sig, at):
    i = int(at * SR)
    buf[i:i + len(sig)] += sig[:max(0, len(buf) - i)]


def splash(rng):
    t = _t(1.0)
    return _lp(_noise(rng, 1.0), 6) * np.exp(-t * 4) * 1.5


def chirp(rng):
    out = np.zeros(int(SR * 1.2))
    for k in range(3):
        t = _t(0.12)
        f = np.linspace(2600, 3900, len(t)) + 150 * np.sin(2 * np.pi * 40 * t)
        _place(out, _tone(f, (1,)) * _env(len(t), .01, .05), 0.05 + k * 0.28)
    return out


def roar(rng, low=70):
    t = _t(1.4)
    f = low + 25 * np.sin(2 * np.pi * 3 * t)
    sig = _tone(f, (1, .8, .6, .5, .4)) * (0.6 + 0.4 * np.sin(2 * np.pi * 22 * t))
    sig += 0.5 * _lp(_noise(rng, 1.4), 4)
    return _lp(sig, 8) * _env(len(t), .1, .5)


def growl(rng):
    return roar(rng, 55) * 0.7


def footsteps(rng):
    out = np.zeros(int(SR * 2.2))
    for k in range(6):
        t = _t(0.15)
        thump = np.sin(2 * np.pi * 90 * t) * np.exp(-t * 30) + 0.3 * _lp(_noise(rng, 0.15), 10) * np.exp(-t * 40)
        _place(out, thump, 0.1 + k * 0.35)
    return out


def trumpet(rng):
    t = _t(1.3)
    f = 380 + 140 * np.sin(np.pi * t / 1.3) + 10 * np.sin(2 * np.pi * 7 * t)
    return _tone(f, (1, .7, .5, .35, .2)) * _env(len(t), .08, .3) * 0.6


def quack(rng):
    out = np.zeros(int(SR * 0.9))
    for k in range(2):
        t = _t(0.16)
        f = np.linspace(380, 290, len(t))
        _place(out, _tone(f, (1, .8, .6, .5, .4)) * _env(len(t), .01, .06) * 0.6, 0.05 + k * 0.3)
    return out


def ribbit(rng):
    out = np.zeros(int(SR * 0.9))
    for k in range(2):
        t = _t(0.2)
        sig = _tone(np.full(len(t), 170), (1, .6, .4)) * (0.5 + 0.5 * np.sin(2 * np.pi * 45 * t))
        _place(out, sig * _env(len(t), .02, .08), 0.05 + k * 0.35)
    return out


def wind(rng):
    t = _t(2.5)
    return _lp(_noise(rng, 2.5), 60) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t)) * 6 * _env(len(t), .5, .6)


def bubbles(rng):
    out = np.zeros(int(SR * 1.5))
    for k in range(6):
        t = _t(0.09)
        f = np.linspace(400, 400 + rng.uniform(300, 700), len(t))
        _place(out, _tone(f, (1,)) * np.exp(-t * 25), rng.uniform(0, 1.2))
    return out


def sparkle(rng):
    out = np.zeros(int(SR * 1.4))
    for k, f in enumerate([1760, 2349, 2637, 3520]):
        t = _t(0.6)
        _place(out, np.sin(2 * np.pi * f * t) * np.exp(-t * 6) * 0.5, k * 0.12)
    return out


def boing(rng):
    t = _t(0.45)
    f = 220 + 280 * np.sin(np.pi * t / 0.45) ** 2 + 20 * np.sin(2 * np.pi * 30 * t)
    return _tone(f, (1, .4)) * np.exp(-t * 4) * _env(len(t), .005, .1)


def whoosh(rng):
    t = _t(0.7)
    return _lp(_noise(rng, 0.7), 20) * np.sin(np.pi * t / 0.7) ** 2 * 5


def pop(rng):
    t = _t(0.12)
    return np.sin(2 * np.pi * np.linspace(700, 200, len(t)) * t) * np.exp(-t * 35)


LIBRARY = {f.__name__: f for f in [splash, chirp, roar, growl, footsteps, trumpet, quack, ribbit,
                                   wind, bubbles, sparkle, boing, whoosh, pop]}


def render(name, seed=1):
    x = LIBRARY[name](np.random.default_rng(seed))
    peak = np.max(np.abs(x)) or 1
    return (x / peak * 0.8).astype(np.float32)


def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())