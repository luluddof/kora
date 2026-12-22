"""ESTAMPE : le monde est une gravure imprimee en couleurs. Un seul script refait toutes les images.
   python estampe.py [debut|pays|royaume|planete|hiver|age|detail|tout] [--carte]"""
import sys, math, json, random
from pathlib import Path
MOI = Path(__file__).resolve().parent
sys.path.insert(0, str(MOI.parent / "kit"))
from rendu import *
SORTIE = Path("./docs/maquettes/esthetique/estampe"); SORTIE.mkdir(parents=True, exist_ok=True)
SAISONS = dict(printemps=0, ete=1, automne=2, hiver=3)

_Vue = Vue
class Vue(_Vue):
    """la vue du kit, ou une vue a moi (le dossier vues/ d'a cote)."""
    def __init__(self, nom, racine=None):
        import rendu; garde = rendu.ICI
        if racine: rendu.ICI = racine
        try: super().__init__(nom)
        finally: rendu.ICI = garde

def flou(a, sigma):
    """Un flou gaussien separable (numpy)."""
    r = int(sigma * 3) + 1; k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma)); k /= k.sum()
    for ax in (0, 1):
        b = np.pad(a, [(r, r) if i == ax else (0, 0) for i in (0, 1)], "edge"); out = np.zeros_like(a)
        for i, w in enumerate(k): out += w * np.take(b, range(i, i + a.shape[ax]), ax)
        a = out
    return a

def agrandir(a, f, hh, ww):
    y = np.clip((np.arange(hh) + .5) / f - .5, 0, a.shape[0] - 1.001); x = np.clip((np.arange(ww) + .5) / f - .5, 0, a.shape[1] - 1.001)
    y0, x0 = y.astype(int), x.astype(int); fy, fx = (y - y0)[:, None].astype(np.float32), (x - x0)[None].astype(np.float32)
    A, B, C, D = a[y0][:, x0], a[y0][:, x0 + 1], a[y0 + 1][:, x0], a[y0 + 1][:, x0 + 1]
    return (A * (1 - fx) + B * fx) * (1 - fy) + (C * (1 - fx) + D * fx) * fy

def large_riviere(w): return {1: 1.5, 2: 2.6, 3: 3.8, 4: 5.0, 5: 6.4, 7: 9.0}.get(w, w * 1.25)

