"""Shared sound service: a game's own wav/ogg files, built-in chip sounds and
a chiptune loop for each round.

Built-in sounds are synthesised at first use. Each is made in a few slightly
different pitches and play() picks one at random, so a sound repeated twenty
times a minute does not drill into the head. combo(n) plays a note that climbs
with the chain. music(mood, seed) writes a short loop for the round (see
MOODS) in a background thread and loops it under the effects.
"""
import array
import hashlib
import math
import os
import random
import threading
import wave
import pygame

RATE = 22050
VARIANTS = 3               # pitches made of each built-in sound
MUSIC_VOLUME = 0.32


# ---- tiny synth ------------------------------------------------------------
def _noise_table(n=4096, seed=7):
    r = random.Random(seed)
    return [r.random() * 2 - 1 for _ in range(n)]


NOISE = _noise_table()


def _wave(ph, wave, duty=0.5):
    if wave == "square":
        return 1.0 if ph < duty else -1.0
    if wave == "tri":
        # 16-step triangle, like the old consoles
        return round((4 * abs(ph - 0.5) - 1.0) * 8) / 8
    if wave == "saw":
        return 2 * ph - 1
    return math.sin(ph * math.tau)


def voice(f0, dur, wave="square", vol=0.3, f1=None, attack=0.002, decay=None,
          duty=0.5, vib=0.0, noise=0.0):
    """One note as floats. f1 slides the pitch, decay (seconds) fades it out
    exponentially, noise mixes in hiss (1.0 = pure noise)."""
    n = max(1, int(RATE * dur))
    f1 = f0 if f1 is None else f1
    out = [0.0] * n
    ph = 0.0
    a_n = max(1, int(attack * RATE))
    r_n = max(1, int(0.01 * RATE))
    k = (1.0 / (decay * RATE)) if decay else 0.0
    ni = 0
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        if vib:
            f *= 1 + vib * math.sin(i / RATE * 38)
        ph = (ph + f / RATE) % 1.0
        v = _wave(ph, wave, duty) if noise < 1 else 0.0
        if noise:
            # noise is held for a stretch tied to pitch: low f = rumble
            if i % max(1, int(RATE / max(f, 50) / 2)) == 0:
                ni = (ni + 1 + i) % len(NOISE)
            v = v * (1 - noise) + NOISE[ni] * noise
        env = min(1.0, i / a_n) * min(1.0, (n - i) / r_n)
        if k:
            env *= math.exp(-i * k)
        out[i] = v * env * vol
    return out


def seq(*parts):
    out = []
    for p in parts:
        out.extend(p)
    return out


def mix(*parts):
    n = max(len(p) for p in parts)
    out = [0.0] * n
    for p in parts:
        for i, v in enumerate(p):
            out[i] += v
    return out


def rest(dur):
    return [0.0] * int(RATE * dur)


def to_pcm(samples, gain=1.0):
    return array.array("h", (int(max(-1.0, min(1.0, v * gain)) * 32767) for v in samples))


