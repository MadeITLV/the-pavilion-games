"""Pēdējais tramvajs: the rules of the game, with no engine imports.

The world is measured in backdrop units on a 320 x 180 canvas (x right, y down).
One unit is one 8-bit pixel; high-definition sprites are drawn at 4 px per unit.

    state = start(seed_or_rng, record=0, best=0)
    update(state, dt, jump=False, squat=False)   # once per frame
    commands = draw(state)                       # back-to-front draw list
    state.over, state.score, details(state)

Draw commands:
    ('bg', name, offset)                   tiling 320-wide strip scrolled left by offset units
    ('sprite', name, x, y, anchor)         anchor: 'bl' bottom-left, 'tl' top-left, 'bc' bottom-centre
    ('text', string, x, y, size, colour, align)   size 's'|'m'|'l', align 'l'|'c'|'r'
    ('bubble', string, x, y)               speech bubble whose tail points at x, y
state.sounds holds the sound names fired during the last update.
"""
import random
from dataclasses import dataclass, field

W, H = 320, 180
GROUND = 150.0          # y of the pavement the hare runs on
HARE_X = 70.0
HARE_HALF = 4.0         # forgiving half-width of the hare's hitbox
JUMP_V = 230.0          # take-off speed, units/s
GRAVITY = 780.0         # gives about 0.6 s in the air and a 34 unit peak
HANG_CLEAR = 26.0       # bottom edge of hanging things, above the ground
V0, V_STEP, V_MAX = 95.0, 13.0, 230.0
SEGMENT = 18.0          # seconds of obstacles between two stops
SPRINT_S = 3.5          # before every stop the street is clear: run on the spot to catch the tram
SPRINT_REACH = 55.0     # a full sprint pulls the tram this much closer
SPRINT_POINTS = 80      # and pays this much
SPRINT_FULL = 0.6       # share of the sprint at full pace that fills the bar
FIRST_SEGMENT = 14.0    # the first stop comes sooner, so everyone sees one
WARM_UP = 3             # this many first obstacles trip the hare but cost no carrot
FINAL_STOP = 4          # every stop with this number is a depot: the tram waits, pays, and sets off again.
                        # There is no last depot. The night ends when the carrots do
DEPOT_POINTS = 500
CARROT_POINTS = 100     # per carrot left at the depot
CHEER_GAP = 10.0        # seconds between two handfuls of talons thrown for a cheering crowd
LATE = 0.14             # seconds the hare may be in an obstacle before it trips: a camera sees
                        # a jump or a squat a moment after the body starts it
MIN_GAP = 1.5           # never less than this many seconds between obstacles
MAX_STUMBLES = 3
BOARD_DIST = 56.0       # tram this close at a stop: the hare hops on
TOKEN_ALT = 42.0        # a talons hangs this high above the pavement, just over the hare's ears
TOKEN_JUMP = 12.0       # the hare's feet must be at least this high to reach it
TOKEN_POINTS = 20
TOKENS_PER_CARROT = 5   # this many talons give a carrot back (or a bonus with all three left)
TOKEN_BONUS = 60

# name: (type, width, height, extra speed toward the player, tier)
# type 'g' sits on the ground and is jumped; 'h' hangs and is squatted under.
KINDS = {
    'pelke':     ('g', 36, 3, 0, 0),    # puddle
    'apmale':    ('g', 22, 13, 0, 0),    # heap of curb stones
    'kaste':     ('g', 20, 18, 0, 0),   # crate
    'izkartne':  ('h', 22, 0, 0, 0),    # low hanging sign
    'lidaka':    ('g', 39, 13, 0, 1),    # puddle with a pike looking out
    'soma':      ('g', 22, 19, 18, 1),  # chequered market bag walking on its own
    'vela':      ('h', 60, 0, 0, 1),    # washing line across the street: hold the squat
    'kaija':     ('h', 36, 0, 30, 2),   # gull with a sprat sandwich
    'alnis':     ('h', 52, 0, 8, 2),    # moose crossing: squat under its belly
}