def ma_couche(v):
    """distance signee au bord des rivieres (2x), hauteur lissee, clairieres (objets), axe."""
    ww, hh = v.size; d = np.full((hh, ww), 90.0, np.float32); ax = np.full((hh, ww), 90.0, np.float32)
    for r in v.obj["rivieres"]:
        p = np.array(r["pts"], np.float32) * SS; half = large_riviere(r["large"]) * SS / 2; mar = 56
        x0, y0 = np.maximum(p.min(0) - mar, 0).astype(int); x1, y1 = np.minimum(p.max(0) + mar, (ww, hh)).astype(int)
        if x1 <= x0 or y1 <= y0: continue
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32); best = np.full(X.shape, 1e9, np.float32)
        for a, b in zip(p[:-1], p[1:]):
            e = b - a; LL = float(e @ e) + 1e-6; t = np.clip(((X - a[0]) * e[0] + (Y - a[1]) * e[1]) / LL, 0, 1)
            best = np.minimum(best, (X - a[0] - t * e[0]) ** 2 + (Y - a[1] - t * e[1]) ** 2)
        q = np.sqrt(best); s = (slice(y0, y1), slice(x0, x1)); d[s] = np.minimum(d[s], q - half); ax[s] = np.minimum(ax[s], q)
    h = v.c["hauteur"].astype(np.float32); f = 8; hp = h[:hh // f * f, :ww // f * f].reshape(hh // f, f, ww // f, f).mean((1, 3))
    hp = flou(hp, max(1.2, v.case_px * SS / f * .55)); hl = agrandir(hp, f, hh, ww)
    cl = np.zeros((hh, ww), np.float32); Y, X = np.ogrid[:hh, :ww]
    for o, rx, ry in clairieres(v): q = np.sqrt(((X - o[0] * SS) / (rx * SS)) ** 2 + ((Y - o[1] * SS) / (ry * SS)) ** 2); cl = np.maximum(cl, np.clip((1.22 - q) / .4, 0, 1))
    return np.stack([d, hl, cl, ax], -1).astype(np.float32)

def clairieres(v):
    for j in v.obj["jetons"]: yield (j["x"], j["y"] + 14), 50, 34
    for j in v.obj["villages"]:
        k = 1 if not j["souvenir"] else .6; yield (j["x"], j["y"] + 6), (92 if v.case_px > 12 else 62) * k, (60 if v.case_px > 12 else 40) * k

_COM = {}
def communes(v):
    """Ce qui ne change jamais : le bruit (une texture 3D) et les betes gravees."""
    if not _COM:
        import betes; r = np.random.default_rng(11).random((64, 64, 64), np.float32).astype(np.float16); x = ctx().texture3d((64, 64, 64), 1, r.tobytes(), dtype="f2"); x.filter = (moderngl.LINEAR, moderngl.LINEAR); x.repeat_x = x.repeat_y = x.repeat_z = True; _COM["tBruit"] = x
        a = betes.atlas(); a = np.concatenate([a, a[..., :1]], -1).astype(np.float16); y = ctx().texture((a.shape[1], a.shape[0]), 4, a.tobytes(), dtype="f2"); y.filter = (moderngl.LINEAR, moderngl.LINEAR); _COM["tBetes"] = y
    v.tex.update(_COM)

def carte(v, tirage=-1, epoque=1):
    if "tMien" not in v.tex:
        a = ma_couche(v); x = ctx().texture(v.size, 4, a.tobytes(), dtype="f4"); x.filter = (moderngl.NEAREST, moderngl.NEAREST); v.tex["tMien"] = x; v.mien = a; communes(v)
    c = v.obj["camera"]; U = dict(cam=(c["cx"] * SS, c["cy"] * SS, c["focal"] * SS, c["dist"]), rot=(math.cos(c["yaw"]), math.sin(c["yaw"]), math.cos(c["pitch"]), math.sin(c["pitch"])), tirage=tirage, epoque=epoque)
    a = v.nuancer((MOI / "encre.glsl").read_text(encoding="utf-8"), brut=True, **U)
    # BENC : la mediane de 7 images
    if "--ms" in sys.argv:
        t = [v.ms]
        for _ in range(8): v.nuancer((MOI / "encre.glsl").read_text(encoding="utf-8"), brut=True, **U); t.append(v.ms)
        v.ms = sorted(t)[len(t) // 2]; print(t)
    s = pygame.Surface(v.size); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s


# --------------------------------------------------------------------------- les objets sur la carte
import figures as F
from figures import ENCRE, PAPIER, VERMILLON, BRAISE, mel
theme = jeu_theme()
P2 = lambda *a: tuple(int(round(x * SS)) for x in a)
BLEU_PALE = (60, 92, 140)

from pygame import gfxdraw
def lisse_poly(s, pts, c):
    p = [(int(round(a)), int(round(b))) for a, b in pts]; gfxdraw.filled_polygon(s, p, c); gfxdraw.aapolygon(s, p, c)

def isolignes(f):
    """les lignes f = 0 d'un champ (marching squares), chainees."""
    a, b, c, d = f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]
    k = (a > 0) * 1 + (b > 0) * 2 + (c > 0) * 4 + (d > 0) * 8; ys, xs = np.nonzero((k > 0) & (k < 15)); nxt = {}
    for y, x in zip(ys.tolist(), xs.tolist()):
        A, B, C, D = float(a[y, x]), float(b[y, x]), float(c[y, x]), float(d[y, x]); q = int(k[y, x])
        N = lambda: ("h", y, x, x + A / (A - B), y); S = lambda: ("h", y + 1, x, x + D / (D - C), y + 1); O = lambda: ("v", y, x, x, y + A / (A - D)); E = lambda: ("v", y, x + 1, x + 1, y + B / (B - C))
        T = {1: [(O, N)], 2: [(N, E)], 3: [(O, E)], 4: [(E, S)], 5: [(O, N), (E, S)], 6: [(N, S)], 7: [(O, S)], 8: [(S, O)], 9: [(S, N)], 10: [(N, E), (S, O)], 11: [(S, E)], 12: [(E, O)], 13: [(E, N)], 14: [(N, O)]}[q]
        for u, v in T: u, v = u(), v(); nxt[u[:3]] = (u[3:], v[:3], v[3:])
    out = []
    while nxt:
        starts = set(nxt) - {v[1] for v in nxt.values()}; k0 = next(iter(starts)) if starts else next(iter(nxt)); line = [nxt[k0][0]]
        while k0 in nxt: _, k1, p = nxt.pop(k0); line.append(p); k0 = k1
        out.append(np.array(line, float))
    return out

def reguler(L, pas):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
    if d[-1] < pas * 2: return None
    n = max(2, int(d[-1] / pas)); t = np.linspace(0, d[-1], n + 1); return np.stack([np.interp(t, d, L[:, 0]), np.interp(t, d, L[:, 1])], 1)

def frontieres(v, s, motifs, fin=False):
    """Le ruban de chaque peuple : un trait d'encre dehors, sa couleur dedans, et des dents a lui."""
    z = v.c["zone"]; dz = v.c["d_zone"]; br = v.c["brume"]; q = 4; loin = v.case_px < 12; larg = 5.0 if loin else 8.0; col = v.c["zone_couleurs"]; hh, ww = z.shape
    for num in [int(n) for n in np.unique(z) if n >= 0]:
        m = z == num; sd = np.where(m, dz, -dz).astype(np.float32)[::q, ::q]; sd = flou(np.clip(sd, -40, 40), 1.6)
        for L in isolignes(sd - .5):
            L = reguler(L * q, 6.0 if loin else 7.5)
            if L is None: continue
            for _ in range(2): L[1:-1] = L[1:-1] * .5 + (L[:-2] + L[2:]) * .25
            T = np.gradient(L, axis=0); T /= np.hypot(*T.T)[:, None] + 1e-6; N = np.stack([-T[:, 1], T[:, 0]], 1); c0 = tuple(int(x) for x in col[num]); mo = motifs.get(num, num % 5)
            mid = L[len(L) // 2] + N[len(L) // 2] * 6; iy, ix = int(np.clip(mid[1], 0, hh - 1)), int(np.clip(mid[0], 0, ww - 1))
            if z[iy, ix] != num: N = -N
            ix = np.clip(L[:, 0].astype(int), 0, ww - 1); iy = np.clip(L[:, 1].astype(int), 0, hh - 1); etat = br[iy, ix]
            def bande(o0, o1, c, sel):
                for i in range(len(L) - 1):
                    if etat[i] in sel: lisse_poly(s, [tuple(L[i] + N[i] * o0), tuple(L[i + 1] + N[i + 1] * o0), tuple(L[i + 1] + N[i + 1] * o1), tuple(L[i] + N[i] * o1)], c)
            pale, fonce = mel(c0, (232, 220, 192), .38), mel(c0, ENCRE, .30)
            bande(-2.6 if not loin else -1.8, .6, ENCRE, (2,)); bande(0, larg, c0, (2,)); bande(-1.6, .4, mel(BLEU_PALE, ENCRE, .2), (1,)); bande(0, larg * .8, pale, (1,))
            if fin: bande(larg + 3, larg + 4.6, c0, (2,))
            for i in range(1, len(L) - 1, 2):
                if not etat[i]: continue
                c = c0 if etat[i] == 2 else pale; k = 1.0 if etat[i] == 2 else .75; o, t, n = L[i], T[i], N[i]; a = larg * (1 if etat[i] == 2 else .8)
                pt = lambda u, w: tuple(o + t * u * k + n * (a - .8 + w * k))
                if loin: lisse_poly(s, [pt(-3.5, 0), pt(3.5, 0), pt(0, 6)], c)
                elif mo == 0: lisse_poly(s, [pt(-6.2, 0), pt(6.2, 0), pt(0, 12)], c)
                elif mo == 4: lisse_poly(s, [pt(0, 1.5), pt(5.4, 7.5), pt(0, 13.5), pt(-5.4, 7.5)], c)
                elif mo == 1: pygame.draw.circle(s, c, pt(0, 6.0), 3.6 * k)
                elif mo == 2: lisse_poly(s, [pt(-2.4, 0), pt(2.4, 0), pt(2.4, 10), pt(-2.4, 10)], c)
                elif mo == 3: lisse_poly(s, [pt(-6, 0), pt(-1, 0), pt(6, 9), pt(1, 9)], c)
                else: lisse_poly(s, [pt(0, 2), pt(4.4, 7), pt(0, 12), pt(-4.4, 7)], c)

def rendre_rivieres(v, s, avant):
    a = pygame.surfarray.pixels3d(s); b = pygame.surfarray.pixels3d(avant); m = ((v.mien[..., 0] < 3.8) | ((v.c["d_cote"] < 3.5) & (v.c["d_cote"] > -5))).T & (v.c["brume"].T > 0); a[m] = b[m]; del a, b

def coller(s, im, x, y, ox, oy): s.blit(im, (int(x * SS - ox * SS), int(y * SS - oy * SS)))

class Textes:
    """Les textes se posent a la fin, a la taille de l'ecran : nets."""
    def __init__(self): self.l = []
    def __call__(self, t, x, y, police="sans-bold", px=16, c=ENCRE, ancre="g", halo=None, esp=0, larg=None):
        self.l.append((t, x, y, police, px, c, ancre, halo, esp)); return self.mesure(t, police, px, esp)
    @staticmethod
    def rendu(t, police, px, c, esp):
        f = theme.font_file(police, px)
        if not esp and " " in t: # l'espace de la police grasse est trop etroite : on lit « unsavoir »
            m = [f.render(a, True, c) for a in t.split(" ")]; e = max(f.size(" ")[0], round(px * .30)); o = pygame.Surface((sum(a.get_width() for a in m) + e * (len(m) - 1), f.get_height()), pygame.SRCALPHA); x = 0
            for a in m: o.blit(a, (x, 0)); x += a.get_width() + e
            return o
        if not esp: return f.render(t, True, c)
        g = [f.render(ch, True, c) for ch in t]; w = sum(a.get_width() + esp for a in g) - esp; o = pygame.Surface((w, f.get_height()), pygame.SRCALPHA); x = 0
        for a in g: o.blit(a, (x, 0)); x += a.get_width() + esp
        return o
    def mesure(self, t, police, px, esp=0): return self.rendu(t, police, px, ENCRE, esp).get_width()
    def poser(self, s, k=1):
        for t, x, y, police, px, c, ancre, halo, esp in self.l:
            x, y, px, esp, halo = x * k, y * k, px * k, esp * k, (halo[0], halo[1] * k) if halo else None
            im = self.rendu(t, police, px, c, esp); w, h = im.get_size(); x = x - (w if ancre == "d" else w / 2 if ancre == "c" else 0); y = y - h / 2
            if halo:
                hc, hr = halo; b = self.rendu(t, police, px, hc, esp)
                for i in range(20): a = i * math.tau / 20; s.blit(b, (round(x + hr * math.cos(a)), round(y + hr * math.sin(a))))
                for i in range(12): a = i * math.tau / 12; s.blit(b, (round(x + hr * .5 * math.cos(a)), round(y + hr * .5 * math.sin(a))))
            s.blit(im, (round(x), round(y)))

def bord_taille(x, y, w, h, seed=0, j=.9, pas=46, coin=0):
    """un rectangle coupe a la main : ses bords ne sont pas tout a fait droits."""
    r = random.Random(seed * 7919 + int(w) * 31 + int(h)); P = []
    def cote(x0, y0, x1, y1):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / pas))
        for i in range(n): t = i / n; P.append((x0 + (x1 - x0) * t + r.uniform(-j, j), y0 + (y1 - y0) * t + r.uniform(-j, j)))
    cote(x, y, x + w, y); cote(x + w, y, x + w, y + h); cote(x + w, y + h, x, y + h); cote(x, y + h, x, y); return P

