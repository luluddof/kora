"""LES TAMPONS : les formes peintes, faites de traits et de doigts (numpy), rangees dans un atlas.
Une case de l'atlas a trois voies : R le corps (feuille, pelage, vetement), G le charbon (traits), B le blanc d'argile.
La couleur du corps et du charbon se choisit a la pose (saison, peuple)."""
import numpy as np
from matieres import onde
G = 256                       # la case de l'atlas
_r = np.random.default_rng(5)
_B1 = np.tanh(onde(_r, 3, 10, 1.0, n=512) * .6); _B2 = np.tanh(onde(_r, 10, 60, .8, n=512) * .6)
_Y, _X = np.mgrid[0:G, 0:G].astype(np.float32) / G + .5 / G


def courbe(pts, n=10, ferme=False):
    """Une courbe douce par les points (Catmull-Rom). pts : (x, y) ou (x, y, largeur)."""
    p = np.asarray(pts, np.float32)
    if len(p) < 3 and not ferme:
        t = np.linspace(0, 1, n)[:, None]; return p[0] * (1 - t) + p[-1] * t
    q = np.vstack([p[-1], p, p[0], p[1]]) if ferme else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    if not ferme: out.append(p[-1:])
    return np.vstack(out)


class Toile:
    """Une petite toile a trois voies ; g : sa taille en pixels."""
    def __init__(self, seed=0, g=G, ratio=1.0):
        self.g = g; self.a = np.zeros((g, g, 3), np.float32); self.r = np.random.default_rng(seed)
        if g == G: self.X, self.Y = _X, _Y
        else: self.Y, self.X = np.mgrid[0:g, 0:g].astype(np.float32) / g + .5 / g
        self.ox, self.oy = self.r.integers(0, 512, 2)

    def _bruit(self, b):
        if self.g > 256:
            u = (np.arange(self.g) * (256 / self.g)); i = u.astype(int); f = (u - i).astype(np.float32); B = b[np.ix_((i + self.oy) % 512, (i + self.ox) % 512)]; Bx = b[np.ix_((i + self.oy) % 512, (i + 1 + self.ox) % 512)]; By = b[np.ix_((i + 1 + self.oy) % 512, (i + self.ox) % 512)]; Bb = b[np.ix_((i + 1 + self.oy) % 512, (i + 1 + self.ox) % 512)]
            return (B * (1 - f) + Bx * f) * (1 - f[:, None]) + (By * (1 - f) + Bb * f) * f[:, None]
        i = (np.arange(self.g) * 256 // self.g)
        return b[np.ix_((i + self.oy) % 512, (i + self.ox) % 512)]

    def pose(self, voie, cov, efface=True):
        """La couche `voie` recoit cov ; les voies d'avant s'effacent dessous (peint par-dessus)."""
        if efface:
            for k in range(3):
                if k != voie: self.a[..., k] *= 1 - cov
        self.a[..., voie] = np.maximum(self.a[..., voie], cov)

    def trait(self, voie, pts, w=None, dens=1.0, rug=.35, net=1.4, efface=True):
        """Un trait de pinceau ; pts (x, y) avec w, ou (x, y, w). w : demi-largeur en parts de la case."""
        p = np.asarray(pts, np.float32)
        if p.shape[1] == 2: p = np.hstack([p, np.full((len(p), 1), w, np.float32)])
        c = courbe(p); g = self.g; ww = float(p[:, 2].max()); m0 = ww * 2.2 + 3 / g
        x0, y0 = np.maximum(((c[:, :2].min(0) - m0) * g).astype(int), 0); x1, y1 = np.minimum(((c[:, :2].max(0) + m0) * g).astype(int) + 2, g)
        cov = np.zeros((g, g), np.float32)
        if x1 <= x0 or y1 <= y0: return cov
        X, Y = self.X[y0:y1, x0:x1], self.Y[y0:y1, x0:x1]; best = np.full(X.shape, 9.0, np.float32)
        for a, b in zip(c[:-1], c[1:]):
            v = b[:2] - a[:2]; l2 = float(v @ v) + 1e-9
            t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / l2, 0, 1)
            best = np.minimum(best, np.hypot(X - a[0] - t * v[0], Y - a[1] - t * v[1]) - (a[2] + (b[2] - a[2]) * t))
        d = best + rug * ww * .55 * self._bruit(_B1)[y0:y1, x0:x1] + rug * ww * .35 * self._bruit(_B2)[y0:y1, x0:x1]
        cov[y0:y1, x0:x1] = np.clip(.5 - d * g / net, 0, 1) * dens
        self.pose(voie, cov, efface); return cov

    def doigt(self, voie, x, y, r, al=1.0, ang=0.0, dens=1.0, rug=.22, efface=True):
        """Une touche de doigt : ovale, plus chargee au bord."""
        c, s = np.cos(ang), np.sin(ang); X, Y = self.X - x, self.Y - y
        u = (X * c + Y * s) / al; v = -X * s + Y * c
        d = np.hypot(u, v) / r + rug * .5 * self._bruit(_B1) + rug * .4 * self._bruit(_B2)
        cov = np.clip((1 - d) * r * self.g / 1.6 + .5, 0, 1) * (dens * (.74 + .26 * np.clip(d, 0, 1) ** 3))
        self.pose(voie, cov, efface); return cov

    def plein(self, voie, pts, dens=1.0, rug=.006, ferme=True, lisse=True, efface=True, n=10):
        """Une forme pleine (contour courbe). Rend sa couverture."""
        import pygame
        k = 4 if self.g <= 256 else 2
        c = courbe(pts, n, True) if lisse else np.asarray(pts, np.float32)
        s = pygame.Surface((self.g * k, self.g * k)); pygame.draw.polygon(s, (255, 255, 255), [(float(x) * self.g * k, float(y) * self.g * k) for x, y in c[:, :2]])
        m = pygame.surfarray.array3d(s)[..., 0].T.astype(np.float32).reshape(self.g, k, self.g, k).mean((1, 3)) / 255
        if rug:
            dx = (rug * self.g * (self._bruit(_B2) * .7 + self._bruit(_B1))).astype(int); I, J = np.mgrid[0:self.g, 0:self.g]
            m = m[np.clip(I + dx, 0, self.g - 1), np.clip(J + np.roll(dx, 40, 0), 0, self.g - 1)]
        self.pose(voie, m * dens, efface); return m


