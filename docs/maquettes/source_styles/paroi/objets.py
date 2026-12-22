"""L'INTERFACE : des objets poses devant le mur. Grotte : ardoises gravees, galets, un os a encoches.
Village : tablettes et sceaux d'argile. Bronze : plaques et disques de metal. Rien n'est un panneau de logiciel."""
import math, unicodedata
import numpy as np, pygame
from matieres import onde, lisse as _lisse
from rendu import jeu_theme, W, H
import tampons as T
th = jeu_theme()
_r = np.random.default_rng(3)
B = {"fin": onde(_r, 40, 250, .4, n=512), "moyen": onde(_r, 6, 40, 1.0, n=512), "gros": onde(_r, 2, 7, 1.3, n=512), "fil": onde(_r, 20, 250, .6, ax=.12, ay=1.0, n=512), "feuillet": onde(_r, 4, 60, 1.0, ax=.35, ay=1.4, n=512)}

STYLES = {
    "paroi": dict(plaque="ardoise", bouton="galet", texte=(243, 234, 212), second=(196, 186, 168), accent=(240, 164, 84), bon=(178, 204, 130), grave=(226, 92, 62), encre=(38, 28, 24), jauge=(150, 176, 96), actif="ocre", creux=(24, 25, 28), decision="ocre_j", crise="ocre"),
    "enduit": dict(plaque="argile", bouton="sceau", texte=(250, 238, 214), second=(226, 196, 164), accent=(255, 196, 108), bon=(206, 220, 146), grave=(255, 128, 96), encre=(52, 26, 18), jauge=(186, 198, 112), actif="chaux", creux=(60, 28, 20), decision="ocre_j", crise="sang"),
    "bronze": dict(plaque="patine", bouton="disque", texte=(252, 236, 196), second=(196, 200, 180), accent=(255, 204, 104), bon=(176, 220, 160), grave=(255, 134, 92), encre=(36, 22, 14), jauge=(230, 182, 86), actif="or", creux=(10, 24, 28), decision="or", crise="cuivre"),
}
#        couleur, bosse (0 plat, 1 rond), poli (reflet), texture
MATIERE = {
    "ardoise": ((64, 66, 71), .10, .05, "feuillet", .16), "galet": ((139, 128, 113), 1.0, .16, "moyen", .10), "galet_s": ((84, 78, 74), 1.0, .14, "moyen", .10), "ocre": ((178, 78, 42), 1.0, .06, "fin", .10), "ocre_j": ((214, 158, 74), .10, .04, "moyen", .06),
    "os": ((228, 212, 178), .55, .12, "fil", .09), "argile": ((120, 62, 42), .22, .05, "moyen", .09), "sceau": ((170, 96, 62), .70, .05, "moyen", .09), "chaux": ((240, 226, 198), .70, .03, "moyen", .06), "sang": ((160, 44, 30), .20, .05, "moyen", .09),
    "patine": ((38, 66, 70), .12, .10, "moyen", .20), "disque": ((156, 108, 58), .55, .40, "moyen", .12), "or": ((222, 168, 78), .40, .50, "fil", .08), "cuivre": ((176, 82, 48), .22, .34, "moyen", .10),
}


def _flou(a, r):
    """Un flou par boites (trois passes), bords a zero."""
    k = max(1, int(r)); m = np.pad(a, 2 * k)
    for _ in range(2):
        for ax in (0, 1):
            c = np.cumsum(m, ax); m = (np.roll(c, -k, ax) - np.roll(c, k, ax)) / (2 * k)
    return np.clip(m[2 * k:-2 * k, 2 * k:-2 * k], 0, 1)


def _marches(a):
    """Des marches aux bords doux (les feuillets de l'ardoise)."""
    f = np.floor(a); u = np.clip((a - f - .32) / .36, 0, 1); return f + u * u * (3 - 2 * u)


def _masque(w, h, pts):
    s = pygame.Surface((w * 2, h * 2)); pygame.draw.polygon(s, (255,) * 3, [(x * 2, y * 2) for x, y in pts])
    return pygame.surfarray.array3d(pygame.transform.smoothscale(s, (w, h)))[..., 0].T.astype(np.float32) / 255


