"""Les figures gravees : les gens, les huttes, l'enceinte, le feu. Tout est dessine ici, en formes et en tailles."""
import math, random
import pygame, numpy as np
K = 8                                   # pixels de travail par pixel d'ecran
ENCRE = (30, 26, 36); PAPIER = (246, 236, 212); VERMILLON = (192, 48, 32); BRAISE = (246, 168, 52)
def mel(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

class Cuivre:
    """Une petite planche : on y dessine en pixels d'ecran, l'origine ou l'on veut, y vers le haut."""
    def __init__(self, w, h, ox, oy): self.w, self.h, self.ox, self.oy = w, h, ox, oy; self.s = pygame.Surface((int(w * K), int(h * K)), pygame.SRCALPHA)
    def p(self, x, y): return ((x + self.ox) * K, (self.h - self.oy - y) * K)
    def poly(self, pts, c): pygame.draw.polygon(self.s, c, [self.p(*q) for q in pts])
    def rond(self, x, y, r, c): pygame.draw.circle(self.s, c, self.p(x, y), r * K)
    def trait(self, pts, w0, w1, c):
        """un trait de burin : il s'amincit du debut a la fin."""
        pts = lisse(pts); n = len(pts) - 1; L, R = [], []
        for i, (x, y) in enumerate(pts):
            a = pts[max(0, i - 1)]; b = pts[min(n, i + 1)]; dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy) or 1; w = (w0 + (w1 - w0) * i / n) / 2
            L.append((x - dy / l * w, y + dx / l * w)); R.append((x + dy / l * w, y - dx / l * w))
        self.poly(L + R[::-1], c); self.rond(*pts[0], w0 / 2, c); self.rond(*pts[-1], w1 / 2, c)
    def pose(self, autre, x, y, ech=1.0, miroir=False):
        a = autre.s
        if miroir: a = pygame.transform.flip(a, True, False)
        ox = autre.w - autre.ox if miroir else autre.ox
        if ech != 1.0: a = pygame.transform.smoothscale(a, (int(a.get_width() * ech), int(a.get_height() * ech)))
        px, py = self.p(x, y); self.s.blit(a, (px - ox * K * ech, py - (autre.h - autre.oy) * K * ech))

def lisse(pts, tours=2):
    if len(pts) < 3: return [pts[0], ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2), pts[-1]]
    for _ in range(tours):
        o = [pts[0]]
        for a, b in zip(pts, pts[1:]): o += [(a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75)]
        pts = o + [pts[-1]]
    return pts

def cerne(s, r, c):
    """la forme grossie de r pixels d'ecran, d'une seule couleur, sous elle-meme."""
    out = pygame.Surface(s.get_size(), pygame.SRCALPHA); m = pygame.mask.from_surface(s, 90).to_surface(setcolor=(*c, 255), unsetcolor=(0, 0, 0, 0)); R = r * K
    for i in range(28): a = i * math.tau / 28; out.blit(m, (R * math.cos(a), R * math.sin(a)))
    return out
def tirer(cu, encre=ENCRE, trait=.9, halo=1.7, papier=PAPIER):
    """le tirage final : halo de papier, contour d'encre, la figure ; rendu a 2x."""
    s = cu.s
    if trait: e = cerne(s, trait, encre); e.blit(s, (0, 0)); s = e
    if halo: h = cerne(s, halo, papier); h.blit(s, (0, 0)); s = h
    return pygame.transform.smoothscale(s, (int(cu.w * 2), int(cu.h * 2)))

def flamme(cu, x, y, t=1.0, seed=1):
    cu.poly(lisse([(x - 3.1 * t, y), (x - 4.2 * t, y + 3.6 * t), (x - 1.8 * t, y + 6.4 * t), (x - .8 * t, y + 11 * t), (x + 1.4 * t, y + 7.6 * t), (x + 4.0 * t, y + 5.0 * t), (x + 3.2 * t, y)]) , VERMILLON)
    cu.poly(lisse([(x - 1.7 * t, y), (x - 2.3 * t, y + 2.4 * t), (x - .1 * t, y + 6.2 * t), (x + 2.2 * t, y + 2.8 * t), (x + 1.8 * t, y)]), BRAISE)

