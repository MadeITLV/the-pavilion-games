"""Shared 90s Riga palette, the same colours as the cover images."""


def _mix(c, t, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, t))


class Palette:
    balsam = (30, 26, 28)
    daugava = (36, 54, 79)
    tram = (63, 111, 168)
    carmine = (158, 43, 53)
    brick = (200, 85, 61)
    amber = (226, 163, 58)
    verdigris = (95, 168, 143)
    concrete = (142, 140, 132)
    plaster = (239, 230, 207)
    white = (255, 255, 255)

    NAMES = ("balsam", "daugava", "tram", "carmine", "brick", "amber",
             "verdigris", "concrete", "plaster", "white")

    @staticmethod
    def lite(c, f=0.35):
        return _mix(c, (255, 250, 235), f)

    @staticmethod
    def dark(c, f=0.35):
        return _mix(c, (20, 14, 22), f)

    @staticmethod
    def mix(a, b, f=0.5):
        return _mix(a, b, f)


pal = Palette()