def contour(w, h, forme, g, m=10):
    """Le tour d'un objet, dans une image (w, h) avec une marge m."""
    r = np.random.default_rng(g); x0, y0, x1, y1 = m, m, w - m, h - m; p = []
    if forme == "eclat":                    # une ardoise : des bords casses net, des angles perdus
        def cote(ax, ay, bx, by):
            L = math.hypot(bx - ax, by - ay); n = max(3, int(L / 34)); nx, ny = -(by - ay) / L, (bx - ax) / L
            for i in range(n):
                t = (i + r.uniform(.15, .85)) / n; o = r.uniform(-1, 1) * 2.6; p.append((ax + (bx - ax) * t + nx * o, ay + (by - ay) * t + ny * o))
        c = [r.uniform(6, 20) for _ in range(8)]
        for a, b, d, e in ((x0 + c[0], y0, x1 - c[1], y0), (x1, y0 + c[2], x1, y1 - c[3]), (x1 - c[4], y1, x0 + c[5], y1), (x0, y1 - c[6], x0, y0 + c[7])): p.append((a, b)); cote(a, b, d, e); p.append((d, e))
        return p
    if forme == "ovale":
        k = r.uniform(0, 6.28, 3); cx, cy, a, b = w / 2, h / 2, (x1 - x0) / 2, (y1 - y0) / 2
        for i in range(60): t = i / 60 * 6.283; u = 1 + .030 * math.sin(2 * t + k[0]) + .022 * math.sin(3 * t + k[1]); p.append((cx + a * u * math.cos(t), cy + b * u * math.sin(t)))
        return p
    ray = min((y1 - y0) / 2, {"tablette": 22, "os": 40, "plaque": 12, "rond": 999}[forme]); k = r.uniform(0, 6.28, 4)
    for cx, cy, a0 in ((x1 - ray, y0 + ray, -90), (x1 - ray, y1 - ray, 0), (x0 + ray, y1 - ray, 90), (x0 + ray, y0 + ray, 180)):
        for i in range(9): t = math.radians(a0 + i * 11.25); p.append((cx + ray * math.cos(t), cy + ray * math.sin(t)))
    q = []; amp = {"tablette": 1.7, "os": 2.0, "plaque": .3, "rond": .6}[forme]
    for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 14))
        for i in range(n): x, y = ax + (bx - ax) * i / n, ay + (by - ay) * i / n; q.append((x + amp * math.sin(y * .045 + k[0]) + amp * .6 * math.sin(y * .10 + k[1]), y + amp * math.sin(x * .026 + k[2]) + amp * .6 * math.sin(x * .063 + k[3])))
    if forme == "os": q = [(x, y + (4.5 * math.cos((x - x0) / (x1 - x0) * 6.283) if 1 else 0) * (1 if y < h / 2 else -1) * -1) for x, y in q]
    return q