# ---- the built-ins ---------------------------------------------------------
# Each takes p, a pitch multiplier, so variants can be made. Kept names from
# engine v1: blip hit miss coin jump lose fanfare.
BUILTIN = {
    "blip": lambda p: voice(880 * p, 0.05, duty=0.25),
    "hit": lambda p: mix(voice(660 * p, 0.12, f1=990 * p, decay=0.05),
                         voice(200 * p, 0.06, noise=0.8, vol=0.25, decay=0.02)),
    "miss": lambda p: voice(220 * p, 0.22, "tri", 0.5, f1=110 * p, decay=0.12),
    "coin": lambda p: seq(voice(988 * p, 0.06, duty=0.25), voice(1319 * p, 0.18, duty=0.25, decay=0.08)),
    "jump": lambda p: voice(300 * p, 0.14, duty=0.25, f1=700 * p, decay=0.1),
    "lose": lambda p: seq(voice(392 * p, 0.14, "tri", 0.5), voice(330 * p, 0.14, "tri", 0.5),
                          voice(262 * p, 0.4, "tri", 0.5, vib=0.02, decay=0.25)),
    "fanfare": lambda p: seq(*(voice(f * p, d, duty=0.25, decay=d) for f, d in
                               ((523, .09), (659, .09), (784, .09), (1047, .12), (784, .08), (1047, .35)))),
    # new in the polish pass
    "pop": lambda p: voice(500 * p, 0.07, "sine", 0.5, f1=1200 * p, decay=0.03),
    "tick": lambda p: voice(1800 * p, 0.015, duty=0.125, vol=0.2),
    "whoosh": lambda p: voice(900 * p, 0.2, noise=1.0, vol=0.22, f1=200 * p, attack=0.06, decay=0.1),
    "swish": lambda p: voice(2400 * p, 0.09, noise=1.0, vol=0.18, f1=4000 * p, attack=0.02, decay=0.05),
    "thud": lambda p: mix(voice(120 * p, 0.14, "sine", 0.7, f1=45 * p, decay=0.06),
                          voice(300 * p, 0.05, noise=1.0, vol=0.2, decay=0.02)),
    "chop": lambda p: mix(voice(1400 * p, 0.05, noise=1.0, vol=0.3, decay=0.015),
                          voice(500 * p, 0.08, "square", 0.18, f1=180 * p, decay=0.03)),
    "splash": lambda p: mix(voice(700 * p, 0.35, noise=1.0, vol=0.3, f1=300 * p, attack=0.01, decay=0.12),
                            voice(400 * p, 0.12, "sine", 0.25, f1=900 * p, decay=0.05)),
    "crunch": lambda p: seq(*(voice((500 + 300 * k) * p, 0.03, noise=1.0, vol=0.3, decay=0.012)
                              for k in (0, 2, 1))),
    "chime": lambda p: mix(voice(1568 * p, 0.5, "sine", 0.3, decay=0.2),
                           voice(2349 * p, 0.4, "sine", 0.15, decay=0.12)),
    "step": lambda p: voice(160 * p, 0.04, noise=0.7, vol=0.25, decay=0.012),
    "hurt": lambda p: mix(voice(300 * p, 0.25, duty=0.5, vol=0.25, f1=90 * p, decay=0.1),
                          voice(200 * p, 0.2, noise=1.0, vol=0.2, decay=0.08)),
    "power": lambda p: seq(*(voice(f * p, 0.05, duty=0.25, vol=0.25) for f in
                             (392, 523, 659, 784, 1047, 1319))),
    "count": lambda p: voice(660 * p, 0.12, duty=0.5, decay=0.08),
    "go": lambda p: voice(1320 * p, 0.35, duty=0.5, decay=0.2, vib=0.01),
    "quack": lambda p: voice(600 * p, 0.13, "saw", 0.3, f1=380 * p, vib=0.06, decay=0.08),
    "boing": lambda p: voice(180 * p, 0.3, "tri", 0.5, f1=420 * p, vib=0.08, decay=0.15),
    # a small crowd: a swell of hiss with a few voices sliding up in it
    # ice: two glassy partials with a click in front
    "tink": lambda p: mix(voice(2637 * p, 0.25, "sine", 0.25, decay=0.08),
                          voice(3951 * p, 0.18, "sine", 0.12, decay=0.05),
                          voice(5000 * p, 0.01, noise=1.0, vol=0.2)),
    # a cat that disapproves: a sliding nasal "mee-ow"
    "meow": lambda p: seq(voice(520 * p, 0.12, "saw", 0.16, f1=820 * p, attack=0.03, vib=0.04),
                          voice(820 * p, 0.28, "saw", 0.16, f1=430 * p, vib=0.06, decay=0.2)),
    "coo": lambda p: seq(voice(330 * p, 0.12, "sine", 0.35, f1=400 * p, attack=0.03, vib=0.05),
                         voice(400 * p, 0.22, "sine", 0.3, f1=300 * p, vib=0.08, decay=0.12)),
    "shutter": lambda p: seq(voice(3000 * p, 0.02, noise=1.0, vol=0.3, decay=0.006), rest(0.04),
                             voice(1800 * p, 0.03, noise=1.0, vol=0.25, decay=0.01)),
    "chatter": lambda p: seq(*(voice(f * p, 0.07, "tri", 0.18, f1=f * 1.15 * p, vib=0.05, decay=0.05)
                               for f in (420, 520, 380, 600, 450))),
    "giggle": lambda p: seq(*(voice(f * p, 0.06, "sine", 0.25, f1=f * 1.2 * p, decay=0.04)
                              for f in (900, 1100, 950, 1200))),
    "honk": lambda p: seq(mix(voice(392 * p, 0.12, "square", 0.14, duty=0.4), voice(494 * p, 0.12, "square", 0.12, duty=0.4)),
                          rest(0.05),
                          mix(voice(392 * p, 0.2, "square", 0.14, duty=0.4, decay=0.15),
                              voice(494 * p, 0.2, "square", 0.12, duty=0.4, decay=0.15))),
    # ambience: small far-off sounds a scene makes by itself (see AMBIENCE)
    "chirp": lambda p: seq(*(voice(f * p, 0.04, "sine", 0.22, f1=f * 1.25 * p, decay=0.03)
                             for f in (3200, 3600, 3300))),
    "cuckoo": lambda p: seq(voice(660 * p, 0.16, "sine", 0.3, decay=0.12), rest(0.06),
                            voice(524 * p, 0.26, "sine", 0.3, decay=0.16)),
    "woodpecker": lambda p: seq(*(seq(voice(1100 * p, 0.014, noise=0.6, vol=0.6, decay=0.008), rest(0.035))
                                  for _ in range(9))),
    "gull": lambda p: seq(voice(1300 * p, 0.14, "saw", 0.12, f1=1700 * p, vib=0.08, decay=0.1),
                          voice(1500 * p, 0.2, "saw", 0.12, f1=1100 * p, vib=0.1, decay=0.12)),
    "plip": lambda p: voice(900 * p, 0.08, "sine", 0.3, f1=1800 * p, decay=0.03),
    "drip": lambda p: seq(voice(1400 * p, 0.04, "sine", 0.3, f1=2400 * p, decay=0.015), rest(0.05),
                          voice(700 * p, 0.05, "sine", 0.12, decay=0.02)),
    "dog": lambda p: seq(voice(260 * p, 0.09, "saw", 0.22, f1=180 * p, noise=0.3, decay=0.06), rest(0.12),
                         voice(280 * p, 0.1, "saw", 0.22, f1=190 * p, noise=0.3, decay=0.06)),
    "static": lambda p: seq(*(voice((900 + 700 * (k % 3)) * p, d, noise=1.0, vol=v, decay=d * 0.6)
                              for k, (d, v) in enumerate(((0.05, 0.3), (0.02, 0.15), (0.09, 0.28), (0.03, 0.2),
                                                          (0.12, 0.25), (0.02, 0.12), (0.06, 0.22))))),
    "cheer": lambda p: mix(voice(900 * p, 1.1, noise=1.0, vol=0.22, attack=0.25, decay=0.6),
                           *(voice(f * p, 0.9, "saw", 0.04, f1=f * 1.25 * p, attack=0.2, vib=0.05,
                                   decay=0.5) for f in (330, 392, 466, 523))),
    "clap": lambda p: seq(*(seq(voice(2500 * p, 0.03, noise=1.0, vol=0.3, decay=0.01), rest(0.05))
                            for _ in range(3))),
    "bell": lambda p: mix(voice(1046 * p, 0.7, "sine", 0.3, decay=0.3),
                          voice(2093 * p, 0.5, "sine", 0.12, decay=0.15),
                          voice(2637 * p, 0.3, "sine", 0.08, decay=0.1)),
}