# --- les plantes : le geste de la grotte (doigts) et celui du village (pinceau) -----------------

def feuillu(seed, nu=False, neige=False):
    t = Toile(seed); r = t.r
    t.trait(1, [(.5, .95, .022), (.49, .75, .017), (.51, .55, .010)])
    for s in (-1, 1): t.trait(1, [(.5, .70, .012), (.5 + s * .10, .56, .009), (.5 + s * .17, .40, .006)])
    if nu:
        for s in (-1, 1):
            t.trait(1, [(.5 + s * .10, .56, .008), (.5 + s * .23, .47, .006), (.5 + s * .29, .34, .004)])
            t.trait(1, [(.51, .56, .009), (.5 + s * .05, .38, .007), (.5 + s * .08, .20, .004)])
            t.trait(1, [(.5 + s * .17, .42, .006), (.5 + s * .16, .30, .004), (.5 + s * .20, .20, .003)])
        if neige:
            for x, y in ((.30, .36), (.70, .36), (.5, .24), (.42, .46), (.60, .47)): t.doigt(2, x + r.normal() * .02, y, .045, 1.5, r.normal() * .3, .95)
        return t.a
    pos = [(.5, .20), (.32, .30), (.68, .29), (.5, .37), (.22, .45), (.78, .45), (.38, .50), (.62, .50)]
    for x, y in pos: t.doigt(0, x + r.normal() * .022, y + r.normal() * .022, r.uniform(.088, .112), r.uniform(1.0, 1.25), r.normal() * .5, r.uniform(.84, 1))
    if neige:
        for x, y in pos[:3]: t.doigt(2, x, y - .05, .06, 1.5, r.normal() * .3, .95)
    return t.a


def sapin(seed, neige=False):
    t = Toile(seed); r = t.r
    t.trait(1, [(.5, .97, .020), (.5, .55, .014), (.5, .08, .006)])
    n = 5
    for i in range(n):
        y = .18 + i * .145; l = .11 + i * .068
        for s in (-1, 1):
            t.trait(0, [(.5, y, .034), (.5 + s * l * .55, y + .07, .036), (.5 + s * l, y + .16 + r.normal() * .01, .014)], dens=r.uniform(.86, 1), efface=False)
            if neige: t.trait(2, [(.5 + s * .02, y - .02, .013), (.5 + s * l * .55, y + .035, .017), (.5 + s * l * .92, y + .115, .008)], dens=.95)
    return t.a


def acacia(seed, neige=False, maigre=False):
    t = Toile(seed); r = t.r; p = r.normal() * .03
    t.trait(1, [(.5, .95, .019), (.48 + p, .74, .014), (.5 + p, .56, .010)])
    t.trait(1, [(.49 + p, .66, .010), (.36, .50, .007), (.27, .43, .005)]); t.trait(1, [(.49 + p, .64, .010), (.62, .50, .007), (.74, .42, .005)])
    pos = [(.20, .42), (.35, .36), (.5, .325), (.66, .355), (.81, .41)]
    if not maigre: pos += [(.42, .45), (.60, .45)]
    for x, y in pos: t.doigt(0, x + r.normal() * .012, y + r.normal() * .012, r.uniform(.055, .068), r.uniform(1.65, 1.95), (x - .5) * .7, r.uniform(.86, 1))
    if neige:
        for x, y in pos[:5]: t.doigt(2, x, y - .035, .032, 2.4, (x - .5) * .7, .95)
    return t.a