T = {  # every on-screen string, Latvian
    'score': 'PUNKTI', 'record': 'REKORDS', 'best': 'TAVS REKORDS', 'stop': 'PIETURA',
    'jump': 'LEC!', 'squat': 'TUPIES!', 'hold': 'TURI!',
    'gone': 'TRAMVAJS AIZBRAUCA', 'boarded': 'TU ESI TRAMVAJĀ!', 'thrown': 'ZAĶIS! ĀRĀ!',
    'bonus': 'PRĒMIJA +250', 'tokens': 'TALONI', 'carrot': 'BURKĀNS ATPAKAĻ!',
    'full': 'PILNA KABATA +60', 'depot': 'DEPO! TU PAGUVI!', 'depot_bonus': 'PRĒMIJA',
    'c_depot': 'GALAPUNKTS. NU LABI, KĀP IEKŠĀ.', 'c_warm': 'IESILDIES, ZAĶI!',
    'r_depot': 'DEPO GODA PASAŽIERIS', 'c_crowd': 'PASAŽIERI MET TALONUS!',
    'crowd_hint': 'SKATĪTĀJI: ROKAS AUGŠĀ!', 'sprint': 'SKRIEN!', 'sprint_how': 'SKRIEN UZ VIETAS, NOĶER TRAMVAJU',
    'c_ticket': 'BIĻETI, LŪDZU!', 'c_faster': 'ĀTRĀK!', 'c_careful': 'UZMANĪGĀK!',
    'c_doors': 'UZMANĪBU, DURVIS AIZVERAS', 'c_never': 'NĀKAMĀ PIETURA: NEKAD',
    'c_almost': 'GANDRĪZ!', 'c_bye': 'ATĀ!',
    'r_walker': 'KĀJĀMGĀJĒJS', 'r_hare': 'ZAĶIS', 'r_fast': 'ĀTRAIS ZAĶIS', 'r_dodger': 'BEZBIĻETNIEKS',
}


@dataclass
class Obstacle:
    kind: str
    x: float
    hit: bool = False
    done: bool = False
    free: bool = False            # a warm-up obstacle: tripping on it costs no carrot
    touch: float = 0.0            # seconds the hare has been in it, low or standing


@dataclass
class State:
    rng: random.Random
    record: int = 0
    best: int = 0
    phase: str = 'run'            # run | stop | board | gone
    phase_t: float = 0.0
    t: float = 0.0
    seg_t: float = 0.0
    speed: float = V0
    scroll: float = 0.0
    metres: float = 0.0
    points: int = 0
    stops: int = 0
    boardings: int = 0
    stumbles: int = 0
    streak: int = 0
    best_streak: int = 0
    near: int = 0                 # clean dodges since the last stumble, pulls the tram closer
    alt: float = 0.0              # hare's feet above the ground
    vy: float = 0.0
    squatting: bool = False
    hurt_t: float = 0.0           # seconds of stumble left (no new hits)
    tram_d: float = 130.0         # distance from the hare to the tram's back end
    tram_pull: float = 0.0        # extra offset for the stop gag and the goodbye
    obstacles: list = field(default_factory=list)
    tokens: list = field(default_factory=list)    # [x, taken]: talons hanging at jump height
    taken: int = 0                # talons collected this round
    spawned: int = 0
    next_spawn: float = 2.5
    force_kind: str = ''
    decor: list = field(default_factory=list)     # [name, x, extra speed]
    granny_t: float = 12.0
    bubble: str = ''
    bubble_t: float = 0.0
    banner: str = ''
    banner_t: float = 0.0
    hint: str = ''
    sounds: list = field(default_factory=list)
    over: bool = False
    won: bool = False             # reached a depot
    depots: int = 0
    purse: int = 0                # talons saved toward the next carrot
    sprint_t: float = 0.0         # seconds into the sprint before a stop, 0 when not sprinting
    sprint: float = 0.0           # how full the sprint bar is, 0 to 1
    sprints: int = 0              # sprints run at least half full
    watchers: int = 0             # people standing behind the player (set by the adapter)
    cheer_cd: float = 4.0         # seconds until the crowd can earn the next talons
    cheers: int = 0
    depot_bonus: int = 0

    @property
    def score(self):
        return int(self.metres) + self.points


def start(seed=0, record=0, best=0):
    """seed is a number or a ready random.Random (the engine's ctx.rng)."""
    rng = seed if isinstance(seed, random.Random) else random.Random(seed)
    s = State(rng=rng, record=record, best=best)
    say(s, 'c_ticket', 2.5)
    return s


