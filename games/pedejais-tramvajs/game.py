"""Pēdējais tramvajs as an engine plug-in. The rules live in rules.py; this file
only passes input in and turns the rules' draw list into engine calls.

Game feel (ctx.fx) is worked out here from how the state changes between two
ticks, so rules.py stays free of it: take-off, landing, squat, clean dodge,
near miss, stumble, the stop, the boarding and the tram leaving for good."""
import pygame
from rbg import Game, Result
from rbg.juice import squash
from . import rules
from .ambient import StreetLife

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
        self.life = StreetLife(ctx)       # backdrop life, its own random stream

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
                self.stumble(ob)
            if ob.done and not w[4]:
                w[4] = True
                cy = FEET - (height + 10 if typ == 'g' else 22)
                fx.sparks(x + 6, cy, pal.plaster, 6, 90)
                fx.ring(x, cy, 3, 14, pal.amber, 0.3)
                fx.pop('+10', x + 10, cy - 8, pal.amber)
                fx.bump('score')
                fx.combo(window=4.0)
                ctx.combo_sound(s.streak, 0.5)
                near = (typ == 'g' and 0 <= w[0] < NEAR_ALT) or \
                       (typ == 'h' and w[1] is not None and w[1] < NEAR_SQUAT)
                if near and not w[2]:
                    w[2] = True
                    fx.pop('!', x + 2, FEET - 36, pal.carmine, scale=2, life=0.6, rise=10)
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
            tram_x = x + s.tram_d + 30
            if s.phase == 'stop':
                ctx.sound('bell', 0.6)
                fx.ring(tram_x, rules.GROUND - 30, 4, 30, pal.amber, 0.5, 2)
                fx.pop('+100', x, FEET - 40, pal.amber, scale=1.5)
            elif s.phase == 'board':
                fx.big(x + 20, rules.GROUND - 30, '+250')
                fx.confetti()
                ctx.sound('power', 0.8)
            elif s.phase == 'gone':
                fx.shake(0.6)
                fx.flash(pal.carmine, 0.35, 120)
                ctx.sound('lose', 0.8)
            elif s.phase == 'run' and self.phase == 'board':
                fx.dust(x, FEET, 10, width=16)
            self.phase = s.phase
        if s.phase == 'board' and 'klup' in s.sounds:      # thrown out of the tram door
            fx.shake(0.2)
            fx.burst(x, FEET - 20, pal.plaster, 8, 60)
            ctx.sound('boing', 0.6)

    def stumble(self, ob):
        fx, ctx, pal, x = self.ctx.fx, self.ctx, self.ctx.pal, rules.HARE_X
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

    # ------------------------------------------------------------------ drawing
    def hare(self, g, name, x, y):
        """The hare, stretched on take-off and squashed on landing."""
        img = self.ctx.image(name + '.png')
        if self.land_t < LAND_SECS:
            sx, sy = squash(self.land_t / LAND_SECS, 0.25)
        elif self.jump_t < TAKEOFF_SECS:
            k = 1 - self.jump_t / TAKEOFF_SECS
            sx, sy = 1 - 0.12 * k, 1 + 0.15 * k
        else:
            g.sprite(img, x, y, anchor='midbottom')
            return
        sx, sy = round(sx * 50) / 50, round(sy * 50) / 50
        key = (name, sx, sy)
        out = self._squashed.get(key)
        if out is None:
            w, h = img.get_size()
            out = pygame.transform.scale(img, (max(1, round(w * sx)), max(1, round(h * sy))))
            self._squashed[key] = out
        g.sprite(out, x, y, h=img.get_height() / 4 * sy, anchor='midbottom')

    def draw(self, g):
        s, ctx = self.s, self.ctx
        score_label = rules.T['score'] + ' '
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
                img = ctx.image(name + '.png')
                if anchor == 'bc':
                    g.sprite(img, x, y, anchor='midbottom')
                elif anchor == 'bl':
                    g.sprite(img, x, y - img.get_height() / 4, anchor='topleft')
                else:
                    g.sprite(img, x, y, anchor='topleft')
            elif kind == 'text':
                _, text, x, y, size, colour, align = cmd
                scale = TEXT_SCALE[size]
                if text.startswith(score_label):
                    scale = ctx.fx.bump_scale('score', scale, 0.5)
                g.text(text, x, y, getattr(g.pal, colour), scale=scale,
                       align={'l': 'left', 'c': 'center', 'r': 'right'}[align],
                       shadow=g.pal.balsam, layer='hd')
            elif kind == 'bubble':
                self._bubble(g, cmd[1], cmd[2], cmd[3])
            elif kind == 'bar':                          # the sprint bar
                _, x, y, w, h, fill = cmd
                k = g.scale
                pygame.draw.rect(g.hd, g.pal.balsam, pygame.Rect((x - 1) * k, (y - 1) * k, (w + 2) * k, (h + 2) * k))
                pygame.draw.rect(g.hd, g.pal.plaster if fill >= 1 else g.pal.amber,
                                 pygame.Rect(x * k, y * k, max(0, w * fill) * k, h * k))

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