class Interface:
    def __init__(self, s, T, saison, epoque): self.s, self.T, self.sa, self.ep = s, T, saison, epoque; self.papier = (247, 238, 216); self.gris = mel(ENCRE, self.papier, .33)
    def forme(self, pts, c): lisse_poly(self.s, [(a * SS, b * SS) for a, b in pts], c)
    def papier_(self, x, y, w, h, seed=0, fond=None, trait=1.6, ombre=3):
        """une feuille : l'ombre est une encre, pas un flou."""
        P = bord_taille(x, y, w, h, seed); o = pygame.Surface((int((w + 14) * SS), int((h + 14) * SS)), pygame.SRCALPHA); dx, dy = x - 4, y - 4
        if ombre: pygame.draw.polygon(o, (22, 18, 28, 150), [((a - dx + ombre * .7) * SS, (b - dy + ombre) * SS) for a, b in P])
        self.s.blit(o, P2(dx, dy)); self.forme(P, ENCRE); r = bord_taille(x + trait, y + trait, w - 2 * trait, h - 2 * trait, seed); self.forme(r, fond or self.papier)
        if self.ep == 2: # le burin : un double filet
            q = [P2(*p) for p in bord_taille(x + 5, y + 5, w - 10, h - 10, seed, j=0)]; pygame.draw.lines(self.s, mel(ENCRE, self.papier, .35), True, q, 1)
    def trait(self, x0, y0, x1, y1, w=1.4, c=ENCRE): dx, dy = x1 - x0, y1 - y0; l = math.hypot(dx, dy) or 1; nx, ny = -dy / l * w / 2, dx / l * w / 2; self.forme([(x0 + nx, y0 + ny), (x1 + nx * .7, y1 + ny * .7), (x1 - nx * .7, y1 - ny * .7), (x0 - nx, y0 - ny)], c)
    def rond(self, x, y, r, c): lisse_poly(self.s, [(x * SS + r * SS * math.cos(i * math.tau / 48), y * SS + r * SS * math.sin(i * math.tau / 48)) for i in range(48)], c)
    def icone(self, k, x, y, t, c=ENCRE): im = theme.icon(k, int(t * SS), c); self.s.blit(im, (int(x * SS - im.get_width() / 2), int(y * SS - im.get_height() / 2)))
    def jauge(self, x, y, w, frac, c=ENCRE, h=6, repere=None):
        self.forme(bord_taille(x, y, w, h, 3, .3), mel(self.papier, ENCRE, .18)); self.forme(bord_taille(x, y, max(3, w * frac), h, 4, .3), c)
        if repere is not None: self.trait(x + w * repere, y - 4, x + w * repere, y + h + 4, 1.6)
    # --- les morceaux
    ANNEE = [((233, 150, 158), (102, 173, 107)), ((236, 188, 64), (64, 148, 84)), ((178, 55, 33), (228, 163, 62)), ((228, 233, 236), (45, 74, 120))]
    def haut(self, saison, titre, age, an, semaine, vitesse, savoir, chiffres, presse=False):
        s, T = self.s, self.T; w = 322; self.papier_(-6, -6, w, 76, 1); ink = self.ANNEE[saison]
        self.rond(36, 32, 25, ENCRE); self.rond(36, 32, 23, ink[0] if saison != 3 else ink[1]); self.icone(("printemps", "ete", "automne", "hiver")[saison], 36, 32, 30, PAPIER if saison != 1 else ENCRE)
        T(titre, 72, 18, "sc-black", 28); n = T(f"an {an} · semaine {semaine}", 73, 41, "sans-bold", 16); T(age, 302, 41, "sc-bold", 15, self.gris, "d")
        # l'annee : quatre encres, et le jour ou l'on est
        x0, L, y = 73, 229, 55
        for q in range(4):
            a, b = self.ANNEE[q]; X = x0 + q * L / 4; self.forme(bord_taille(X, y, L / 4 - 2, 6, q, .3), a); self.forme([(X, y + 6), (X + L / 4 - 2, y + 6), (X + L / 4 - 2, y + 2.5)], b)
        X = x0 + L * (semaine - .5) / 52; self.forme([(X - 5, y - 5.5), (X + 5, y - 5.5), (X, y + 2)], ENCRE); self.trait(X, y - 2, X, y + 8, 1.8)
        # le temps
        x, w = 640, 258; self.papier_(x, -6, w, 58, 2); self.rond(x + 30, 24, 17, ENCRE); self.forme([(x + 25, 15), (x + 25, 33), (x + 40, 24)], PAPIER)
        for i in range(5):
            X = x + 66 + i * 25; on = i + 1 == vitesse
            if on: self.forme(bord_taille(X - 11, 12, 22, 24, i, .5), ENCRE)
            T(str(i + 1), X, 24, "sans-black", 18, PAPIER if on else self.gris, "c")
        T("pause", x + w - 34, 24, "sc-bold", 17, ENCRE, "c")
        # les nombres
        cols = [28 + 20 + T.mesure(a[1], 'sans-black', 19) + (16 if a[3] else 0) for a in chiffres]; cols = [max(76, a) for a in cols]; w = sum(cols) + 4 + 182; x = W - w; self.papier_(x, -6, w + 8, 58, 3)
        if savoir[0] is None: self.forme(bord_taille(x + 10, 8, 158, 32, 5, .5), ENCRE); self.forme(bord_taille(x + 11.5, 9.5, 155, 29, 5, .5), BRAISE); self.icone("savoir", x + 28, 24, 22); T("Choisir un savoir", x + 43, 24, "sans-bold", 16)
        else: self.icone("savoir", x + 26, 24, 26); T(savoir[0], x + 46, 16, "sans-bold", 16); self.jauge(x + 46, 29, 112, savoir[1])
        for i, (ic, val, nom, sens) in enumerate(chiffres):
            X = x + 184 + sum(cols[:i]); self.icone(ic, X + 13, 17, 22); T(val, X + 28, 17, "sans-black", 19); T(nom, X + 28, 36, "sans-medium", 14, self.gris)
            if sens: q = X + 30 + T.mesure(val, "sans-black", 19); self.forme([(q, 21), (q + 9, 21), (q + 4.5, 13)] if sens > 0 else [(q, 13), (q + 9, 13), (q + 4.5, 21)], (62, 120, 74) if sens > 0 else VERMILLON)
    def onglets(self, noms, actif=()):
        for i, (ic, nom) in enumerate(noms):
            y = 86 + i * 58; on = nom in actif; self.papier_(W - 72, y, 82, 52, 10 + i, fond=None); c = ENCRE
            self.icone(ic, W - 35, y + 20, 26, c); self.T(nom, W - 35, y + 41, "sans-bold", 14, c, "c")
            if on: self.rond(W - 70, y + 3, 7, ENCRE); self.rond(W - 70, y + 3, 5.4, BRAISE)
    def alertes(self, l, y=88):
        """une affaire, une ligne ; ce qui presse est rouge ; la meche dit le temps qui reste."""
        for i, (ic, txt, sem, grave) in enumerate(l):
            Y = y + i * 45; w = 286; self.papier_(-6, Y, w, 38, 30 + i, fond=VERMILLON if grave else None); c = PAPIER if grave else ENCRE
            self.icone(ic, 21, Y + 19, 25, c); self.T(txt, 41, Y + (14 if sem else 19), "sans-bold", 17, c)
            if sem:
                L = 222 * min(1, sem / 16); self.trait(41, Y + 29, 41 + L, Y + 29, 1.8, c); X = 41 + L; self.forme([(X - 2, Y + 32), (X - 3.4, Y + 28), (X + .4, Y + 21), (X + 4, Y + 28), (X + 2.4, Y + 32)], ENCRE if grave else VERMILLON); self.forme([(X - .8, Y + 31), (X - 1.2, Y + 29), (X + .4, Y + 25.5), (X + 2, Y + 29), (X + 1.2, Y + 31)], BRAISE)
                self.T(f"{sem} sem.", 270, Y + 14, "sans-bold", 15, c, "d")
    def influence(self, y=822): self.papier_(-6, y, 146, 34, 50); self.icone("zones", 22, y + 17, 22); self.T("Influence", 40, y + 17, "sans-bold", 16); self.forme([(118, y + 21), (130, y + 21), (124, y + 13)], ENCRE)
    def fiche(self, vignette, titre, sous, lignes, bas, x=0, y=664, w=432, h=146):
        self.papier_(x - 6, y, w, h, 60); fx, fy, fw, fh = x + 8, y + 12, 104, h - 24
        ink = self.ANNEE[self.sa]; self.forme(bord_taille(fx, fy, fw, fh, 1, .5), ENCRE); r = pygame.Rect(*P2(fx + 1.6, fy + 1.6, fw - 3.2, fh - 3.2)); old = self.s.get_clip(); self.s.set_clip(r); self.s.fill(ink[1] if self.sa != 3 else ink[0], r)
        cx, cy = fx + fw / 2, fy + fh * .43; self.rond(cx + 8, cy, 35, ink[0] if self.sa != 3 else ink[1])
        for i in range(5): self.trait(fx, fy + fh * .74 + i * 6.4, fx + fw, fy + fh * .72 + i * 6.4, 1 + i * .75, mel(ink[1] if self.sa != 3 else ink[0], ENCRE, .55))
        im, ox, oy = vignette; coller(self.s, im, cx, fy + fh - 9, ox, oy); self.s.set_clip(old)
        X = x + 126; self.T(titre, X, y + 25, "sc-black", 23); self.T(sous, w - 24, y + 26, "sans-bold", 16, ENCRE, "d"); self.trait(X, y + 40, w - 24, y + 39, 1.8)
        ww = (w - 24 - X - 18) / len(lignes)
        for i, (nom, val, frac, rep, c) in enumerate(lignes):
            a = X + i * (ww + 18 / max(1, len(lignes) - 1) if len(lignes) > 1 else 0); self.T(nom, a, y + 55, "sans-medium", 15, self.gris); self.T(val, a + ww, y + 55, "sans-black", 17, ENCRE, "d"); self.jauge(a, y + 67, ww, frac, c or ENCRE, 7, rep)
        for i, (ic, on, n) in enumerate(bas):
            a = X + 15 + i * (w - 24 - X - 30) / max(1, len(bas) - 1); b = y + 109; H2 = 20 if n else 16
            if on: self.forme(bord_taille(a - 15, b - H2, 30, 2 * H2, i, .4), ENCRE); self.forme(bord_taille(a - 13.6, b - H2 + 1.4, 27.2, 2 * H2 - 2.8, i, .4), self.papier)
            self.icone(ic, a, b - (6 if n else 0), 21, ENCRE if on else mel(ENCRE, self.papier, .62))
            if n: self.T(str(n), a, b + 12, "sans-black", 14, ENCRE, "c")