def jungle(seed, neige=False):
    t = Toile(seed); r = t.r
    t.trait(1, [(.44, .97, .02), (.46, .70, .014), (.44, .5, .01)]); t.trait(1, [(.66, .97, .014), (.70, .62, .011), (.72, .32, .008)])
    for x, y in ((.24, .62), (.44, .66), (.30, .46), (.52, .50), (.17, .52), (.42, .34)): t.doigt(0, x + r.normal() * .02, y + r.normal() * .02, r.uniform(.10, .125), 1.2, r.normal(), r.uniform(.84, 1))
    for a in (-2.7, -2.15, -1.6, -1.0, -.45, .1):       # une palme
        c, s = np.cos(a), np.sin(a)
        t.trait(0, [(.72, .31, .012), (.72 + c * .13, .31 + s * .11, .022), (.72 + c * .22, .33 + s * .09 + .05, .007)], dens=.98)
    if neige:
        for x, y in ((.30, .40), (.42, .28), (.55, .45)): t.doigt(2, x, y, .05, 1.6, 0, .9)
    return t.a


def herbe(seed):
    t = Toile(seed); r = t.r
    for i in range(6):
        x = .5 + (i - 2.5) * .075; dx = (i - 2.5) * .085 + r.normal() * .02; h = r.uniform(.34, .56)
        t.trait(0, [(x, .90, .015), (x + dx * .4, .90 - h * .6, .012), (x + dx * 1.3, .90 - h, .003)], dens=r.uniform(.8, 1), efface=False)
    return t.a


def roseaux(seed):
    t = Toile(seed); r = t.r
    for i in range(5):
        x = .30 + i * .10 + r.normal() * .01; h = r.uniform(.45, .72)
        t.trait(1, [(x, .84, .010), (x + r.normal() * .02, .84 - h * .6, .008), (x + r.normal() * .04, .84 - h, .005)])
        if i % 2 == 0: t.trait(0, [(x, .84 - h * .78, .020), (x + .005, .84 - h * 1.02, .018)])
    for y, l in ((.86, .34), (.93, .24)): t.trait(1, [(.5 - l, y, .006), (.5, y + .012, .011), (.5 + l, y, .005)], dens=.85)
    return t.a


def fleur(seed):
    t = Toile(seed); r = t.r
    for i in range(5):
        a = i / 5 * 6.28; t.doigt(0, .5 + .14 * np.cos(a), .5 + .14 * np.sin(a), .10, 1.2, a)
    t.doigt(1, .5, .5, .06)
    return t.a


def colline(seed):
    t = Toile(seed); r = t.r; w = r.uniform(.36, .42); h = r.uniform(.24, .32)
    arc = [(.5 - w, .72, .010), (.5 - w * .62, .72 - h * .72, .022), (.5 - .02, .72 - h, .026), (.5 + w * .6, .72 - h * .66, .018), (.5 + w, .74, .007)]
    c = courbe(arc)
    t.plein(0, [(x, y) for x, y, _ in arc] + [(.5 + w * .5, .80), (.5 - w * .5, .80)], dens=.55)
    t.trait(1, arc, dens=.92)
    for i in range(4):
        x = .5 + w * (.10 + i * .19); y = .72 - h * (.80 - i * .16)
        t.trait(1, [(x, y + .03, .010), (x + .035, y + .12, .009), (x + .045, y + .19 - i * .02, .003)], dens=.62, efface=False)
    return t.a


