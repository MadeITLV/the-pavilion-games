"""Pēdējais tramvajs as an engine plug-in. The rules live in rules.py; this file
only passes input in and turns the rules' draw list into engine calls."""
import pygame
from rbg import Game, Result
from . import rules

SOUNDS = {'lec': 'jump', 'klup': 'miss', 'punkts': 'blip',
          'zvans': 'zvans', 'zvans2': 'zvans2', 'durvis': 'durvis',
          'talons': 'coin', 'burkans': 'fanfare', 'depo': 'fanfare'}
TEXT_SCALE = {'s': 1, 'm': 2, 'l': 3}


class PedejaisTramvajs(Game):
    def start(self, ctx):
        self.ctx = ctx
        for key in rules.T:
            rules.T[key] = ctx.t('s.' + key)
        player = ctx.players[0] if ctx.players else None
        best = getattr(player, 'best', None) or 0
        self.s = rules.start(ctx.rng, record=ctx.record or 0, best=best)

    def update(self, dt, inp):
        s = self.s
        rules.update(s, dt, jump=bool(inp.fired('LEC')), squat=inp.held('TUPIES') > 0)
        for name in s.sounds:
            self.ctx.sound(SOUNDS[name])
        if s.over:
            return Result(s.score, detail=rules.details(s), title=rules.T[rules.rank(s)])
        return None

    def draw(self, g):
        s, ctx = self.s, self.ctx
        if s.hurt_t > 1.0:
            g.shake((-2, 2)[int(s.t * 30) % 2], 0)
        for cmd in rules.draw(s):
            kind = cmd[0]
            if kind == 'bg':
                img = ctx.image(cmd[1] + '.png')
                x = -int(cmd[2]) % rules.W
                g.lo.blit(img, (x - rules.W, 0))
                g.lo.blit(img, (x, 0))
            elif kind == 'sprite':
                _, name, x, y, anchor = cmd
                img = ctx.image(name + '.png')
                if anchor == 'bc':
                    g.sprite(img, x, y, anchor='midbottom')
                elif anchor == 'bl':
                    g.sprite(img, x, y - img.get_height() / 4, anchor='topleft')
                else:
                    g.sprite(img, x, y, anchor='topleft')
            elif kind == 'text':
                _, text, x, y, size, colour, align = cmd
                g.text(text, x, y, getattr(g.pal, colour), scale=TEXT_SCALE[size],
                       align={'l': 'left', 'c': 'center', 'r': 'right'}[align],
                       shadow=g.pal.balsam, layer='hd')
            elif kind == 'bubble':
                self._bubble(g, cmd[1], cmd[2], cmd[3])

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