def plaque(ui, x, y, nombre, c, moi=True):
    """le nombre de gens : une petite etiquette de papier, une bande a la couleur du peuple."""
    w = ui.T.mesure(nombre, "sans-black", 16) + 17; ui.forme(bord_taille(x - w / 2 - 1.4, y - 10.4, w + 2.8, 20.8, 2, .4), ENCRE); ui.forme(bord_taille(x - w / 2, y - 9, w, 18, 2, .3), ui.papier); ui.forme([(x - w / 2, y - 9), (x - w / 2 + 6.5, y - 9), (x - w / 2 + 6.5, y + 9), (x - w / 2, y + 9)], c)
    ui.T(nombre, x + 3.5, y, "sans-black", 16, ENCRE, "c")

def cachet(ui, x, y, ic, c=VERMILLON): ui.rond(x, y, 13.6, ENCRE); ui.rond(x, y, 12.2, PAPIER); ui.rond(x, y, 10.8, c); ui.icone(ic, x, y, 15, PAPIER)

NOMS = {"L I L I M A E": "Lilimae", "T A E": "Tae", "A R M A E": "Armae"}
def scene(nom, tirage=-1, epoque=1, habillage=True):
    v = Vue(nom); s = carte(v, tirage, epoque); ms = v.ms; T = Textes(); sa = tirage if tirage >= 0 else int(np.bincount(v.c["saison"][v.c["brume"] > 0]).argmax()); neige = sa == 3
    moi = v.obj["joueur"]["peuple"]; loin = v.case_px < 12
    avant = s.copy(); frontieres(v, s, {0: 0 if moi == "Kora" else 4}, fin=epoque == 2); rendre_rivieres(v, s, avant); ui = Interface(s, T, sa, epoque)
    O = v.obj; chef = {0}; tous = []
    for j in O["jetons"]: tous.append((j["y"], "clan", j))
    for j in O["villages"]: tous.append((j["y"], "village", j))
    pops = {"debut": {(768, 458): 15, (795, 634): 17, (533, 621): 17, (477, 311): 18}, "pays": {(888, 332): 31, (645, 569): 57, (672, 369): 50, (869, 529): 60, (729, 302): 48}}.get(nom, {})
    for _, g, j in sorted(tous, key=lambda a: a[0]):
        x, y, c = j["x"], j["y"], tuple(j["couleur"])
        if g == "clan":
            n = pops.get((x, y), 20); est_chef = nom == "debut" and (x, y) == (768, 458)
            if est_chef: # la bande choisie : un cercle taille au couteau
                for i in range(18): a, b = i * math.tau / 18, (i + .62) * math.tau / 18; pygame.draw.polygon(s, PAPIER, [P2(x + r * math.cos(t), y + 13 + r * .46 * math.sin(t)) for r, t in ((52, a), (52, (a + b) / 2), (52, b), (46, b), (46, (a + b) / 2), (46, a))])
            cu = F.groupe(n, c, est_chef, seed=n + (x % 5)); coller(s, F.tirer(cu), x, y + 14, cu.ox, cu.h - cu.oy); plaque(ui, x, y + 26, str(n), c)
        elif j["souvenir"]:
            cu = F.village(mel(c, (200, 200, 190), .25), 1, 1, 0, feu=False, seed=int(x) % 9, age=epoque); im = F.tirer(cu, papier=(231, 220, 192)); k = .62 if not loin else .42; im = pygame.transform.smoothscale(im, (int(im.get_width() * k), int(im.get_height() * k)))
            voile = pygame.Surface(im.get_size(), pygame.SRCALPHA); voile.fill((255, 255, 255, 178)); im.blit(voile, (0, 0), special_flags=pygame.BLEND_RGBA_MULT); coller(s, im, x, y + 12 * k, cu.ox * k, (cu.h - cu.oy) * k)
        else:
            b = j["batiments"]; cu = F.village(c, b.get("huttes", 1), b.get("grenier", 0), b.get("palissade", 0), b.get("atelier", 0), neige, epoque, vivres=.55); im = F.tirer(cu); k = (1.28 if nom == 'pays' else 1.12) if not loin else .80
            if k != 1: im = pygame.transform.smoothscale(im, (int(im.get_width() * k), int(im.get_height() * k)))
            coller(s, im, x, y + 12 * k, cu.ox * k, (cu.h - cu.oy) * k); plaque(ui, x, y + (35 if b.get("palissade") else 26) * k, str(j["gens"]), c)
            cachet(ui, x + 48 * k, y - 28 * k, "epidemie" if nom != "pays" else "famine")
    for e in O["etiquettes"]:
        t = e["texte"]
        if " " not in t or not 0 < e["y"] < H: continue
        grand = t.replace(" ", "") == moi.upper(); c0 = min(O["villages"], key=lambda j: (j["x"] - e["x"]) ** 2 + (j["y"] - e["y"]) ** 2); c = tuple(c0["couleur"])
        if grand: T(t.replace(" ", ""), c0["x"] + (4 if not loin else 0), c0["y"] - (98 if not loin else 66), "sc-black", 32 if not loin else 25, mel(c, ENCRE, .78), "c", (PAPIER, 3), 5)
        else: T(t.replace(" ", ""), c0["x"], c0["y"] + (-42 if not loin else 30 if t.startswith("L") else -28), "sc-bold", 19 if not loin else 16, mel(c, ENCRE, .62), "c", ((236, 227, 202), 2), 3)
    if habillage: habiller(nom, ui, v, sa, epoque)
    if not habillage and nom == 'debut': return s, ms, T
    out = pygame.transform.smoothscale(s, (W, H)); T.poser(out); return out, ms, s