def montagne(seed, haut=False):
    """Un pic : le trait de charbon, le flanc frotte a la main, la cime blanche."""
    t = Toile(seed); r = t.r
    px, py = .5 + r.normal() * .04, .13 + r.uniform(0, .04); g, d = .06 + r.uniform(0, .05), .94 - r.uniform(0, .05)
    crete_g = [(g, .88), (g + .12, .66), (g + .20, .60), (px - .13, .36), (px - .05, .27), (px, py)]
    crete_d = [(px, py), (px + .07, .30), (px + .14, .36), (px + .22, .56), (d - .12, .68), (d, .88)]
    corps = np.vstack([courbe(crete_g, 8), courbe(crete_d, 8), [(.6, .90), (.4, .90)]])
    t.plein(0, corps, dens=.80, lisse=False)
    arete = [(px, py), (px + .03, .32), (px - .03, .46), (px + .05, .62), (px - .02, .88)]
    ombre = np.vstack([courbe(arete, 8), [(d - .10, .90)], courbe(crete_d, 8)[::-1]])
    m = t.plein(1, ombre, dens=.60, lisse=False, efface=False)
    n = np.clip(.62 + .55 * t._bruit(_B2) - (t.Y - .35) * .9, .12, 1); t.a[..., 1] = np.where(m > 0, t.a[..., 1] * n, t.a[..., 1])
    if haut:
        t.plein(2, np.vstack([[(px, py)], [(px + .07, .30), (px + .115, .345), (px + .06, .37), (px + .03, .45), (px - .02, .37), (px - .07, .43), (px - .12, .35), (px - .05, .27)]]), dens=1, lisse=False)
    t.trait(1, [(x, y, .012 + .016 * i / 5) for i, (x, y) in enumerate(crete_g)], dens=.95); t.trait(1, [(x, y, .030 - .020 * i / 5) for i, (x, y) in enumerate(crete_d)], dens=.95)
    for i in range(3):
        x = px - .10 - i * .075; y = .46 + i * .11
        t.trait(1, [(x, y, .008), (x + .02, y + .10, .009), (x - .005, y + .20, .003)], dens=.6, efface=False)
    return t.a


def dune(seed):
    t = Toile(seed)
    t.trait(0, [(.08, .62, .006), (.35, .44, .018), (.62, .50, .020), (.92, .64, .006)], dens=.9); t.trait(0, [(.26, .74, .004), (.50, .64, .012), (.80, .74, .004)], dens=.7)
    return t.a


def vague(seed):
    """Le signe de l'eau : un trait qui ondule (la grotte)."""
    t = Toile(seed); r = t.r
    for k, (y, l) in enumerate(((.42, .40), (.58, .28))):
        n = 5; t.trait(2, [(.5 - l + 2 * l * i / (n - 1), y + (.035 if i % 2 else -.035), .013 if 0 < i < n - 1 else .004) for i in range(n)], dens=.95)
    return t.a


def chevrons(seed):
    """Le signe de l'eau au village : le zigzag."""
    t = Toile(seed)
    for y in (.40, .56):
        n = 9; p = [(.10 + .80 * i / (n - 1), y + (.055 if i % 2 else -.055)) for i in range(n)]
        for a, b in zip(p[:-1], p[1:]): t.trait(2, [(*a, .014), (*b, .014)], dens=1, rug=.2)
    return t.a


def point(seed):
    t = Toile(seed); t.doigt(0, .5, .5, .30, 1.12, t.r.uniform(0, 3), 1.0, .20); return t.a


def dents(seed):
    """Le motif de frontiere du village : une bande et une rangee de triangles (vers l'interieur : le haut)."""
    t = Toile(seed)
    t.plein(0, [(-.02, .60), (1.02, .60), (1.02, .76), (-.02, .76)], lisse=False, rug=.004)
    t.plein(0, [(.08, .60), (.5, .18), (.92, .60)], lisse=False, rug=.004, efface=False)
    return t.a


# --- les betes : un corps d'ocre, un contour de charbon qui respire ------------------------------
# des contours dessines a la main, dans une boite 100 x 70 (y vers le bas), la bete regarde a gauche

