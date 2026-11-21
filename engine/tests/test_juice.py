"""Effects and sound: they run headless, stay bounded and never touch the game's randomness."""
import os, sys, random
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pygame
from rbg.juice import FX, MAX_PARTICLES, punch, ease_out_back
from rbg.render import G
from rbg.palette import pal
from rbg import sound


def test_fx_draws_and_clears():
    pygame.display.init()
    pygame.display.set_mode((320, 180))
    g = G(2)
    fx = FX(random.Random(1))
    fx.good(100, 80, "+10")
    fx.bad(150, 90, "AU")
    fx.big(160, 90, "BONUSS")
    fx.confetti()
    fx.dust(60, 150)
    fx.splash(200, 120)
    fx.shards(80, 70, pal.carmine)
    for _ in range(3000):
        fx.burst(10, 10)
    assert len(fx.parts) <= MAX_PARTICLES
    assert fx.frozen
    g.begin()
    fx.update(1 / 60)
    fx.draw(g)
    assert g.hd.get_bounding_rect().width > 0
    assert fx.bump_scale("score") > 1.0
    for _ in range(60 * 5):
        fx.update(1 / 60)
    assert not fx.parts and not fx.pops and not fx.rings and not fx.frozen
    assert fx.offset() == (0.0, 0.0)
    g.begin()
    fx.draw(g)
    assert g.hd.get_bounding_rect().width == 0


def test_combo_chain_breaks_after_a_pause():
    fx = FX()
    assert [fx.combo() for _ in range(4)] == [1, 2, 3, 4]
    fx.update(2.0)
    assert fx.combo() == 1


def test_easing_ends_where_it_should():
    assert abs(ease_out_back(1.0) - 1.0) < 1e-9
    assert punch(0.0) == 1.0 and abs(punch(1.0) - 1.0) < 1e-9


def test_music_loops_are_whole_bars_and_do_not_clip_much():
    for mood in sound.MOODS:
        pcm = sound.compose(mood, "x")
        bpm, bars = sound.MOODS[mood][2], len(sound.MOODS[mood][3])
        n_step = int(sound.RATE * 60.0 / bpm / 4)
        assert len(pcm) == n_step * 16 * bars * 2
        assert sum(1 for v in pcm if abs(v) >= 32767) < len(pcm) * 0.001, mood
    assert sound.compose("folk", "a") != sound.compose("folk", "b")


def test_builtins_synthesise():
    for name, make in sound.BUILTIN.items():
        s = make(1.0)
        assert 0 < len(s) < sound.RATE * 2, name
        assert max(abs(v) for v in s) <= 1.0, name
    for n in range(1, 15):
        assert sound.combo_note(n)


def test_effects_do_not_use_the_game_random_stream():
    from rbg.contract import Context

    class Spec:
        folder, id, manifest, music = ".", "x", {}, "bouncy"
    rng = random.Random(5)
    ctx = Context(Spec(), [], None, 5, rng, None)
    before = rng.getstate()
    ctx.fx.burst(1, 1, n=50)
    ctx.fx.confetti()
    assert rng.getstate() == before


def test_stings_in_every_mood():
    for mood in sound.MOODS:
        for kind in ("start", "win", "end", "lose"):
            s = sound.sting(mood, kind)
            assert 0.2 * sound.RATE < len(s) < 4 * sound.RATE, (mood, kind)
            assert max(abs(v) for v in s) <= 1.0


def test_ambience_names_are_builtins_and_games_can_set_their_own():
    from rbg.sound import AMBIENCE, BUILTIN, Sound
    for game, (names, vol, _) in AMBIENCE.items():
        assert names and all(n in BUILTIN for n in names), game
        assert 0 < vol <= 0.3, game
    s = Sound(enabled=False)
    s.ambient(10.0, "baravika")          # a disabled sound does nothing and does not fail
    s.ambient(10.0, "baravika", [])
