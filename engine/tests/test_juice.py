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


def test_outlined_text_and_fading_pops_reuse_one_picture():
    """A pop is drawn with a dark ring around its letters, and fading it out does not
    make a new picture of the word every frame (a mixed colour used to)."""
    from rbg import font
    pygame.display.init()
    pygame.display.set_mode((640, 360))
    g = G(2)
    plain = font.render("+10", pal.amber, 2)
    ring = font.render("+10", pal.amber, 2, pal.balsam)
    assert ring.get_size() == (plain.get_width() + 4, plain.get_height() + 4)
    g.begin()
    g.lo.fill(pal.plaster)
    g.hd.fill((*pal.plaster, 255))
    g.text("I", 50, 50, pal.amber, scale=2, layer="hd", outline=pal.balsam)
    px, row = 4, 50 * 2 + (font.TOP + 3) * 4 + 1          # scale 2 on a 2x hd layer: 4 pixels a dot
    stem = g.hd.get_at((50 * 2 + 2 * px + 1, row))[:3]     # the I's stem is its middle column
    beside = g.hd.get_at((50 * 2 + 1 * px + 1, row))[:3]   # the ring right beside it
    assert stem == tuple(pal.amber)[:3] and beside == tuple(pal.balsam)[:3], (stem, beside)
    fx = FX(random.Random(1))
    fx.pop("+10", 100, 100)
    for _ in range(30):                   # past the punch-in
        fx.update(1 / 60)
        g.begin(); fx.draw(g)
    n = len(font._cache)
    for _ in range(20):                   # the fade: no new pictures
        fx.update(1 / 60)
        g.begin(); fx.draw(g)
    assert len(font._cache) == n
    assert ring.get_alpha() in (None, 255)       # the shared picture is left as it was


def test_a_new_banner_takes_the_place_of_one_still_showing():
    fx = FX(random.Random(1))
    fx.banner("KOMBO X2")
    fx.pop("+10", 160, 60)                # a pop at the same height is not a banner: it stays
    fx.update(0.3)
    fx.banner("KOMBO X3")
    fx.banner("ZEMĀK", y=120)             # another height: both show
    texts = [q.text for q in fx.pops]
    assert texts == ["+10", "KOMBO X3", "ZEMĀK"], texts


def test_the_font_cache_never_empties_all_at_once():
    from rbg import font
    font._cache.clear()
    for i in range(font.CACHE_MAX + 50):
        font.render(str(i), pal.amber, 1)
    assert len(font._cache) == font.CACHE_MAX
    assert ("0", tuple(pal.amber), 1, font.MODE, None) not in font._cache       # the oldest went
    assert (str(font.CACHE_MAX + 49), tuple(pal.amber), 1, font.MODE, None) in font._cache


def test_present_draws_the_same_picture_by_either_path():
    pygame.display.init()
    win = pygame.display.set_mode((640, 360))
    g = G(2)
    g.crt = "off"
    rng = random.Random(3)
    g.begin()
    for _ in range(40):
        pygame.draw.rect(g.lo, [rng.randrange(256) for _ in range(3)],
                         (rng.randrange(300), rng.randrange(160), 20, 20))
    pygame.draw.circle(g.hd, (*pal.amber, 255), (300, 100), 40)
    g.present(win)
    assert g._direct_ok
    direct = pygame.image.tobytes(win, "RGB")
    g._direct_ok = False                  # the copying path
    win.fill((0, 0, 0))
    g.present(win)
    assert pygame.image.tobytes(win, "RGB") == direct