_CACHE = {}
def objet(w, h, mat, forme, g=0, m=12, rebord=False, creux=()):
    """L'objet en image (pixels 2x, marge m comprise), son ombre dessous. creux : des rectangles enfonces."""
    cle = (w, h, mat, forme, g, rebord, tuple(creux))
    if cle in _CACHE: return _CACHE[cle]
    w, h = int(w) + 2 * m, int(h) + 2 * m; col, bosse, poli, tx, ft = MATIERE[mat]; a = _masque(w, h, contour(w, h, forme, g, m)); r = np.random.default_rng(g)
    oy, ox = r.integers(0, 512, 2); I = np.ix_((np.arange(h) + oy) % 512, (np.arange(w) + ox) % 512); t = {k: v[I] for k, v in B.items()}
    ht = 5.0 * np.clip(2 * _flou(a, 5) - 1, 0, 1) ** .6
    if bosse > .15: R = max(6, min(w, h) * .24); ht = ht + bosse * R * 1.0 * np.clip(2 * _flou(a, R * .9) - .9, 0, 1.1) ** .75
    ht = ht + t[tx] * (.42 if mat == "ardoise" else .16 if mat in ("argile", "sceau", "chaux", "sang", "ocre_j") else .30) + t["fin"] * .07
    if forme == "eclat": ht = ht + .9 * _marches(t["gros"] * 1.1)            # les feuillets de l'ardoise
    for x, y, cw, ch in creux:
        k = np.zeros((h, w), np.float32); k[int(y + m):int(y + ch + m), int(x + m):int(x + cw + m)] = 1; ht = ht - 3.2 * _flou(k, 2)
    if rebord: e = _flou(a, 3); ht = ht + 4.0 * np.exp(-((e - .72) / .13) ** 2) * (a > .3)
    gx, gy = np.gradient(ht, axis=1), np.gradient(ht, axis=0); nz = 1 / np.sqrt(gx * gx + gy * gy + 1); L = (-.46, -.62, .63); d = np.clip((-gx * L[0] - gy * L[1] + L[2]) * nz, 0, None) / L[2]
    hv = np.array([-.46, -.62, 1.63]); hv /= np.linalg.norm(hv); sp = np.clip((-gx * hv[0] - gy * hv[1] + hv[2]) * nz, 0, 1) ** (18 if poli < .3 else 30)
    c = np.array(col, np.float32)[None, None] * (1 + ft * .55 * np.clip(t[tx], -2, 2) + .05 * np.clip(t["gros"], -2, 2))[..., None]
    if mat in ("galet", "galet_s"): c = c * (1 - .28 * np.clip(t["fin"] - 1.4, 0, 1))[..., None]
    if mat == "patine": k = np.clip(t["gros"] * .5 + t["moyen"] * .35 - .2, 0, 1)[..., None]; c = c * (1 - k * .5) + np.array((70, 112, 104), np.float32) * k * .5
    if rebord: e = np.exp(-((_flou(a, 3) - .72) / .15) ** 2)[..., None]; c = c * (1 - e) + np.array((214, 160, 74), np.float32) * e; sp = sp + .6 * sp * e[..., 0]
    c = c * (.30 + .72 * d)[..., None] * np.array((1.03, 1.0, .95)) + 255 * poli * sp[..., None] * np.array((1.0, .93, .80))
    bas = np.linspace(1.05, .88, h)[:, None, None]; c = c * bas
    om = _flou(np.roll(np.roll(a, 5, 0), 2, 1), 5) * .62; al = a + (1 - a) * om; rgb = np.clip(c * a[..., None] / np.maximum(al, 1e-3)[..., None], 0, 255)
    s = pygame.Surface((w, h), pygame.SRCALPHA); pygame.surfarray.pixels3d(s)[:] = rgb.astype(np.uint8).transpose(1, 0, 2); pygame.surfarray.pixels_alpha(s)[:] = (al * 255).astype(np.uint8).T
    _CACHE[cle] = s; return s


