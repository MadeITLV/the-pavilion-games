"""Headless checks of the rules. Run: python3 test_rules.py"""
import rules
from rules import KINDS, HARE_X, details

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


def run(seed, skill=1.0, limit=600.0, idle=False, depots=1):
    """Play until the round is over, or until this many depots are behind the hare and it is off again."""
    s = rules.start(seed)
    t = 0.0
    while not s.over and t < limit and not (s.depots >= depots and s.phase == 'run'):
        j, q = (False, False) if idle else bot(s, skill)
        rules.update(s, DT, j, q)
        rules.draw(s)
        t += DT
    return s, t


def test_idle_player_loses():
    s, t = run(1, idle=True)
    assert s.over and s.stumbles == 3 and not s.won, (s.over, s.stumbles)
    assert t < 45, t
    print('idle player: over after %.1f s, score %d' % (t, s.score))


def test_perfect_player_reaches_the_depot():
    for seed in range(5):
        s, t = run(seed, limit=300.0)
        assert not s.over and s.won and s.stumbles == 0, ('perfect bot stumbled', seed, s.t, s.stumbles)
        assert s.stops == rules.FINAL_STOP and s.boardings >= 1, (s.stops, s.boardings)
        assert s.depot_bonus == rules.DEPOT_POINTS + 3 * rules.CARROT_POINTS and t < 150
        assert rules.rank(s) == 'r_depot' and details(s)['depot']
        print('perfect player seed %d: depot after %.0f s, boarded %d, score %d'
              % (seed, t, s.boardings, s.score))


def test_warm_up_is_free_and_a_stop_gives_a_carrot_back():
    s = rules.start(4)
    t, hits = 0.0, set()
    while s.spawned < rules.WARM_UP or any(not o.hit and not o.done for o in s.obstacles):
        rules.update(s, DT)
        t += DT
        hits |= {id(o) for o in s.obstacles if o.hit}
        if s.spawned > rules.WARM_UP:
            break
    assert s.stumbles == 0 and len(hits) >= 1, (s.stumbles, t)
    s = rules.start(4)
    s.stumbles = 2
    rules._arrive_at_stop(s)
    assert s.stumbles == 1 and s.stops == 1
    print('warm-up: first %d obstacles cost nothing; a stop gives a carrot back' % rules.WARM_UP)


def test_gaps_are_humane():
    """Obstacles never reach the hare less than MIN_GAP apart."""
    for seed in range(5):
        s = rules.start(seed)
        t, last, seen = 0.0, None, set()
        while t < 300 and not s.over:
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
    for seed in range(4):
        s = rules.start(seed)
        while not s.over and s.depots < 1:
            rules.update(s, DT, *bot(s))
            kinds |= {o.kind for o in s.obstacles}
    assert kinds == set(KINDS), set(KINDS) - kinds
    print('all %d obstacle kinds appeared' % len(kinds))


def test_talons_reward_jumps_and_give_a_carrot_back():
    s, _ = run(2, limit=120.0)
    assert s.taken >= 3, s.taken                     # a well-timed jump over an obstacle takes the talons above it
    assert s.points >= s.taken * rules.TOKEN_POINTS
    s = rules.start(1)
    s.stumbles, s.taken, s.purse = 2, rules.TOKENS_PER_CARROT - 1, rules.TOKENS_PER_CARROT - 1
    s.tokens.append([HARE_X, False])
    s.alt, s.vy = rules.TOKEN_JUMP + 5, 0.0
    rules.update(s, DT)
    assert s.taken == rules.TOKENS_PER_CARROT and s.stumbles == 1 and s.banner == rules.T['carrot']
    s.tokens.append([HARE_X, False])                 # feet on the ground: out of reach
    s.alt = 0.0
    rules.update(s, DT)
    assert s.taken == rules.TOKENS_PER_CARROT and len(s.tokens) == 1
    print('talons: %d taken in 120 s by the perfect player' % run(2, limit=120.0)[0].taken)