PENTA = (0, 2, 4, 7, 9)


def combo_note(n):
    """Rising pentatonic for the nth hit in a chain (1-based), capped at two octaves."""
    n = max(1, min(n, 11)) - 1
    semis = PENTA[n % 5] + 12 * (n // 5)
    f = 523.25 * 2 ** (semis / 12)
    return mix(voice(f, 0.12, duty=0.25, vol=0.28, decay=0.06),
               voice(f * 2, 0.08, "sine", 0.1, decay=0.04))


# ---- music -----------------------------------------------------------------
# Scale degrees are semitones from the key. prog is one chord root per bar,
# as scale-step indexes. Moods are picked by name; a game can set
# music = "<mood>" in game.toml, otherwise MOOD_FOR_GAME or "bouncy".
MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)
DORIAN = (0, 2, 3, 5, 7, 9, 10)
MIXO = (0, 2, 4, 5, 7, 9, 10)

MOODS = {
    #           scale   key bpm  progression          bass       drums      lead wave, duty
    "bouncy": (MAJOR, 0, 138, (0, 4, 5, 3, 0, 4, 3, 4), "octave", "beat", ("square", 0.25)),
    "folk":   (DORIAN, 2, 112, (0, 6, 0, 4, 0, 6, 3, 0), "root5", "soft", ("tri", 0.5)),
    "lilt":   (MAJOR, 5, 100, (0, 3, 4, 0, 5, 3, 4, 4), "waltz", "soft", ("square", 0.125)),
    "chase":  (MINOR, 9, 160, (0, 5, 6, 4, 0, 5, 3, 4), "drive", "fast", ("square", 0.5)),
    "polka":  (MIXO, 7, 150, (0, 0, 4, 4, 3, 3, 4, 0), "oompah", "polka", ("square", 0.25)),
    "groove": (DORIAN, 4, 118, (0, 3, 0, 3, 5, 4, 0, 4), "walk", "swing", ("square", 0.125)),
    "frost":  (MIXO, 1, 128, (0, 6, 5, 6, 0, 6, 3, 4), "octave", "beat", ("square", 0.125)),
    "march":  (MAJOR, 3, 104, (0, 3, 4, 0, 5, 3, 4, 0), "oompah", "march", ("square", 0.5)),
    "menu":   (MAJOR, 0, 96, (0, 5, 3, 4, 0, 5, 3, 4), "root5", "none", ("tri", 0.5)),
}
# far-off one-shots a game's scene makes on its own, quietly, every few seconds:
# (sounds, volume, pitch semitones). A game's manifest can set its own list with
# ambience = ["name", ...] or switch it off with ambience = [].
AMBIENCE = {
    "baravika": (("cuckoo", "woodpecker", "chirp", "chirp"), 0.22, -2),
    "goda-sardze": (("coo", "chirp", "chatter", "bell"), 0.16, -7),
    "jumta-balodis": (("coo", "chirp", "chirp", "dog"), 0.16, 0),
    "kanala-piles": (("gull", "quack", "plip", "plip"), 0.18, 0),
    "lastekas": (("drip", "drip", "chirp", "plip"), 0.2, 0),
    "pedejais-tramvajs": (("dog", "bell", "dog"), 0.12, -9),
    "tirgus-cirtiens": (("chatter", "chatter", "coo", "bell"), 0.14, -3),
    "uz-kortockam": (("dog", "chirp", "meow", "coo"), 0.14, -2),
}
AMBIENT_GAP = (4.0, 9.0)        # seconds between two of them

