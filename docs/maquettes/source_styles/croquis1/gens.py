"""LES GENS ET LES VILLAGES : les memes corps, dessines en code, rendus de trois facons.
  mode volume  : chaque piece est gonflee puis eclairee (une figurine) ; papier : des feuilles posees l'une sur l'autre ; signe : une silhouette."""
from outils import *
Z = 8
LUM = np.array([-.60, -.58, .55]); LUM = LUM / np.linalg.norm(LUM)
def flou_vite(a, s):
    """Trois moyennes glissantes : un flou presque gaussien, vite fait."""
    r = max(1, int(round(s * .98)))
    for _ in range(3):
        for ax in (0, 1):
            b = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)]); c = np.cumsum(b, ax, dtype=np.float32)
            a = (c[2 * r + 1:] - c[:-2 * r - 1] if ax == 0 else c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
    return a
def courbe(p, n=8):
    """Une forme fermee adoucie (Catmull-Rom). Un point (x, y, 1) reste un coin."""
    o = []; N = len(p)
    for i in range(N):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % N], p[(i + 2) % N]
        if len(b) > 2: a = b
        if len(c) > 2: d = c
        for k in range(n):
            t = k / n; o.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in (0, 1)))
    return o
class Toile:
    """w x h pixels 1x ; (ox, oy) : le pied. rgb premultiplie + alpha, en flottants, indices [y, x]."""
    def __init__(self, w, h, mode="volume"):
        self.w, self.h, self.mode = w, h, mode; self.ox, self.oy = w * .5, h - 8.; self.c = np.zeros((h * Z, w * Z, 3), np.float32); self.a = np.zeros((h * Z, w * Z), np.float32)
        self.Y, self.X = np.mgrid[0:h * Z, 0:w * Z].astype(np.float32); self.X = self.X / Z - self.ox; self.Y = self.Y / Z - self.oy
    def _masque(self, f):
        s = pygame.Surface((self.w * Z, self.h * Z)); f(s); return pygame.surfarray.array_red(s).T.astype(np.float32) / 255.
    def P(self, p): return [((self.ox + q[0]) * Z, (self.oy + q[1]) * Z) for q in p]
    def poly(self, p, c, r=2.5, **k): q = self.P(p); self.piece(self._masque(lambda s: pygame.draw.polygon(s, (255, 255, 255), q)), c, r, **k)
    def forme(self, p, c, r=2.5, **k): self.poly(courbe(p), c, r, **k)
    def rond(self, x, y, rx, c, ry=None, r=2.5, **k):
        ry = rx if ry is None else ry; X, Y = self.P([(x, y)])[0]; self.piece(self._masque(lambda s: pygame.draw.ellipse(s, (255, 255, 255), (X - rx * Z, Y - ry * Z, 2 * rx * Z, 2 * ry * Z))), c, r, **k)
    def trait(self, a, b, c, e=1.5, e2=None, r=1., **k):
        e2 = e if e2 is None else e2; dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy) or 1; nx, ny = -dy / n / 2, dx / n / 2; q = self.P([(a[0] + nx * e, a[1] + ny * e), (b[0] + nx * e2, b[1] + ny * e2), (b[0] - nx * e2, b[1] - ny * e2), (a[0] - nx * e, a[1] - ny * e)]); A, B = self.P([a, b])
        def f(s): pygame.draw.polygon(s, (255, 255, 255), q); pygame.draw.circle(s, (255, 255, 255), A, e * Z / 2); pygame.draw.circle(s, (255, 255, 255), B, e2 * Z / 2)
        self.piece(self._masque(f), c, r, **k)
    def piece(self, m, c, r=2.5, tex=None, brille=0., contact=.45, n=None):
        """Pose une piece : m (0..1), sa couleur, r : la rondeur (pixels 1x), tex(X, Y) -> facteur, n : des normales deja connues."""
        c = np.array(c, np.float32) / 255.
        if self.mode == "signe": self.c = self.c * (1 - m[..., None]) + c * m[..., None]; self.a = np.maximum(self.a, m); return
        o = flou_vite(m, (.9 if self.mode == "volume" else .55) * Z); d = int((1.0 if self.mode == "volume" else .8) * Z); o = np.roll(np.roll(o, d, 0), d // 2 if self.mode == "volume" else d, 1); self.c *= (1 - contact * o * (1 - m))[..., None]
        if self.mode == "papier":
            t = np.ones_like(m); t = t + .10 * np.clip(m - np.roll(np.roll(m, 5, 0), 5, 1), 0, 1) * 2.2 - .10 * np.clip(m - np.roll(np.roll(m, -5, 0), -5, 1), 0, 1) * 1.6; col = c * t[..., None]
            if tex: col = col * tex(self.X, self.Y)[..., None]
        else:
            if n is None:
                h = sum(np.sqrt(np.clip(flou_vite(m, q * r * Z) * 1.6 - .6, 0, 1) + 1e-4) * q * r for q in (.35, .8)); h = flou_vite(h, .22 * Z); gy, gx = np.gradient(h * Z); n = np.stack([-gx, -gy, np.ones_like(gx) * .75], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
            l = np.clip(n @ LUM, 0, 1); demi = LUM + np.array([0, 0, 1.]); demi /= np.linalg.norm(demi); sp = np.clip(n @ demi, 0, 1) ** 40 * brille; amb = np.array([.54, .56, .64]) * (.78 - .22 * n[..., 1:2]); col = c * (amb + np.array([.98, .90, .76]) * l[..., None]) 
            if tex: col = col * tex(self.X, self.Y)[..., None]
            col = col + sp[..., None]
        self.c = self.c * (1 - m[..., None]) + col * m[..., None]; self.a = self.a + m * (1 - self.a)
    def ombre(self, k=.70, q=.36, base=0.):
        """L'ombre portee d'une chose debout : couchee vers le bas a droite. Rend un tableau alpha de meme taille."""
        t = (self.Y - base) / q; X = self.X - t * k; Y = base - t; x = ((X + self.ox) * Z).astype(int); y = ((Y + self.oy) * Z).astype(int); ok = (x >= 0) & (x < self.w * Z) & (y >= 0) & (y < self.h * Z) & (t >= -1)
        o = np.zeros_like(self.a); o[ok] = self.a[y[ok], x[ok]]; return o
    def surface(self):
        a = np.clip(self.a, 0, 1); col = np.where(a[..., None] > 1e-3, self.c / np.maximum(a[..., None], 1e-3), 0); return surf(col, a)
def surf(col, a):
    """Reduit (Z fois) des tableaux [y, x] en une surface 1x."""
    h, w = a.shape; p = (col * a[..., None]).reshape(h // Z, Z, w // Z, Z, 3).mean((1, 3)); q = a.reshape(h // Z, Z, w // Z, Z).mean((1, 3)); col = np.where(q[..., None] > 1e-3, p / np.maximum(q[..., None], 1e-3), 0)
    s = pygame.Surface((w // Z, h // Z), pygame.SRCALPHA); pygame.surfarray.pixels3d(s)[:] = (np.clip(col, 0, 1) * 255).transpose(1, 0, 2).astype(np.uint8); pygame.surfarray.pixels_alpha(s)[:] = (np.clip(q, 0, 1) * 255).T.astype(np.uint8); return s

# --- les corps --------------------------------------------------------------------------------------------------------
class Teintes: rouge = (200, 40, 34); peau = (142, 92, 62); cheveu = (46, 32, 26); cuir = (176, 130, 84); fourrure = (116, 82, 56); bois = (112, 78, 48); vannerie = (206, 162, 92); pierre = (196, 200, 204); paille = (214, 178, 104); terre = (186, 142, 100); toit2 = (186, 146, 80); noir = (48, 34, 28)
def humain(T, x, y, h, role="lance", C=Teintes, s=1):
    """Un marcheur de `h` pixels, pied en (x, y). role : lance, panier, enfant, femme. s : -1 regarde a gauche."""
    p = lambda a, b, *k: (x + s * a * h, y + b * h, *k); e = h
    if role in ("panier",): T.rond(*p(-.21, -.58), .145 * e, C.vannerie, .19 * e, tex=lambda X, Y: 1 - .16 * (np.sin(Y * 2.6) > .3)); T.rond(*p(-.21, -.745), .125 * e, C.noir, .045 * e)
    if role == "femme":
        T.forme([p(-.10, -.74), p(.10, -.74), p(.17, -.40), p(.21, -.04, 1), p(-.21, -.04, 1), p(-.16, -.40)], C.cuir, .12 * e); T.trait(p(-.08, -.03), p(-.05, .0), C.peau, .07 * e); T.trait(p(.09, -.03), p(.13, .0), C.peau, .07 * e)
    else:
        T.trait(p(-.05, -.36), p(-.13, -.02), C.peau, .115 * e, .085 * e); T.trait(p(-.13, -.02), p(-.07, -.01), C.fourrure, .09 * e); T.trait(p(.06, -.36), p(.13, -.02), C.peau, .115 * e, .085 * e); T.trait(p(.13, -.02), p(.20, -.01), C.fourrure, .09 * e)
        T.forme([p(-.12, -.74), p(.12, -.74), p(.17, -.46), p(.19, -.26, 1), p(.03, -.22), p(-.17, -.26, 1), p(-.16, -.46)], C.cuir, .12 * e)
    if role == "lance": T.trait(p(.31, .02), p(.31, -1.10), C.bois, .045 * e); T.poly([p(.265, -1.06), p(.31, -1.27), p(.355, -1.06)], C.pierre, .04 * e)
    T.forme([p(-.07, -.80), p(.09, -.80), p(.17, -.68), p(.15, -.48), p(.21, -.30, 1), p(-.02, -.36), p(-.24, -.26, 1), p(-.19, -.52), p(-.17, -.70)], C.rouge, .13 * e)   # le manteau, a la couleur du peuple
    if role in ("lance", "panier"): T.trait(p(.12, -.66), p(.25, -.52), C.rouge, .11 * e, .09 * e); T.trait(p(.25, -.52), p(.31, -.55), C.peau, .08 * e)
    T.rond(*p(-.015, -.915), .118 * e, C.cheveu); T.rond(*p(.022, -.895), .098 * e, C.peau); T.forme([p(-.125, -.90), p(-.09, -1.02), p(.03, -1.045), p(.115, -.965), p(.02, -.965), p(-.05, -.90), p(-.08, -.80)], C.cheveu, .06 * e)
def groupe(T, n, h=43, C=Teintes):
    """Un clan : plus il a de gens, plus on voit de marcheurs."""
    if n < 40: L = [(-11, -2, .92, "femme"), (8, 0, 1., "lance")]
    elif n < 55: L = [(-18, -3, .92, "panier"), (0, -4, .90, "femme"), (16, 0, 1., "lance")]
    else: L = [(-25, -3, .92, "panier"), (-8, -4, .90, "femme"), (6, 0, .60, "femme"), (21, 0, 1., "lance")]
    for x, y, k, r in L: humain(T, x, y, h * k, r, C)
def hutte(T, x, y, r, C=Teintes, bande=True, porte=True):
    """Une hutte ronde : un mur de terre, un toit de paille, un bandeau aux couleurs du peuple."""
    h = r * .62; T.forme([(x - r * .84, y - h, 1), (x + r * .84, y - h, 1), (x + r * .84, y - r * .10), (x + r * .5, y + r * .14), (x, y + r * .22), (x - r * .5, y + r * .14), (x - r * .84, y - r * .10)], C.terre, r * .45)
    if porte: T.forme([(x - r * .20, y + r * .20, 1), (x - r * .20, y - r * .32), (x, y - r * .46), (x + r * .20, y - r * .32), (x + r * .20, y + r * .20, 1)], C.noir, .5)
    ty = y - h - r * 1.02; stries = lambda X, Y: 1 + .13 * np.sin(np.arctan2(X - x, Y - ty + .5) * 46.) - .16 * (np.abs(((np.hypot(X - x, (Y - ty)) / r) % .42) - .02) < .035)
    T.forme([(x, ty, 1), (x + r * .42, y - h - r * .52), (x + r * 1.12, y - h + r * .06), (x + r * .62, y - h + r * .27), (x, y - h + r * .34), (x - r * .62, y - h + r * .27), (x - r * 1.12, y - h + r * .06), (x - r * .42, y - h - r * .52)], C.paille, r * .5, tex=stries)
    if bande: T.forme([(x, ty - r * .10), (x + r * .22, ty + r * .20), (x + r * .36, ty + r * .42), (x, ty + r * .52), (x - r * .36, ty + r * .42), (x - r * .22, ty + r * .20)], C.rouge, r * .25)
def drapeau(T, x, y, h, C=Teintes, l=22):
    T.trait((x, y), (x, y - h), C.bois, 1.8); T.forme([(x + .5, y - h + 1, 1), (x + l * .4, y - h + 2.6), (x + l, y - h + .6, 1), (x + l * .82, y - h + 6.5, 1), (x + l, y - h + 12.5, 1), (x + l * .4, y - h + 14.2), (x + .5, y - h + 12.6, 1)], C.rouge, 2.5)
def village(T, C=Teintes, r=14.5):
    for x, y, k in ((-29, -21, .86), (2, -27, .92), (33, -20, .88), (-43, -3, .98), (-14, 2, 1.08)): hutte(T, x, y, r * k, C)
    for a in range(8): T.rond(13 + 5.2 * math.cos(a * .785), -1.5 + 3. * math.sin(a * .785), 1.35, (150, 146, 140), 1.1, r=.8)
    T.forme([(9.5, -1), (11, -5), (12.4, -10), (14, -6), (15.8, -8), (16.8, -1), (13, 1)], (244, 136, 36), 1.5); T.forme([(11, -.8), (13, -5), (15, -.8)], (255, 216, 110), 1.)
    hutte(T, 40, 4, r * 1.0, C); drapeau(T, 17, -29, 32, C)

def village_signe(T, C):
    for x, y, k in ((-27, -20, .95), (4, -26, 1.), (34, -18, .95), (-40, 0, 1.05), (-9, 3, 1.15), (30, 5, 1.1)):
        r = 14.5 * k; T.rond(x, y - r * .5, r * 1.32, (255, 255, 255), r * 1.0, r=.5); hutte(T, x, y, r, C, bande=False)
    drapeau(T, 4, -44, 24, C, 20)

def arbre(T, vallee, k):
    """Un arbre de papier : une boule sur un tronc (la vallee), un parasol d'acacia (la savane) ; quelques-uns en feu d'automne."""
    c = [(94, 146, 74), (122, 164, 78), (226, 122, 48)][k] if vallee else [(168, 152, 66), (196, 142, 56), (216, 112, 48)][k]; cl = mel(c, (255, 246, 214), .22)
    if vallee: T.trait((0, 0), (0, -9), (112, 74, 56), 2.2); T.rond(0, -14.5, 7.4 + k * .5, c, 8.0 + k * .3); T.rond(-1.5, -16., 4.9 + k * .4, cl, 5.2)
    else: T.trait((0, 0), (0, -8), (112, 74, 56), 1.9); T.trait((0, -6), (-4.5, -11), (112, 74, 56), 1.4); T.trait((0, -6), (4.5, -11), (112, 74, 56), 1.4); T.forme([(-10, -11.5, 1), (-6.5, -15.5), (0, -17), (6.5, -15.5), (10, -11.5, 1), (0, -10.4)], c, 1.); T.forme([(-6, -14), (-1, -16), (5, -14.8), (0, -13.4)], cl, 1.)

# --- garder les dessins (lents a refaire), et les poser -----------------------------------------------------------------
import hashlib, pickle
_SRC = hashlib.md5(Path(__file__).read_bytes().split(b"# --- garder")[0]).hexdigest()[:8]; _SRC2 = hashlib.md5(Path(__file__).read_bytes().split(b"# --- les pions")[-1]).hexdigest()[:4]
def lutin(nom, w, h, mode, f, k=.70, q=.36, base=0.):
    """Rend (dessin, ombre portee) : deux surfaces, le pied a (w/2, h-8) ; l'ombre est dans une toile deux fois plus large."""
    d = ICI1 / "cache"; d.mkdir(exist_ok=True); g = d / f"{nom}_{mode}_{_SRC}{_SRC2 if nom.startswith("bois") else ""}.pkl"
    if g.exists(): ww, hh, a, b = pickle.loads(g.read_bytes()); return pygame.image.frombytes(a, (ww, hh), "RGBA"), pygame.image.frombytes(b, (ww, hh), "RGBA")
    T = Toile(w, h, mode); f(T); s = T.surface(); o = surf(np.zeros_like(T.c), T.ombre(k, q, base)); g.write_bytes(pickle.dumps((w, h, pygame.image.tobytes(s, "RGBA"), pygame.image.tobytes(o, "RGBA")))); return s, o
def poser_lutin(s, l, x, y, omb=(20, 24, 40), a=130, r=1.0):
    im, o = l; w, h = im.get_size(); X, Y = x - w / 2, y - h + 8
    if a: ombre(s, (o, X, Y), 0, 0, r, omb, a)
    s.blit(im, (round(X), round(Y)))
def _village(T): T.oy = T.h - 26.; T.Y = T.Y + (T.h - 8.) - T.oy; village(T)
def tous(s, P, mode, omb=(20, 24, 40), a=130, r=1.0, dy=10, clan=None, vill=None, cle=""):
    clan, vill = clan or groupe, vill or _village
    """Pose les cinq clans et le village ; rend la liste (nom, nombre, x, y du bas) pour les etiquettes."""
    g, (vx, vy) = P.groupes(); L = []; F = [(y + dy, n, k, x) for n, k, x, y in g] + [(vy + 18, "Anmae", 116, vx)]
    for y, n, k, x in sorted(F):
        if n == "Anmae": l = lutin(cle + "anmae", 140, 104, mode, vill); im, o = l; X, Y = x - 70, y - 78; ombre(s, (o, X, Y), 0, 0, r, omb, a); s.blit(im, (round(X), round(Y))); L.append((n, k, x, y + 6))
        else: poser_lutin(s, lutin(f"{cle}clan{k}", 104, 76, mode, lambda T: clan(T, k)), x, y, omb, a, r); L.append((n, k, x, y))
    return L

# --- les pions de bois tourne (la maquette) ------------------------------------------------------------------------------
def tour(T, x, y, profil, c, brille=.5, grain=.05, e=.24):
    """Une piece tournee : profil = [(hauteur, rayon)...] de bas en haut, vue un peu d'en haut."""
    hs = np.array([q[0] for q in profil], np.float32); rs = np.array([q[1] for q in profil], np.float32); t = y - T.Y
    for _ in range(3): r = np.interp(t, hs, rs); nx = np.clip((T.X - x) / np.maximum(r, .01), -1, 1); t = y + e * rs[0] * np.sqrt(1 - nx * nx) - T.Y
    r = np.interp(t, hs, rs); r = np.where((t < hs[0]) | (t > hs[-1]), 0, r); m = np.clip((r - np.abs(T.X - x)) * Z * .5 + .5, 0, 1) * np.clip((t - hs[0]) * Z * .5 + .5, 0, 1) * np.clip((hs[-1] - t) * Z * .5 + .5, 0, 1)
    d = (np.interp(t + .3, hs, rs) - np.interp(t - .3, hs, rs)) / .6; d = np.clip(d, -4, 4); q = 1 / np.sqrt(1 + d * d); nx = np.clip((T.X - x) / np.maximum(r, .01), -1, 1); n = np.stack([nx * q, d * q, np.sqrt(np.clip(1 - nx * nx, 0, 1)) * q], -1)
    T.piece(m, c, 1., brille=brille, n=n, contact=.5, tex=(lambda X, Y: 1 + grain * np.sin((X - x) * 3.1 + np.sin(Y * .5) * .8)) if grain else None)
def boule(r, h0=0., n=14, a0=.0): return [(h0 + r - r * math.cos(a0 + (math.pi - a0) * i / n), max(.02, r * math.sin(a0 + (math.pi - a0) * i / n))) for i in range(n + 1)]
LAQUE, BOIS, SOCLE = (204, 34, 30), (222, 178, 124), (112, 74, 48)
def pion(T, x, y, h, lance=False):
    b = h * .27; corps = [(0, b), (h * .05, b * 1.02), (h * .09, b * .96), (h * .30, b * .74), (h * .50, b * .56), (h * .60, b * .50), (h * .655, b * .40), (h * .68, b * .30)]
    if lance: T.trait((x + b * 1.25, y + 1), (x + b * 1.25, y - h * 1.18), BOIS, 1.7); T.poly([(x + b * 1.25 - 2.6, y - h * 1.12), (x + b * 1.25, y - h * 1.36), (x + b * 1.25 + 2.6, y - h * 1.12)], (236, 232, 222), .8)
    tour(T, x, y, corps, LAQUE, .75, 0.); tour(T, x, y, boule(h * .185, h * .62, a0=.35), BOIS, .35)
def socle(T, w): T.rond(0, 1.6, w, SOCLE, w * .27, r=1.2); T.rond(0, 0, w, BOIS, w * .27, r=1.2, tex=lambda X, Y: 1 + .06 * np.sin(Y * 5 + np.sin(X * .3)))
def pions(T, n):
    if n < 40: socle(T, 25); L = [(-10, -1, 35, 0), (8, 2, 42, 1)]
    elif n < 55: socle(T, 33); L = [(-19, -1, 35, 0), (-1, -3, 35, 0), (16, 2, 42, 1)]
    else: socle(T, 38); L = [(-26, -1, 35, 0), (-8, -4, 35, 0), (6, 3, 24, 0), (22, 1, 42, 1)]
    for x, y, h, l in L: pion(T, x, y, h, l)
def case_bois(T, x, y, r):
    tour(T, x, y, [(0, r * .80), (r * .62, r * .80)], BOIS, .25); T.forme([(x - r * .20, y + r * .19, 1), (x - r * .20, y - r * .30), (x, y - r * .42), (x + r * .20, y - r * .30), (x + r * .20, y + r * .19, 1)], (70, 44, 30), .5)
    tour(T, x, y - r * .55, [(0, r * 1.10), (r * .07, r * 1.10), (r * .16, r * 1.0), (r * .95, r * .14), (r * 1.02, .3)], LAQUE, .7, 0.)
def village_bois(T):
    T.oy = T.h - 28.; T.Y = T.Y + (T.h - 8.) - T.oy; r = 14.5; T.rond(0, -6.4, 63, SOCLE, 26, r=1.5); T.rond(0, -8.4, 63, (206, 160, 104), 26, r=1.5, tex=lambda X, Y: 1 + .05 * np.sin(Y * 3.2 + np.sin(X * .12) * 1.5))
    for x, y, k in ((-28, -20, .86), (2, -25, .92), (32, -19, .88), (-42, -4, .96), (-14, 2, 1.06)): case_bois(T, x, y, r * k)
    tour(T, 14, -2, [(0, 5), (1.2, 5), (1.5, 4.2)], (120, 116, 112), .2, 0.); T.forme([(10.5, -3), (12, -8), (14, -13), (15.5, -8), (17.2, -10), (17.8, -3), (14, -1)], (240, 140, 40), 1.5)
    case_bois(T, 40, 3, r); T.trait((18, -27), (18, -60), BOIS, 2.); T.poly([(19, -59), (41, -52.5), (19, -46)], LAQUE, 1.2)