def test_a_cheering_crowd_gets_talons_thrown():
    s = rules.start(4)
    assert not rules.cheer(s)                  # not in the first seconds
    while not rules.cheer_ready(s):
        rules.update(s, DT, False, False)
    n = len(s.tokens)
    assert rules.cheer(s) and len(s.tokens) == n + 3 and not rules.cheer(s)
    for x, _ in s.tokens[-3:]:                 # they land on a clear stretch of street
        assert all(not (o.x - 20 < x < o.x + KINDS[o.kind][1] + 20) for o in s.obstacles)
    s.watchers = 2
    assert rules.draw(s)

def to_sprint(seed, pace):
    """Play perfectly up to the first sprint, run it at this pace, return the state at the stop."""
    s = rules.start(seed)
    while s.stops == 0 and not s.over:
        j, q = bot(s)
        rules.update(s, DT, j, q, pace=pace)
    return s


def test_running_on_the_spot_before_a_stop_catches_the_tram():
    lazy, keen = to_sprint(5, 0.0), to_sprint(5, 1.0)
    assert lazy.sprints == 0 and keen.sprints == 1
    assert keen.score - lazy.score >= rules.SPRINT_POINTS      # the sprint pays
    assert lazy.phase == 'stop' and keen.phase == 'board'      # and gets a clean runner on board
    half = to_sprint(5, 0.4)
    assert lazy.score < half.score < keen.score

def test_a_jump_or_a_squat_seen_a_moment_late_still_clears():
    """A camera sees a move a moment after the body starts it. The hare may be in an
    obstacle for rules.LATE seconds before it trips."""
    def one(kind, late):
        s = rules.start(1)
        s.spawned = 99                       # past the warm-up
        while s.phase != 'run':
            rules.update(s, DT)
        s.obstacles.clear()
        s.next_spawn = 99.0
        typ, width = rules.KINDS[kind][0], rules.KINDS[kind][1]
        ob = rules.Obstacle(kind, rules.HARE_X + 60.0)
        s.obstacles.append(ob)
        t_in = None
        for i in range(240):
            left = ob.x + 3
            if t_in is None and left < rules.HARE_X + rules.HARE_HALF:
                t_in = s.t
            go = t_in is not None and s.t - t_in >= late
            rules.update(s, DT, jump=go and typ == 'g', squat=go and typ == 'h')
            if ob.hit or ob.done:
                break
        return ob.hit
    for kind in ('kaste', 'izkartne'):
        assert not one(kind, rules.LATE - 0.04), kind
        assert one(kind, rules.LATE + 0.08), kind



def test_no_last_depot_the_night_goes_on_faster_and_without_breathers():
    s, t = run(2, limit=400.0, depots=2)
    assert s.depots == 2 and not s.over and s.stops == 2 * rules.FINAL_STOP
    assert s.speed > rules.V0 + rules.V_STEP * rules.FINAL_STOP          # faster than the first line ever was
    s.stumbles = 2
    stops = s.stops
    while s.stops == stops and not s.over:
        rules.update(s, DT, *bot(s))
    assert s.stumbles == 2                                               # no carrot back at a stop any more
    print('two depots after %.0f s, speed %.0f' % (t, s.speed))


if __name__ == '__main__':
    test_talons_reward_jumps_and_give_a_carrot_back()
    test_a_cheering_crowd_gets_talons_thrown()
    test_idle_player_loses()
    test_running_on_the_spot_before_a_stop_catches_the_tram()
    test_perfect_player_reaches_the_depot()
    test_no_last_depot_the_night_goes_on_faster_and_without_breathers()
    test_warm_up_is_free_and_a_stop_gives_a_carrot_back()
    test_gaps_are_humane()
    test_all_kinds_appear()
    test_a_jump_or_a_squat_seen_a_moment_late_still_clears()
    print('late moves: forgiven up to %.2f s' % rules.LATE)
    print('OK')