BETES = {
    "bison": dict(
        corps=[(10, 33), (13, 27), (18, 23), (24, 16), (33, 9), (42, 7), (51, 11), (60, 17), (70, 19), (80, 20), (88, 24), (92, 31), (91, 40), (86, 46), (78, 46), (68, 45), (58, 47), (48, 50), (38, 53), (30, 53), (24, 52), (19, 53), (15, 50), (12, 45), (8, 41)],
        pattes=[[(84, 40, 5), (85, 49, 3), (82, 56, 1.8), (84, 64, 1.7), (82, 66, 1.8)], [(77, 42, 4), (75, 50, 2.3), (71, 56, 1.6), (72, 64, 1.5), (70, 66, 1.6)], [(42, 48, 4.4), (43, 55, 2.4), (41, 60, 1.7), (42, 65, 1.5), (40, 66.5, 1.6)], [(33, 48, 4), (31, 56, 2.2), (32, 61, 1.5), (31, 65, 1.4), (29, 66.5, 1.5)]],
        traits=[[(18, 23, .9), (15, 18, 1.0), (17, 13, .7), (20, 11, .3)], [(22, 21, .9), (22, 16, .9), (25, 12, .6), (28, 11, .3)], [(91, 28, .8), (96, 34, .8), (95, 42, .7), (96, 48, 1.4)], [(16, 50, 2.0), (17, 57, 1.4), (19, 61, .5)], [(24, 17, 1.6), (31, 22, 1.3), (34, 31, 1.0), (33, 42, .6)]],
        oeil=(15, 33), ombre=[(24, 16), (33, 9), (42, 7), (47, 12), (44, 26), (38, 42), (32, 52), (22, 53), (15, 50), (11, 42), (13, 30)]),
    "cheval": dict(
        corps=[(5, 32), (7, 28), (12, 23), (16, 18), (20, 14), (26, 13), (33, 17), (41, 21), (50, 23), (60, 22), (70, 19), (79, 21), (85, 27), (86, 35), (83, 42), (77, 45), (69, 46), (58, 50), (47, 50), (38, 48), (31, 44), (26, 36), (23, 29), (18, 28), (13, 32), (8, 35)],
        pattes=[[(80, 38, 5), (82, 47, 2.6), (79, 53, 1.7), (81, 61, 1.3), (79, 64, 1.7)], [(74, 40, 4), (71, 49, 2.2), (68, 54, 1.5), (68, 61, 1.2), (66, 63.5, 1.6)], [(39, 43, 4), (40, 52, 2.1), (38, 57, 1.4), (39, 62, 1.2), (37, 64, 1.6)], [(33, 41, 3.6), (29, 50, 2.0), (25, 53, 1.4), (25, 59, 1.1), (23, 61, 1.5)]],
        traits=[[(16, 19, 1.2), (19, 10, .9), (22, 14, 1.0)], [(20, 13, 1.8), (27, 11, 2.6), (34, 15, 2.6), (41, 20, 1.4)], [(84, 25, 1.4), (91, 32, 1.8), (91, 42, 1.6), (90, 50, .6)]],
        oeil=(13, 25), ombre=[(16, 17), (26, 12), (34, 16), (42, 21), (38, 27), (28, 24), (20, 22)]),
    "cerf": dict(
        corps=[(13, 27), (15, 23), (20, 21), (25, 22), (29, 27), (34, 33), (42, 34), (54, 33), (66, 32), (76, 33), (81, 38), (81, 45), (75, 49), (64, 49), (52, 51), (42, 51), (34, 48), (28, 41), (24, 32), (20, 30), (15, 30)],
        pattes=[[(77, 43, 4), (79, 52, 2.0), (76, 58, 1.2), (78, 66, .9), (76, 69, 1.2)], [(71, 45, 3.4), (69, 53, 1.7), (65, 58, 1.1), (65, 66, .8), (63, 68.5, 1.1)], [(42, 47, 3.4), (43, 55, 1.6), (41, 60, 1.1), (42, 67, .8), (40, 69, 1.1)], [(37, 46, 3), (33, 54, 1.6), (29, 57, 1.1), (29, 64, .8), (27, 66, 1.1)]],
        traits=[[(21, 21, 1.1), (18, 13, 1.0), (22, 6, .8), (29, 2, .5)], [(24, 21, 1.1), (27, 14, 1.0), (34, 8, .8), (43, 6, .5)], [(18.5, 14, .7), (13, 11, .6), (10, 6, .3)], [(20, 9, .6), (15, 5, .5), (14, 1, .3)], [(27, 14, .7), (28, 8, .5), (32, 3, .3)], [(33, 9, .6), (36, 4, .5), (40, 1, .3)], [(25, 22, 1.0), (29, 19, 1.1), (31, 21, .5)], [(81, 36, 1.2), (84, 39, 1.0), (84, 43, .4)]],
        oeil=(18.5, 24.5), ombre=[(24, 22), (29, 27), (35, 33), (33, 44), (28, 40), (24, 31)]),
    "mammouth": dict(
        corps=[(17, 33), (16, 24), (20, 15), (26, 9), (32, 8), (36, 13), (42, 12), (50, 7), (59, 8), (70, 14), (80, 23), (86, 33), (87, 44), (83, 53), (74, 55), (64, 53), (54, 54), (44, 56), (35, 54), (29, 47), (24, 43), (20, 40)],
        pattes=[[(80, 44, 6), (80, 56, 4.4), (79, 65, 3.8), (79, 68, 4.0)], [(70, 46, 5.4), (68, 57, 4.0), (67, 65, 3.6), (67, 67.5, 3.8)], [(44, 47, 6), (44, 57, 4.4), (43, 65, 3.8), (43, 68, 4.0)], [(36, 46, 5.2), (34, 57, 4.0), (33, 65, 3.5), (33, 67.5, 3.7)]],
        traits=[[(18, 30, 3.0), (14, 40, 2.4), (12, 50, 1.9), (14, 58, 1.5), (18, 61, .9)], [(86, 32, 1.0), (91, 40, .9), (90, 48, .6)], [(30, 18, 1.0), (35, 22, 1.4), (33, 31, 1.2), (28, 30, .6)]],
        defense=[(20, 38, 1.7), (15, 49, 1.6), (10, 55, 1.4), (4, 54, 1.0), (2, 48, .4)],
        oeil=(22, 27), ombre=[(26, 9), (33, 9), (37, 14), (50, 8), (60, 9), (52, 24), (42, 40), (36, 54), (28, 46), (30, 26)]),
    "auroch": dict(
        corps=[(3, 36), (4, 31), (9, 25), (14, 20), (18, 17), (26, 14), (36, 9), (45, 11), (56, 15), (67, 15), (78, 13), (87, 17), (92, 24), (91, 34), (87, 42), (77, 43), (66, 44), (55, 47), (45, 49), (35, 50), (28, 45), (24, 37), (19, 34), (13, 37), (8, 40), (4, 39)],
        pattes=[[(84, 36, 6), (87, 46, 3.0), (83, 54, 1.8), (85, 62, 1.5), (83, 65, 2.0)], [(77, 38, 4.4), (75, 48, 2.6), (71, 55, 1.6), (72, 62, 1.4), (70, 65, 1.9)], [(41, 44, 5), (42, 53, 2.6), (40, 59, 1.7), (41, 64, 1.5), (39, 66.5, 2.0)], [(34, 43, 4.4), (28, 52, 2.4), (23, 56, 1.6), (23, 62, 1.4), (21, 64.5, 1.9)]],
        traits=[[(15, 19, 1.5), (10, 14, 1.4), (3, 13, 1.1), (-1, 7, .8), (2, 1, .3)], [(18, 17, 1.5), (17, 10, 1.4), (12, 5, 1.1), (13, -1, .8), (18, -5, .3)], [(20, 18, 1.2), (26, 20, 1.2), (29, 24, .4)], [(91, 21, .9), (96, 30, .9), (96, 42, .8), (97, 50, 1.7)]],
        oeil=(12, 26), ombre=[(14, 20), (26, 14), (36, 9), (41, 18), (35, 32), (29, 43), (24, 36), (12, 37), (5, 33)]),
}


