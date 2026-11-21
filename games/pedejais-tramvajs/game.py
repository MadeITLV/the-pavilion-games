"""Pēdējais tramvajs as an engine plug-in. The rules live in rules.py; this file
only passes input in and turns the rules' draw list into engine calls.

Game feel (ctx.fx) is worked out here from how the state changes between two
ticks, so rules.py stays free of it: take-off, landing, squat, clean dodge,
near miss, stumble, the stop, the boarding and the tram leaving for good."""
import math
import os
import random

import pygame
from rbg import Game, Result
from rbg.juice import squash, ease_out_cubic
from . import rules
from .ambient import StreetLife
from .anim import Stretch, Blinker, Clocks, breathe, recoil, wobble, pop_in

SOUNDS = {'lec': 'jump', 'klup': 'miss', 'punkts': 'blip',
          'zvans': 'zvans', 'zvans2': 'zvans2', 'durvis': 'durvis',
          'talons': 'coin', 'burkans': 'fanfare', 'depo': 'fanfare'}
TEXT_SCALE = {'s': 1, 'm': 2, 'l': 3}
FEET = rules.GROUND + 4          # where the hare's feet touch the pavement
NEAR_ALT = 5.0                   # cleared a ground thing by less than this: a near miss
NEAR_SQUAT = 0.15                # ducked less than this many seconds before a hanging thing
JUMP_WAIT = 0.15                 # seconds a jump made just before landing is remembered
LAND_SECS = 0.35                 # landing squash
TAKEOFF_SECS = 0.12              # take-off stretch
W2 = rules.W / 2
AFTER_LAYER = {'fons_tali': 'after_far', 'fons_majas': 'after_houses', 'iela': 'after_street'}