def marcheur(h, c, genre="lance", seed=0, encre=ENCRE, nu=False):
    """Une personne qui marche vers la droite. h : sa taille en pixels d'ecran."""
    r = random.Random(seed); cu = Cuivre(h * 1.7, h * 1.9, h * .75, h * .16); k = lambda x, y: (x * h, y * h); T = lambda pts, a, b, col: cu.trait([k(*q) for q in pts], a * h, b * h, col)
    peau = mel(encre, (190, 110, 70), .32); fonce = mel(c, encre, .42); clair = mel(c, (255, 250, 235), .30)
    pas = .17 + r.random() * .04
    if genre == "hotte": cu.poly([k(-.34, .50), k(-.40, .84), k(-.10, .92), k(-.06, .52)], mel((196, 140, 70), encre, .10)); [T([(-.375, y), (-.09, y + .035)], .022, .022, encre) for y in (.60, .69, .78)]
    # les jambes
    T([(-.02, .42), (-.05, .22), (-pas - .03, .03)], .115, .065, encre); T([(-pas - .04, .025), (-pas + .06, .02)], .06, .045, encre)
    T([(.05, .42), (.13, .22), (pas, .03)], .115, .065, encre); T([(pas - .01, .02), (pas + .11, .02)], .06, .045, encre)
    # l'arme ou le feu
    if genre in ("lance", "chef"):
        haut = 1.34 if genre == "lance" else 1.02
        T([(.36, .02), (.27, haut)], .026, .022, encre)
        if genre == "lance": cu.poly([k(.245, haut - .02), k(.232, haut + .07), k(.258, haut + .19), k(.300, haut + .08), k(.292, haut - .02)], encre)
        else: flamme(cu, .272 * h, (haut - .03) * h, h / 27)
    # le manteau
    m = lisse([k(.02, .88), k(.125, .83), k(.17, .66), k(.235, .42), k(.20, .27), k(-.02, .30), k(-.25, .24), k(-.23, .50), k(-.15, .74), k(-.08, .87), k(.02, .88)], 1)
    cu.poly(m, c)
    cu.poly([k(-.25, .24), k(-.23, .50), k(-.15, .74), k(-.08, .87), k(-.10, .60), k(-.13, .28)], fonce)
    T([(-.03, .70), (-.045, .30)], .008, .034, fonce); T([(.055, .56), (.07, .30)], .006, .030, fonce)
    T([(.125, .76), (.165, .46)], .030, .012, clair)
    if genre == "chef": cu.poly([k(-.12, .72), k(-.10, .88), k(.03, .92), k(.14, .82), k(.12, .73), k(.02, .78)], PAPIER); [T([(x, .86 - abs(x) * .25), (x * 1.25, .76 - abs(x) * .2)], .012, .022, encre) for x in (-.07, -.01, .05, .10)]
    # le bras
    if genre in ("lance", "chef"): T([(.06, .74), (.17, .60), (.315, .62)], .085, .060, encre)
    elif genre == "guerre":
        T([(-.34, .60), (.86, .84)], .026, .022, encre); cu.poly([k(.84, .80), k(.86, .88), k(1.03, .875)], encre); T([(.02, .74), (.10, .62), (.22, .70)], .085, .060, encre)
        cu.poly(lisse([k(.13, .30), k(.10, .52), k(.20, .74), k(.31, .52), k(.28, .30), k(.20, .24), k(.13, .30)], 2), encre); cu.poly(lisse([k(.15, .33), k(.13, .52), k(.20, .69), k(.28, .52), k(.255, .33), k(.20, .28), k(.15, .33)], 2), clair); T([(.205, .32), (.205, .64)], .03, .03, encre)
    elif genre == "panier": T([(.05, .73), (.12, .58), (.24, .55)], .08, .06, encre); cu.poly([k(.17, .56), k(.41, .56), k(.37, .38), k(.21, .38)], (206, 150, 78)); T([(.18, .50), (.395, .50)], .02, .02, encre); T([(.20, .44), (.38, .44)], .02, .02, encre)
    else: T([(.05, .73), (.11, .57), (.20, .50)], .08, .055, encre)
    # la tete et les cheveux
    cu.rond(.055 * h, .955 * h, .098 * h, peau); cu.poly(lisse([k(-.075, .90), k(-.085, 1.03), k(.02, 1.085), k(.125, 1.04), k(.10, 1.0), k(.03, .99), k(.0, .90)], 1), encre)
    return cu

