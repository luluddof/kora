"""LES GENS : de petites choses construites et peintes (tentes, huttes, palissades, troupeaux, etendards, fumees).
Tout est dessine en code, six fois plus grand, puis reduit. La lumiere vient du meme soleil que le pays."""
import math, random, pygame
Z = 6
def mel(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def fonce(c, t): return mel(c, (38, 40, 66), t)
def clair(c, t): return mel(c, (255, 246, 222), t)
OMBRE = (44, 54, 92)
_LETTRES = {}
def lettres(f, texte, c, k=3):
    """Un texte compose trois fois plus grand puis reduit : les blancs entre les mots sont justes."""
    cle = (id(f), texte, tuple(c))
    if cle not in _LETTRES:
        g = f.grand; i = pygame.font.Font.render(g, texte, True, c); w, h = i.get_size(); t = pygame.Surface(((w // k + 1) * k, (h // k + 1) * k), pygame.SRCALPHA); t.fill((*c, 0)); t.blit(i, (0, 0)); _LETTRES[cle] = pygame.transform.smoothscale(t, (t.get_width() // k, t.get_height() // k))
    return _LETTRES[cle]
class Toile:
    """Un petit carre de dessin, en pixels 1x, dessine a Z fois, centre sur (0,0)."""
    def __init__(self, w, h, ox=None, oy=None):
        self.w, self.h = int(w), int(h); self.ox = w / 2 if ox is None else ox; self.oy = h / 2 if oy is None else oy
        self.s = pygame.Surface((self.w * Z, self.h * Z), pygame.SRCALPHA)
    def P(self, x, y): return ((self.ox + x) * Z, (self.oy + y) * Z)
    def poly(self, pts, c, a=255): self._p(lambda s: pygame.draw.polygon(s, (*c, 255), [self.P(*p) for p in pts]), a)
    def _p(self, f, a):
        if a >= 255: f(self.s); return
        t = pygame.Surface(self.s.get_size(), pygame.SRCALPHA); f(t); t.set_alpha(a); self.s.blit(t, (0, 0))
    def rond(self, x, y, r, c, a=255, ry=None):
        X, Y = self.P(x, y); ry = r if ry is None else ry
        self._p(lambda s: pygame.draw.ellipse(s, (*c, 255), (X - r * Z, Y - ry * Z, 2 * r * Z, 2 * ry * Z)), a)
    def anneau(self, x, y, r, ry, c, e, a=255):
        X, Y = self.P(x, y)
        def f(s):
            pygame.draw.ellipse(s, (*c, 255), (X - r * Z, Y - ry * Z, 2 * r * Z, 2 * ry * Z)); r2, y2 = r - e, ry - e
            pygame.draw.ellipse(s, (0, 0, 0, 0), (X - r2 * Z, Y - y2 * Z, 2 * r2 * Z, 2 * y2 * Z))
        t = pygame.Surface(self.s.get_size(), pygame.SRCALPHA); f(t); t.set_alpha(a); self.s.blit(t, (0, 0))
    def trait(self, a, b, c, e=1.0, al=255):
        dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy) or 1; nx, ny = -dy / n * e / 2, dx / n * e / 2
        self.poly([(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], c, al)
    def poser(self, surf, x, y, alpha=255):
        t = pygame.transform.smoothscale(self.s, (self.w, self.h))
        if alpha < 255: t.set_alpha(alpha)
        surf.blit(t, (round(x - self.ox), round(y - self.oy)))

PEAUX = [((246, 222, 184), (214, 172, 124), (140, 98, 78)), ((236, 206, 164), (198, 150, 104), (126, 86, 70)), ((250, 232, 202), (222, 188, 146), (150, 112, 92))]
CHAUME = [((244, 214, 138), (208, 164, 92), (134, 96, 70)), ((236, 200, 124), (194, 148, 82), (122, 86, 66)), ((248, 224, 156), (216, 178, 108), (144, 106, 78))]
BOIS = ((214, 172, 120), (158, 114, 78), (92, 64, 58))
def police(theme, nom, taille, k=3):
    f = theme.font_file(nom, taille)
    if not hasattr(f, "grand"): f.grand = pygame.font.Font(str(theme.data_dir() / "fonts" / theme.FONT_FILES[nom]), taille * k)
    return f
def ombre_au_sol(t, x, y, larg, haut, sol, a=105):
    """L'ombre couchee d'un volume : du pied vers l'oppose du soleil. sol = (x, y) du soleil a l'ecran."""
    n = math.hypot(*sol) or 1; dx, dy = -sol[0] / n, -sol[1] / n; px, py = -dy, dx; L = haut * 1.25
    pts = [(x - larg * .5, y), (x + larg * .5, y), (x + dx * L + px * larg * .16, y + dy * L * .8 + 1), (x + dx * L - px * larg * .16, y + dy * L * .8 + 1)]
    cx = sum(p[0] for p in pts) / 4; cy = sum(p[1] for p in pts) / 4; pts.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx)); t.poly(pts, OMBRE, a)
def tente(t, x, y, h, coul, sol, k=0, neige=False):
    l, m, d = PEAUX[k % 3]; w = h * .56; ap = (x + h * .03, y - h); dr = sol[0] > 0; ar = x + (w * .16 if dr else -w * .16)
    for i, q in ((-1, .16), (1, .20), (0, .05)): t.trait((ap[0], ap[1] + h * .10), (ap[0] + i * h * .13 + .01, ap[1] - h * q), BOIS[2], max(.7, h * .05))
    g = [(x - w, y), (x - w * .5, y + h * .10), (ar, y + h * .15), ap]; r = [(ar, y + h * .15), (x + w * .55, y + h * .09), (x + w, y - h * .01), ap]
    t.poly(g, m if dr else l); t.poly(r, l if dr else m); t.poly([(x - w, y), (x - w * .62, y + h * .07), ap] if dr else [(x + w, y), (x + w * .62, y + h * .06), ap], d if dr else d)
    if neige: t.poly([ap, (x - w * .45, y - h * .5), (x - w * .1, y - h * .42), (x + w * .15, y - h * .5), (x + w * .48, y - h * .44)], (250, 248, 244))
    # la bande peinte a la couleur du peuple
    def b(q, s): return (ap[0] + (x + s * w - ap[0]) * q, ap[1] + (y - ap[1]) * q)
    for q0, q1 in ((.60, .80),):
        t.poly([b(q0, -.95), (ar + (ap[0] - ar) * (1 - q0), y - h * (1 - q0) + h * .13), b(q0, .95), b(q1, .97), (ar + (ap[0] - ar) * (1 - q1), y - h * (1 - q1) + h * .14), b(q1, -.97)], coul)
        t.poly([b(q0, -.95), b(q0, -.6), b(q1, -.6), b(q1, -.97)] if dr else [b(q0, .95), b(q0, .6), b(q1, .6), b(q1, .97)], fonce(coul, .35))
    e = ar + (-.18 if dr else .18) * w; t.poly([(e - w * .20, y + h * .10), (e + w * .20, y + h * .13), (e + w * .04, y - h * .42)], (74, 50, 54))
def hutte(t, x, y, h, coul, sol, k=0, neige=False, marque=False):
    l, m, d = CHAUME[k % 3]; w = h * .60; dr = sol[0] >= 0; mur = h * .34
    t.poly([(x - w * .74, y - mur), (x + w * .74, y - mur), (x + w * .74, y), (x + w * .4, y + h * .07), (x - w * .4, y + h * .07), (x - w * .74, y)], (206, 172, 132)); t.poly([(x - w * .74, y - mur), (x - w * .18, y - mur), (x - w * .30, y + h * .07), (x - w * .4, y + h * .07), (x - w * .74, y)] if dr else [(x + w * .74, y - mur), (x + w * .18, y - mur), (x + w * .30, y + h * .07), (x + w * .4, y + h * .07), (x + w * .74, y)], (140, 106, 92))
    t.poly([(x - w * .15, y + h * .08), (x + w * .17, y + h * .08), (x + w * .15, y - mur * .75), (x - w * .13, y - mur * .75)], (70, 48, 52))
    ap = (x, y - h); base = y - mur + h * .08; pts = [(x - w, base), (x - w * .5, base + h * .07), (x, base + h * .09), (x + w * .5, base + h * .07), (x + w, base)]
    t.poly([ap] + pts, m); t.poly([ap, pts[0], pts[1], (x - w * .28, base + h * .08)] if dr else [ap, pts[4], pts[3], (x + w * .28, base + h * .08)], d); t.poly([ap, pts[4], pts[3], (x + w * .20, base + h * .085)] if dr else [ap, pts[0], pts[1], (x - w * .20, base + h * .085)], l)
    if neige: t.poly([ap, (x - w * .7, base - h * .20), (x - w * .3, base - h * .10), (x, base - h * .2), (x + w * .4, base - h * .09), (x + w * .72, base - h * .2)], (250, 248, 244))
    if marque: t.poly([(x - w * .16, y - h * .86), (x + w * .16, y - h * .86), (x + w * .30, y - h * .68), (x - w * .30, y - h * .68)], coul)
def maison(t, x, y, h, coul, sol, k=0, neige=False, tuile=False):
    """Une longue maison a deux pentes."""
    l, m, d = ((236, 160, 116), (200, 108, 78), (120, 62, 64)) if tuile else CHAUME[k % 3]; w = h * 1.05; mur = h * .38; dr = sol[0] >= 0
    t.poly([(x - w * .8, y - mur), (x + w * .8, y - mur), (x + w * .8, y), (x - w * .8, y)], (226, 200, 160) if tuile else (190, 152, 114)); t.poly([(x - w * .8, y - mur), (x - w * .45, y - mur), (x - w * .45, y), (x - w * .8, y)] if dr else [(x + w * .8, y - mur), (x + w * .45, y - mur), (x + w * .45, y), (x + w * .8, y)], (140, 106, 92))
    t.poly([(x - w * .06, y), (x + w * .2, y), (x + w * .2, y - mur * .8), (x - w * .06, y - mur * .8)], (70, 48, 52))
    t.poly([(x - w, y - mur * .72), (x + w, y - mur * .72), (x + w * .78, y - h), (x - w * .72, y - h)], m); t.poly([(x - w, y - mur * .72), (x - w * .5, y - mur * .72), (x - w * .38, y - h), (x - w * .72, y - h)] if dr else [(x + w, y - mur * .72), (x + w * .5, y - mur * .72), (x + w * .42, y - h), (x + w * .78, y - h)], d); t.poly([(x - w * .72, y - h), (x + w * .78, y - h), (x + w * .84, y - h * .86), (x - w * .78, y - h * .86)], l)
    if neige: t.poly([(x - w * .72, y - h), (x + w * .78, y - h), (x + w * .9, y - h * .62), (x + w * .3, y - h * .52), (x - w * .4, y - h * .62), (x - w * .9, y - h * .56)], (250, 248, 244))
def grenier(t, x, y, h, sol, neige=False):
    for i in (-.30, 0, .30): t.trait((x + i * h, y), (x + i * h, y - h * .42), BOIS[2], h * .08)
    hutte(t, x, y - h * .30, h * .80, (0, 0, 0), sol, 1, neige)
def personne(t, x, y, h, coul, k=0):
    peau = ((176, 116, 82), (206, 150, 112), (142, 92, 70))[k % 3]; hab = (coul, clair(coul, .35), (236, 214, 176), fonce(coul, .25))[k % 4]
    t.rond(x - h * .12, y + h * .02, h * .30, OMBRE, 80, h * .12); t.poly([(x - h * .17, y - h * .62), (x + h * .17, y - h * .62), (x + h * .26, y), (x - h * .26, y)], hab); t.poly([(x - h * .17, y - h * .62), (x - h * .03, y - h * .62), (x - h * .08, y), (x - h * .26, y)], fonce(hab, .30)); t.rond(x, y - h * .80, h * .19, peau); t.rond(x, y - h * .88, h * .185, (62, 44, 44), 255, h * .12)
def bete(t, x, y, h, sorte="aurochs", sens=1, sol=(1, -1)):
    c = {"aurochs": (92, 60, 54), "cheval": (190, 140, 92), "chevre": (236, 224, 204)}[sorte]; s = sens; o = fonce(c, .35); L = h * .62
    t.poly([(x - L * .8, y), (x + L * .8, y), (x + L * .4 - sol[0] * h * .6, y - sol[1] * h * .42), (x - L * .9 - sol[0] * h * .6, y - sol[1] * h * .42)], OMBRE, 90)
    for i in (-.55, -.35, .35, .55): t.trait((x + i * L * 1.2, y - h * .38), (x + i * L * 1.2, y), o, h * .10)
    t.poly([(x - L, y - h * .62), (x - L * .4, y - h * .74), (x + L * .3 * s + L * .1, y - h * .82), (x + L, y - h * .62), (x + L * .92, y - h * .34), (x - L * .92, y - h * .32)], c); t.poly([(x - L * .9, y - h * .64), (x - L * .4, y - h * .74), (x + L * .4, y - h * .82), (x + L * .9, y - h * .64), (x, y - h * .62)], clair(c, .28))
    hx = x + s * L * 1.22; hy = y - h * (.66 if sorte != "cheval" else .92); t.poly([(x + s * L * .75, y - h * .72), (hx, hy - h * .10), (hx + s * h * .16, hy + h * .14), (x + s * L * .8, y - h * .40)], c)
    if sorte == "aurochs": t.trait((hx - s * h * .02, hy - h * .08), (hx + s * h * .22, hy - h * .30), (244, 230, 200), h * .09); t.trait((hx - s * h * .06, hy - h * .08), (hx - s * h * .14, hy - h * .30), (244, 230, 200), h * .08)
def etendard(surf, theme, x, y, h, coul, texte, chef=False, taille=17, alpha=255, vers=1, souvenir=False):
    """La hampe et la toile : la couleur dit le peuple, le nombre dit les gens."""
    f = police(theme, "sans-black", taille); tw = lettres(f, texte, (0, 0, 0)).get_width() if texte else 14; w = max(tw + 13, 26); hh = taille + 5; H = h; t = Toile(w + 40, H + 30, 14 if vers > 0 else w + 26, H + 18)
    t.rond(0, 0, 3.4, OMBRE, 120, 1.6); t.trait((0, 0), (0, -H), (74, 52, 50), 2.6); t.trait((.5, 0), (.5, -H), (206, 164, 116), 1.1)
    c = coul; v = vers; y0 = -H + 1; q = hh * .16; b = [(0, y0), (v * w * .33, y0 + q * .55), (v * w * .66, y0 - q * .2), (v * (w + 2), y0 + q * .3), (v * (w - 5), y0 + hh * .5), (v * (w + 2), y0 + hh + q * .3), (v * w * .66, y0 + hh - q * .2), (v * w * .33, y0 + hh + q * .55), (0, y0 + hh)]
    t.poly([(px + 1.2, py + 1.8) for px, py in b], OMBRE, 90); bord = clair(c, .82); cx = v * w * .5; cy = y0 + hh * .5
    t.poly([(cx + (px - cx) * 1.07, cy + (py - cy) * 1.14) for px, py in b], bord); t.poly(b, c); t.poly([(v * w * .20, y0 + q * .4), (v * w * .42, y0 + q * .45), (v * w * .42, y0 + hh + q * .4), (v * w * .20, y0 + hh + q * .35)], clair(c, .13)); t.poly([(v * w * .70, y0 - q * .15), (v * w * .86, y0 + q * .05), (v * w * .86, y0 + hh + q * .05), (v * w * .70, y0 + hh - q * .15)], fonce(c, .16))
    if chef:
        for i in range(8): a = i * math.pi / 4; t.trait((0, -H - 4), (math.cos(a) * 7.4, -H - 4 + math.sin(a) * 7.4), (255, 224, 130), 1.7)
        t.rond(0, -H - 4, 4.9, (120, 74, 44)); t.rond(0, -H - 4, 4.1, (250, 190, 70)); t.rond(.8, -H - 4.9, 1.9, (255, 236, 170))
    else: t.rond(0, -H, 2.2, (120, 84, 62))
    t.poser(surf, x, y, alpha)
    if texte:
        fonc = 0.299 * c[0] + .587 * c[1] + .114 * c[2]; cc = fonce(c, .55); s = lettres(f, texte, (255, 252, 240)); o = lettres(f, texte, cc); tw = s.get_width(); px = x + v * w * .5 - tw / 2 - (0 if v > 0 else 0); py = y + y0 + hh * .5 - s.get_height() / 2
        for dx, dy in ((-1, 0), (1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)): surf.blit(o, (px + dx, py + dy))
        surf.blit(s, (px, py))
    return w
FUMEE = [(250, 244, 236)]
def fumee(surf, x, y, h, vent=-.5, force=1.0, teinte=None, graine=0):
    """Un fil de fumee : le foyer est allume, le clan mange."""
    teinte = teinte or FUMEE[0]; r = random.Random(graine); W = int(h * 1.8 + 60); t = pygame.Surface((W, int(h + 30)), pygame.SRCALPHA); X = W * .70 if vent < 0 else W * .30; n = 60; ep = max(1.0, h / 62)
    for i in range(n):
        q = i / (n - 1); px = X + vent * h * q ** 1.6 + math.sin(q * 7 + graine) * 3.4 * q * ep; py = h + 14 - h * q; rr = (1.2 + 6.4 * q) * ep; D = int(rr * 1.4) + 2; b = pygame.Surface((2 * D, 2 * D), pygame.SRCALPHA); pygame.draw.circle(b, (*teinte, min(255, int(40 * force * (1 - q) ** .8 + 3))), (D, D), rr * 1.35); pygame.draw.circle(b, (*teinte, min(255, int(54 * force * (1 - q) ** .8 + 3))), (D, D), rr * .8); t.blit(b, (px - D, py - D))
    k = pygame.transform.smoothscale(pygame.transform.smoothscale(t, (W // 2, t.get_height() // 2)), t.get_size()); surf.blit(k, (round(x - X), round(y - h - 14)))
def feu(t, x, y, r):
    for i in range(6): a = i * math.pi / 3; t.rond(x + math.cos(a) * r * 1.25, y + math.sin(a) * r * .72, r * .30, (126, 116, 120))
    t.poly([(x - r * .8, y + r * .3), (x + r * .8, y + r * .3), (x + r * .45, y - r * .7), (x + r * .1, y - r * 1.7), (x - r * .35, y - r * .8)], (232, 104, 40)); t.poly([(x - r * .42, y + r * .25), (x + r * .42, y + r * .25), (x + r * .08, y - r * .95)], (255, 214, 104))
def lueur(surf, x, y, r, c, a):
    n = 14; t = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
    for i in range(n): q = 1 - i / n; pygame.draw.circle(t, (*c, int(a * (1 - q) ** 1.4)), (r, r), max(1, int(r * q)))
    surf.blit(t, (x - r, y - r))
def cercle(surf, x, y, r, coul, choisi=False, alpha=255):
    """Le cercle du peuple au sol : on retrouve ses gens d'un coup d'oeil."""
    t = Toile(2 * r + 24, r * 1.4 + 24); t.rond(0, 0, r, coul, 58, r * .56); t.anneau(0, 0, r + 1.6, r * .56 + 1.4, clair(coul, .85), 1.6, 235); t.anneau(0, 0, r, r * .56, coul, 2.6)
    if choisi:
        R, Y = r + 6.5, r * .56 + 5.6
        for i in range(20):
            if i % 2: continue
            a0, a1 = i * math.pi / 10, (i + 1) * math.pi / 10; p = [(R * math.cos(a0 + (a1 - a0) * j / 5), Y * math.sin(a0 + (a1 - a0) * j / 5)) for j in range(6)]; q = [((R - 2.6) * math.cos(a0 + (a1 - a0) * j / 5), (Y - 2.4) * math.sin(a0 + (a1 - a0) * j / 5)) for j in range(6)]; t.poly(p + q[::-1], (255, 250, 232))
    t.poser(surf, x, y, alpha)
def clan(surf, theme, x, y, gens, coul, sol, e=1.0, chef=False, choisi=False, neige=False, graine=1, fum=True):
    """Un campement : des tentes selon les gens, un feu, quelques personnes, l'etendard."""
    r = random.Random(graine * 7 + gens); n = 2 if gens < 12 else 3 if gens < 30 else 4 if gens < 52 else 5; R = (25 + 3.2 * n) * e
    cercle(surf, x, y, R, coul, choisi); t = Toile(R * 2 + 60, R * 2 + 60); places = {2: [(-.42, -.10), (.40, -.02)], 3: [(-.50, .02), (-.02, -.30), (.50, -.02)], 4: [(-.58, .05), (-.20, -.32), (.27, -.30), (.60, .03)], 5: [(-.62, .06), (-.32, -.28), (.08, -.40), (.44, -.22), (.66, .10)]}[n]
    h = 25 * e
    for i, (a, b) in enumerate(places): ombre_au_sol(t, a * R, b * R, h * 1.0, h * (.98 if i % 2 else .86), sol)
    for i, (a, b) in enumerate(sorted(places, key=lambda q: q[1])): tente(t, a * R, b * R, h * (1.0 if i % 2 else .9), coul, sol, i + graine, neige)
    feu(t, 0, .20 * R, 3.0 * e)
    for i in range(min(5, 2 + n // 2 + 1)): a = (-.32, .30, -.12, .16, .5)[i] * R; b = (.24, .30, .42, .44, .34)[i] * R; personne(t, a, b, 8.6 * e, coul, i + graine)
    t.poser(surf, x, y)
    if fum: fumee(surf, x, y + .12 * R, 58 * e, -.45 if sol[0] >= 0 else .45, .62, graine=graine)
    etendard(surf, theme, x + R * .80, y + R * .34, 44 * e, coul, str(gens), chef, taille=round(17 * max(.92, e)))
    return R
def palissade(t, cx, cy, rx, ry, devant, sol, h=9.0):
    n = int(rx * 1.05); 
    for i in range(n):
        a = 2 * math.pi * i / n; s = math.sin(a)
        if (s > 0) != devant or (devant and abs(math.cos(a)) < .13): continue
        x, y = cx + rx * math.cos(a), cy + ry * s; L = math.cos(a) * sol[0] + s * sol[1] > -.15; c = BOIS[0] if (L if devant else not L) else BOIS[1]; w = 2 * math.pi * rx / n * .62
        t.poly([(x - w / 2, y), (x + w / 2, y), (x + w / 2, y - h * .85), (x, y - h * 1.08), (x - w / 2, y - h * .85)], c); t.poly([(x - w / 2, y), (x - w * .1, y), (x - w * .1, y - h * .95), (x - w / 2, y - h * .85)], fonce(c, .30))
def village(surf, theme, v, sol, e=1.0, neige=False, age=0, choisi=False, etat="paix"):
    """Un village : une hutte pour une douzaine de gens, ses greniers, sa palissade, son etendard."""
    x, y, coul, gens = v["x"], v["y"], tuple(v["couleur"]), v.get("gens", 60); bat = v.get("batiments", {}); r = random.Random(gens); n = max(5, min(12, round(gens / 16))); enc = v.get("enceinte", 0)
    rx = (26 + 3.0 * n) * e; ry = rx * .60; t = Toile(rx * 2 + 80, ry * 2 + 90); 
    cercle(surf, x, y, rx + (6 if enc else 4) * e, coul, choisi)
    t.rond(0, 0, rx * .98, (222, 194, 146) if not neige else (228, 224, 220), 225, ry * .98); t.rond(-rx * .1, ry * .1, rx * .6, (236, 212, 168) if not neige else (240, 238, 234), 200, ry * .5)
    if enc:
        for i in range(40):
            a = math.pi * 2 * i / 40; t.poly([(rx * math.cos(a) * 1.0, ry * math.sin(a)), (rx * math.cos(a + .17), ry * math.sin(a + .17)), (rx * math.cos(a + .17) - sol[0] * 8 * e, ry * math.sin(a + .17) - sol[1] * 7 * e), (rx * math.cos(a) - sol[0] * 8 * e, ry * math.sin(a) - sol[1] * 7 * e)], OMBRE, 26)
        palissade(t, 0, 0, rx, ry, False, sol, 9.5 * e)
    pos = [(0.0, -.62, "m")]; anneaux = [(.86, 10), (.44, 5)] if n > 9 else [(.72, 8)]
    k = 0
    for rr, m in anneaux:
        for i in range(m):
            a = 2 * math.pi * (i + .5 * (m % 2)) / m + .25; px, py = rr * math.cos(a), rr * math.sin(a) * .92
            if abs(px) < .20 and py > .1: continue
            if len(pos) < n + 1: pos.append((px * .86, py * .80, "h"))
    ng = min(3, bat.get("grenier", 0)); h = (18 if n > 9 else 19.5) * e; pos = [(a, b, "g" if k == "h" and i in (3, 6, 9)[:ng] else k) for i, (a, b, k) in enumerate(pos)]; pos.sort(key=lambda q: q[1])
    for a, b, k in pos: ombre_au_sol(t, a * rx, b * ry, h * (1.5 if k == "m" else 1.0), h, sol, 95)
    for i, (a, b, k) in enumerate(pos):
        if k == "m": maison(t, a * rx, b * ry + 2 * e, h * 1.18, coul, sol, i, neige, age > 0)
        elif k == "g": grenier(t, a * rx, b * ry, h * 1.0, sol, neige)
        elif age > 0 and i % 2: maison(t, a * rx, b * ry, h * .92, coul, sol, i, neige, i % 4 == 1)
        else: hutte(t, a * rx, b * ry, h * (.92 + .16 * r.random()), coul, sol, i, neige, i % 3 == 0)
    if etat == "faim": t.rond(0, 0, rx * .98, (206, 196, 178), 70, ry * .98)
    if etat != "faim": feu(t, 0, ry * .18, 3.1 * e)
    for i in range({"paix": 6, "faim": 2, "fievre": 0, "guerre": 0}[etat]): personne(t, (-.24, .20, -.10, .32, .06, -.36)[i] * rx, (.22, .30, .46, .10, .60, .04)[i] * ry, 7.6 * e, coul, i)
    if enc: palissade(t, 0, 0, rx, ry, True, sol, 9.5 * e)
    if etat == "guerre":
        for a, b in ((-.62, -.34), (.10, -.72), (.58, .06)):
            for q, cf in ((1.5, (226, 84, 34)), (1.0, (250, 150, 50)), (.55, (255, 226, 130))): X, Y, R = a * rx, b * ry, 7 * e * q; t.poly([(X - R, Y), (X + R, Y), (X + R * .8, Y - R * .9), (X + R * .35, Y - R * .7), (X + R * .1, Y - R * 2.1), (X - R * .3, Y - R * .9), (X - R * .75, Y - R * 1.3)], cf)
    t.poser(surf, x, y)
    if etat == "guerre":
        for i, (a, b) in enumerate(((-.62, -.50), (.10, -.90), (.58, -.10))): fumee(surf, x + a * rx, y + b * ry, (74, 80, 62)[i] * e, -.45 if sol[0] >= 0 else .45, 2.0, (46, 38, 50), i)
        return rx, ry
    if etat == "faim": return rx, ry
    if etat == "fievre":
        b = pygame.Surface((int(rx * 3), int(ry * 3)), pygame.SRCALPHA); q = random.Random(4)
        for i in range(26): a = q.uniform(0, 6.28); d = q.uniform(0, 1); pygame.draw.ellipse(b, (204, 204, 62, 84), (b.get_width() / 2 + math.cos(a) * rx * d - 30 * e, b.get_height() / 2 + math.sin(a) * ry * d - 9 * e, 60 * e, 18 * e))
        surf.blit(pygame.transform.smoothscale(pygame.transform.smoothscale(b, (b.get_width() // 8, b.get_height() // 8)), b.get_size()), (x - rx * 1.5, y - ry * 1.5))
    for i in range(3 if n > 9 else 2): fumee(surf, x + (-.40, .34, -.02)[i] * rx, y + (-.42, -.34, -.62)[i] * ry, (52, 60, 70)[i] * e, -.42 if sol[0] >= 0 else .42, .62, graine=i + 3)
    return rx, ry
def hameau(surf, v, sol, e=1.0, neige=False):
    """Un village dont on se souvient : pas de gens, pas de fumee ; il est pale."""
    t = Toile(90, 80); coul = tuple(v["couleur"]); vif = mel(coul, (120, 170, 190), .15); t.rond(0, 0, 21 * e, (196, 188, 168), 220, 12 * e); t.anneau(0, 0, 23.5 * e, 14 * e, clair(vif, .8), 1.4, 230); t.anneau(0, 0, 22.2 * e, 13 * e, vif, 2.4)
    for i, (a, b) in enumerate(((-11, -3), (1, -7), (12, -2), (-4, 5), (8, 6))): hutte(t, a * e, b * e, 12.5 * e, vif, sol, i, neige, i == 1)
    t.poser(surf, v["x"], v["y"], 215)
def signal(surf, theme, x, y, icone, grave, e=1.0):
    """Le mal se montre SUR le village : la meme couleur et la meme icone que l'alerte ; le grave a une pointe et tremble en rouge."""
    t = Toile(60 * e, 60 * e, 30 * e, 46 * e); c = (190, 48, 42) if grave else (214, 142, 30); t.rond(0, 1, 7 * e, OMBRE, 110, 2.6 * e)
    for q, d in ((1.16, (255, 250, 236)), (1.0, c)): r = 14 * q * e; t.rond(0, -24 * e, r, d); t.poly([(-r * .82, -24 * e + r * .55), (r * .82, -24 * e + r * .55), (0, (-1 + (q - 1) * 14) * e)], d)
    t.poser(surf, x, y); n = round(19 * e); ic = theme.icon(icone, n, (255, 250, 236)); surf.blit(ic, (round(x - n / 2), round(y - 24 * e - n / 2)))
def troupeau(surf, x, y, n, sorte, e, sol, graine=2, etale=1.0):
    r = random.Random(graine); t = Toile(150 * max(1, etale), 110 * max(1, etale)); p = sorted([(r.uniform(-44, 44) * etale, r.uniform(-22, 22) * etale) for _ in range(n)], key=lambda q: q[1])
    for a, b in p: bete(t, a, b, (10.5 if sorte != "chevre" else 7) * e, sorte, 1 if r.random() < .8 else -1, sol)
    t.poser(surf, x, y)
def pirogue(surf, x, y, e, coul, sens=1, voile=False):
    t = Toile(70, 60); s = sens; t.poly([(-15 * e, 3 * e), (15 * e, 3 * e), (10 * e, 6.5 * e), (-10 * e, 6.5 * e)], (20, 60, 96), 110); t.poly([(-15 * e, -1.5 * e), (15 * e, -2.5 * e), (10 * e, 4 * e), (-10 * e, 4 * e)], (150, 98, 66)); t.poly([(-15 * e, -1.5 * e), (15 * e, -2.5 * e), (13 * e, 0), (-13 * e, .8 * e)], (228, 182, 126))
    if voile: t.trait((0, 0), (0, -25 * e), (96, 66, 56), 1.8 * e); t.poly([(-9 * e, -24 * e), (10 * e, -22 * e), (12 * e, -5 * e), (-8 * e, -5 * e)], (250, 240, 216)); t.poly([(-9 * e, -17.5 * e), (11 * e, -16 * e), (11.5 * e, -10.5 * e), (-8.4 * e, -11 * e)], coul)
    else:
        for a in (-5, 5): personne(t, a * e, 1 * e, 8 * e, coul, 1 if a > 0 else 0)
    t.poser(surf, x, y); pygame.draw.arc(surf, (236, 248, 244), (x - 24 * e, y + 3 * e, 48 * e, 9 * e), 3.5, 5.9, 1)