def gravure(nom, seed=0, g=1024):
    """La bete gravee, grande : un seul contour qui respire, le poitrail frotte, des hachures. Une voie 0..1."""
    import matieres
    b = BETES[nom]; t = Toile(seed, g); f = lambda q: [((x * .86 + 7) / 100, (y * .86 + 24) / 100, *([z[0] * .86 / 100] if z else [])) for x, y, *z in q]
    def masque(ids, corps):
        k = Toile(seed, g)
        for i in ids: k.trait(0, f(b["pattes"][i]), rug=.10, efface=False)
        if corps: k.plein(0, f(b["corps"]), rug=.0015)
        return k.a[..., 0]
    pres, loin = masque((0, 2), True), masque((1, 3), False)
    def bord(m, w):
        d = matieres.lisse(m, w); return np.clip(1 - np.abs(d - .5) * 3.0, 0, 1) ** 1.3
    vie = .55 + .45 * np.clip(t._bruit(_B1) * 1.2 + .5, 0, 1)
    c = bord(pres, 5.0 * g / 1024) * vie; c = np.maximum(c, bord(loin, 3.6 * g / 1024) * (pres < .4) * .75 * vie)
    for i, p in enumerate(b["traits"]): t.trait(1, [(x, y, z * .8) for x, y, z in f(p)], rug=.25, efface=False)
    if "defense" in b: t.trait(1, f(b["defense"]), rug=.1, efface=False)
    x, y = f([b["oeil"]])[0]; t.doigt(1, x, y, .008, efface=False)
    tr = t.a[..., 1] * (.6 + .4 * vie)
    o = Toile(seed, g); om = o.plein(0, f(b["ombre"]), rug=.012); om = matieres.lisse(om, 9) * pres * np.clip(.45 + .8 * t._bruit(_B2), 0, 1) * .42
    h = Toile(seed + 1, g); r = h.r; cx = np.array(f(b["corps"]))
    bas = cx[cx[:, 1] > np.median(cx[:, 1])]
    for x, y in bas[::1]:
        for k in range(5): u = x + r.uniform(-.035, .035); h.trait(0, [(u, y - .008, .0016), (u + .012, y - .03 - r.uniform(0, .045), .0006)], efface=False)
    return np.clip(np.maximum.reduce([c, tr, om, h.a[..., 0] * pres * .7]), 0, 1)