ROLES = ["lance", "hotte", "panier", "lance", "hotte", "panier"]
def groupe(n_gens, c, chef=False, seed=0, h=34, guerre=False):
    """Un clan en marche : plus il est nombreux, plus on voit de monde."""
    n = 2 if n_gens < 25 else 3 if n_gens < 40 else 4 if n_gens < 55 else 5
    r = random.Random(seed); ec = h * .52; cu = Cuivre(n * ec + h * 1.5, h * 2.0, (n - 1) * ec / 2 + h * .75, h * .22)
    pos = [(n - 1) / 2 * ec - i * ec for i in range(n)]
    for i in sorted(range(n), key=lambda i: -((i * 7 + seed) % 3)):
        g = "chef" if chef and i == 0 else "guerre" if guerre else ROLES[i % 6]; t = h * (1.10 if chef and i == 0 else 1.0 if i == 0 else (.93 if i % 3 != 2 else .72)); dy = ((i * 7 + seed) % 3 - 1) * 1.6
        f = marcheur(t, mel(mel(c, (255, 240, 220), .06), ENCRE, .10 * (i % 2)), g, seed + i); f2 = Cuivre(f.w, f.h, f.ox, f.oy); f2.s = cerne(f.s, .5, ENCRE); f2.s.blit(f.s, (0, 0)); cu.pose(f2, pos[i], dy)
    return cu

def hutte(t, c, seed=0, neige=False, encre=ENCRE, age=1):
    """Une hutte ronde au toit de chaume ; a l'age du bronze : une maison longue."""
    r = random.Random(seed); cu = Cuivre(t * 2.2, t * 1.9, t * 1.1, t * .22); k = lambda x, y: (x * t, y * t); T = lambda pts, a, b, col: cu.trait([k(*q) for q in pts], a * t, b * t, col)
    mur = (232, 208, 160); chaume = (236, 190, 100) if not neige else (240, 240, 236); om = mel(chaume, encre, .72)
    if age == 2:
        cu.poly([k(-.62, 0), k(-.62, .40), k(.30, .40), k(.30, 0)], mur); cu.poly([k(.30, 0), k(.30, .40), k(.48, .74), k(.70, .40), k(.70, 0)], mel(mur, encre, .30))
        cu.poly([k(-.74, .36), k(-.50, .80), k(.50, .80), k(.32, .36)], chaume); cu.poly([k(.50, .80), k(.32, .36), k(.38, .36), k(.52, .68), k(.76, .36), k(.80, .40)], mel(c, encre, .15))
        for i in range(9): x = -.66 + i * .115; T([(x, .37), (x + .20, .78)], .012, .020, om)
        for i in range(5): x = -.56 + i * .19; T([(x, .02), (x, .33)], .030, .024, encre)
        cu.poly([k(.42, 0), k(.42, .27), k(.58, .27), k(.58, 0)], encre); T([(-.52, .80), (.50, .80)], .045, .045, encre); return cu
    cu.poly([k(-.46, .0), k(-.47, .36), k(.47, .36), k(.46, .0)], mur)
    for i in range(7): x = -.38 + i * .125; T([(x, .30), (x, .02)], .022 + .02 * (x > 0), .016 + .03 * (x > 0), encre)
    cu.poly(lisse([k(-.13, 0), k(-.13, .20), k(0, .30), k(.13, .20), k(.13, 0)], 1), encre)
    toit = [k(-.66, .27), k(-.34, .66), k(-.05, 1.02), k(.05, 1.02), k(.34, .66), k(.66, .27), k(.32, .20), k(0, .18), k(-.32, .20)]
    cu.poly(toit, chaume)
    for i in range(11):
        u = -1 + i * .2; ep = .010 + .034 * max(0, u + .35); T([(u * .60, .245 + .02 * (1 - u * u) * -1), (u * .30, .62), (u * .045, .96)], ep + .012, .006, om)
    cu.poly([k(.05, 1.02), k(.34, .66), k(.66, .27), k(.47, .235), k(.24, .58)], om)
    T([(-.045, 1.0), (-.14, 1.17)], .035, .02, encre); T([(.045, 1.0), (.13, 1.18)], .035, .02, encre)
    return cu

