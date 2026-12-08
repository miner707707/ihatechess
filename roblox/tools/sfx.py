"""Synthesised sound: move clicks, pops, ticks, stings and a quiet original music bed. No samples, no licences needed."""
import numpy as np
from scipy.io import wavfile

SR = 44100
rng = np.random.default_rng(7)


def t(d): return np.arange(int(SR * d)) / SR


def env(n, a=.003, r=None):
    x = np.arange(n) / SR; e = np.minimum(1, x / a)
    return e * np.exp(-x / (r or n / SR / 4))


def tone(f0, f1, d, r=None, wave=np.sin):
    x = t(d); f = np.linspace(f0, f1, len(x)); ph = 2 * np.pi * np.cumsum(f) / SR
    return wave(ph) * env(len(x), r=r)


def noise(d, r=.01):
    n = rng.standard_normal(int(SR * d)); n = np.diff(n, prepend=0)   # brighter
    return n * env(len(n), .001, r)


def click(cap=False):
    s = _mix(.6 * noise(.05, .006), .5 * tone(1100, 700, .06, .012))
    if cap: s = _mix(s, np.pad(_mix(.9 * noise(.05, .01), .6 * tone(600, 300, .08, .02)), (int(SR * .045), 0)))
    return s


def pop(): return _mix(.5 * tone(300, 1100, .12, .05), .2 * noise(.03, .005))
def tick(): return .45 * tone(1600, 1600, .06, .015)
def whoosh():
    n = rng.standard_normal(int(SR * .45)); k = np.hanning(len(n)) ** 2
    lp = np.convolve(n, np.ones(12) / 12, 'same'); return .5 * lp * k
def boom(): return _mix(.9 * tone(120, 40, .7, .25), .3 * noise(.08, .03))
def chime(): return _mix(*(np.pad(.3 * tone(f, f, .6, .18), (int(SR * .07 * i), 0)) for i, f in enumerate((1047, 1319, 1568))))
def wah(): return _mix(.3 * tone(420, 90, .65, .4, lambda p: np.sign(np.sin(p)) * .5 + np.sin(p) * .5), .6 * tone(110, 40, .5, .2))


SOUNDS = {'move': lambda: click(), 'capture': lambda: click(True), 'pop': pop, 'tick': tick, 'whoosh': whoosh,
          'good': lambda: _mix(pop(), chime()), 'bad': lambda: _mix(pop(), wah()), 'mate': lambda: _mix(boom(), chime())}


def _mix(*xs):
    out = np.zeros(max(map(len, xs)))
    for x in xs: out[:len(x)] += x
    return out


def music(d, bpm=96):
    """Soft original loop: Am–F–C–G pads, kick and hat. Kept low under the effects."""
    beat = 60 / bpm; out = np.zeros(int(SR * (d + 8 * beat)) + SR)
    chords = ((220, 261.6, 329.6), (174.6, 220, 261.6), (130.8, 164.8, 196), (196, 246.9, 293.7))
    bar = 4 * beat; i = 0
    while i * bar < d:
        x = t(bar); pad = sum(np.sin(2 * np.pi * f * x) + .3 * np.sin(4 * np.pi * f * x) for f in chords[i % 4])
        pad *= np.minimum(1, x / .3) * np.minimum(1, (bar - x) / .3) * .05
        s = int(SR * i * bar); out[s:s + len(pad)] += pad[:len(out) - s]
        for b in range(4):
            p = int(SR * (i * bar + b * beat))
            if b % 2 == 0: k = .35 * tone(90, 45, .25, .08); out[p:p + len(k)] += k[:len(out) - p]
            h = .05 * noise(.04, .008); q = p + int(SR * beat / 2); out[q:q + len(h)] += h[:len(out) - q]
        i += 1
    out = out[:int(SR * d)]; fade = min(len(out), SR); out[-fade:] *= np.linspace(1, 0, fade)
    return out


def track(events, d, path, duck=0.0):
    """events: [(time_s, sound_name)]. duck: seconds of voiceover at the start (music drops under it). Writes a 16-bit stereo wav."""
    a = music(d) * .8
    if duck: g = np.ones(len(a)); n = int(SR * duck); g[:n] = .35; r = min(SR // 2, len(a) - n); g[n:n + r] = np.linspace(.35, 1, r); a *= g
    for at, name in events:
        s = SOUNDS[name]() * .7; p = int(SR * at)
        a[p:p + len(s)] += s[:max(0, len(a) - p)]
    a = np.tanh(a * 1.2) * .9
    wavfile.write(path, SR, (np.stack([a, a], 1) * 32767).astype(np.int16))


if __name__ == '__main__':
    track([(.2, 'move'), (.7, 'capture'), (1.2, 'tick'), (1.6, 'good'), (2.6, 'bad'), (3.6, 'mate'), (4.8, 'whoosh')], 6, '/tmp/sfx_test.wav')
    r, x = wavfile.read('/tmp/sfx_test.wav'); assert r == SR and x.shape[1] == 2 and np.abs(x).max() > 1000; print('ok', x.shape)