def bete(nom, seed=0, g=G, seul_trait=False, fin=1.0):
    """Une bete dans une case (la boite 100 x 70 occupe toute la largeur, posee en bas)."""
    b = BETES[nom]; t = Toile(seed, g)
    f = lambda q: [((x * .92 + 4) / 100, (y * .92 + 26) / 100, *([z[0] / 100] if z else [])) for x, y, *z in q]
    if not seul_trait:
        for i, p in enumerate(b["pattes"]): t.trait(0, f(p), dens=1 if i % 2 == 0 else .82, rug=.12, efface=False)
        t.plein(0, f(b["corps"]), rug=.004)
        m = t.plein(1, f(b["ombre"]), dens=.85, efface=False, rug=.02); t.a[..., 1] *= np.where(m > 0, np.clip(.62 + .5 * t._bruit(_B2), 0, 1), 1)
        # le ventre clair, reserve
    c = f(b["corps"]); w = [.55 + .55 * abs(np.sin(i * .9 + seed)) for i in range(len(c))]
    k = fin * (1.0 if not seul_trait else 1.0)
    t.trait(1, [(*q[:2], .010 * k * v) for q, v in zip(c + c[:1], w + w[:1])], dens=.95, efface=not seul_trait)
    for p in b["pattes"]:
        q = f(p)
        if seul_trait:
            for s in (-1, 1): t.trait(1, [(x + s * z * .9, y, .0055 * k) for x, y, z in q], dens=.9, efface=False)
        else: t.trait(1, [(x + .7 * z, y, .0045 * k) for x, y, z in q[1:]], dens=.9)
    for p in b["traits"]: t.trait(1, [(x, y, z * (1 if not seul_trait else .8 * k)) for x, y, z in f(p)], rug=.2, efface=not seul_trait)
    if "defense" in b: t.trait(2 if not seul_trait else 1, f(b["defense"]), rug=.1, efface=not seul_trait)
    x, y = f([b["oeil"]])[0]
    t.doigt(2 if not seul_trait else 1, x, y, .013 * k)
    return t.a


# --- les gens : elances, en marche, comme dans les abris du Levant ------------------------------

def homme(t, x, y, h, sens=1, arme="lance", voie=0, coiffe=0, pas=1.0, gros=1.0):
    """Une silhouette : (x, y) les pieds, h la taille (parts de la case), sens 1 a droite."""
    P = lambda q: [(x + sens * a * h, y - b * h, c * h * gros) for a, b, c in q]
    hanche = (0, .47)
    t.trait(voie, P([(0, .47, .050), (.10 * pas, .27, .050), (.19 * pas, .13, .030), (.27 * pas, .01, .020), (.33 * pas, .0, .014)]), rug=.1, efface=False)
    t.trait(voie, P([(0, .47, .050), (-.03, .27, .046), (-.17 * pas, .14, .030), (-.25 * pas, .02, .019), (-.20 * pas, .0, .014)]), rug=.1, efface=False)
    t.plein(voie, [(a, b) for a, b, _ in P([(-.055, .45, 0), (.06, .45, 0), (.05, .58, 0), (.13, .76, 0), (.02, .80, 0), (-.10, .75, 0), (-.045, .58, 0)])], rug=.002, efface=False)
    t.doigt(voie, *P([(.035, .905, 0)])[0][:2], .072 * h * gros, 1.12, -1.3, rug=.08, efface=False)
    t.trait(voie, P([(.02, .78, .030), (.03, .86, .028)]), rug=.05, efface=False)
    if arme == "lance":
        t.trait(voie, P([(.10, .74, .030), (.20, .60, .024), (.31, .68, .020)]), rug=.1, efface=False); t.trait(voie, P([(-.09, .73, .028), (-.17, .58, .022), (-.07, .47, .018)]), rug=.1, efface=False)
        t.trait(1, P([(.22, .16, .011), (.33, .72, .012), (.41, 1.16, .010)]), rug=.1, efface=False); t.trait(1, P([(.405, 1.13, .026), (.435, 1.28, .003)]), rug=.05, efface=False)
    elif arme == "arc":
        t.trait(voie, P([(.10, .74, .030), (.24, .73, .022), (.38, .74, .018)]), rug=.1, efface=False); t.trait(voie, P([(-.09, .74, .028), (-.17, .70, .022), (.02, .72, .018)]), rug=.1, efface=False)
        t.trait(1, P([(.28, 1.08, .010), (.42, .92, .013), (.44, .74, .015), (.41, .56, .013), (.27, .40, .010)]), rug=.1, efface=False); t.trait(1, P([(.0, .74, .007), (.58, .75, .009)]), rug=.05, efface=False)
    elif arme == "panier":
        t.trait(voie, P([(.10, .74, .030), (.21, .62, .022), (.24, .50, .018)]), rug=.1, efface=False); t.trait(voie, P([(-.09, .73, .028), (-.14, .60, .022), (-.05, .50, .018)]), rug=.1, efface=False)
        t.plein(1, [(a, b) for a, b, _ in P([(.15, .50, 0), (.35, .50, 0), (.31, .33, 0), (.19, .33, 0)])], rug=.002, efface=False)
    elif arme == "bras":       # les bras leves
        for s in (-1, 1): t.trait(voie, P([(s * .09, .75, .030), (s * .22, .82, .022), (s * .24, 1.02, .016)]), rug=.1, efface=False)
    if coiffe:
        for a in (-.5, 0, .5): t.trait(1, P([(.03, .96, .012), (.03 + a * .10 - .03, 1.08, .014), (.03 + a * .20 - .06, 1.19, .004)]), rug=.1, efface=False)