def grenier(t, c, neige=False, encre=ENCRE):
    cu = Cuivre(t * 1.7, t * 2.0, t * .85, t * .16); k = lambda x, y: (x * t, y * t); T = lambda pts, a, b, col: cu.trait([k(*q) for q in pts], a * t, b * t, col)
    for x in (-.30, 0, .30): T([(x * 1.1, 0), (x, .36)], .07, .06, encre)
    cu.poly([k(-.42, .34), k(-.36, .84), k(.36, .84), k(.42, .34)], (226, 190, 128)); [T([(-.38, y), (.38, y)], .018, .026, encre) for y in (.46, .58, .70)]; cu.poly([k(.16, .34), k(.18, .84), k(.36, .84), k(.42, .34)], mel((226, 190, 128), encre, .55))
    ch = (240, 240, 236) if neige else (236, 190, 100); cu.poly(lisse([k(-.60, .78), k(-.24, 1.16), k(0, 1.38), k(.24, 1.16), k(.60, .78), k(0, .72)], 1), ch)
    for u in (-.8, -.5, -.2, .1, .4, .65, .85): T([(u * .52, .80), (u * .05, 1.30)], .02 + .03 * max(0, u), .008, mel(ch, encre, .72))
    return cu

def fumee(cu, x, y, t, c=PAPIER, seed=0):
    """une volute de fumee, epargnee dans le papier."""
    pts = lisse([(x, y), (x + .12 * t, y + .35 * t), (x - .12 * t, y + .72 * t), (x + .20 * t, y + 1.05 * t), (x + .10 * t, y + 1.42 * t), (x + .55 * t, y + 1.62 * t), (x + 1.0 * t, y + 1.52 * t)], 3); n = len(pts) - 1
    def ruban(k, dx, col):
        L, R = [], []
        for i, (px, py) in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(n, i + 1)]; ux, uy = b[0] - a[0], b[1] - a[1]; l = math.hypot(ux, uy) or 1; u = i / n; w = k * t * (.03 + .26 * u ** 1.1) * max(0.0, 1 - u ** 5) / 2
            L.append((px + dx - uy / l * w, py + ux / l * w)); R.append((px + dx + uy / l * w, py - ux / l * w))
        cu.poly(L + R[::-1], col)
    ruban(1, 0, c); ruban(.22, .03 * t, mel(c, ENCRE, .45))