def habiller(nom, ui, v, sa, epoque):
    vj = next((j for j in v.obj["villages"] if j.get("a_moi")), None); rouge, sarcelle = (220, 70, 70), (60, 190, 190); titre = ("Printemps", "Été", "Automne", "Hiver")[sa]
    def vig(cu, k=1.0, trait=.9):
        im = F.tirer(cu, trait=trait)
        if k != 1: im = pygame.transform.smoothscale(im, (int(im.get_width() * k), int(im.get_height() * k)))
        return im, cu.ox * k, (cu.h - cu.oy) * k
    O7 = [("savoir", "Savoirs"), ("tribu", "Tribu"), ("peuples", "Peuples"), ("journal", "Journal"), ("couronne", "Décisions"), ("combat", "Guerre"), ("commerce", "Commerce")]
    if nom == "debut":
        ui.haut(sa, titre, "Âge tribal", 3, 40, 1, ("Propulseur", .47), [("vivres", "670", "vivres", 1), ("gens", "67", "gens", 0), ("prestige", "30", "prestige", 0)])
        ui.alertes([("tribu", "Savoir camper  1 / 4", 0, False)]); ui.onglets(O7[:5])
        ui.fiche(vig(F.marcheur(74, sarcelle, "chef")), "Bande d'Ilta", "15 personnes", [("Vivres", "150", 1.0, None, (62, 120, 74)), ("Collecte", "53 / 15", 1.0, .5, (62, 120, 74))],
                 [("scinder", False, 0), ("reunir", True, 0), ("pas", True, 0), ("chasse", False, 0), ("hutte", False, 0), ("camp", False, 0), ("deposer", False, 0), ("honorer", False, 0), ("herbes", False, 0)])
    elif nom == "pays":
        sem = 36 if sa == 2 else 46
        ui.haut(sa, titre, "Néolithique", 20, sem, 3, (None, 0), [("vivres", "8425", "vivres", 1 if sa == 2 else -1), ("gens", "362", "gens", 0), ("prestige", "100", "prestige", 0)])
        ui.alertes([("grenier", "Disette en vue à Anmae", 0, True), ("troupeau", "Le grand troupeau", 3, False), ("ble", "Manger les semences ?", 16, False)]); ui.onglets(O7, ("Décisions",))
        ui.fiche(vig(F.village(rouge, 1, 1, 0, neige=sa == 3), .78), "Anmae", "116 personnes", [("Vivres", "2767", .46, .62, VERMILLON), ("Récolte", "2559", .85, None, None)], [(i, True, 1) for i in ("grenier", "hutte", "feu", "peche", "eau", "totem", "deposer")])
    else:
        ui.haut(sa, "Printemps sec", "Néolithique" if epoque < 2 else "Le bronze", 48, 11, 1, (None, 0), [("vivres", "1439", "vivres", 0), ("gens", "200", "gens", 0), ("pieces", "121", "sicles", 0), ("prestige", "99", "prestige", 0)])
        ui.alertes([("epidemie", "La fièvre au village", 10, True), ("peuples", "Une offre d'alliance", 10, False), ("grenier", "Disette en vue à Ilsen", 0, False)]); ui.onglets([O7[0], ("village", "Village")] + O7[2:] + [("tresor", "Trésor"), ("balance", "Pays")], ("Décisions",))
        ui.fiche(vig(F.village(sarcelle, 6, 3, 3, 2, age=epoque), .70), "Ilsen", "200 personnes", [("Vivres", "1439", .30, .55, VERMILLON), ("Récolte", "4619", .56, None, None)], [("hutte", True, 6), ("grenier", True, 3), ("palissade", True, 3), ("peche", True, 3), ("poterie", True, 2), ("combat", True, 1), ("deposer", True, 1)])
    ui.influence()

