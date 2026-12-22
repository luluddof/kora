"""La boite a dessin : tout se dessine en grand (x3) puis se reduit, pour des bords lisses. Les mots se posent apres."""
import math, os, random, sys, json
os.environ["SDL_VIDEODRIVER"] = "dummy"
ROOT = "."
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from pathlib import Path
import pygame
pygame.init(); pygame.display.set_mode((64, 64))
from src.kora import theme
ICI = Path(__file__).resolve().parent; SORTIE = Path(ROOT) / "docs/maquettes/interface2"
W, H, K = 1536, 864, 3
PAPIER = (246, 240, 226); ENCRE = (33, 29, 26); GRIS = (109, 100, 90); ACCENT = (200, 67, 31); VERT = (47, 125, 70); ROUGE = (184, 39, 27); BLANC = (255, 252, 245); FILET = (216, 206, 186)
def mel(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def fonce(c, t=.2): return mel(c, (40, 26, 16), t)
def clair(c, t=.2): return mel(c, (255, 248, 228), t)
def courbe(pts, ferme=False, n=10):
    """Une courbe souple qui passe par les points (Catmull-Rom)."""
    P = list(pts); m = len(P); out = []
    for i in range(m if ferme else m - 1):
        a, b, c, d = (P[(i + j) % m] if ferme else P[max(0, min(m - 1, i + j))] for j in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t * t + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t ** 3) for z in (0, 1)))
    if not ferme: out.append(tuple(P[-1]))
    return out
