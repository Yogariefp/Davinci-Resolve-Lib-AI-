"""Synthesise the Zoth Motion sound pack (48 kHz, 16-bit stereo). Every sound is made from maths, no samples."""
import os, wave
import numpy as np

SR = 48000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sfx")
T = lambda d: np.arange(int(d * SR)) / SR
rng = None


def noise(d, freq, width=.6):
    """Noise through a band whose centre (Hz) follows freq(x), x = 0..1. width is in octaves."""
    n, N, hop = int(d * SR), 1024, 256
    src, win = rng.standard_normal(n + 2 * N), np.hanning(N)
    pos = np.arange(0, n + N, hop)
    spec = np.fft.rfft(src[pos[:, None] + np.arange(N)] * win, axis=1)
    f = np.maximum(np.fft.rfftfreq(N, 1 / SR), 20)
    c = np.asarray(freq(np.clip((pos - N / 2) / n, 0, 1)), float) * np.ones(len(pos))
    spec *= np.exp(-.5 * (np.log2(f / c[:, None]) / width) ** 2)
    out = np.zeros(n + 2 * N)
    for p, fr in zip(pos, np.fft.irfft(spec, N, axis=1) * win):
        out[p:p + N] += fr
    y = out[N // 2:N // 2 + n]
    return y / (np.abs(y).max() + 1e-9)


def tone(d, f0, f1=None, curve=1.0):
    t = T(d)
    f = f0 if f1 is None else f0 * (f1 / f0) ** ((t / d) ** curve)
    return np.sin(2 * np.pi * np.cumsum(f * np.ones(len(t))) / SR)


decay = lambda d, k: np.exp(-T(d) * k)
bell = lambda d, peak=.5, sharp=3: (lambda x: np.where(x < peak, x / peak, (1 - x) / (1 - peak)) ** sharp)(T(d) / d)
sweep = lambda *k: (lambda x: np.exp(np.interp(x, np.linspace(0, 1, len(k)), np.log(k))))


def mix(d, *parts):
    y = np.zeros(int(d * SR))
    for at, s in parts:
        i = int(at * SR); s = s[:len(y) - i]; y[i:i + len(s)] += s
    return y


def pan(y, a=0, b=0):
    p = (np.linspace(a, b, len(y)) + 1) * np.pi / 4
    return np.stack([y * np.cos(p), y * np.sin(p)], 1) * 1.414


def room(y, size=.5, wet=.25):
    """Short diffuse tail."""
    k = int(size * SR)
    ir = rng.standard_normal((k, 2)) * np.exp(-np.arange(k) / SR * 6 / size)[:, None]
    st = pan(y) if y.ndim == 1 else y
    n = len(st) + k
    F = 1 << (n - 1).bit_length()
    tail = np.fft.irfft(np.fft.rfft(st, F, axis=0) * np.fft.rfft(ir, F, axis=0), F, axis=0)[:n]
    tail *= wet * np.abs(st).max() / (np.abs(tail).max() + 1e-9)
    tail[:len(st)] += st
    return tail


def whoosh(d, f, peak=.5, sharp=3, a=-.5, b=.5, width=.7):
    return pan(noise(d, sweep(*f), width) * bell(d, peak, sharp), a, b)


def blip(f0, f1, d=.12, k=30):
    return tone(d, f0, f1, .5) * decay(d, k)


def tick(f=3000, d=.03, k=250):
    return noise(d, lambda x: f, .5) * decay(d, k) + .4 * tone(d, f * .6) * decay(d, k * 1.3)


def chord(notes, gap, d=1.0, k=5):
    return mix(gap * len(notes) + d, *[(i * gap, (tone(d, f) + .25 * tone(d, 2 * f) + .08 * tone(d, 3.01 * f)) * decay(d, k)) for i, f in enumerate(notes)])


SOUNDS = {
    "Whoosh/Whoosh Fast": lambda: whoosh(.45, (400, 3500, 700)),
    "Whoosh/Whoosh Soft": lambda: whoosh(.8, (300, 1100, 350), sharp=2),
    "Whoosh/Whoosh Deep": lambda: whoosh(1.0, (90, 420, 100), sharp=2.2),
    "Whoosh/Whoosh Airy": lambda: whoosh(.7, (2500, 7500, 3000), sharp=2, width=.9),
    "Whoosh/Whoosh Long": lambda: whoosh(1.8, (200, 2400, 300), peak=.6, a=-.8, b=.8),
    "Whoosh/Whoosh Left To Right": lambda: whoosh(.6, (400, 2600, 500), a=-1, b=1),
    "Whoosh/Whoosh Right To Left": lambda: whoosh(.6, (400, 2600, 500), a=1, b=-1),
    "Whoosh/Whoosh Double": lambda: mix2(.75, (0, whoosh(.4, (400, 3000, 700))), (.3, whoosh(.45, (500, 4200, 800), a=.5, b=-.5))),
    "Whoosh/Spin Whirr": lambda: whoosh(.9, (300, 2000, 400), sharp=2) * (.6 + .4 * np.sin(2 * np.pi * 14 * T(.9)))[:, None],
    "Pop/Pop Soft": lambda: pan(blip(300, 720)),
    "Pop/Pop High": lambda: pan(blip(700, 1700, .09, 45)),
    "Pop/Pop Deep": lambda: pan(blip(260, 90, .2, 20)),
    "Pop/Bubble": lambda: pan(mix(.3, (0, blip(350, 900, .12, 28)), (.09, .8 * blip(500, 1300, .12, 28)))),
    "Pop/Bounce": lambda: pan(mix(.7, *[(at, g * blip(200 + 60 * i, 380 + 90 * i, .12, 26)) for i, (at, g) in enumerate(((0, 1), (.24, .6), (.4, .35), (.5, .2)))])),
    "Click/Click": lambda: pan(tick()),
    "Click/Tick High": lambda: pan(tick(6000, .02, 350)),
    "Click/Tap Low": lambda: pan(tick(900, .06, 110)),
    "Click/Typing Run": lambda: pan(mix(1.8, *[(i * .098 + rng.uniform(0, .03), rng.uniform(.5, 1) * tick(rng.uniform(1800, 3400), .04, 170)) for i in range(17)])),
    "Click/Camera Shutter": lambda: room(mix(.25, (0, tick(2500, .05, 90)), (.07, .9 * tick(1500, .07, 70))), .2, .12),
    "Impact/Impact Deep": lambda: room(mix(1.2, (0, tone(1.2, 110, 38, .4) * decay(1.2, 4)), (0, .4 * noise(.15, lambda x: 500, 1) * decay(.15, 35))), 1.0, .25),
    "Impact/Impact Tight": lambda: room(mix(.4, (0, tone(.4, 180, 55, .4) * decay(.4, 13)), (0, .5 * noise(.08, lambda x: 1500, 1) * decay(.08, 60))), .3, .15),
    "Impact/Sub Drop": lambda: pan(tone(1.8, 95, 28, .7) * decay(1.8, 1.6) * np.minimum(T(1.8) * 60, 1)),
    "Riser/Riser Short": lambda: riser(1.2),
    "Riser/Riser Long": lambda: riser(3.0),
    "Riser/Reverse Swell": lambda: room(np.concatenate([noise(1.2, sweep(3500, 1500), 1) * decay(1.2, 4), [0]]), .5, .3)[:int(1.2 * SR)][::-1],
    "Interface/Notify": lambda: room(chord((784, 1175), .1, .6, 8), .5, .15),
    "Interface/Success": lambda: room(chord((523, 659, 988), .085, .8, 6), .6, .18),
    "Interface/Error": lambda: pan(mix(.45, (0, np.tanh(3 * tone(.15, 196)) * bell(.15, .1, .5)), (.2, np.tanh(3 * tone(.22, 147)) * bell(.22, .1, .5)))),
    "Interface/Slide": lambda: pan(noise(.18, sweep(1500, 4000), .5) * bell(.18, .4, 2) + .15 * tone(.18, 500, 900) * bell(.18, .4, 2)),
    "Texture/Shimmer": lambda: room(mix(1.4, *[(i * .045, .5 * tone(.6, f) * decay(.6, 9)) for i, f in enumerate(rng.uniform(2200, 6500, 18))]), .9, .35),
    "Texture/Glitch": lambda: pan(np.concatenate([np.sign(tone(.03, f)) * (.4 + .6 * rng.random()) * (rng.random() > .25) for f in rng.uniform(90, 2600, 15)])),
    "Texture/Liquid": lambda: room(mix(.9, *[(at, blip(f, f * 2.4, .13, 20)) for at, f in zip(np.sort(rng.uniform(0, .7, 11)), rng.uniform(180, 520, 11))]), .3, .15),
    "Texture/Warm Glow": lambda: pan(sum(tone(1.6, f) for f in (220, 277.2, 329.6, 440)) / 4 * bell(1.6, .45, 1.6) + .12 * noise(1.6, lambda x: 5000, .8) * bell(1.6, .45, 2)),
}


def mix2(d, *parts):
    return np.stack([mix(d, *[(at, s[:, c]) for at, s in parts]) for c in (0, 1)], 1)


def riser(d):
    x = T(d) / d
    return pan((.7 * noise(d, sweep(200, 900, 6500), .7) + .35 * tone(d, 110, 880)) * x ** 2.2 * np.minimum((1 - x) * d * 60, 1), -.3, .3)


def main():
    global rng
    for i, (name, make) in enumerate(SOUNDS.items()):
        rng = np.random.default_rng(100 + i)
        y = make()
        y = y / np.abs(y).max() * 10 ** (-3 / 20)                       # peak -3 dBFS
        k = min(len(y) // 4, 240)                                       # 5 ms end fade, no clicks
        y[-k:] *= np.linspace(1, 0, k)[:, None]
        p = os.path.join(OUT, *name.split("/")) + ".wav"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with wave.open(p, "wb") as w:
            w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((y * 32767).astype("<i2").tobytes())
    print(len(SOUNDS), "sounds ->", OUT)


if __name__ == "__main__":
    main()