def ruban(s, L, c0, mo, guerre=False):
    """un bout de frontiere, pour la planche (en pixels 2x)."""
    L = reguler(np.array(L, float), 7.5); T = np.gradient(L, axis=0); T /= np.hypot(*T.T)[:, None]; N = np.stack([-T[:, 1], T[:, 0]], 1); a = 8
    for o0, o1, c in ((-2.6, .6, ENCRE), (0, a, c0)):
        for i in range(len(L) - 1): lisse_poly(s, [tuple(L[i] + N[i] * o0), tuple(L[i + 1] + N[i + 1] * o0), tuple(L[i + 1] + N[i + 1] * o1), tuple(L[i] + N[i] * o1)], c)
    for i in range(1, len(L) - 1, 2):
        o, t, n = L[i], T[i], N[i]; pt = lambda u, w: tuple(o + t * u + n * (a - .8 + w))
        F_ = {0: [(-6.2, 0), (6.2, 0), (0, 12)], 1: [(3.8 * math.cos(q * math.tau / 14), 6.5 + 3.8 * math.sin(q * math.tau / 14)) for q in range(14)], 2: [(-2.4, 0), (2.4, 0), (2.4, 11), (-2.4, 11)], 3: [(-6, 0), (-1, 0), (6, 10), (1, 10)], 4: [(0, 1.5), (5.4, 7.5), (0, 13.5), (-5.4, 7.5)]}[mo]
        lisse_poly(s, [pt(*q) for q in F_], c0)
        if guerre and i % 4 == 1: pf = lambda u, w: tuple(o + t * u - n * w); lisse_poly(s, [pf(-7.5, 1), pf(7.5, 1), pf(0, 27)], ENCRE); lisse_poly(s, [pf(-4.6, 2.4), pf(4.6, 2.4), pf(0, 20)], VERMILLON)