def ovale(x, y, rx, ry, a0=0, a1=360, n=48):
    return [(x + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
class Toile:
    def __init__(s, w=W, h=H, fond=None):
        s.w, s.h = w, h; s.s = pygame.Surface((w * K, h * K), pygame.SRCALPHA)
        if fond is not None: s.s.fill(fond) if not isinstance(fond, pygame.Surface) else s.s.blit(pygame.transform.smoothscale(fond, (w * K, h * K)), (0, 0))
        s.masque = None
    def poly(s, col, pts, bord=None, e=1.3, a=255):
        if len(pts) < 3: return
        P = [(p[0] * K, p[1] * K) for p in pts]
        if a < 255 or s.masque:
            x0 = max(0, int(min(p[0] for p in P)) - 2); y0 = max(0, int(min(p[1] for p in P)) - 2); x1 = min(s.w * K, int(max(p[0] for p in P)) + 3); y1 = min(s.h * K, int(max(p[1] for p in P)) + 3)
            if x1 <= x0 or y1 <= y0: return
            t = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA); pygame.draw.polygon(t, (*col, a), [(p[0] - x0, p[1] - y0) for p in P])
            if s.masque:
                m = pygame.Surface(t.get_size(), pygame.SRCALPHA); pygame.draw.polygon(m, (255, 255, 255, 255), [(p[0] * K - x0, p[1] * K - y0) for p in s.masque]); t.blit(m, (0, 0), None, pygame.BLEND_RGBA_MIN)
            s.s.blit(t, (x0, y0))
        else: pygame.draw.polygon(s.s, col, P)
        if bord: s.trait(bord, list(pts) + [pts[0]], e)
    def trait(s, col, pts, e=1.3, a=255):
        """Un trait souple aux bouts ronds."""
        if a < 255 or s.masque:
            g, d = [], []; m = len(pts)
            for i, p in enumerate(pts):
                o, q = pts[max(0, i - 1)], pts[min(m - 1, i + 1)]; n = math.hypot(q[0] - o[0], q[1] - o[1]) or 1; nx, ny = -(q[1] - o[1]) / n * e / 2, (q[0] - o[0]) / n * e / 2; g.append((p[0] + nx, p[1] + ny)); d.append((p[0] - nx, p[1] - ny))
            s.poly(col, g + d[::-1], a=a)
            return
        r = e * K / 2
        for p, q in zip(pts, pts[1:]):
            d = math.hypot(q[0] - p[0], q[1] - p[1]) or 1; nx, ny = -(q[1] - p[1]) / d * e / 2, (q[0] - p[0]) / d * e / 2
            pygame.draw.polygon(s.s, col, [((p[0] + nx) * K, (p[1] + ny) * K), ((q[0] + nx) * K, (q[1] + ny) * K), ((q[0] - nx) * K, (q[1] - ny) * K), ((p[0] - nx) * K, (p[1] - ny) * K)])
        if r >= 1.4:
            for p in pts: pygame.draw.circle(s.s, col, (p[0] * K, p[1] * K), r)
    def rond(s, col, x, y, rx, ry=None, bord=None, e=1.3, a=255): s.poly(col, ovale(x, y, rx, ry or rx), bord, e, a)
    def ombre(s, x, y, rx, ry, a=46): s.poly((30, 34, 20), ovale(x + rx * .16, y + ry * .1, rx, ry), a=a)
    def boite(s, col, r, ray=8, bord=None, e=1.3, a=255): s.poly(col, coins(r, ray), bord, e, a)
    def rendre(s): return pygame.transform.smoothscale(s.s, (s.w, s.h))
def coins(r, ray=8):
    x, y, w, h = r; ray = min(ray, w / 2, h / 2)
    return ovale(x + w - ray, y + ray, ray, ray, -90, 0, 8) + ovale(x + w - ray, y + h - ray, ray, ray, 0, 90, 8) + ovale(x + ray, y + h - ray, ray, ray, 90, 180, 8) + ovale(x + ray, y + ray, ray, ray, 180, 270, 8)
# --- la vue de trois quarts : X vers la droite et le bas, Y vers la gauche et le bas, Z vers le haut ---
def iso(ox, oy, X, Y, Z=0): return ox + (X - Y) * .86, oy + (X + Y) * .44 - Z
# --- les gens ------------------------------------------------------------------------------------------
PEAUX = [(196, 142, 100), (168, 114, 78), (212, 160, 118), (142, 94, 64)]; CHEVEUX = [(52, 36, 28), (84, 52, 32), (36, 28, 26), (120, 78, 44)]; HABITS = [(190, 120, 62), (120, 134, 92), (168, 92, 70), (206, 170, 104), (96, 116, 132), (148, 110, 84)]
def gens(t, x, y, h=30, i=0, geste="", sens=1, habit=None, long=None, blanc=False):
    """Une personne debout, les pieds en (x, y)."""
    pe, ch, ha = PEAUX[i % 4], CHEVEUX[(i * 7 + i // 3) % 4], habit or HABITS[(i * 5 + 1) % 6]; u = h / 30
    if blanc: ch = (222, 214, 202)
    long = (i % 2 == 0) if long is None else long; b = fonce(ha, .45)
    t.ombre(x, y, 8 * u, 3 * u)
    for d in (-3, 3): t.trait(fonce(pe, .15), [(x + d * u, y - 9 * u), (x + d * u, y - 1 * u)], 3 * u)
    if long: t.poly(ch, courbe([(x - 6.6 * u, y - 25 * u), (x, y - 31 * u), (x + 6.6 * u, y - 25 * u), (x + 6 * u, y - 15 * u), (x - 6 * u, y - 15 * u)], True))
    bras = {"": [((-6, -17), (-8, -9)), ((6, -17), (8, -9))], "porte": [((-6, -17), (3 * sens, -11)), ((6, -17), (7 * sens, -11))], "leve": [((-6 * sens, -17), (-8 * sens, -9)), ((6 * sens, -17), (11 * sens, -23))], "tend": [((-5, -16), (9 * sens, -14)), ((5, -16), (11 * sens, -16))]}[geste]
    t.poly(ha, courbe([(x - 5 * u, y - 19 * u), (x + 5 * u, y - 19 * u), (x + 8 * u, y - 7 * u), (x + 6.6 * u, y - 5 * u), (x - 6.6 * u, y - 5 * u), (x - 8 * u, y - 7 * u)], True, 5), b, .9 * u)
    t.trait(b, [(x - 6.4 * u, y - 12 * u), (x + 6.4 * u, y - 12 * u)], 1.3 * u)
    for (ax, ay), (bx, by) in bras: t.trait(fonce(ha, .16), [(x + ax * u, y + ay * u), (x + (ax + bx) / 2 * u, y + (ay + by) / 2 * u)], 3.4 * u); t.trait(pe, [(x + (ax + bx) / 2 * u, y + (ay + by) / 2 * u), (x + bx * u, y + by * u)], 2.8 * u)
    t.rond(pe, x, y - 24 * u, 5.4 * u, 5.8 * u, fonce(pe, .4), .8 * u)
    t.poly(ch, courbe([(x - 5.8 * u, y - 23 * u), (x - 5 * u, y - 29 * u), (x, y - 31 * u), (x + 5 * u, y - 29 * u), (x + 5.8 * u, y - 23 * u), (x + 3 * u, y - 26.4 * u), (x - 2 * u, y - 27 * u)], True))
    for d in (-2, 2): t.rond((40, 28, 22), x + (d + sens * .8) * u, y - 23.4 * u, .8 * u)
def lance(t, x, y, h=30): t.trait((96, 66, 40), [(x, y), (x + 1, y - h * 1.35)], 1.6); t.poly((120, 116, 110), [(x - 2, y - h * 1.33), (x + 1, y - h * 1.6), (x + 4, y - h * 1.33)])
def panier(t, x, y, u=1, plein=(150, 52, 60)):
    t.poly((186, 138, 78), courbe([(x - 7 * u, y - 7 * u), (x + 7 * u, y - 7 * u), (x + 5 * u, y), (x - 5 * u, y)], True, 5), (110, 74, 38), 1 * u)
    if plein: [t.rond(plein, x + d * u, y - (8 + (d % 3) * .6) * u, 2.1 * u) for d in (-4, -1.4, 1.4, 4)]
# --- les maisons ---------------------------------------------------------------------------------------
CHAUME, TORCHIS, BOIS = (206, 164, 92), (226, 200, 158), (134, 92, 56)
def hutte(t, x, y, s=1, col=CHAUME, porte=1):
    rnd = random.Random(int(x * 3 + y)); t.ombre(x + 6 * s, y - 2 * s, 38 * s, 13 * s)
    mur = [(x - 27 * s, y - 24 * s)] + ovale(x, y - 8 * s, 27 * s, 10 * s, 180, 0, 20) + [(x + 27 * s, y - 24 * s)]
    t.poly(TORCHIS, mur, fonce(TORCHIS, .5), 1.2); t.masque = mur; t.poly(fonce(TORCHIS, .35), [(x + 8 * s, y - 30 * s), (x + 40 * s, y - 30 * s), (x + 40 * s, y + 4), (x + 13 * s, y + 4)], a=110); t.masque = None
    px = x - 6 * s * porte; t.poly((70, 46, 32), [(px - 7 * s, y + 1.4 * s)] + ovale(px, y - 15 * s, 7 * s, 7 * s, 180, 360, 12) + [(px + 7 * s, y + 1.4 * s)], (120, 80, 50), 1.4)
    toit = courbe([(x, y - 66 * s), (x + 16 * s, y - 45 * s), (x + 39 * s, y - 20 * s)], n=8) + ovale(x, y - 20 * s, 39 * s, 11 * s, 0, 180, 24)[1:] + courbe([(x - 39 * s, y - 20 * s), (x - 16 * s, y - 45 * s), (x, y - 66 * s)], n=8)[1:]
    t.poly(col, toit, fonce(col, .5), 1.3); t.masque = toit
    t.poly(fonce(col, .4), [(x, y - 68 * s), (x + 46 * s, y - 24 * s), (x + 30 * s, y), (x + 9 * s, y)], a=95)
    for k in range(13):
        a = math.radians(8 + k * 13.6 + rnd.uniform(-2, 2)); ex, ey = x + 40 * s * math.cos(a), y - 20 * s + 12 * s * math.sin(a); t.trait(fonce(col, .32), [(x + (ex - x) * .22, y - 66 * s + (ey - y + 66 * s) * .22), (ex, ey)], .9, 130)
    t.trait(clair(col, .4), ovale(x, y - 31 * s, 27 * s, 7 * s, 160, 60, 14), 1.1, 150); t.masque = None
    t.poly(fonce(col, .3), [(x - 4 * s, y - 60 * s), (x - 5 * s, y - 72 * s), (x, y - 68 * s), (x + 5 * s, y - 73 * s), (x + 4 * s, y - 60 * s)], fonce(col, .55), 1)
def maison(t, ox, oy, L=100, l=56, h=30, r=36, col=CHAUME, mur=TORCHIS, porte=True, ouvert=False, deb=7):
    """Une maison longue : (ox, oy) le coin du fond ; longueur L vers la droite, largeur l vers la gauche."""
    P = lambda X, Y, Z=0: iso(ox, oy, X, Y, Z); b = fonce(mur, .5)
    t.poly((30, 34, 20), [P(4, l + 4), P(L + 24, l + 10), P(L + 26, 4), P(10, -4)], a=44)
    if not ouvert:
        t.poly(mur, [P(0, l), P(L, l), P(L, l, h), P(0, l, h)], b, 1.2); t.poly(fonce(mur, .22), [P(L, 0), P(L, l), P(L, l, h), P(L, l / 2, h + r), P(L, 0, h)], b, 1.2)
        for q in range(1, int(L // 22) + 1): t.trait(fonce(mur, .35), [P(q * L / (L // 22 + 1), l), P(q * L / (L // 22 + 1), l, h)], 1.6)
        if porte: t.poly((70, 46, 32), [P(L, l * .34), P(L, l * .66), P(L, l * .66, h * .86), P(L, l * .5, h * 1.02), P(L, l * .34, h * .86)], (120, 80, 50), 1.4)
    else:
        for X, Y in ((0, 0), (L, 0), (0, l), (L / 2, l), (L, l)): t.trait(BOIS, [P(X, Y), P(X, Y, h)], 4); t.trait(clair(BOIS, .25), [P(X, Y), P(X, Y, h)], 1.2)
    d = deb; av = [P(-d, l / 2, h + r), P(L + d, l / 2, h + r), P(L + d, l + d, h - d * r / (l / 2) * .9), P(-d, l + d, h - d * r / (l / 2) * .9)]
    ar = [P(L + d, l / 2, h + r), P(L + d, -d, h - d * r / (l / 2) * .9), P(-d, -d, h - d * r / (l / 2) * .9), P(-d, l / 2, h + r)]
    if ouvert: t.poly(fonce(col, .45), [P(L, 0, h), P(L, l, h), P(L, l / 2, h + r)])
    t.poly(fonce(col, .3), ar, fonce(col, .55), 1.2); t.poly(col, av, fonce(col, .5), 1.3); n = int(L // 9)
    for q in range(1, n): a, c = [(av[0][z] + (av[1][z] - av[0][z]) * q / n, av[3][z] + (av[2][z] - av[3][z]) * q / n) for z in (0, 1)], 0; t.trait(fonce(col, .3), [(a[0][0], a[1][0]), (a[0][1], a[1][1])], .9, 130)
    t.trait(fonce(col, .38), [av[0], av[1]], 4); t.trait(clair(col, .35), [(av[0][0], av[0][1] - 1), (av[1][0], av[1][1] - 1)], 1.2)
def grenier(t, x, y, s=1, plein=.1, marque=None, coupe=True):
    """Une jarre-maison de terre, sur des pierres ; sa paroi est ouverte : on voit le grain."""
    t.ombre(x + 10 * s, y + 2 * s, 78 * s, 22 * s, 60); h, r, e = 118 * s, 62 * s, 17 * s; y0 = y - 14 * s; yt = y0 - h * .95
    if marque:
        c = [(x, yt - 82 * s), (x + 34 * s, yt - 44 * s), (x + 84 * s, yt + 4 * s), (x + 40 * s, yt + 24 * s), (x + r * 1.05, y0 - h * .5), (x + r, y0 + 8 * s), (x, y0 + e * 1.2), (x - r, y0 + 8 * s), (x - r * 1.05, y0 - h * .5), (x - 40 * s, yt + 24 * s), (x - 84 * s, yt + 4 * s), (x - 34 * s, yt - 44 * s), (x, yt - 82 * s)]
        t.trait((255, 246, 230), c, 17); t.trait(marque, c, 11)
    for a in (200, 160, 130, 95, 60, 25, -10): t.rond((150, 140, 124), x + r * .92 * math.cos(math.radians(a)), y0 + 4 * s + e * .9 * math.sin(math.radians(a)), 10 * s, 8 * s, (92, 84, 74), 1.2)
    mur = [(x - r * .94, y0 - h)] + courbe([(x - r * .94, y0 - h), (x - r * 1.05, y0 - h * .5), (x - r * .93, y0)], n=8) + ovale(x, y0, r * .93, e, 180, 0, 24) + courbe([(x + r * .93, y0), (x + r * 1.05, y0 - h * .5), (x + r * .94, y0 - h)], n=8)
    terre = (214, 172, 128); t.poly(terre, mur, fonce(terre, .55), 1.6); t.masque = mur
    t.poly(fonce(terre, .4), courbe([(x + r * .45, y0 - h * 1.1), (x + r * 1.3, y0 - h * 1.1), (x + r * 1.3, y0 + e * 1.4), (x + r * .55, y0 + e * 1.4)], False, 3), a=90); t.poly(clair(terre, .6), [(x - r * .8, y0 - h), (x - r * .66, y0 - h), (x - r * .66, y0 + e), (x - r * .8, y0 + e)], a=80); t.masque = None
    if coupe:
        a, b_, haut, bas = x - r * .56, x + r * .56, y0 - h * .93, y0 + e * .28; cr = lambda Y, q: ovale(x, Y, r * .56, e * .5 * q, 180, 0, 20)
        trou = [(a, haut)] + cr(bas, 1) + [(b_, haut)]; t.poly((74, 50, 36), trou, (92, 60, 38), 3 * s); t.masque = trou
        t.poly((104, 74, 52), [(a, haut), (a + r * .2, haut), (a + r * .2, bas + 20), (a, bas + 20)], a=255)
        ng = bas - (bas - haut) * plein; t.poly((232, 180, 74), courbe([(a, ng + 2 * s), (x - r * .3, ng - 3 * s), (x, ng - 6 * s), (x + r * .3, ng - 2 * s), (b_, ng + 3 * s)], n=6) + [(b_, bas + 20), (a, bas + 20)])
        rnd = random.Random(4)
        for _ in range(60): t.rond(rnd.choice(((250, 214, 118), (196, 140, 48))), rnd.uniform(a, b_), rnd.uniform(ng, bas + e * .5), 1.7 * s, 1.1 * s)
        t.masque = None; t.trait((250, 222, 130), courbe([(a + 2, ng + 2 * s), (x - r * .3, ng - 3 * s), (x, ng - 6 * s), (x + r * .3, ng - 2 * s), (b_ - 2, ng + 3 * s)], n=6), 2 * s)
        for q in (.25, .5, .75): Y = bas - (bas - haut) * q; t.trait((168, 132, 98), [(b_ - 13 * s, Y), (b_ - 2 * s, Y)], 1.6 * s)
        t.poly((92, 60, 38), trou[:0] or []); t.trait((110, 74, 46), trou + [trou[0]], 2.6 * s); t.trou = (a, haut, b_, bas, ng)
    col = CHAUME; yt = y0 - h * .95; toit = courbe([(x, yt - 82 * s), (x + 34 * s, yt - 44 * s), (x + 84 * s, yt + 4 * s)], n=8) + ovale(x, yt + 4 * s, 84 * s, 20 * s, 0, 180, 24)[1:] + courbe([(x - 84 * s, yt + 4 * s), (x - 34 * s, yt - 44 * s), (x, yt - 82 * s)], n=8)[1:]
    t.poly(col, toit, fonce(col, .5), 1.6); t.masque = toit; t.poly(fonce(col, .4), [(x, yt - 90 * s), (x + 100 * s, yt), (x + 60 * s, yt + 40 * s), (x + 18 * s, yt + 40 * s)], a=95)
    for k in range(19):
        a = math.radians(4 + k * 9.6); ex, ey = x + 86 * s * math.cos(a), yt + 4 * s + 21 * s * math.sin(a); t.trait(fonce(col, .32), [(x + (ex - x) * .2, yt - 82 * s + (ey - yt + 82 * s) * .2), (ex, ey)], 1.1, 120)
    t.masque = None; t.poly(fonce(col, .3), [(x - 7 * s, yt - 74 * s), (x - 9 * s, yt - 94 * s), (x, yt - 86 * s), (x + 9 * s, yt - 95 * s), (x + 7 * s, yt - 74 * s)], fonce(col, .55), 1.3)
def tente(t, x, y, s=1, col=(214, 178, 128)):
    t.ombre(x + 5 * s, y - 1 * s, 25 * s, 8 * s)
    for d in (-1, 0, 1): t.trait((96, 66, 40), [(x + d * 6 * s, y - 52 * s), (x - d * 6 * s, y - 34 * s)], 1.8 * s)
    c = [(x, y - 45 * s), (x + 22 * s, y - 2 * s)] + ovale(x, y - 2 * s, 22 * s, 6 * s, 0, 180, 16)[1:]; t.poly(col, c, fonce(col, .55), 1.3 * max(1, s * .9)); t.masque = c
    t.poly(fonce(col, .4), [(x, y - 48 * s), (x + 30 * s, y), (x + 20 * s, y + 9 * s), (x + 7 * s, y + 9 * s)], a=100); t.masque = None
    t.poly((72, 48, 34), [(x - 3 * s, y - 27 * s), (x + 3.5 * s, y + 3.8 * s), (x - 9 * s, y + 3 * s)])
def feu(t, x, y, s=1):
    t.trait((90, 60, 38), [(x - 7 * s, y), (x + 7 * s, y - 3 * s)], 3 * s); t.trait((110, 74, 46), [(x - 7 * s, y - 3 * s), (x + 7 * s, y)], 3 * s)
    t.poly((228, 112, 40), courbe([(x - 5 * s, y - 3 * s), (x - 4 * s, y - 10 * s), (x, y - 18 * s), (x + 4 * s, y - 9 * s), (x + 5 * s, y - 3 * s)], True, 6)); t.poly((252, 204, 92), courbe([(x - 2.4 * s, y - 3 * s), (x, y - 11 * s), (x + 2.4 * s, y - 3 * s)], True, 6))
# --- la nature ------------------------------------------------------------------------------------------
def arbre(t, x, y, s=1, i=0):
    v = [(92, 128, 72), (110, 142, 78), (80, 116, 74), (126, 150, 84)][i % 4]; t.ombre(x + 5 * s, y, 18 * s, 6 * s); t.trait((112, 78, 50), [(x, y), (x, y - 18 * s)], 5 * s)
    if i % 3 == 2:
        for q, (w, yy) in enumerate(((19, -10), (15, -26), (10, -40))): t.poly(mel(v, (255, 250, 200), q * .06), [(x - w * s, y + yy * s), (x, y + (yy - 24) * s), (x + w * s, y + yy * s)] + ovale(x, y + yy * s, w * s, 4 * s, 0, 180, 10)[1:-1], fonce(v, .35), 1.1)
        return
    for dx, dy, r in ((-9, -26, 12), (9, -25, 12), (0, -38, 14), (0, -26, 14)): t.rond(fonce(v, .4), x + dx * s, y + dy * s, (r + 1.1) * s)
    for dx, dy, r in ((-9, -26, 12), (9, -25, 12), (0, -38, 14), (0, -26, 14)): t.rond(v, x + dx * s, y + dy * s, r * s)
    for dx, dy, r in ((-8, -31, 6), (-3, -43, 7)): t.rond(clair(v, .22), x + dx * s, y + dy * s, r * s)
def buisson(t, x, y, s=1, baies=True):
    v = (96, 134, 76); t.ombre(x + 3 * s, y, 15 * s, 5 * s)
    for dx, dy, r in ((-8, -6, 8), (8, -6, 8), (0, -10, 9)): t.rond(fonce(v, .4), x + dx * s, y + dy * s, (r + 1) * s)
    for dx, dy, r in ((-8, -6, 8), (8, -6, 8), (0, -10, 9)): t.rond(v, x + dx * s, y + dy * s, r * s)
    if baies: [t.rond((190, 50, 58), x + a * s, y + b * s, 1.9 * s) for a, b in ((-9, -7), (-3, -13), (3, -8), (9, -8), (5, -14), (-5, -4))]
def pieu(t, x, y, h=34, w=8.4, i=0):
    c = [(168, 122, 76), (156, 110, 68), (178, 132, 84)][i % 3]; t.poly(c, [(x - w / 2, y), (x - w / 2, y - h + w * .8), (x, y - h - w * .3), (x + w / 2, y - h + w * .8), (x + w / 2, y)], fonce(c, .5), 1); t.trait(clair(c, .35), [(x - w * .22, y - 3), (x - w * .22, y - h + w)], 1.2)
def palissade(t, cx, cy, rx, ry, a0, a1, h=34):
    """Les pieux entre deux angles (0 a droite, 90 en bas), du fond vers l'avant."""
    n = int(abs(a1 - a0) / 360 * 2 * math.pi * math.sqrt((rx * rx + ry * ry) / 2) / 7.2); P = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)), i) for i in range(n + 1)]
    for x, y, i in P: t.poly((30, 34, 20), [(x - 5, y), (x + 5, y), (x + 17, y + 6), (x + 7, y + 7)], a=34)
    for x, y, i in sorted(P, key=lambda p: p[1]): pieu(t, x, y, h, i=i)
    for z in (.42, .74): t.trait((104, 70, 42), [(x, y - h * z) for x, y, i in P], 1.8)
def champ(t, ox, oy, L, l, vert=.5, i=0):
    """Un champ : des sillons, et ce qui y pousse."""
    P = lambda X, Y, Z=0: iso(ox, oy, X, Y, Z); terre = (172, 128, 84) if i % 2 else (180, 136, 90); t.poly(terre, [P(0, 0), P(L, 0), P(L, l), P(0, l)], fonce(terre, .35), 1.4); n = max(3, int(l // 9)); rnd = random.Random(i)
    for q in range(n):
        Y = (q + .5) * l / n; t.trait(fonce(terre, .22), [P(3, Y + 2), P(L - 3, Y + 2)], 1.6); X = 4
        while X < L - 3:
            a, b = P(X + rnd.uniform(-1, 1), Y); g = mel((126, 158, 72), (160, 184, 88), rnd.random()); t.trait(g, [(a - 1.8, b - 6 * vert), (a, b), (a + 1.8, b - 7 * vert)], 1.5); X += 6.5
def pirogue(t, x, y, s=1, ang=0):
    c = (138, 94, 56); f = lambda a, b: (x + (a * math.cos(ang) - b * math.sin(ang)) * s, y + (a * math.sin(ang) + b * math.cos(ang)) * s)
    t.poly((40, 80, 110), courbe([f(-44, 6), f(0, 15), f(46, 6), f(0, 0)], True), a=70)
    t.poly(c, courbe([f(-42, -8), f(-20, 5), f(20, 5), f(42, -8), f(24, -4), f(-24, -4)], True, 8), fonce(c, .5), 1.4); t.poly(fonce(c, .35), courbe([f(-36, -7), f(0, -1), f(36, -7), f(0, -5)], True, 8))
def poisson(t, x, y, s=1, col=(150, 176, 190)): t.poly(col, courbe([(x - 9 * s, y), (x - 2 * s, y - 4 * s), (x + 6 * s, y), (x - 2 * s, y + 4 * s)], True, 6), fonce(col, .5), 1); t.poly(col, [(x + 5 * s, y), (x + 11 * s, y - 4 * s), (x + 11 * s, y + 4 * s)], fonce(col, .5), 1); t.rond((30, 30, 30), x - 5 * s, y - 1 * s, .9 * s)
def bete(t, x, y, s=1, sens=1, col=(124, 86, 58)):
    """Une bete du grand troupeau."""
    f = lambda a, b: (x + a * s * sens, y + b * s); t.ombre(x, y, 16 * s, 4 * s)
    for a in (-9, -5, 6, 10): t.trait(fonce(col, .35), [f(a, -8), f(a, 0)], 2.6 * s)
    t.poly(col, courbe([f(-13, -14), f(-6, -20), f(5, -23), f(13, -18), f(17, -13), f(12, -8), f(0, -7), f(-12, -8)], True, 6), fonce(col, .5), 1.1 * s); t.poly(fonce(col, .25), courbe([f(12, -20), f(20, -18), f(23, -11), f(18, -8), f(12, -11)], True, 6), fonce(col, .6), 1.1 * s)
    t.trait((226, 210, 180), courbe([f(16, -19), f(19, -25), f(23, -24)], n=5), 1.8 * s); t.trait(fonce(col, .4), [f(-13, -14), f(-17, -7)], 1.6 * s)
# --- les mots (poses sur l'image reduite) ----------------------------------------------------------------
F = {"n": "sans", "m": "sans-medium", "g": "sans-bold", "k": "sans-black", "t": "sc-bold", "i": "sans-italic"}
def pol(st, h): return theme.font_file(F[st], h)
ECRITS = []
def mot(s, txt, st, h, col, x, y, ancre="g"):
    """(x, y) : le bord et la LIGNE DE BASE du texte."""
    f = pol(st, h); w = f.size(txt)[0]; x = x - (w if ancre == "d" else w / 2 if ancre == "c" else 0); im = f.render(txt, True, col); s.blit(im, (round(x), round(y - f.get_ascent()))); ECRITS.append((txt, h, x, y - h * .72, w, h * .9, col)); return w
def larg(txt, st, h): return pol(st, h).size(txt)[0]
def phrase(s, bouts, h, x, y, st="n", col=ENCRE):
    """Une ligne dont certains mots sont gras ou colores : [texte ou (texte, style, couleur)]."""
    for b in bouts:
        a, c, d = (b if isinstance(b, tuple) else (b, st, col)); mot(s, a, c or st, h, d or col, x, y); x += larg(a, c or st, h)
    return x
def lignes(txt, st, h, w): return theme.wrap(pol(st, h), txt, w)
def para(s, txt, st, h, col, x, y, w, pas=None):
    for l in lignes(txt, st, h, w): mot(s, l, st, h, col, x, y); y += pas or round(h * 1.25)
    return y
def icone(s, nom, h, col, x, y): s.blit(theme.icon(nom, h, col), (round(x), round(y)))
def verifier(nom):
    vus = []
    for t, h, x, y, w, hh, c in ECRITS:
        if h < 17: print("  PETIT", h, t)
        if x < 0 or y < 0 or x + w > W or y + hh > H: print("  SORT", t, x, y)
        r = pygame.Rect(x, y, w, hh)
        for t2, r2 in vus:
            if r.colliderect(r2): print("  CHEVAUCHE", repr(t), repr(t2))
        vus.append((t, r))
    print(nom, len(ECRITS), "textes"); ECRITS.clear()
# --- les pieces d'interface, les memes partout --------------------------------------------------------------
def carton(t, r, ray=10, col=PAPIER, bord=None, e=1.3, a=255, omb=True):
    x, y, w, h = r
    if omb:
        for q, al in ((7, 10), (4, 16), (2, 22)): t.boite((20, 14, 8), (x - q * .5, y + 2 - q * .3, w + q, h + q), ray + q * .5, a=al)
    t.boite(col, r, ray, bord, e, a)
def fleche(t, x, y, s, bas=True, col=ROUGE):
    d = 1 if bas else -1; t.trait(col, [(x, y - 7 * s * d), (x, y + 5 * s * d)], 3 * s); t.poly(col, [(x - 6.5 * s, y + 1 * s * d), (x + 6.5 * s, y + 1 * s * d), (x, y + 9 * s * d)])