def details(s):
    return {'stops': s.stops, 'boarded': s.boardings, 'streak': s.best_streak, 'talons': s.taken,
            'depot': s.won, 'depots': s.depots, 'cheers': s.cheers, 'sprints': s.sprints}


def rank(s):
    """Key of the title shown on the result screen."""
    if s.won:
        return 'r_depot'
    if s.boardings:
        return 'r_dodger'
    return 'r_fast' if s.stops >= 3 else 'r_hare' if s.stops >= 2 else 'r_walker'


def say(s, key, dur=2.2):
    s.bubble, s.bubble_t = T[key], dur


def tram_target(s):
    return max(50.0, 130.0 + 40.0 * s.stumbles - 6.0 * s.near)


def _spawn(s):
    tier = min(2, (s.stops + 1) // 2)        # new kinds after the first stop and after the third
    if s.spawned == 0:
        kind = 'pelke'
    elif s.spawned == 1:
        kind = 'izkartne'
    elif s.force_kind:
        kind = s.force_kind
    else:
        pool = [k for k, v in KINDS.items() if v[4] <= tier]
        weights = [3 if KINDS[k][4] == tier else 1 for k in pool]
        kind = s.rng.choices(pool, weights)[0]
    s.force_kind = ''
    s.obstacles.append(Obstacle(kind, W + 12.0, free=s.spawned < WARM_UP))
    s.spawned += 1
    gap = max(MIN_GAP, 2.5 - 0.12 * s.stops) + s.rng.uniform(0.0, 0.8)
    if s.stops >= 2 and s.rng.random() < 0.25:      # combination: the opposite move straight after
        gap = MIN_GAP
        other = 'h' if KINDS[kind][0] == 'g' else 'g'
        s.force_kind = s.rng.choice([k for k, v in KINDS.items() if v[0] == other and v[4] <= tier])
    # a long obstacle takes time to pass, so the next one waits for it
    s.next_spawn = gap + KINDS[kind][1] / s.speed
    _spawn_tokens(s, kind, gap)


def _spawn_tokens(s, kind, gap):
    """Talons hang at jump height. One over a ground obstacle rewards a well-timed
    jump; a pair in a long empty stretch asks for a jump nobody forced."""
    typ, width, _, extra, _ = KINDS[kind]
    if s.spawned <= 2:
        return
    if typ == 'g' and extra == 0 and s.rng.random() < 0.5:
        s.tokens.append([W + 12.0 + width / 2, False])
    elif gap >= 2.3 and not s.force_kind and s.rng.random() < 0.45:
        mid = W + 12.0 + width + s.speed * gap * 0.5
        s.tokens.append([mid - 7, False])
        s.tokens.append([mid + 7, False])


def tokens_needed(s):
    """Talons for a carrot: five, and twice as many after every depot."""
    return TOKENS_PER_CARROT * 2 ** min(3, s.depots)


def _take_token(s, tok):
    tok[1] = True
    s.taken += 1
    s.points += TOKEN_POINTS
    s.sounds.append('talons')
    s.purse += 1
    if s.purse >= tokens_needed(s):
        s.purse = 0
        if s.stumbles > 0:
            s.stumbles -= 1
            s.banner, s.banner_t = T['carrot'], 2.0
        else:
            s.points += TOKEN_BONUS
            s.banner, s.banner_t = T['full'], 2.0
        s.sounds.append('burkans')


def _stumble(s, ob):
    ob.hit = True
    s.streak = s.near = 0
    s.hurt_t = 1.2
    s.sounds.append('klup')
    if ob.free:
        say(s, 'c_warm', 1.6)
        return
    s.stumbles += 1
    if s.stumbles >= MAX_STUMBLES:
        s.phase, s.phase_t = 'gone', 0.0
        s.obstacles = [o for o in s.obstacles if o.x < HARE_X + 40]
        s.banner, s.banner_t = T['gone'], 9.0
        say(s, 'c_bye', 2.0)
        s.sounds.append('zvans2')
    else:
        say(s, 'c_careful', 1.6)


def _clear(s, ob):
    ob.done = True
    s.streak += 1
    s.near = min(20, s.near + 1)
    s.best_streak = max(s.best_streak, s.streak)
    s.points += 10
    s.sounds.append('punkts')
    if s.streak in (6, 12, 18):
        say(s, 'c_faster', 1.6)


def _arrive_at_stop(s):
    s.stops += 1
    s.points += 100
    s.decor.append(['pietura', W + 20.0, 0.0])
    s.banner, s.banner_t = '%s %d' % (T['stop'], s.stops), 3.5
    if s.depots == 0:
        s.stumbles = max(0, s.stumbles - 1)    # a breather at every stop, one carrot back: until the first depot.
                                               # After it only talons bring a carrot back
    if s.stops % FINAL_STOP == 0:
        s.phase, s.won = 'depot', True
        s.depots += 1
        s.depot_bonus = DEPOT_POINTS + CARROT_POINTS * (MAX_STUMBLES - s.stumbles)
        s.points += s.depot_bonus
        s.banner, s.banner_t = T['depot'], 4.0
        say(s, 'c_depot', 3.5)
        s.sounds.append('durvis')
        s.sounds.append('depo')
    elif s.tram_d <= BOARD_DIST:
        s.phase = 'board'
        s.boardings += 1
        s.points += 250
        say(s, 'c_ticket', 2.2)
        s.sounds.append('durvis')
    else:
        s.phase = 'stop'
        say(s, 'c_doors', 2.2)
        s.sounds.append('durvis')
    s.phase_t = 0.0


def _leave_stop(s):
    if s.phase == 'board':                 # thrown off: the chase restarts
        s.near = 0
        s.tram_d = 60.0
    s.phase, s.phase_t = 'run', 0.0
    s.seg_t = 0.0
    s.sprint_t = s.sprint = 0.0
    s.tram_pull = 0.0
    s.speed = min(V_MAX, V0 + V_STEP * s.stops)
    s.next_spawn = 1.2
    s.sounds.append('zvans')


def cheer_ready(s):
    return s.phase == 'run' and s.cheer_cd <= 0 and not s.over and s.sprint_t <= 0


def cheer(s):
    """The crowd behind the player cheered: the passengers throw three talons out
    of the tram window, one jump's worth, where the street is clear."""
    if not cheer_ready(s):
        return False
    s.cheer_cd = CHEER_GAP
    s.cheers += 1
    x = max([W + 12.0] + [o.x + KINDS[o.kind][1] + 60.0 for o in s.obstacles])
    for i in range(3):
        s.tokens.append([x + i * 13.0, False])
    s.next_spawn = max(s.next_spawn, (x + 26.0 - W) / s.speed + 0.9)     # nothing lands on top of them
    say(s, 'c_crowd', 1.8)
    return True


def _riding(s):
    return (s.phase == 'board' and 0.6 < s.phase_t < 3.6) or (s.phase == 'depot' and s.phase_t > 1.0)


def segment(s):
    return FIRST_SEGMENT if s.stops == 0 else SEGMENT


def update(s, dt, jump=False, squat=False, pace=0.0):
    s.sounds = []
    if s.over:
        return
    s.t += dt
    s.phase_t += dt
    s.bubble_t = max(0.0, s.bubble_t - dt)
    s.banner_t = max(0.0, s.banner_t - dt)
    s.hurt_t = max(0.0, s.hurt_t - dt)
    s.cheer_cd = max(0.0, s.cheer_cd - dt)
    riding = _riding(s)

    # the hare
    on_ground = s.alt <= 0.0
    if jump and on_ground and not riding and s.phase != 'gone':
        s.vy = JUMP_V
        s.alt = 0.01
        s.sounds.append('lec')
    if s.alt > 0.0:
        s.vy -= GRAVITY * (3.0 if squat else 1.0) * dt     # squatting in the air drops you fast
        s.alt += s.vy * dt
        if s.alt <= 0.0:
            s.alt, s.vy = 0.0, 0.0
    s.squatting = squat and s.alt <= 0.0

    # the street
    v = s.speed * (0.45 if s.phase == 'gone' else 1.0)
    if s.phase == 'depot':
        v = s.speed * max(0.0, 1.0 - s.phase_t / 1.5)       # the street rolls to a halt
    s.scroll += v * dt
    if s.phase != 'gone':
        s.metres += v * dt / 10.0
    for d in s.decor:
        d[1] -= (v + d[2]) * dt
    s.decor = [d for d in s.decor if -80 < d[1] < W + 80]

    # obstacles
    s.hint = ''
    for ob in s.obstacles:
        typ, width, height, extra, _ = KINDS[ob.kind]
        ob.x -= (v + extra) * dt
        left, right = ob.x + 3, ob.x + width - 3
        overlap = left < HARE_X + HARE_HALF and right > HARE_X - HARE_HALF
        if overlap and not ob.hit and s.hurt_t <= 0 and not riding and s.phase != 'gone':
            # on the way up the hare is already getting clear, so that time does not count
            if (typ == 'g' and s.alt < height and s.vy <= 0) or (typ == 'h' and not s.squatting):
                ob.touch += dt
                if ob.touch > LATE:
                    _stumble(s, ob)
        if not ob.done and not ob.hit and right < HARE_X - HARE_HALF:
            _clear(s, ob)
        if s.spawned <= 4 and not ob.hit and not ob.done:
            ahead = left - HARE_X
            if typ == 'h' and overlap:
                s.hint = T['hold'] if width > 30 else T['squat']
            elif 0 < ahead < (v + extra) * 0.9:
                s.hint = T['jump'] if typ == 'g' else T['squat']
    s.obstacles = [o for o in s.obstacles if o.x > -80]
    for tok in s.tokens:
        tok[0] -= v * dt
        if (not tok[1] and abs(tok[0] - HARE_X) < HARE_HALF + 6 and not riding and s.phase != 'gone'
                and s.alt >= TOKEN_JUMP):
            _take_token(s, tok)
    s.tokens = [k for k in s.tokens if k[0] > -20 and not k[1]]

    # the tram
    target = tram_target(s) + s.tram_pull
    s.tram_d += (target - s.tram_d) * min(1.0, 2.5 * dt)

    if s.phase == 'run':
        s.seg_t += dt
        if s.seg_t < segment(s):
            s.next_spawn -= dt
            if s.next_spawn <= 0:
                _spawn(s)
        elif s.sprint_t > 0:                               # the sprint: run on the spot, the tram comes closer
            s.sprint_t += dt
            s.sprint = min(1.0, s.sprint + max(0.0, min(1.0, pace)) * dt / (SPRINT_S * SPRINT_FULL))
            s.tram_pull = -SPRINT_REACH * s.sprint
            if s.sprint_t >= SPRINT_S:
                s.points += int(SPRINT_POINTS * s.sprint)
                s.sprints += s.sprint >= 0.5
                s.tram_d = min(s.tram_d, tram_target(s) + s.tram_pull + 2.0)
                _arrive_at_stop(s)
        elif not s.obstacles and not s.tokens:
            s.sprint_t, s.sprint = dt, 0.0
            s.banner, s.banner_t = T['sprint'], SPRINT_S
            s.sounds.append('zvans')
        if s.stops >= 3:                                   # a granny overtakes, for no reason
            s.granny_t -= dt
            if s.granny_t <= 0:
                s.granny_t = s.rng.uniform(14, 24)
                s.decor.append(['vecmamina', -40.0, -(s.speed + 70.0)])
    elif s.phase == 'stop':
        # the tram slows, you almost reach it, the doors shut and it leaves
        if s.phase_t < 2.2:
            s.tram_pull = -28.0
        else:
            s.tram_pull = 0.0
            if s.bubble_t <= 0 and s.phase_t < 2.3:
                say(s, 'c_never' if s.stops % 2 else 'c_almost', 1.8)
        if s.phase_t > 4.2:
            _leave_stop(s)
    elif s.phase == 'board':
        if 2.2 < s.phase_t < 2.3 and s.bubble != T['thrown']:
            s.bubble, s.bubble_t = T['thrown'], 1.6
        if 3.6 <= s.phase_t and s.alt <= 0 and s.vy == 0 and s.phase_t - dt < 3.6:
            s.vy, s.alt = JUMP_V * 0.8, 0.01               # thrown out in an arc
            s.sounds.append('klup')
        if s.phase_t > 4.6:
            _leave_stop(s)
    elif s.phase == 'depot':
        s.tram_pull = -max(0.0, s.tram_d - 34.0)             # it waits, for once
        if s.phase_t > 4.2:
            s.tram_d = 60.0                                  # and is off again, faster than before
            _leave_stop(s)
    elif s.phase == 'gone':
        s.tram_pull += 160.0 * dt
        if s.phase_t > 3.0:
            s.over = True


def draw(s):
    c = [('bg', 'fons_tali', s.scroll * 0.15), ('bg', 'fons_majas', s.scroll * 0.5),
         ('bg', 'iela', s.scroll)]
    for name, x, _ in s.decor:
        if name == 'pietura':
            c.append(('sprite', name, x, GROUND - 4, 'bl'))
    tram_x = HARE_X + s.tram_d
    c.append(('sprite', 'tramvajs', tram_x, GROUND - 3, 'bl'))
    for name, x, _ in s.decor:
        if name != 'pietura':
            c.append(('sprite', name, x, GROUND + 2, 'bl'))

    riding = _riding(s)
    if not riding:
        if s.hurt_t > 0.7 or s.phase == 'gone':
            frame = 'zakis_klup'
        elif s.alt > 0:
            frame = 'zakis_lec'
        elif s.squatting:
            frame = 'zakis_tup'
        else:
            frame = 'zakis_skrien1' if int(s.t / 0.11) % 2 == 0 else 'zakis_skrien2'
        blink = 0 < s.hurt_t <= 0.7 and int(s.t / 0.08) % 2 == 0
        if not blink:
            c.append(('sprite', frame, HARE_X, GROUND + 4 - s.alt, 'bc'))

    for ob in s.obstacles:
        if KINDS[ob.kind][0] == 'g':
            c.append(('sprite', ob.kind, ob.x, GROUND + 5, 'bl'))
        else:
            c.append(('sprite', ob.kind, ob.x, 0, 'tl'))

    for x, _ in s.tokens:
        bob = 1.5 if int(s.t * 4 + x / 40) % 2 else 0.0
        c.append(('sprite', 'talons', x, GROUND - TOKEN_ALT + bob, 'bc'))

    if s.bubble_t > 0 and tram_x < W - 20:
        text = T['boarded'] if riding and s.phase_t < 1.2 else s.bubble
        c.append(('bubble', text, tram_x + 14, GROUND - 62))

    # heads-up display
    c.append(('text', '%s %05d' % (T['score'], s.score), 6, 5, 's', 'plaster', 'l'))
    top = max(s.record, s.score)
    c.append(('text', '%s %05d' % (T['record'], top), W - 6, 5, 's', 'amber', 'r'))
    if s.best:
        c.append(('text', '%s %05d' % (T['best'], max(s.best, s.score)), W - 6, 15, 's', 'concrete', 'r'))
    for i in range(MAX_STUMBLES - s.stumbles):
        c.append(('sprite', 'burkans', 6 + i * 11, 15, 'tl'))
    if s.phase not in ('depot', 'gone'):
        c.append(('text', '%s %d/%d' % (T['tokens'], s.purse, tokens_needed(s)),
                  6, 27, 's', 'amber', 'l'))
    if s.banner_t > 0:
        big = s.phase == 'gone'
        c.append(('text', s.banner, W / 2, 46 if big else 22, 'm',
                  'carmine' if big else 'amber', 'c'))
        if s.phase == 'board' and s.phase_t < 3.0:
            c.append(('text', T['bonus'], W / 2, 48, 's', 'plaster', 'c'))
        if s.phase == 'depot' and s.phase_t > 1.2:
            c.append(('text', '%s +%d' % (T['depot_bonus'], s.depot_bonus), W / 2, 48, 's', 'plaster', 'c'))
    if s.phase == 'run' and s.sprint_t > 0:
        c.append(('bar', W / 2 - 50, 44, 100, 7, s.sprint))
        c.append(('text', T['sprint_how'], W / 2, 55, 's', 'plaster', 'c'))
    if s.watchers and cheer_ready(s) and int(s.t * 2) % 4:
        c.append(('text', T['crowd_hint'], W / 2, 168, 's', 'plaster', 'c'))
    if s.hint:
        c.append(('text', s.hint, HARE_X + 4, 70, 'l', 'plaster', 'c'))
    return c