MAIN = dict(paume=[(.36, .58), (.35, .72), (.40, .85), (.50, .90), (.60, .87), (.66, .75), (.665, .60), (.60, .54), (.50, .52), (.42, .53)],
            doigts=[[(.41, .60, .048), (.365, .42, .042), (.335, .24, .034)], [(.485, .58, .050), (.47, .36, .044), (.462, .15, .035)], [(.56, .58, .050), (.575, .37, .043), (.59, .18, .034)], [(.625, .62, .044), (.67, .45, .037), (.71, .30, .029)], [(.40, .77, .056), (.28, .68, .047), (.17, .56, .036)]])


def main(seed=0, voie=0, g=G):
    """La forme d'une main ouverte (pour la reserver dans un souffle de pigment)."""
    t = Toile(seed, g); t.plein(voie, MAIN["paume"], rug=.004)
    for d in MAIN["doigts"]: t.trait(voie, d, rug=.10, efface=False)
    return t.a


def hutte(t, x, y, w, toit=.62, porte=True, seed=0, mur=True, voie_toit=0):
    """Une hutte ronde : le toit de chaume (corps), le mur clair, la porte noire. (x, y) : le milieu du sol."""
    h = w * toit
    if mur:
        t.plein(2, [(x - w * .40, y - h * .46), (x + w * .40, y - h * .46), (x + w * .38, y), (x, y + w * .03), (x - w * .38, y)], rug=.002, lisse=False)
    t.plein(voie_toit, [(x, y - h * 1.36), (x + w * .20, y - h * .98), (x + w * .56, y - h * .36), (x + w * .28, y - h * .30), (x, y - h * .27), (x - w * .28, y - h * .30), (x - w * .56, y - h * .36), (x - w * .20, y - h * .98)], rug=.003)
    for a in (-.62, -.3, .02, .34, .64): t.trait(1, [(x + a * w * .10, y - h * 1.22, .0045), (x + a * w * .52, y - h * .72, .005), (x + a * w * .84, y - h * .36, .004)], dens=.75, efface=False)
    t.trait(1, [(x - w * .57, y - h * .345, .007), (x, y - h * .25, .008), (x + w * .57, y - h * .345, .007)], dens=.95)
    if mur:
        for s in (-1, 1): t.trait(1, [(x + s * w * .40, y - h * .34, .006), (x + s * w * .385, y, .006)])
    if porte: t.plein(1, [(x - w * .085, y + .004), (x - w * .085, y - h * .22), (x, y - h * .30), (x + w * .085, y - h * .22), (x + w * .085, y + .004)], rug=.002, lisse=False)


def maison(t, x, y, w, h=None, porte=True):
    """Une maison de terre a toit plat (Catal Hoyuk) : mur blanc, bande peinte, poutres."""
    h = h or w * .62
    t.plein(2, [(x - w / 2, y - h), (x + w / 2, y - h), (x + w / 2, y), (x - w / 2, y)], rug=.003, lisse=False)
    t.plein(0, [(x - w / 2, y - h * .42), (x + w / 2, y - h * .42), (x + w / 2, y - h * .20), (x - w / 2, y - h * .20)], rug=.003, lisse=False)
    for q in ([(x - w * .53, y - h), (x + w * .53, y - h)], [(x - w / 2, y), (x - w / 2, y - h)], [(x + w / 2, y), (x + w / 2, y - h)], [(x - w * .5, y), (x + w * .5, y)]):
        t.trait(1, [(*q[0], .0075), (*q[1], .0075)], rug=.2)
    for i in range(3): t.trait(1, [(x + (i - 1) * w * .30, y - h * 1.0, .007), (x + (i - 1) * w * .30, y - h * 1.13, .006)], rug=.1)
    if porte: t.plein(1, [(x - w * .09, y), (x - w * .09, y - h * .44), (x + w * .09, y - h * .44), (x + w * .09, y)], rug=.002, lisse=False)