def langage():
    """La planche : ce que l'estampe sait dire sans un mot."""
    s = pygame.Surface((W * SS, H * SS)); fond = (240, 229, 203); s.fill(fond); T = Textes(); ui = Interface(s, T, 2, 1); R_, S_ = (220, 70, 70), (60, 190, 190); ocre, vert = (226, 164, 66), (102, 146, 116)
    def tuile(nom, tir, ep, src, x, y, w, h):
        v = Vue(nom if nom != "age" else "royaume"); c = carte(v, tir, ep); r = c.subsurface(pygame.Rect(*P2(*src))); r = pygame.transform.smoothscale(r, P2(w, h)); lisse_poly(s, [P2(a, b) for a, b in bord_taille(x - 2, y - 2, w + 4, h + 4, 3, .6)], ENCRE); s.blit(r, P2(x, y))
    def titre(t, x, y, sous=""): n = T(t, x, y, "sc-black", 22); T(sous, x + n + 12, y + 2, "sans-medium", 16, ui.gris) if sous else None
    titre("Ce que l'on sait du monde", 28, 26, "trois états d'une gravure"); tuile("pays", -1, 1, (870, 150, 480, 176), 28, 46, 480 * 1.0, 176)
    for x, t in ((130, "en vue"), (290, "déjà vu"), (420, "inconnu")): T(t, x, 208, "sc-bold", 18, ENCRE, "c", (PAPIER, 3))
    titre("L'âge change la planche", 536, 26, "l'éclat de silex, le bois taillé, le bronze au burin")
    for i, (n, e, src, t) in enumerate((("debut", 0, (900, 480, 308, 176), "âge tribal"), ("royaume", 1, (300, 330, 308, 176), "néolithique"), ("age", 2, (300, 240, 308, 176), "bronze"))): tuile(n, -1, e, src, 536 + i * 324, 46, 308, 176); T(t, 536 + i * 324 + 154, 208, "sc-bold", 18, ENCRE, "c", (PAPIER, 3))
    def sol(x, y, w, h, c, g=1): lisse_poly(s, [P2(a, b) for a, b in bord_taille(x - 2, y - 2, w + 4, h + 4, g, .6)], ENCRE); lisse_poly(s, [P2(a, b) for a, b in bord_taille(x, y, w, h, g, .6)], c); [ui.trait(x + 6 + random.Random(i * g).random() * (w - 90), y + 8 + i * (h - 14) / 9, x + 50 + random.Random(i * g + 5).random() * (w - 60), y + 8 + i * (h - 14) / 9, 1.4, mel(c, PAPIER, .22)) for i in range(9)]
    titre("Un clan se compte d'un regard", 28, 256, "plus il est nombreux, plus on voit de monde"); sol(28, 276, 716, 130, ocre)
    for x, n, kw, t in ((100, 15, dict(chef=True), "le chef porte le feu"), (226, 18, {}, ""), (340, 31, {}, ""), (470, 60, {}, ""), (640, 48, dict(guerre=True), "une troupe de guerre")):
        cu = F.groupe(n, S_ if n < 20 else R_, seed=n, **kw); im = F.tirer(cu); coller(s, im, x, 356, cu.ox, cu.h - cu.oy); plaque(ui, x, 370, str(n), S_ if n < 20 else R_); T(t, x, 393, "sans-bold", 15, ENCRE, "c") if t else None
    titre("À qui est la terre", 772, 256, "un motif par peuple, en plus de la couleur"); sol(772, 276, 736, 130, vert, 2)
    for i, (c, m) in enumerate((((220, 70, 70), 0), ((60, 190, 190), 4), ((236, 190, 70), 1), ((170, 100, 210), 2), ((70, 130, 215), 3))): ruban(s, [((x) * SS, (296 + i * 20 + 3 * math.sin(x * .05 + i)) * SS) for x in range(790, 1120, 4)], c, m)
    ruban(s, [(x * SS, (345 + 9 * math.sin(x * .035)) * SS) for x in range(1160, 1492, 4)], R_, 0, True); T("en guerre : des pointes vers l'ennemi", 1326, 388, "sans-bold", 15, PAPIER, "c")
    titre("Le feu dit comment va le village", 28, 440, "le feu haut : on mange ; le feu bas : la faim approche ; le feu partout : la guerre"); sol(28, 462, 1480, 176, ocre, 4)
    for x, kw, t, ic in ((150, dict(vivres=1.1, huttes=1), "on mange", None), (420, dict(vivres=.1, huttes=1), "la disette", "famine"), (700, dict(vivres=1, huttes=6, greniers=3, enceinte=3), "clos de pieux", None), (1000, dict(vivres=1, huttes=6, greniers=3, enceinte=3, brule=True), "le village brûle", "combat"), (1320, dict(vivres=1, huttes=6, greniers=3, enceinte=3, age=2), "la ville du bronze", None)):
        cu = F.village(mel(R_, (214, 190, 140), .55) if kw["vivres"] < .3 else R_ if x < 600 else S_, **kw); im = F.tirer(cu); im = pygame.transform.smoothscale(im, (int(im.get_width() * 1.3), int(im.get_height() * 1.3))); coller(s, im, x, 584, cu.ox * 1.3, (cu.h - cu.oy) * 1.3); T(t, x, 626, "sans-bold", 16, ENCRE, "c")
        if ic: cachet(ui, x + 66, 520, ic)
    titre("Quatre saisons, quatre tirages", 28, 672, "on les reconnaît à un mètre de l'écran")
    for i, t in enumerate(("printemps", "été", "automne", "hiver")): tuile("debut", i, 0, (440, 520, 358, 150), 28 + i * 374, 692, 358, 150); T(t, 28 + i * 374 + 179, 826, "sc-bold", 18, ENCRE, "c", (PAPIER, 3))
    out = pygame.transform.smoothscale(s, (W, H)); T.poser(out); pygame.image.save(out, str(SORTIE / "langage.png"))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; args = ["debut", "pays", "royaume", "planete", "hiver", "age", "detail", "saisons", "montagnes", "langage"] if not args or args == ["tout"] else args
    for n in args:
        if n == "detail": # le tirage a 2x, sans reduction : les vrais points de la carte
            im, ms, T2 = scene("debut", -1, 0, False); x, y = 446, 424; T2.poser(im, 2); pygame.image.save(im.subsurface((x * 2, y * 2, 1536, 864)), str(SORTIE / "detail.png")); print("detail"); continue
        if n == "saisons":
            pl = pygame.Surface((W, H)); L = W // 4
            for q in range(4): im, *_ = scene("pays", q, 1, False); im = im.subsurface((576, 0, L, H)).copy(); pl.blit(im, (q * L, 0)); pygame.draw.rect(pl, PAPIER, (q * L - 3, 0, 6, H))
            pygame.image.save(pl, str(SORTIE / "saisons.png")); print("saisons"); continue
        if n == "langage": langage(); print("langage"); continue
        if n == "montagnes":
            v = Vue("montagne", MOI); im = pygame.transform.smoothscale(carte(v, -1, 1), (W, H)); pygame.image.save(im, str(SORTIE / "montagnes.png")); print("montagnes", v.ms); continue
        nom, tir, ep = {"hiver": ("pays", 3, 1), "age": ("royaume", -1, 2), "debut": ("debut", -1, 0)}.get(n, (n, -1, 1))
        if "--carte" in sys.argv: v = Vue(nom); im = pygame.transform.smoothscale(carte(v, tir, ep), (W, H)); ms = v.ms; pygame.image.save(im, str(MOI / "essais" / f"carte_{n}.png"))
        else: im, ms, _ = scene(nom, tir, ep); pygame.image.save(im, str(SORTIE / f"{n}.png"))
        print(n, ms, "ms")
