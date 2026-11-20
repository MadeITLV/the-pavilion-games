"""Makes the four little sounds Kanāla pīles brings itself. Usage: python3 make_sounds.py OUTDIR"""
import sys, os, wave
import numpy as np

OUT = sys.argv[1] if len(sys.argv) > 1 else 'assets'
SR = 22050
rng = np.random.default_rng(7)


def save(name, x):
    x = np.clip(x, -1, 1)
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((x * 32000).astype('<i2').tobytes())


def tone(freqs, dur, shape='square'):
    n = int(SR * dur)
    f = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(freqs)), freqs)
    ph = np.cumsum(f) / SR * 2 * np.pi
    return np.sign(np.sin(ph)) if shape == 'square' else np.sin(ph)


def env(x, a=0.01, r=0.08):
    n = len(x); e = np.ones(n)
    na, nr = int(SR * a), int(SR * r)
    e[:na] = np.linspace(0, 1, na); e[-nr:] = np.linspace(1, 0, nr)
    return x * e


# pēk: two nasal square honks falling in pitch
q = env(tone([520, 380], 0.11)) * (0.6 + 0.4 * tone([70, 70], 0.11, 'sine'))
save('pek', np.concatenate([q, np.zeros(int(SR * 0.03)), q * 0.8]) * 0.5)
# pīkst: a rubber squeak, up then down
save('pikst', env(tone([900, 2100, 1300], 0.22, 'sine')) * 0.5)
# plunkš: a burst of noise that sinks
n = int(SR * 0.3)
noise = rng.uniform(-1, 1, n)
k = np.linspace(2, 60, n).astype(int)
low = np.array([noise[max(0, i - k[i]):i + 1].mean() for i in range(n)])
save('plunks', env(low * 2.2 + tone([300, 90], 0.3, 'sine') * 0.3, 0.005, 0.2) * 0.8)
# ššš: the swan
n = int(SR * 0.55)
h = np.diff(rng.uniform(-1, 1, n + 1))
save('sss', env(h, 0.05, 0.3) * 0.35)
print('ok')
