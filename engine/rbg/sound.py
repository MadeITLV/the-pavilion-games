"""Shared sound service: a game's own wav/ogg files plus a few built-in chip sounds."""
import array
import math
import os
import pygame

RATE = 22050


def _tone(notes, wave="square", vol=0.35):
    """notes: [(frequency Hz or 0 for a rest, seconds)]."""
    buf = array.array("h")
    for freq, dur in notes:
        n = int(RATE * dur)
        for i in range(n):
            if freq <= 0:
                v = 0.0
            else:
                ph = (i * freq / RATE) % 1.0
                v = (1.0 if ph < 0.5 else -1.0) if wave == "square" else (
                    4 * abs(ph - 0.5) - 1.0 if wave == "tri" else
                    ((i * 1103515245 + 12345) >> 7 & 255) / 127.5 - 1.0)
            env = min(1.0, i / 60) * min(1.0, (n - i) / (RATE * 0.02))
            buf.append(int(v * env * vol * 32767))
    return buf


BUILTIN = {
    "blip": lambda: _tone([(880, 0.05)]),
    "hit": lambda: _tone([(660, 0.04), (990, 0.07)]),
    "miss": lambda: _tone([(180, 0.12)], "tri", 0.5),
    "coin": lambda: _tone([(988, 0.06), (1319, 0.14)]),
    "jump": lambda: _tone([(330, 0.03), (440, 0.03), (587, 0.05)]),
    "lose": lambda: _tone([(392, 0.12), (330, 0.12), (262, 0.25)], "tri", 0.5),
    "fanfare": lambda: _tone([(523, 0.09), (659, 0.09), (784, 0.09), (1047, 0.25)]),
}


class Sound:
    def __init__(self, enabled=True):
        self.ok = False
        self.cache = {}
        if not enabled:
            return
        try:
            pygame.mixer.init(RATE, -16, 1, 512)
            self.ok = True
        except pygame.error:
            self.ok = False

    def play(self, name, volume=1.0, folder=None):
        """Plays folder/name.wav|ogg if it exists, else a built-in. Unknown names are silent."""
        if not self.ok:
            return
        key = (folder, name)
        snd = self.cache.get(key)
        if snd is None and key not in self.cache:
            snd = None
            if folder:
                base = name if os.path.splitext(name)[1] else None
                cands = [base] if base else [name + ".wav", name + ".ogg"]
                for c in cands:
                    p = os.path.join(folder, c)
                    if os.path.exists(p):
                        try:
                            snd = pygame.mixer.Sound(p)
                        except pygame.error:
                            snd = None
                        break
            if snd is None and name in BUILTIN:
                snd = pygame.mixer.Sound(buffer=BUILTIN[name]().tobytes())
            self.cache[key] = snd
        if snd is not None:
            snd.set_volume(max(0.0, min(1.0, volume)))
            snd.play()
