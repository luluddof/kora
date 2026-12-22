"""La trousse a dessin : du papier, de l'encre, des nombres droits, des boutons banals."""
import os, sys, json, math, unicodedata
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = "."
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
import pygame
from src.kora import theme
pygame.init(); pygame.display.set_mode((1536, 864))
W, H = 1536, 864
ICI = Path(__file__).resolve().parent; SORTIE = Path(ROOT) / "docs/maquettes/interface2"
PAPIER, PAPIER2, ENCRE, GRIS, ACCENT, VERT, ROUGE = (246, 240, 226), (233, 224, 203), (33, 29, 26), (100, 91, 82), (200, 67, 31), (47, 125, 70), (184, 39, 27)
TRAIT = (208, 197, 172); BLANC = (255, 252, 244)
LIEUX = json.loads((ICI / "lieux.json").read_text())
_P = {"r": "Regular", "m": "Medium", "b": "Bold", "x": "ExtraBold"}; _f = {}; TEXTES = []
def police(g, t):
    if (g, t) not in _f: _f[g, t] = pygame.font.Font(str(ICI / f"polices/AlegreyaSans-{_P[g]}.ttf"), t)
    return _f[g, t]
def pousse(f, t):
    """Une capitale accentuee (É, À) pousse toute la ligne vers le bas : de combien."""
    u = "".join(unicodedata.normalize("NFD", c)[0] if c in "ÉÈÊÀÂÎÔÇ" else c for c in t)
    return 0 if u == t else f.render(t, True, ENCRE).get_bounding_rect().bottom - f.render(u, True, ENCRE).get_bounding_rect().bottom
def larg(t, g, k): return police(g, k).size(t)[0]
def mot(s, t, g, k, col, x, y, a="g", halo=None):
    """Un texte, pose sur sa LIGNE (y : le pied des lettres). Rend le bord droit."""
    f = police(g, k); w = f.size(t)[0]; x = int(round(x - (w if a == "d" else w / 2 if a == "c" else 0))); Y = int(y) - f.get_ascent()
    if halo:
        h = f.render(t, True, halo)
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                if dx * dx + dy * dy <= 10: s.blit(h, (x + dx, Y + dy))
    im = f.render(t, True, col); s.blit(im, (x, Y - pousse(f, t))); TEXTES.append((t, k, x, Y, w, f.get_height(), col, bool(halo))); return x + w
def suite(s, x, y, *m):
    """Des morceaux a la suite : (texte, graisse, taille, couleur)."""
    for t, g, k, c in m: x = mot(s, t, g, k, c, x, y)
    return x
def para(s, t, g, k, col, x, y, w, pas=None):
    f = police(g, k); l = ""
    for m in t.split(" "):
        if l and f.size(l + " " + m)[0] > w: mot(s, l, g, k, col, x, y); y += pas or k + 4; l = m
        else: l = (l + " " + m).strip()
    mot(s, l, g, k, col, x, y); return y + (pas or k + 4)
def lisse(w, h, fn, k=4):
    g = pygame.Surface((int(w) * k, int(h) * k), pygame.SRCALPHA); fn(g, k); return pygame.transform.smoothscale(g.premul_alpha(), (int(w), int(h)))
def poser(s, im, x, y): s.blit(im, (int(x), int(y)), None, pygame.BLEND_PREMULTIPLIED)
def forme(s, x, y, w, h, fn, k=4): poser(s, lisse(w, h, fn, k), x, y)
def boite(s, x, y, w, h, fond=PAPIER, bord=None, r=8, ep=1.5, ombre=False):
    if ombre:
        def o(g, k): pygame.draw.rect(g, (20, 14, 8, 150), (14 * k, 14 * k, w * k, h * k), border_radius=int(r * k))
        g = pygame.Surface((w + 28, h + 28), pygame.SRCALPHA); pygame.draw.rect(g, (20, 14, 8, 120), (14, 14, w, h), border_radius=r); g = pygame.transform.gaussian_blur(g, 6); s.blit(g, (x - 14, y - 10))
    def f(g, k):
        R = g.get_rect()
        if bord: pygame.draw.rect(g, bord, R, border_radius=int(r * k)); R = R.inflate(-2 * ep * k, -2 * ep * k)
        pygame.draw.rect(g, fond, R, border_radius=int((r - (ep if bord else 0)) * k))
    forme(s, x, y, w, h, f)
def icone(s, nom, t, col, x, y): s.blit(theme.icon(nom, t, col), (int(x), int(y)))
def fleche(s, x, y, t, col, haut=False):
    """Une pointe ; (x, y) son coin haut gauche."""
    forme(s, x, y, t, t, lambda g, k: pygame.draw.polygon(g, col, [(0, t * k * .1), (t * k, t * k * .1), (t * k / 2, t * k * .92)] if not haut else [(0, t * k * .9), (t * k, t * k * .9), (t * k / 2, t * k * .08)]))
def croix(s, x, y, t, col, ep=2.6):
    def f(g, k):
        for a, b in (((2, 2), (t - 2, t - 2)), ((2, t - 2), (t - 2, 2))): pygame.draw.line(g, col, (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), int(ep * k))
    forme(s, x, y, t, t, f)