class Ecran:
    """L'ecran compose : la carte (deja a l'echelle k), puis les objets, les textes. Toutes les mesures en pixels 1x."""
    def __init__(self, carte, k, mat):
        self.s, self.k, self.st, self.mat = carte, k, STYLES[mat], mat

    def f(self, nom, t): return th.font_file(nom, int(round(t * self.k)))

    def pose(self, o, x, y, m=12):
        """Pose une image 2x : (x, y) le coin de l'objet lui-meme (sans la marge)."""
        if self.k != 2: o = pygame.transform.smoothscale(o, (round(o.get_width() * self.k / 2), round(o.get_height() * self.k / 2)))
        self.s.blit(o, (round((x - m / 2) * self.k), round((y - m / 2) * self.k)))

    def objet(self, x, y, w, h, mat, forme, g=0, **p):
        if "creux" in p: p["creux"] = tuple((a * 2, b * 2, c * 2, d * 2) for a, b, c, d in p["creux"])
        self.pose(objet(w * 2, h * 2, mat, forme, g, **p), x, y)

    def plaque(self, x, y, w, h, g=0, mat=None, **p):
        mat = mat or self.st["plaque"]; f = {"paroi": "eclat", "enduit": "tablette", "bronze": "plaque"}[self.mat]; self.objet(x, y, w, h, mat, f, g, rebord=self.mat == "bronze", **p)

    def rond(self, cx, cy, d, g=0, mat=None): self.objet(cx - d / 2, cy - d / 2, d, d, mat or self.st["bouton"], "ovale" if self.mat == "paroi" else "rond", g, rebord=self.mat == "bronze" and d > 30)

    def texte(self, s, x, y, nom="sans", t=15, c=None, ancre="g", ombre=True):
        """Le texte, sa ligne de base mesuree par le milieu : y est le milieu de la ligne. Rend la largeur 1x."""
        c = tuple(int(v) for v in (c or self.st["texte"])); f = self.f(nom, t); i = self._mots(f, s, c); w = i.get_width() / self.k; x = x - {"g": 0, "m": w / 2, "d": w}[ancre]; q = (round(x * self.k), round((y) * self.k - i.get_height() / 2))
        if ombre: o = self._mots(f, s, (0, 0, 0)); o.set_alpha(150); self.s.blit(o, (q[0], q[1] + self.k)); 
        self.s.blit(i, q); return w

    def _mots(self, f, s, c):
        """Mot par mot, avec un vrai blanc entre deux (la police grasse le mange)."""
        L = [f.render(q, True, c) for q in s.split(" ")]; g = f.size(" ")[0] + round(1.3 * self.k); o = pygame.Surface((sum(i.get_width() for i in L) + g * (len(L) - 1), max(i.get_height() for i in L)), pygame.SRCALPHA); o.fill((*c, 0)); x = 0
        for q, i in zip(s.split(" "), L):
            nu = "".join(z for z in unicodedata.normalize("NFD", q) if not unicodedata.combining(z)); d = 0
            if nu != q and any(z.isupper() and ord(z) > 127 for z in q): d = i.get_bounding_rect().bottom - f.render(nu, True, c).get_bounding_rect().bottom     # un accent sur une capitale pousse le mot vers le bas
            o.blit(i, (x, -d)); x += i.get_width() + g
        return o

    def icone(self, cle, cx, cy, t, c=None, ombre=True):
        i = th.icon(cle, int(t * self.k), tuple(int(v) for v in (c or self.st["texte"]))); q = (round(cx * self.k - i.get_width() / 2), round(cy * self.k - i.get_height() / 2))
        if ombre: o = th.icon(cle, int(t * self.k), (0, 0, 0)).copy(); o.set_alpha(120); self.s.blit(o, (q[0], q[1] + self.k))
        self.s.blit(i, q)

    def tampon(self, a, cx, cy, l, c0, c1, c2):
        """Un tampon de la carte (tampons.py) pose dans l'interface."""
        n = a.shape[0]; al = 1 - np.prod(1 - a, 2); q = (a[..., :1] * np.array(c0) + a[..., 1:2] * np.array(c1) + a[..., 2:3] * np.array(c2)) / np.maximum(a.sum(2, keepdims=True), 1e-3)
        s = pygame.Surface((n, n), pygame.SRCALPHA); pygame.surfarray.pixels3d(s)[:] = np.clip(q, 0, 255).astype(np.uint8).transpose(1, 0, 2); pygame.surfarray.pixels_alpha(s)[:] = (np.clip(al, 0, 1) * 255).astype(np.uint8).T
        l = int(l * self.k); s = pygame.transform.smoothscale(s, (l, l)); self.s.blit(s, (round(cx * self.k - l / 2), round(cy * self.k - l / 2)))

    def touche(self, cx, cy, rx, ry, c, a=255, g=0):
        """Une touche de pigment, faite au doigt."""
        t = T.Toile(700 + g, 128); t.doigt(0, .5, .5, .40, 1.0, 0, 1, .12); n = 128; s = pygame.Surface((n, n), pygame.SRCALPHA); s.fill((*[int(v) for v in c], 0)); pygame.surfarray.pixels_alpha(s)[:] = (np.clip(t.a[..., 0] * 1.15, 0, 1) * a).astype(np.uint8).T
        w, h = int(rx * 2.5 * self.k), int(ry * 2.5 * self.k); self.s.blit(pygame.transform.smoothscale(s, (w, h)), (round(cx * self.k - w / 2), round(cy * self.k - h / 2)))

    def jauge(self, x, y, w, part, c, repere=None, h=6):
        """Une rainure creusee, remplie de pigment."""
        k = self.k; r = pygame.Rect(round(x * k), round(y * k), round(w * k), round(h * k)); pygame.draw.rect(self.s, self.st["creux"], r.inflate(2 * k, 2 * k), border_radius=int(4 * k)); q = r.copy(); q.w = max(2, int(r.w * min(1, part))); pygame.draw.rect(self.s, c, q, border_radius=int(3 * k))
        pygame.draw.line(self.s, tuple(min(255, int(v * 1.25)) for v in c), (q.x + 2 * k, q.y + 1), (q.right - 2 * k, q.y + 1), max(1, int(k)))
        if repere is not None: X = round((x + w * repere) * k); pygame.draw.line(self.s, self.st["texte"], (X, r.y - 3 * k), (X, r.bottom + 2 * k), int(2 * k))

    def nom(self, s, x, y, c, t=19, espace=True):
        """Le nom d'un lieu, peint : sombre sur la roche claire, clair dans l'ombre, toujours cerne."""
        k = self.k; X, Y = int(x * k), int(y * k); f = self.f("sc-bold", t); g = max(1, int(2.2 * k)) if espace else 0; L = [f.render(q, True, (255, 255, 255)) for q in s]; w = sum(i.get_width() + g for i in L) - g; h = L[0].get_height()
        zone = pygame.Rect(X - w // 2, Y - h // 2, w, h).clip(self.s.get_rect()); lum = np.mean(pygame.transform.average_color(self.s, zone)[:3]) if zone.w > 0 and zone.h > 0 else 0; clair = lum > 118
        m = 8 * k; q = pygame.Surface((w + 2 * m, h + 2 * m)); u = m
        for i in L: q.blit(i, (u, m)); u += i.get_width() + g
        a = pygame.surfarray.array3d(q)[..., 0].T.astype(np.float32) / 255; ha = np.clip(_flou(a, 3 * k) * 2.6 + _flou(a, 1.5 * k) * 1.2, 0, 1)
        en, fo = (np.array(c) * .30 + np.array((14, 8, 6)), np.array((252, 243, 222))) if clair else (np.array(c) * .35 + np.array((250, 240, 220)) * .68, np.array((16, 11, 9))); en = np.clip(en, 0, 255)
        al = a + (1 - a) * ha * (.62 if clair else .72); rgb = (en * a[..., None] + fo * (al - a)[..., None]) / np.maximum(al, 1e-3)[..., None]; o = pygame.Surface(q.get_size(), pygame.SRCALPHA)
        pygame.surfarray.pixels3d(o)[:] = np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2); pygame.surfarray.pixels_alpha(o)[:] = (al * 255).astype(np.uint8).T; self.s.blit(o, (X - w // 2 - m, Y - h // 2 - m))

    def marque(self, ic, genre, x, y):
        """Un signe sur la carte, a cote du village : la meme couleur que son alerte."""
        self.rond(x, y, 27, 80, {"grave": "sang" if self.mat != "bronze" else "cuivre", "decision": "ocre_j" if self.mat != "bronze" else "or"}[genre]); self.icone(ic, x, y, 17, (255, 244, 222) if genre == "grave" else (40, 22, 14), False)

    def nombre(self, s, x, y):
        """Combien ils sont : une touche de charbon, le nombre en argile blanche."""
        self.touche(x, y, 7 + 4.2 * len(s), 9.5, (34, 24, 21), 238, len(s)); self.texte(s, x, y - .5, "sans-black", 15, (252, 243, 222), "m", False)


# --- l'interface entiere --------------------------------------------------------------------------
SAISON_ARBRE = {"PRINTEMPS": ("feuillu", (126, 158, 72)), "ETE": ("feuillu", (86, 120, 54)), "AUTOMNE": ("feuillu", (196, 96, 40)), "HIVER": ("nu", (240, 236, 224))}
ONGLETS = {"savoir": "Savoirs", "tribu": "Tribu", "village": "Village", "peuples": "Peuples", "journal": "Journal", "couronne": "Décisions", "combat": "Guerre", "commerce": "Commerce", "tresor": "Trésor", "balance": "Pays"}


def interface(e, d):
    """d : ce que dit l'ecran (les vrais noms, les vrais nombres)."""
    st = e.st; k = e.k; g = 11
    # la saison : un caillou ou pousse l'arbre du moment
    lw = e.f("sc-bold", 23).size(d["saison_nom"])[0] / k + e.f("sans-bold", 14).size(d["age"])[0] / k + 56
    e.plaque(38, 9, max(224, int(lw)), 50, 1); e.rond(34, 34, 54, 2, "chaux" if e.mat == "enduit" else None)
    nom, c = SAISON_ARBRE[d["saison"]]; a = T.feuillu(21, True, True) if nom == "nu" else T.feuillu(20); e.tampon(a, 34, 33, 38, c, st["encre"], (250, 246, 236))
    w = e.texte(d["saison_nom"], 70, 25, "sc-bold", 23); e.texte(d["age"], 38 + max(224, int(lw)) - 11, 26, "sans-bold", 14, st["accent"], "d"); e.texte(d["date"], 71, 46, "sans-medium", 15, st["second"])
    # le temps : un os a encoches, de une a cinq
    e.rond(640, 34, 46, 5, None); e.icone("jouer", 641, 34, 20, st["encre"], False)
    mat = {"paroi": "os", "enduit": "chaux", "bronze": "or"}[e.mat]; e.objet(670, 17, 196, 34, mat, {"paroi": "os", "enduit": "tablette", "bronze": "plaque"}[e.mat], 7)
    for i in range(1, 6):
        x = 652 + i * 36; on = i == d["vitesse"]
        if on: e.touche(x, 34, 13, 12.5, (172, 52, 30) if e.mat != "bronze" else (30, 72, 78), 255, 3)
        e.texte(str(i), x, 33.5, "sans-black", 18, (253, 244, 224) if on else (74, 52, 38), "m", False)
        if i < 5:
            for q in (0, 1): pygame.draw.line(e.s, ((112, 86, 60), (250, 238, 210))[q], ((x + 18 + q * .7) * k, 24 * k), ((x + 18 + q * .7) * k, 44 * k), max(1, int(k)))
    e.nom("en pause", 912, 34, (220, 120, 50), 17, False)
    # ce que l'on a : trois ou quatre nombres
    R = d["biens"]; lw = 88; x0 = 1526 - lw * len(R); e.plaque(x0, 9, lw * len(R) - 2, 50, 9)
    for i, (ic, v, lab, tend) in enumerate(R):
        x = x0 + i * lw + 10; e.icone(ic, x + 12, 28, 24, st["accent"] if i == 0 else st["texte"]); w = e.texte(v, x + 28, 25, "sans-black", 19); e.texte(lab, x + 29, 45, "sans-medium", 14, st["second"])
        if tend: X, Y = (x + 35 + w) * k, 26 * k; q = 4.5 * k; pygame.draw.polygon(e.s, st["bon"], [(X - q * .9, Y + q * .7), (X + q * .9, Y + q * .7), (X, Y - q)])
    # le savoir en cours, ou celui qu'il faut choisir
    sx = x0 - 214
    if d.get("savoir"): e.plaque(sx, 13, 200, 42, 12); e.icone("savoir", sx + 22, 34, 24, (120, 200, 188)); e.texte(d["savoir"][0], sx + 41, 26, "sans-bold", 15.5); e.jauge(sx + 42, 39, 146, d["savoir"][1], (96, 180, 168))
    else: e.plaque(sx, 13, 200, 42, 13, st["crise"]); e.icone("savoir", sx + 23, 34, 25, (255, 240, 214)); e.texte("Choisir un savoir", sx + 43, 33.5, "sans-bold", 16.5, (255, 242, 218))
    # les alertes : l'ardoise nue pour savoir, l'ocre jaune pour decider, le rouge entaille pour le grave
    y = 76
    for i, (ic, s, reste, genre) in enumerate(d["alertes"]):
        w = 250; mat = {"info": None, "decision": st["decision"], "grave": st["crise"], "but": None}[genre]; gr = genre == "grave"
        e.plaque(12, y, w, 32, 20 + i, mat); c = (255, 244, 222) if mat else st["texte"]
        if genre == "decision" and e.mat != "enduit" : c = (40, 24, 14)
        if genre == "decision" and e.mat == "enduit": c = (48, 24, 14)
        if gr:
            for j in range(3): X = (18 + j * 5) * k; pygame.draw.line(e.s, (255, 236, 206), (X, (y + 9) * k), (X - 1.5 * k, (y + 23) * k), int(2 * k))
        x = 40 if gr else 30; e.icone(ic, x + 4, y + 16, 21, c if mat else st["accent"], not mat); e.texte(s, x + 21, y + 15.5, "sans-bold" if mat else "sans-medium", 16, c, ombre=genre != "decision")
        if reste: e.texte(reste, 12 + w - 12, y + 15.5, "sans-bold", 15, c, "d", ombre=genre != "decision")
        y += 40
    # les portes : un collier de galets
    n = len(d["onglets"]); X = 1500; pts = [(X + 2.2 * math.sin(i * .7), 60 + i * 8) for i in range(int((n * 62 - 10) / 8))]
    cord = {"paroi": (122, 92, 62), "enduit": (150, 104, 70), "bronze": (206, 156, 78)}[e.mat]
    for q, lar in (((20, 14, 10), 4), (cord, 2)): pygame.draw.lines(e.s, q, False, [(x * k, yy * k + (k if lar == 4 else 0)) for x, yy in pts], int(lar * k))
    for i, o in enumerate(d["onglets"]):
        yy = 98 + i * 62; chaud = o == d.get("chaud"); e.rond(X, yy, 42, 40 + i, st["actif"] if chaud else None); e.icone(o, X, yy, 24, ((255, 244, 220) if e.mat != "bronze" and e.mat != "enduit" else st["encre"]) if chaud else st["encre"], False); 
        e.nom(ONGLETS[o], X - 2, yy + 30, (240, 180, 110) if chaud else (225, 215, 195), 14.5, False) if 0 else _legende(e, ONGLETS[o], X, yy + 29, st["accent"] if chaud else (240, 230, 208))
    # la vue de la carte
    e.plaque(12, 818, 128, 34, 30); e.icone("zones", 30, 835, 19, st["accent"]); e.texte("Influence", 46, 834.5, "sans-medium", 16)
    if d.get("fiche"): fiche(e, d["fiche"])


def _legende(e, s, x, y, c):
    f = e.f("sans-bold", 14); i = f.render(s, True, (255, 255, 255)); m = int(7 * e.k); w, h = i.get_width() + 2 * m, i.get_height() + 2 * m; q = pygame.Surface((w, h)); q.blit(i, (m, m)); a = pygame.surfarray.array3d(q)[..., 0].T.astype(np.float32) / 255
    ha = np.clip(_flou(a, 3 * e.k) * 2.4, 0, 1) * .8; o = pygame.Surface((w, h), pygame.SRCALPHA); o.fill((12, 9, 8)); pygame.surfarray.pixels_alpha(o)[:] = (ha * 255).astype(np.uint8).T
    p = (min(round(x * e.k - w / 2), round((W + 5) * e.k) - w), round(y * e.k - h / 2)); e.s.blit(o, p); e.s.blit(f.render(s, True, tuple(int(v) for v in c)), (p[0] + m, p[1] + m))


def fiche(e, d):
    """La bande ou le village choisi : qui, combien, de quoi vivre, que faire."""
    st = e.st; k = e.k; w, h = 372, d.get("h", 128); x, y = 12, 808 - h; e.plaque(x, y, w, h, 33); c = d["couleur"]
    e.touche(x + 24, y + 24, 14, 14, c, 255, 5); m = 1 - T.main(0)[..., :1]; a = np.concatenate([T.main(0)[..., :1]] * 1 + [np.zeros((T.G, T.G, 2), np.float32)], 2); e.tampon(a, x + 24, y + 24.5, 23, st["creux"], (0, 0, 0), (0, 0, 0))
    lw = e.texte(d["nom"], x + 46, y + 23, "sc-bold", 22); e.texte(d["gens"], x + w - 16, y + 23, "sans-bold", 16, st["second"], "d")
    for i, (lab, v, part, rep, cc) in enumerate(d["jauges"]):
        X = x + 18 + i * 176; e.texte(lab, X, y + 53, "sans-medium", 15, st["second"]); e.texte(v, X + 158, y + 52, "sans-black", 17, cc or st["bon"], "d"); e.jauge(X, y + 65, 158, part, st["jauge"] if not cc else cc, rep)
    n = len(d["actes"]); pas = (w - 36) / n
    for i, (ic, on) in enumerate(d["actes"]):
        X = x + 18 + pas * (i + .5); 
        if on: e.rond(X, y + h - 25, 31, 60 + i); e.icone(ic, X, y + h - 25, 20, st["encre"], False)
        else: e.icone(ic, X, y + h - 25, 19, tuple(int(a * .70 + b * .30) for a, b in zip(st["second"], st["creux"])))