MOOD_FOR_GAME = {
    "baravika": "folk",
    "jumta-balodis": "bouncy",
    "kanala-piles": "lilt",
    "pedejais-tramvajs": "chase",
    "tirgus-cirtiens": "polka",
    "uz-kortockam": "groove",
}


def _hz(semis_from_a4):
    return 440.0 * 2 ** (semis_from_a4 / 12)


def compose(mood="bouncy", seed=0, hurry=False):
    """Returns 16-bit mono PCM of a 16-bar loop: an A section, then a B
    section that climbs to another chord, thins the tune out and busies the
    hats, then turns back home, so the loop takes half a minute to repeat."""
    mixed = _section(mood, seed, hurry, "A") + _section(mood, seed, hurry, "B")
    return array.array("h", (int(max(-1.0, min(1.0, v)) * 32767) for v in mixed))


def _section(mood, seed, hurry, part):
    scale, key, bpm, prog, bass_kind, drum_kind, (lead_wave, duty) = MOODS.get(mood, MOODS["bouncy"])
    if hurry:
        bpm = int(bpm * 1.18)
    b = part == "B"
    if b:       # up a fourth for six bars, then the A cadence brings it home
        prog = tuple((p + 3) % 7 if i < len(prog) - 2 else p for i, p in enumerate(prog))
    r = random.Random(f"{mood}:{seed}" + (":B" if b else ""))
    step = 60.0 / bpm / 4                       # a sixteenth note
    n_step = int(RATE * step)
    bars = len(prog)
    total = n_step * 16 * bars
    base = key - 9 - 12                          # key's root, an octave below middle C, from A4

    def deg(d, octave=0):
        o, i = divmod(d, len(scale))
        return base + scale[i] + 12 * (o + octave)

    def note(semis, steps, wave, vol, d=0.5, decay=None, vib=0.0, f1=None):
        return voice(_hz(semis), steps * step, wave, vol, duty=d, decay=decay, vib=vib,
                     f1=None if f1 is None else _hz(f1))

    lead = [0.0] * total
    arp = [0.0] * total
    bass = [0.0] * total
    drums = [0.0] * total

    def put(buf, at_step, samples):
        a = at_step * n_step
        end = min(total, a + len(samples))
        for i in range(a, end):
            buf[i] += samples[i - a]

    # melody: a motif for bars 1-2, repeated over the chords, new tail at 4 and 8
    rhythms = [(4, 2, 2, 4, 4), (2, 2, 2, 2, 4, 4), (3, 3, 2, 4, 4), (4, 4, 2, 2, 4),
               (2, 2, 4, 2, 2, 4), (6, 2, 4, 4)]
    if b:                                        # B sings in longer notes
        rhythms = [(8, 4, 4), (4, 4, 8), (6, 2, 8), (4, 4, 4, 4)]
    motif = []
    for _ in range(2):
        rh = r.choice(rhythms)
        pos, last = 0, r.choice((0, 2, 4))
        for i, ln in enumerate(rh):
            if i == 0:
                d = r.choice((0, 2, 4))          # chord tone on the downbeat
            else:
                d = last + r.choice((-2, -1, -1, 1, 1, 2, 0, 3))
            d = max(-2, min(9, d))
            rest_ = r.random() < 0.12 and i > 0
            motif.append((pos, ln, None if rest_ else d))
            last, pos = d, pos + ln
    for bar in range(bars):
        root = prog[bar]
        half = bar % 2
        notes = [m for m in motif if (m[0] >= 16) == bool(half)]
        if bar in (3, bars - 1):                 # cadence: land on the chord root
            notes = [(0, 4, 4), (4, 4, 2), (8, 8, 0)] if bar == bars - 1 else [(0, 6, 2), (6, 2, 1), (8, 8, 4)]
        for pos, ln, d in notes:
            if d is None:
                continue
            p = pos % 16
            semis = deg(root + d, 2)
            put(lead, bar * 16 + p, note(semis, ln * 0.92, lead_wave, 0.16, duty,
                                         decay=ln * step * 1.4, vib=0.008 if ln >= 4 else 0))
    # arpeggio: quiet chord tones in sixteenths, every other bar busier
    for bar in range(bars):
        root = prog[bar]
        tones = (0, 2, 4, 7) if r.random() < 0.5 else (0, 4, 2, 4)
        for s in range(16):
            if drum_kind == "none" and s % 2:
                continue
            if bar % 2 == 0 and s % 2:
                continue
            semis = deg(root + tones[s % 4], 1)
            put(arp, bar * 16 + s, note(semis, 0.9, "square", 0.05, 0.125, decay=step * 0.8))
    # bass
    for bar in range(bars):
        root = prog[bar]
        r0, r5, r8 = deg(root, 0), deg(root + 4, 0), deg(root, 1)
        if bass_kind == "octave":
            pat = [(s, 2, r0 if s % 4 == 0 else r8) for s in range(0, 16, 2)]
        elif bass_kind == "root5":
            pat = [(0, 6, r0), (6, 2, r0), (8, 6, r5), (14, 2, r0)]
        elif bass_kind == "waltz":
            pat = [(0, 4, r0), (6, 2, r5), (8, 4, r5), (12, 4, r8)]
        elif bass_kind == "drive":
            pat = [(s, 1, r0 if s < 12 else r5) for s in range(16)]
        elif bass_kind == "oompah":
            pat = [(0, 2, r0), (4, 2, r5), (8, 2, r0), (12, 2, r5)]
        else:                                    # walk
            walk = [deg(root, 0), deg(root + 2, 0), deg(root + 4, 0), deg(root + 5, 0)]
            pat = [(s, 3, walk[s // 4]) for s in range(0, 16, 4)]
        for s, ln, semis in pat:
            put(bass, bar * 16 + s, note(semis, ln * 0.95, "tri", 0.42))
        if bass_kind == "oompah":                # the "pah": a short chord stab
            for s in (2, 6, 10, 14):
                for d in (2, 4):
                    put(bass, bar * 16 + s, note(deg(root + d, 1), 1.2, "square", 0.05, 0.25, decay=step))
    # drums
    kick = voice(140, 0.12, "sine", 0.55, f1=40, decay=0.05)
    snare = mix(voice(1800, 0.12, noise=1.0, vol=0.18, decay=0.04), voice(220, 0.05, "tri", 0.15))
    hat = voice(6000, 0.03, noise=1.0, vol=0.07, decay=0.01)
    pats = {
        "beat":  ({0, 8}, {4, 12}, set(range(0, 16, 2))),
        "soft":  ({0}, {8}, {4, 12}),
        "fast":  ({0, 6, 8, 10}, {4, 12}, set(range(16))),
        "polka": ({0, 4, 8, 12}, {2, 6, 10, 14}, set()),
        "swing": ({0, 10}, {4, 12}, {0, 3, 4, 7, 8, 11, 12, 15}),
        "march": ({0, 8}, {4, 12, 14, 15}, set()),
        "none":  (set(), set(), set()),
    }
    ks, ss, hs = pats[drum_kind]
    if b and hs:
        hs = hs | {s for s in range(16) if s % 4 == 3}
    for bar in range(bars):
        fill = bar == bars - 1 and drum_kind not in ("none", "soft")
        for s in range(16):
            at = bar * 16 + s
            if s in ks:
                put(drums, at, kick)
            if s in ss or (fill and s >= 12):
                put(drums, at, snare)
            if s in hs:
                put(drums, at, hat)
    return [(w + x + y + z) * 0.8 for w, x, y, z in zip(lead, arp, bass, drums)]


def sting(mood="bouncy", kind="start"):
    """A short phrase in the mood's key and lead sound: start (a rising call
    to begin), win (a record), end (round over), lose (a sad fall)."""
    scale, key, bpm, _prog, _b, _d, (wave, duty) = MOODS.get(mood, MOODS["bouncy"])
    base = key - 9                               # middle-octave root, from A4
    beat = 60.0 / bpm / 2                        # an eighth note

    def deg(d, o=0):
        q, i = divmod(d, len(scale))
        return _hz(base + scale[i] + 12 * (q + o))

    phrases = {
        "start": [(0, 1), (2, 1), (4, 1), (7, 3)],
        "win":   [(4, 1), (4, 1), (4, 1), (7, 2), (5, 1), (7, 1), (9, 1), (11, 4)],
        "end":   [(4, 2), (3, 1), (1, 1), (0, 4)],
        "lose":  [(4, 2), (3, 2), (2, 2), (0, 5)],
    }
    lead, bass = [], []
    for d, ln in phrases.get(kind, phrases["start"]):
        dur = ln * beat
        lead.extend(voice(deg(d, 1), dur * 0.95, wave, 0.24, duty=duty, decay=dur * 1.5,
                          vib=0.01 if ln >= 3 else 0))
        lead.extend(rest(dur * 0.05))
        bass.extend(voice(deg(0 if d % 7 in (0, 2, 4) else 4, -1), dur * 0.95, "tri", 0.35))
        bass.extend(rest(dur * 0.05))
    if kind == "lose":
        lead = [v * (1 - i / len(lead) * 0.5) for i, v in enumerate(lead)]
    return mix(lead, bass)


# ---- baking: synthesis happens in another process, once, onto disk ---------
# Synthesis is plain Python. Done in the game's own process it holds the
# interpreter lock for seconds and steals frames from the drawing and the
# camera's pose model. So the engine bakes every sound in a separate process
# into data/cache/sound/<version>/ and the game only loads finished files.
with open(__file__, "rb") as _f:
    VERSION = hashlib.md5(_f.read()).hexdigest()[:10]     # a new synth means new files


def job_pcm(job):
    kind = job[0]
    if kind == "music":
        return compose(job[1], job[2], job[3]).tobytes()
    if kind == "sfx":
        return to_pcm(BUILTIN[job[1]](1.0)).tobytes()
    if kind == "sting":
        return to_pcm(sting(job[1], job[2])).tobytes()
    if kind == "combo":
        return to_pcm(combo_note(job[1])).tobytes()
    raise ValueError(job)


def job_file(cache_dir, job):
    name = "-".join(str(x) for x in job)
    return os.path.join(cache_dir, "".join(c if c.isalnum() or c in "-_" else "_" for c in name) + ".wav")


def bake(cache_dir, jobs):
    """Runs in the baking process: writes each job's wav unless it is there."""
    os.makedirs(cache_dir, exist_ok=True)
    out = []
    for job in jobs:
        path = job_file(cache_dir, job)
        if not os.path.exists(path):
            pcm = job_pcm(job)
            tmp = f"{path}.{os.getpid()}.tmp"
            with wave.open(tmp, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(pcm)
            os.replace(tmp, path)
        out.append((job, path))
    return out


def shift(raw, semis):
    """Pitch a 16-bit mono buffer by resampling (cheap, for built-in variants)."""
    a = array.array("h")
    a.frombytes(raw)
    k = 2 ** (semis / 12)
    n = max(1, int(len(a) / k))
    return array.array("h", (a[int(i * k)] for i in range(n))).tobytes()


class Sound:
    def __init__(self, enabled=True, music=True, cache_dir=None):
        self.ok = False
        self.cache = {}
        self.baked = {}               # job -> pygame Sound, loaded from the bake
        self._pending = {}            # job -> callbacks waiting for it
        self._pool = None
        if cache_dir is None:                    # no data folder: bake into a temporary one
            import tempfile
            cache_dir = os.path.join(tempfile.gettempdir(), "rbg-sound")
        self.cache_dir = os.path.join(cache_dir, VERSION)
        self.music_on = music
        self._music_key = None
        self._music_chan = None
        self._music_cache = {}
        self._music_vol = MUSIC_VOLUME
        self._lock = threading.Lock()
        if not enabled:
            return
        try:
            pygame.mixer.init(RATE, -16, 1, 512)
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)            # channel 0 is the music's
            self._music_chan = pygame.mixer.Channel(0)
            self.ok = True
        except pygame.error:
            self.ok = False
        if self.ok and os.environ.get("SDL_AUDIODRIVER") != "dummy":
            try:
                import concurrent.futures
                import multiprocessing
                self._pool = concurrent.futures.ProcessPoolExecutor(
                    1, mp_context=multiprocessing.get_context("spawn"))
            except Exception:
                self._pool = None
            self._load_baked()

    # ---- baked files -------------------------------------------------------
    def _load_baked(self):
        """Whatever an earlier run baked is ready at once."""
        try:
            names = set(os.listdir(self.cache_dir))
        except OSError:
            return
        for job in self._all_jobs([]):
            if os.path.basename(job_file(self.cache_dir, job)) in names:
                self._loaded(job, job_file(self.cache_dir, job))

    def _loaded(self, job, path):
        try:
            snd = pygame.mixer.Sound(path)
        except pygame.error:
            return
        with self._lock:
            self.baked[job] = snd
            waiting = self._pending.pop(job, [])
        for cb in waiting:
            cb(snd)

    def _want(self, job, cb=None):
        """Ask the baker for job; cb(sound) runs when it is ready. Returns
        False when there is no baker (then the caller makes it itself)."""
        if self._pool is None:
            return False
        with self._lock:
            if job in self.baked:
                snd = self.baked[job]
            else:
                first = job not in self._pending
                self._pending.setdefault(job, [])
                if cb:
                    self._pending[job].append(cb)
                snd = None
        if snd is not None:
            if cb:
                cb(snd)
            return True
        if first:
            self._submit([job])
        return True

    def _submit(self, jobs):
        try:
            fut = self._pool.submit(bake, self.cache_dir, jobs)
        except Exception:
            self._pool = None
            return

        def done(f):
            try:
                for job, path in f.result():
                    self._loaded(job, path)
            except Exception:
                pass
        fut.add_done_callback(done)

    @staticmethod
    def _all_jobs(games):
        jobs = [("sfx", n) for n in BUILTIN] + [("combo", n) for n in range(1, 12)]
        jobs += [("sting", m, k) for m in MOODS for k in ("start", "win", "end", "lose")]
        for mood, seed in games:
            jobs += [("music", mood, seed, False), ("music", mood, seed, True)]
        return jobs

    def close(self):
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
            self._pool = None

    def _builtin(self, name, semis=0):
        key = ("@", name, semis)
        snd = self.cache.get(key)
        if snd is None:
            base = self.baked.get(("sfx", name))
            if base is not None:                     # baked: variants are a cheap resample
                snd = base if semis == 0 else pygame.mixer.Sound(buffer=shift(base.get_raw(), semis))
            elif self._want(("sfx", name)):
                return None                          # being baked; silent for this once
            else:
                snd = pygame.mixer.Sound(buffer=to_pcm(BUILTIN[name](2 ** (semis / 12))).tobytes())
            self.cache[key] = snd
        return snd

    def play(self, name, volume=1.0, folder=None, pitch=None):
        """Plays folder/name.wav|ogg if it exists, else a built-in. Unknown
        names are silent. Built-ins get a small random pitch change; pass
        pitch (semitones) to fix it."""
        if not self.ok:
            return
        snd = None
        if folder:
            key = (folder, name)
            if key in self.cache:
                snd = self.cache[key]
            else:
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
                self.cache[key] = snd
        if snd is None and name in BUILTIN:
            if pitch is None:
                pitch = random.choice((-1, 0, 0, 1)) if VARIANTS > 1 else 0
            snd = self._builtin(name, int(pitch))
        if snd is not None:
            snd.set_volume(max(0.0, min(1.0, volume)))
            snd.play()

    def combo(self, n, volume=0.8):
        """A note that climbs with each hit in a chain."""
        if not self.ok:
            return
        n = max(1, min(int(n), 11))
        snd = self._made(("combo", n), lambda: combo_note(n))
        if snd is None:
            return
        snd.set_volume(volume)
        snd.play()

    def sting(self, mood, kind="start", volume=0.8):
        """A short jingle in the game's own key: start, win, end or lose."""
        if not self.ok:
            return
        snd = self._made(("sting", mood if mood in MOODS else "bouncy", kind), lambda: sting(mood, kind))
        if snd is None:
            return
        snd.set_volume(volume)
        snd.play()

    def _made(self, job, make):
        snd = self.baked.get(job) or self.cache.get(job)
        if snd is None:
            if self._want(job):
                return None
            snd = self.cache[job] = pygame.mixer.Sound(buffer=to_pcm(make()).tobytes())
        return snd

    # ---- music -------------------------------------------------------------
    def music(self, mood="bouncy", seed=0, hurry=False):
        """Start the loop for mood, made in the background the first time."""
        if not (self.ok and self.music_on):
            return
        if mood not in MOODS:
            self.music_stop()
            return
        key = (mood, seed, hurry)
        if key == self._music_key and self._music_chan.get_busy():
            return
        self._music_key = key
        snd = self._music_cache.get(key) or self.baked.get(("music",) + key)
        if snd is not None:
            self._start(key, snd)
            return
        if self._want(("music",) + key, lambda s: self._start(key, s)):
            return

        def work():
            try:
                pcm = compose(mood, seed, hurry)
                s = pygame.mixer.Sound(buffer=pcm.tobytes())
            except Exception:          # music is a nicety; never take a round down
                return
            with self._lock:
                self._music_cache[key] = s
            if self._music_key == key:
                self._start(key, s)
        threading.Thread(target=work, daemon=True).start()

    def _start(self, key, snd):
        if self._music_key != key:
            return
        self._music_chan.set_volume(self._music_vol)
        self._music_chan.play(snd, loops=-1, fade_ms=300)

    def music_stop(self, fade_ms=500):
        self._music_key = None
        if self.ok and self._music_chan is not None:
            self._music_chan.fadeout(fade_ms)

    def ambient(self, dt, game_id, sounds=None):
        """Call every frame of play: now and then plays one of the scene's far-off
        sounds. sounds overrides AMBIENCE for this game; an empty list is silence.
        Uses its own random numbers, so a seeded round stays the same."""
        if not self.ok:
            return
        rng = self.__dict__.setdefault("_amb_rng", random.Random())
        if self.__dict__.get("_amb_game") != game_id:
            self._amb_game = game_id
            self._amb_left = rng.uniform(*AMBIENT_GAP) * 0.6
        self._amb_left -= dt
        if self._amb_left > 0:
            return
        self._amb_left = rng.uniform(*AMBIENT_GAP)
        names, vol, pitch = AMBIENCE.get(game_id, ((), 0.0, 0))
        if sounds is not None:
            names, vol = tuple(sounds), vol or 0.16
        if names:
            self.play(rng.choice(names), vol, pitch=pitch + rng.choice((-1, 0, 0, 1)))

    def music_volume(self, v, now=True):
        """0..1 of the normal music level, e.g. 0.3 while paused. now=False only sets
        the level the next loop starts at (a loop fading out is left alone)."""
        self._music_vol = MUSIC_VOLUME * max(0.0, min(1.0, v))
        if now and self.ok and self._music_chan is not None:
            self._music_chan.set_volume(self._music_vol)

    def warm(self, moods):
        """Make every sound and these games' loops ahead of time (call at start-up)."""
        if not self.ok:
            return
        if self._pool is not None:
            todo = [j for j in self._all_jobs(moods if self.music_on else []) if j not in self.baked]
            with self._lock:
                todo = [j for j in todo if j not in self._pending]
                for j in todo:
                    self._pending[j] = []
            small = [j for j in todo if j[0] != "music"]
            if small:
                self._submit(small)                     # effects first: they are needed at once
            for j in todo:
                if j[0] == "music":
                    self._submit([j])
            return
        # No baker (no audio device, or processes cannot be started): sounds are
        # made the moment they are first needed instead. Nothing is composed ahead
        # here: a thread would hold the interpreter lock and starve the camera.