def jouer(s, x, y, t, col): forme(s, x, y, t, t, lambda g, k: pygame.draw.polygon(g, col, [(t * k * .12, 0), (t * k * .12, t * k), (t * k * .98, t * k / 2)]))
def bouton(s, x, y, w, h, t, plein=False, ic=None, k=19, dessin=None, clair=True):
    """Un bouton : un verbe. plein : le geste conseille."""
    boite(s, x, y, w, h, ACCENT if plein else BLANC, None if plein else ENCRE, 7)
    c = (255, 255, 255) if plein else ENCRE; f = police("b", k); L = f.size(t)[0] + (h * .5 + 8 if ic or dessin else 0); X = x + (w - L) / 2; Y = y + h / 2
    if ic: icone(s, ic, int(h * .56), c, X - 1, Y - h * .28); X += h * .5 + 8
    if dessin: dessin(s, X, Y - h * .22, int(h * .44), c); X += h * .5 + 8
    mot(s, t, "b", k, c, X, Y + k * .32)
    CLICS.append((x, y, w, h, t))
CLICS = []
def signe(n): return ("+" if n > 0 else "−" if n < 0 else "") + str(abs(n))
def ton(n): return VERT if n > 0 else ROUGE if n < 0 else GRIS
def fond(nom): return pygame.image.load(str(ICI / f"fond_{nom}.png")).convert()
def verifier(s, nom):
    """Rien sous 17 px, rien qui sort, rien qui se chevauche, contraste >= 4,5."""
    from collections import Counter
    vus = []
    for t, k, x, y, w, h, c, halo in TEXTES:
        if k < 17: print("  PETIT", k, t)
        if x < 0 or y < -6 or x + w > W or y + h > H + 4: print("  SORT", t, (x, y, w, h))
        r = pygame.Rect(x, y + int(h * .25), w, int(h * .5))
        for t2, r2 in vus:
            if r.colliderect(r2): print("  CHEVAUCHE", repr(t), repr(t2))
        vus.append((t, r))
        if not halo:
            z = pygame.Rect(x, y, w, h).clip(s.get_rect()); n = Counter(tuple(s.get_at((i, j)))[:3] for i in range(z.x, z.right, 2) for j in range(z.y + 3, z.bottom - 3, 2)); q = theme.contrast(c, n.most_common(1)[0][0])
            if q < 4.5: print(f"  CONTRASTE {q:.1f}", t)
    SORTIE.mkdir(parents=True, exist_ok=True); pygame.image.save(s, str(SORTIE / f"{nom}.png")); print(nom, len(TEXTES), "textes,", len(CLICS), "boutons, plus petit", min(k for _t, k, *_ in TEXTES)); TEXTES.clear(); CLICS.clear()
# ------------------------------------------------------------------ ce qui est pareil partout
def temps(s, x, y, vitesse, w=148):
    """Reprendre, et la vitesse : cinq cases numerotees."""
    bouton(s, x, y, w, 40, "Reprendre", True, dessin=jouer); X = mot(s, "Vitesse", "r", 18, GRIS, x + w + 22, y + 26) + 10
    for i in range(1, 6):
        on = i == vitesse; boite(s, X, y + 4, 30, 32, ENCRE if on else PAPIER2, None, 5); mot(s, str(i), "b", 18, PAPIER if on else ENCRE, X + 15, y + 26, "c"); X += 34
    return X
MENUS = (("savoir", "Savoirs"), ("peuples", "Voisins"), ("commerce", "Commerce"), ("armee", "Guerre"), ("couronne", "Décisions"), ("journal", "Journal"))
def menus(s, x, y, w=82, h=58):
    n = len(MENUS); boite(s, x, y, w * n, h, PAPIER, None, 8, ombre=True)
    for i, (ic, t) in enumerate(MENUS):
        X = x + i * w
        if i: pygame.draw.line(s, TRAIT, (X, y + 10), (X, y + h - 10))
        icone(s, ic, 24, ENCRE, X + w / 2 - 12, y + 7); mot(s, t, "m", 17, ENCRE, X + w / 2, y + h - 9, "c")
def pointille(s, pts, col, r=3, pas=13, blanc=PAPIER):
    """Un chemin : des points, cernes de clair."""
    reste = 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0); a = reste
        while a < d:
            X, Y = x0 + (x1 - x0) * a / d, y0 + (y1 - y0) * a / d
            forme(s, X - r - 2, Y - r - 2, 2 * r + 4, 2 * r + 4, lambda g, k: (pygame.draw.circle(g, blanc, ((r + 2) * k, (r + 2) * k), (r + 1.8) * k), pygame.draw.circle(g, col, ((r + 2) * k, (r + 2) * k), r * k))); a += pas
        reste = a - d
def anneau(s, x, y, r, col, ep=3): forme(s, x - r - 3, y - r - 3, 2 * r + 6, 2 * r + 6, lambda g, k: (pygame.draw.circle(g, ENCRE, ((r + 3) * k, (r + 3) * k), (r + 1.5) * k, int((ep + 3) * k)), pygame.draw.circle(g, col, ((r + 3) * k, (r + 3) * k), r * k, int(ep * k))))
def souris(s, x, y, t=26):
    P = [(0, 0), (0, .78), (.19, .61), (.32, .92), (.46, .86), (.33, .56), (.58, .55)]
    forme(s, x - 2, y - 2, t + 6, t + 6, lambda g, k: (pygame.draw.polygon(g, BLANC, [((2 + a * t) * k, (2 + b * t) * k) for a, b in P]), pygame.draw.lines(g, ENCRE, True, [((2 + a * t) * k, (2 + b * t) * k) for a, b in P], int(2 * k))))