def pieux(cu, rx, ry, a0, a1, h, c, encre=ENCRE, pas=5.2, pierre=False, cy=0):
    """l'enceinte : des pieux tailles en pointe, ou un mur de pierre."""
    n = max(3, int(abs(a1 - a0) * (rx + ry) / 2 / pas)); P = [(rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    if pierre:
        cu.poly(P + [(x, y + h) for x, y in reversed(P)], c)
        for j in (.34, .67): cu.trait([(x, y + h * j) for x, y in P], .5, .5, encre)
        for i in range(0, n): x, y = P[i]; [cu.trait([(x + (j % 2) * pas * .5, y + h * j / 3), (x + (j % 2) * pas * .5, y + h * (j + 1) / 3)], .5, .5, encre) for j in range(3)]
        for i in range(0, n, 2): x, y = P[i]; x2, y2 = P[i + 1]; cu.poly([(x, y + h), (x, y + h + 3), (x2, y2 + h + 3), (x2, y2 + h)], c)
        return
    for i, (x, y) in enumerate(P):
        w = pas * .43; hh = h * (1 + .13 * math.sin(i * 2.4)); cu.poly([(x - w, y), (x - w, y + hh * .8), (x, y + hh), (x + w, y + hh * .8), (x + w, y)], c); cu.poly([(x + w * .15, y), (x + w * .1, y + hh * .95), (x + w, y + hh * .8), (x + w, y)], mel(c, encre, .55))
        cu.trait([(x - w, y), (x - w, y + hh * .8)], .5, .5, encre)
    cu.trait([(x, y + h * .42) for x, y in P], .9, .9, encre)

def village(c, huttes=1, greniers=1, enceinte=0, atelier=0, neige=False, age=1, seed=3, feu=True, vivres=1.0, brule=False):
    """Le village : ce qu'on y a bati se voit."""
    cu = Cuivre(150, 112, 75, 24); E = lambda f, x, y, m=False: cu.pose(contour(f), x, y, miroir=m)
    bois = (196, 142, 84) if age < 2 else (214, 196, 166); rx, ry = 52, 21
    if enceinte: cu.poly([(rx * 1.02 * math.cos(a / 24 * math.tau), 4 + ry * 1.05 * math.sin(a / 24 * math.tau)) for a in range(24)], (236, 214, 164) if not neige else (243, 243, 240)); pieux(cu, rx, ry, math.pi * .97, math.pi * .03, 11, mel(bois, ENCRE, .30), pierre=age == 2, cy=4)
    pl = [(-29, 6), (24, 10), (-4, 14), (-13, -3), (36, 1), (12, -2), (-38, 0)][:max(2, huttes if huttes > 1 else 3)]
    if not enceinte: pl = [(-24, 5), (22, 8), (-2, 14)] if huttes <= 1 else pl
    objs = [(y, x, "h", i) for i, (x, y) in enumerate(pl)]
    if greniers: objs.append((3 if not enceinte else 8, 42 if not enceinte else 6, "g", 0))
    if greniers > 2: objs.append((-1, 24, "g", 1))
    for y, x, g, i in sorted(objs, reverse=True):
        if g == "h": E(hutte((23, 21, 24, 20, 19, 21, 18)[i % 7] * (1 if age < 2 else 1.05), c, seed + i, neige, age=age), x, y, i % 2 == 1)
        else: E(grenier(16 if enceinte else 18, c, neige), x, y)
    if feu:
        (fumee(cu, -3, 4 if enceinte else 2, 34 * (.55 + .45 * vivres), seed=seed) if vivres > .25 else None); cu.trait([(-7, -4), (3, -1)], 2.2, 1.6, ENCRE); cu.trait([(4, -4), (-6, -1)], 2.2, 1.6, ENCRE); flamme(cu, -1.5, -2.5, .50 + .60 * vivres)
    if enceinte: pieux(cu, rx, ry, math.pi * 1.03, math.pi * 1.42, 13, bois, pierre=age == 2, cy=4); pieux(cu, rx, ry, math.pi * 1.58, math.pi * 1.97, 13, bois, pierre=age == 2, cy=4)
    if brule:
        for x, y, t in ((-24, 12, 1.5), (22, 14, 1.8), (-2, 24, 1.3), (40, 10, 1.0)): flamme(cu, x, y, t)
    if age == 2:
        for x in (-13, 13): cu.poly([(x - 7, -17), (x - 6, 7), (x + 6, 7), (x + 7, -17)], bois); [cu.trait([(x - 6.4, y), (x + 6.4, y)], .5, .5, ENCRE) for y in (-10, -4, 2)]; cu.poly([(x - 9, 6), (x, 15), (x + 9, 6)], (178, 112, 46)); cu.poly([(x, 15), (x + 9, 6), (x + 2, 6)], mel((178, 112, 46), ENCRE, .5))
    # l'etendard : la couleur du peuple, haute et franche
    X, Y = (0, 12) if False else (-46 if not enceinte else -52, 2 if not enceinte else 6); cu.trait([(X, Y - 4), (X, Y + 45)], 1.9, 1.5, ENCRE)
    cu.poly(lisse([(X + 1, Y + 45), (X + 11, Y + 47), (X + 20, Y + 43), (X + 27, Y + 44)], 1) + [(X + 21, Y + 37)] + lisse([(X + 26, Y + 29), (X + 19, Y + 29), (X + 11, Y + 32), (X + 1, Y + 30)], 1), c)
    for i in range(3): cu.trait([(X + 3, Y + 41.5 - i * 3.6), (X + 17 - i * 3, Y + 42 - i * 3.8)], .5, 1.1, mel(c, ENCRE, .5))
    return cu
def contour(f, e=.8):
    g = Cuivre(f.w, f.h, f.ox, f.oy); g.s = cerne(f.s, e, ENCRE); g.s.blit(f.s, (0, 0)); return g

if __name__ == "__main__":
    pygame.init(); pygame.display.set_mode((1, 1)); s = pygame.Surface((1536, 860)); s.fill((224, 163, 62)); pygame.draw.rect(s, (96, 145, 115), (0, 430, 1536, 430)); x = 20
    T, R = (60, 190, 190), (220, 70, 70)
    for n, ch, c in ((15, 1, T), (18, 0, T), (31, 0, R), (48, 0, R), (60, 0, R)): f = tirer(groupe(n, c, ch, seed=n)); s.blit(f, (x, 60)); x += f.get_width() + 20
    f = tirer(marcheur(80, T, "chef")); s.blit(f, (1230, 10))
    x = 0
    for a in (dict(c=R), dict(c=T, huttes=6, greniers=3, enceinte=3, atelier=2), dict(c=T, huttes=6, greniers=3, enceinte=3, age=2), dict(c=R, neige=True)): f = tirer(village(**a)); s.blit(f, (x, 430)); x += f.get_width() + 20
    pygame.image.save(s, "essais/figures.png")
