"""Headless checks of the rules. Run: python3 test_rules.py"""
import rules
from rules import KINDS, HARE_X

DT = 1 / 60


def bot(s, skill=1.0):
    """Stand-in player: jumps and squats at the right time. Returns (jump, squat)."""
    jump = squat = False
    for ob in s.obstacles:
        typ, width, height, extra, _ = KINDS[ob.kind]
        v = s.speed + extra
        ahead = ob.x + 3 - (HARE_X + rules.HARE_HALF)
        behind = ob.x + width - 3 - (HARE_X - rules.HARE_HALF)
        if behind < 0 or ob.hit:
            continue
        if typ == 'g':
            air = 2 * rules.JUMP_V / rules.GRAVITY
            pass_t = (width + 2 * rules.HARE_HALF) / v
            lead = (air - pass_t) / 2 + pass_t * 0 + 0.02
            if 0 < ahead / v <= max(0.03, lead) and s.alt <= 0:
                jump = s.rng.random() < skill or True if skill >= 1 else s.rng.random() < skill
        else:
            if ahead / v < 0.25:
                squat = True
    return jump, squat


def run(seed, skill=1.0, limit=600.0, idle=False):
    s = rules.start(seed)
    t = 0.0
    while not s.over and t < limit:
        j, q = (False, False) if idle else bot(s, skill)
        rules.update(s, DT, j, q)
        rules.draw(s)
        t += DT
    return s, t


def test_idle_player_loses():
    s, t = run(1, idle=True)
    assert s.over and s.stumbles == 3, (s.over, s.stumbles)
    assert t < 20, t
    print('idle player: over after %.1f s, score %d' % (t, s.score))


def test_perfect_player_boards_and_survives():
    for seed in range(5):
        s, t = run(seed, limit=300.0)
        assert not s.over, ('perfect bot stumbled', seed, s.t, s.stumbles)
        assert s.stops >= 8 and s.boardings >= 1, (s.stops, s.boardings)
        assert s.speed <= rules.V_MAX
        print('perfect player seed %d: 300 s, %d stops, boarded %d, score %d'
              % (seed, s.stops, s.boardings, s.score))


def test_gaps_are_humane():
    """Obstacles never reach the hare less than MIN_GAP apart."""
    for seed in range(5):
        s = rules.start(seed)
        t, last, seen = 0.0, None, set()
        while t < 300:
            rules.update(s, DT, *bot(s))
            for ob in s.obstacles:
                if id(ob) not in seen and ob.x + 3 <= HARE_X:
                    seen.add(id(ob))
                    if last is not None:
                        assert t - last >= rules.MIN_GAP - 0.25, (seed, t, t - last, ob.kind)
                    last = t
            t += DT
    print('gaps: never under %.2f s' % (rules.MIN_GAP - 0.25))


def test_all_kinds_appear():
    kinds = set()
    s = rules.start(3)
    t = 0.0
    while t < 400:
        rules.update(s, DT, *bot(s))
        kinds |= {o.kind for o in s.obstacles}
        t += DT
    assert kinds == set(KINDS), set(KINDS) - kinds
    print('all %d obstacle kinds appeared' % len(kinds))


def test_talons_reward_jumps_and_give_a_carrot_back():
    s, _ = run(2, limit=120.0)
    assert s.taken >= 5, s.taken                     # a well-timed jump over an obstacle takes the talons above it
    assert s.points >= s.taken * rules.TOKEN_POINTS
    s = rules.start(1)
    s.stumbles, s.taken = 2, rules.TOKENS_PER_CARROT - 1
    s.tokens.append([HARE_X, False])
    s.alt, s.vy = rules.TOKEN_JUMP + 5, 0.0
    rules.update(s, DT)
    assert s.taken == rules.TOKENS_PER_CARROT and s.stumbles == 1 and s.banner == rules.T['carrot']
    s.tokens.append([HARE_X, False])                 # feet on the ground: out of reach
    s.alt = 0.0
    rules.update(s, DT)
    assert s.taken == rules.TOKENS_PER_CARROT and len(s.tokens) == 1
    print('talons: %d taken in 120 s by the perfect player' % run(2, limit=120.0)[0].taken)


if __name__ == '__main__':
    test_talons_reward_jumps_and_give_a_carrot_back()
    test_idle_player_loses()
    test_perfect_player_boards_and_survives()
    test_gaps_are_humane()
    test_all_kinds_appear()
    print('OK')