class PedejaisTramvajs(Game):
    def start(self, ctx):
        self.ctx = ctx
        for key in rules.T:
            rules.T[key] = ctx.t('s.' + key)
        player = ctx.players[0] if ctx.players else None
        best = getattr(player, 'best', None) or 0
        self.s = rules.start(ctx.rng, record=ctx.record or 0, best=best)
        self.alt = 0.0
        self.phase = self.s.phase
        self.points = self.s.points
        self.squat_t = 9.0          # seconds the hare has been down (9 = long ago)
        self.land_t = 9.0
        self.jump_t = 9.0
        self.watch = {}             # id(obstacle) -> [min clearance, squat age at entry, near shown]
        self._squashed = {}
        self.jump_wait = 0.0             # seconds a jump made in the air is still remembered
        assets = os.path.join(os.path.dirname(__file__), 'assets')
        for name in sorted(os.listdir(assets)):       # load every picture now, not on its first frame
            if name.endswith('.png'):
                ctx.image(name)
        self.life = StreetLife(ctx)       # backdrop life, its own random stream
        # character animation: draw-time only, its own random stream
        self.arng = random.Random()
        self.st = Stretch()
        self.blink = Blinker(self.arng, every=(1.8, 4.2))
        self.clk = Clocks()
        self.at = 0.0
        self.toks = []                    # the talons lists seen last tick, to see which were taken
        self.tok_age = {}                 # id(talons) -> age, for the ones that appear on screen
        self.ghosts = []                  # taken talons flying off
        self.ob_hit = {}                  # id(obstacle) -> age since the hare hit it
        self.depot_paid = True

    def _tell_flow(self, hits=0, misses=0):
        """Tell the engine's dial how the player is doing. Three misses in a row
        and the engine shows the move again in a corner box."""
        flow = getattr(self.ctx, "flow", None)
        if flow is None:
            return
        for _ in range(hits):
            flow.hit()
        for _ in range(misses):
            flow.miss()

    def update(self, dt, inp):
        s = self.s
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        s.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            rules.cheer(s)
        if inp.fired('LEC'):                          # a jump a moment before landing still counts
            self.jump_wait = JUMP_WAIT
        rules.update(s, dt, jump=self.jump_wait > 0, squat=inp.held('TUPIES') > 0,
                     pace=inp.level('SKREJIENS'))
        self.jump_wait = 0.0 if 'lec' in s.sounds else max(0.0, self.jump_wait - dt)
        self._tell_flow(hits=s.sounds.count('punkts'), misses=s.sounds.count('klup'))
        self.life.tick(dt, s.scroll)
        for name in s.sounds:
            self.ctx.sound(SOUNDS[name], 0.6 if name == 'punkts' else 1.0)
        self.feel(dt)
        self.animate(dt)
        if s.over:
            return Result(s.score, detail=rules.details(s), title=rules.T[rules.rank(s)])
        return None

    # ------------------------------------------------------------------ game feel
    def feel(self, dt):
        s, ctx, fx, pal = self.s, self.ctx, self.ctx.fx, self.ctx.pal
        x = rules.HARE_X
        self.land_t += dt
        self.jump_t += dt
        # body moves
        if 'lec' in s.sounds and s.phase != 'board':
            self.jump_t = 0.0
            fx.dust(x, FEET, 6, width=8)
            ctx.sound('whoosh', 0.35)
        if self.alt > 0 and s.alt <= 0:
            self.land_t = 0.0
            fx.dust(x, FEET, 8, width=12)
            ctx.sound('step', 0.7)
        self.alt = s.alt
        if s.squatting:
            if self.squat_t >= 9.0:
                fx.dust(x, FEET, 4, width=10)
                ctx.sound('swish', 0.25, pitch=-7)
                self.squat_t = 0.0
            else:
                self.squat_t += dt
        else:
            self.squat_t = 9.0
        # obstacles: watch each one go past the hare
        half = rules.HARE_HALF
        alive = set()
        for ob in s.obstacles:
            alive.add(id(ob))
            typ, width, height, _, _ = rules.KINDS[ob.kind]
            w = self.watch.setdefault(id(ob), [99.0, None, False, False, False])
            left, right = ob.x + 3, ob.x + width - 3
            if left < x + half and right > x - half:
                if typ == 'g':
                    w[0] = min(w[0], s.alt - height)
                elif w[1] is None:
                    w[1] = self.squat_t
            if ob.hit and not w[3]:
                w[3] = True
                self.ob_hit[id(ob)] = [ob, 0.0]
                self.stumble(ob)
            if ob.done and not w[4]:
                w[4] = True
                cy = FEET - (height + 10 if typ == 'g' else 22)
                fx.sparks(x + 6, cy, pal.plaster, 6, 90)
                fx.ring(x, cy, 3, 14, pal.amber, 0.3)
                fx.pop('+10', x + 10, cy - 8, pal.amber)
                fx.bump('score')
                fx.combo(window=4.0)
                self.clk.start('dodge')
                ctx.combo_sound(s.streak, 0.5)
                near = (typ == 'g' and 0 <= w[0] < NEAR_ALT) or \
                       (typ == 'h' and w[1] is not None and w[1] < NEAR_SQUAT)
                if near and not w[2]:
                    w[2] = True
                    fx.pop('!', x + 2, FEET - 36, pal.carmine, scale=2, life=0.6, rise=10)
                    self.clk.start('near')
                    fx.ring(x, FEET - 14, 4, 22, pal.plaster, 0.25)
                    ctx.sound('tick', 0.8)
                if s.streak in (6, 12, 18):
                    fx.pop('x%d' % s.streak, x, FEET - 50, pal.amber, scale=2)
                    fx.ring(x, FEET - 14, 6, 34, pal.amber, 0.45, 2)
                    ctx.sound('chime', 0.6)
        self.watch = {k: v for k, v in self.watch.items() if k in alive}
        if s.points != self.points:
            if s.points - self.points >= 100:
                fx.bump('score')
            self.points = s.points
        # the tram
        if s.phase != self.phase:
            self.clk.start('phase_' + s.phase)
            tram_x = x + s.tram_d + 30
            if s.phase == 'stop':
                ctx.sound('bell', 0.6)
                fx.ring(tram_x, rules.GROUND - 30, 4, 30, pal.amber, 0.5, 2)
                fx.pop('+100', x, FEET - 40, pal.amber, scale=1.5)
            elif s.phase == 'board':
                fx.big(x + 20, rules.GROUND - 30, '+250')
                fx.confetti()
                ctx.sound('power', 0.8)
            elif s.phase == 'depot':
                self.depot_paid = False
                fx.big(tram_x - 10, rules.GROUND - 34)
                fx.confetti(n=70)
                fx.flash(pal.amber, 0.2, 80)
                if s.depots > 1:                          # the second, third... depot of the night
                    fx.pop(ctx.t('s.depot_n', n=s.depots), 58, 100, pal.plaster, scale=2, life=2.4, rise=6)
            elif s.phase == 'gone':
                fx.shake(0.6)
                fx.flash(pal.carmine, 0.35, 120)
                ctx.sound('lose', 0.8)
            elif s.phase == 'run' and self.phase == 'board':
                fx.dust(x, FEET, 10, width=16)
            elif s.phase == 'run' and self.phase == 'depot':   # off again, faster than before
                fx.dust(x, FEET, 12, width=18)
                fx.banner(rules.T['c_faster'], pal.carmine, scale=2.5, life=1.1, y=40)
                fx.bump('tokens')
                fx.shake(0.15)
                ctx.sound('whoosh', 0.7)
                ctx.sound('zvans', 0.6)
            self.phase = s.phase
        if s.phase == 'depot' and not self.depot_paid and s.phase_t > 1.2:
            self.depot_paid = True                        # the depot bonus lands
            fx.ring(W2, 52, 4, 46, pal.amber, 0.5, 2)
            fx.burst(W2, 52, pal.amber, 18, 90)
            fx.bump('depot')
            ctx.sound('coin', 0.8)
        if 'burkans' in s.sounds:                         # five talons: a carrot comes back
            i = rules.MAX_STUMBLES - s.stumbles - 1
            cx, cy = 10 + max(0, i) * 11, 19
            fx.ring(cx, cy, 2, 14, pal.amber, 0.4, 2)
            fx.burst(cx, cy, pal.amber, 12, 60)
            fx.bump('carrot')
            fx.bump('score')
        if s.phase == 'board' and 'klup' in s.sounds:      # thrown out of the tram door
            fx.shake(0.2)
            fx.burst(x, FEET - 20, pal.plaster, 8, 60)
            ctx.sound('boing', 0.6)

    def stumble(self, ob):
        fx, ctx, pal, x = self.ctx.fx, self.ctx, self.ctx.pal, rules.HARE_X
        self.clk.start('stumble')
        fx.break_combo()
        fx.bad(x, FEET - 14)
        fx.hitstop(0.07)
        fx.dust(x, FEET, 10, width=14)
        if ob.kind in ('pelke', 'lidaka'):
            fx.splash(x + 6, FEET)
            ctx.sound('splash', 0.7)
        if ob.kind == 'kaija':
            ctx.sound('quack', 0.7)
        ctx.sound('hurt', 0.8)

    # ------------------------------------------------------------------ animation
    def animate(self, dt):
        """Clocks for draw-time animation. Reads the state, never changes it."""
        s = self.s
        self.at += dt
        self.clk.tick(dt)
        self.blink.tick(dt)
        for tok in self.toks:
            if tok[1]:                                   # taken this tick: it flies off
                self.ghosts.append([tok[0], 0.0])
        self.toks = list(s.tokens)
        ages = {}
        for tok in s.tokens:
            ages[id(tok)] = self.tok_age.get(id(tok), -1.0 if tok[0] > rules.W else 0.0) + dt
        self.tok_age = ages
        for v in self.ob_hit.values():
            v[1] += dt
        self.ob_hit = {k: v for k, v in self.ob_hit.items() if v[1] < 1.0}
        self.ghosts = [[x, a + dt] for x, a in self.ghosts if a + dt < 0.45]

    # ------------------------------------------------------------------ drawing
    def hare(self, g, name, x, y):
        """The hare: stretched on take-off and on the way up, squashed on
        landing and when it ducks, leaning into a sprint, reeling on a stumble."""
        s, clk = self.s, self.clk
        img = self.ctx.image(name + '.png')
        sx = sy = 1.0
        ang = 0.0
        if self.land_t < LAND_SECS:
            sx, sy = squash(self.land_t / LAND_SECS, 0.25)
        elif self.jump_t < TAKEOFF_SECS:
            k = 1 - self.jump_t / TAKEOFF_SECS
            sx, sy = 1 - 0.12 * k, 1 + 0.15 * k
        elif s.alt > 0:                                  # stretched by the speed it moves at
            v = max(-1.0, min(1.0, s.vy / rules.JUMP_V))
            k = 0.1 * abs(v) if v > 0 else 0.05 * abs(v)
            sx, sy = 1 - k * 0.7, 1 + k
        elif name == 'zakis_tup' and self.squat_t < 0.25:
            sx, sy = recoil(self.squat_t, 0.25, 0.16)
        elif name.startswith('zakis_skrien'):
            if s.sprint_t > 0:
                ang = -6.0                               # leaning into the sprint
            da = clk.age('dodge')
            if da < 0.22:                                # cleared one: a proud little pump
                k = math.sin(da / 0.22 * math.pi)
                sx, sy = 1 - 0.05 * k, 1 + 0.07 * k
            na = clk.age('near')
            if na < 0.3:                                 # that was close: ears shoot up
                k = math.sin(na / 0.3 * math.pi)
                sx, sy = 1 - 0.07 * k, 1 + 0.12 * k
        if name == 'zakis_klup':
            ang = wobble(clk.age('stumble'), 0.7, 12, 20) if s.phase != 'gone' else -4 + math.sin(self.at * 3) * 3
        if sx == 1.0 and sy == 1.0 and not ang:
            g.sprite(img, x, y, anchor='midbottom')
            return
        self.st.draw(g, img, x, y, img.get_height() / 4, sx, sy, angle=ang)

    def tram(self, g, x, y):
        """The tram rocks a little on the rail joints; the passengers sway on
        their own, lurch when it brakes and bounce when the hare gets on; the
        conductor blinks and grins whenever the hare comes to grief."""
        s, clk, k = self.s, self.clk, g.scale
        img = self.ctx.image('tramvajs.png')
        moving = s.phase != 'depot'
        bounce = 0.5 * abs(math.sin(s.scroll * 0.09)) ** 8 if moving else 0.0
        top = y - img.get_height() / 4 - bounce
        g.sprite(img, x, top, anchor='topleft')
        brake = clk.age('phase_stop')
        lurch = 2.5 * math.sin(min(1.0, brake / 0.8) * math.pi) * (1 - min(1.0, brake / 1.6)) if brake < 1.6 else 0.0
        joy = clk.age('phase_board') < 1.5 or clk.age('phase_depot') < 2.5
        for i in range(1, 6):
            wx = 6 + 26 + i * 110
            win = pygame.Rect(round((x + (wx + 5) / 4) * k), round((top + 181 / 4) * k),
                              round(78 / 4 * k), round(82 / 4 * k))
            if win.right < 0 or win.left > g.hd.get_width():
                continue
            sway = math.sin(self.at * 2.1 + i * 1.7) * 0.7
            if joy:
                sway -= abs(math.sin(self.at * 9 + i)) * 2
            g.hd.set_clip(win)
            g.sprite(self.ctx.image('pasazieris%d.png' % (1 + (i * 2) % 3)), x + (wx + 20) / 4 + lurch,
                     top + 210 / 4 + sway, anchor='topleft')
            g.hd.set_clip(None)
        face = None
        if (clk.within('stumble', 1.0) or s.phase == 'gone'
                or (s.phase == 'board' and 2.2 < s.phase_t < 4.2)):
            face = 'konduktors_smaids'                   # gloating
        elif self.blink.shut:
            face = 'konduktors_mirkst'
        if face:
            g.sprite(self.ctx.image(face + '.png'), x + 40 / 4, top + 216 / 4, anchor='topleft')

    def obstacle(self, g, name, x, y, anchor):
        """Hanging things sway from their top and swing hard when hit; things on
        the ground shudder when hit; the bag waddles, the gull flaps, the moose plods."""
        img = self.ctx.image(name + '.png')
        hit = next((v[1] for v in self.ob_hit.values() if v[0].kind == name and abs(v[0].x - x) < 1), 99.0)
        w = img.get_width() / 4
        t = self.at
        if anchor == 'tl':                               # hangs from the top edge
            ang = math.sin(t * 2.2 + x * 0.05) * 1.5 + wobble(hit, 1.0, 12, 9)
            dy = 0.0
            if name == 'kaija':
                dy = math.sin(t * 7 + x * 0.1) * 1.5
            elif name == 'alnis':
                dy = abs(math.sin(t * 5)) * 1.5
                ang = math.sin(t * 5) * 1.5 + wobble(hit, 1.0, 8, 12)
            self.st.draw(g, img, x + w / 2, y + dy, img.get_height() / 4, anchor='midtop', angle=ang)
            return
        h = img.get_height() / 4
        ang, dy, sx, sy = wobble(hit, 0.5, 9, 30), 0.0, 1.0, 1.0
        if name == 'soma':                               # the bag that walks on its own
            ph = t * 10 + x * 0.1
            dy = -abs(math.sin(ph)) * 1.2
            ang += math.sin(ph) * 5
        elif name == 'lidaka':
            sy = 1 + math.sin(t * 4 + x) * 0.04
        if not ang and sy == 1.0 and not dy:
            g.sprite(img, x, y - h, anchor='topleft')
            return
        self.st.draw(g, img, x + w / 2, y + dy, h, sx, sy, angle=ang)

    def decor(self, g, name, x, y):
        img = self.ctx.image(name + '.png')
        h = img.get_height() / 4
        if name == 'vecmamina':                          # the overtaking granny trots
            ph = self.at * 11
            self.st.draw(g, img, x + img.get_width() / 8, y - abs(math.sin(ph)) * 1.5, h,
                         angle=math.sin(ph) * 3 - 4)
        else:
            g.sprite(img, x, y - h, anchor='topleft')

    def token(self, g, x, y, age):
        img = self.ctx.image('talons.png')
        if age < 0.3:                                    # thrown in by the crowd: pops in
            p = pop_in(age, 0.3)
            self.st.draw(g, img, x, y, img.get_height() / 4, p, p)
        else:
            g.sprite(img, x, y, anchor='midbottom')

    def draw(self, g):
        s, ctx = self.s, self.ctx
        score_label = rules.T['score'] + ' '
        tokens_label = rules.T['tokens'] + ' '
        depot_label = rules.T['depot_bonus'] + ' +'
        ghosts = True
        for cmd in rules.draw(s):
            kind = cmd[0]
            if kind == 'bg':
                img = ctx.image(cmd[1] + '.png')
                x = -int(cmd[2]) % rules.W
                g.lo.blit(img, (x - rules.W, 0))
                g.lo.blit(img, (x, 0))
                life = AFTER_LAYER.get(cmd[1])
                if life:
                    getattr(self.life, life)(g)
            elif kind == 'sprite':
                _, name, x, y, anchor = cmd
                if name.startswith('zakis'):
                    self.hare(g, name, x, y)
                    continue
                if name == 'tramvajs':
                    self.tram(g, x, y)
                    continue
                if name in rules.KINDS:
                    self.obstacle(g, name, x, y, anchor)
                    continue
                if name == 'vecmamina':
                    self.decor(g, name, x, y)
                    continue
                if name == 'talons':
                    tok = next((t for t in s.tokens if abs(t[0] - x) < 0.01), None)
                    self.token(g, x, y, self.tok_age.get(id(tok), 9.0) if tok else 9.0)
                    continue
                img = ctx.image(name + '.png')
                if anchor == 'bc':
                    g.sprite(img, x, y, anchor='midbottom')
                elif anchor == 'bl':
                    g.sprite(img, x, y - img.get_height() / 4, anchor='topleft')
                else:
                    g.sprite(img, x, y, anchor='topleft')
            elif kind == 'text':
                if ghosts:                               # above the world, under the HUD
                    self.draw_ghosts(g)
                    ghosts = False
                _, text, x, y, size, colour, align = cmd
                scale = TEXT_SCALE[size]
                if text.startswith(score_label):
                    scale = ctx.fx.bump_scale('score', scale, 0.5)
                elif text.startswith(tokens_label):
                    scale = ctx.fx.bump_scale('tokens', scale, 0.6, 0.4)
                elif text.startswith(depot_label):
                    scale = ctx.fx.bump_scale('depot', scale, 0.8, 0.35)
                g.text(text, x, y, getattr(g.pal, colour), scale=scale,
                       align={'l': 'left', 'c': 'center', 'r': 'right'}[align],
                       shadow=g.pal.balsam, layer='hd')
            elif kind == 'bubble':
                self.draw_ghosts(g)
                ghosts = False
                self._bubble(g, cmd[1], cmd[2], cmd[3])
            elif kind == 'bar':                          # the sprint bar
                _, x, y, w, h, fill = cmd
                k = g.scale
                pygame.draw.rect(g.hd, g.pal.balsam, pygame.Rect((x - 1) * k, (y - 1) * k, (w + 2) * k, (h + 2) * k))
                pygame.draw.rect(g.hd, g.pal.plaster if fill >= 1 else g.pal.amber,
                                 pygame.Rect(x * k, y * k, max(0, w * fill) * k, h * k))

    def draw_ghosts(self, g):
        img = self.ctx.image('talons.png')
        for gx, ga in self.ghosts:                       # taken talons spin up and fade
            f = ga / 0.45
            self.st.draw(g, img, gx, rules.GROUND - rules.TOKEN_ALT - 14 * ease_out_cubic(f),
                         img.get_height() / 4 * (1 + 0.6 * f), abs(math.cos(f * 9)) * 0.8 + 0.2, 1,
                         alpha=255 * (1 - f))

    def _bubble(self, g, text, tx, ty):
        """Speech bubble on the hd layer, kept on screen, tail pointing at (tx, ty)."""
        k = g.scale
        w = g.text_width(text) + 10
        h = 16
        x = max(4, min(rules.W - w - 4, tx - w / 2))
        y = ty - h - 8
        ink, paper = g.pal.balsam, g.pal.plaster
        tail = [((tx - 4) * k, (y + h - 1) * k), ((tx + 4) * k, (y + h - 1) * k), (tx * k, (ty) * k)]
        pygame.draw.rect(g.hd, ink, pygame.Rect((x - 1) * k, (y - 1) * k, (w + 2) * k, (h + 2) * k), border_radius=3 * k)
        pygame.draw.polygon(g.hd, ink, [(tail[0][0] - k, tail[0][1]), (tail[1][0] + k, tail[1][1]), (tail[2][0], tail[2][1] + 2 * k)])
        pygame.draw.rect(g.hd, paper, pygame.Rect(x * k, y * k, w * k, h * k), border_radius=2 * k)
        pygame.draw.polygon(g.hd, paper, tail)
        g.text(text, x + 5, y + 2, ink, layer='hd')
