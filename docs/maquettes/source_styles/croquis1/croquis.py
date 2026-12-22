"""LES QUATRE CROQUIS : python croquis.py [realiste maquette atlas papier] -> docs/maquettes/styles2/<nom>.png"""
from outils import *
import sols as S
import gens as G
MOINS = "−"
def barre(s, fond, c, fort, alerte, icone, y=12, h=40, nom="sans-bold", t=20, seps=None, dedans=16):
    """La barre du haut : trois choses. `fond(x, y, w, h)` dessine le support ; rend le rectangle."""
    a, b = "Automne,", "an 20"; bl = [[("saison", None), (a, fort), (b, c)], [("gens", None), ("362", fort), ("gens", c)], [("vivres", None), ("Vivres", c), ("2767,", fort), (MOINS + "64", alerte), ("par semaine", c)]]
    lar = lambda q: sum((26 if v is None else largeur(k, nom, t)) + 7 for k, v in q) - 7; tot = sum(lar(q) for q in bl) + 2 * dedans + 2 * 44; x = (W - tot) // 2; fond(x, y, tot, h); xx = x + dedans; m = y + h / 2
    for i, q in enumerate(bl):
        for k, v in q:
            if v is None: ic = theme.icon({"saison": "automne", "gens": "gens", "vivres": "vivres"}[k], 24, icone); s.blit(ic, (xx, m - 12)); xx += 33
            else: xx = ecrire(s, k, xx, m, nom, t, v) + 7
        xx += 44 - 7
        if i < 2 and seps: seps(xx - 22, y, h)
    return x, y, tot, h
def cartels(s, L, dessine, plus=0):
    for n, k, x, y in L: dessine(n, str(k), x, y + 17 + plus, n == "Anmae")

def realiste(P):
    s = P.peindre(S.REAL1, S.REAL2); L = G.tous(s, P, "volume", (22, 24, 34), 150, 1.1)
    def cartel(n, k, x, y, gros):
        t = 21 if gros else 18; w1, w2 = largeur(n, "sans-bold", t), largeur(k, "sans-black", t); h = 28 if gros else 24; w = w1 + w2 + 26; X, Y = round(x - w / 2), round(y - h / 2)
        f = plaque(w, h, 4, (26, 25, 26)); f.set_alpha(225); ombre(s, (f, X, Y), 1, 2, 2, (0, 0, 0), 110); s.blit(f, (X, Y)); r = plaque(w2 + 13, h - 4, 3, (190, 36, 30)); s.blit(r, (X + w - w2 - 15, Y + 2))
        ecrire(s, n, X + 7, y, "sans-bold", t, (250, 243, 228)); ecrire(s, k, X + w - 8.5, y, "sans-black", t, (255, 255, 255), "d")
    cartels(s, L, cartel)
    def fond(x, y, w, h):
        f = plaque(w, h, 5, (28, 28, 30)); f.set_alpha(232); ombre(s, (f, x, y), 0, 3, 5, (0, 0, 0), 120); s.blit(f, (x, y)); pygame.draw.line(s, (190, 156, 96), (x + 5, y + h - 1), (x + w - 6, y + h - 1))
    barre(s, fond, (214, 206, 190), (255, 250, 238), (255, 138, 96), (214, 178, 112), seps=lambda x, y, h: pygame.draw.line(s, (84, 80, 76), (x, y + 10), (x, y + h - 11)))
    return s
def cordon(s, P, c1=(214, 40, 34), c2=(150, 20, 22), e=5.0, z=4):
    """Le territoire : un fil de laine rouge torsade, tenu par des clous de laiton."""
    t = toile(z=z)
    for l in contour(P.f["zone"], 0., 7, .5):
        n = len(l); d = np.roll(l, -2, 0) - np.roll(l, 2, 0); d /= np.maximum(np.hypot(*d.T), 1e-3)[:, None]; pygame.draw.lines(t, c2, True, l * z, int(e * z)); 
        for p in l[::2]: pygame.draw.circle(t, c2, p * z, e * z / 2)
        for i in range(0, n, 9):
            a, b = l[i - 5], l[(i + 5) % n]; na, nb = d[i - 5], d[(i + 5) % n]; w = e * .34; p, q = (a + np.array([-na[1], na[0]]) * w) * z, (b - np.array([-nb[1], nb[0]]) * w) * z; pygame.draw.line(t, c1, p, q, int(1.9 * z)); pygame.draw.circle(t, c1, p, .95 * z); pygame.draw.circle(t, c1, q, .95 * z); m = (p + q) / 2; pygame.draw.line(t, (240, 96, 80), (p + m) / 2, (m + (q - m) * .4), int(.6 * z))
        for i in range(0, n - 60, max(120, n // max(1, round(n / 210)))): pygame.draw.circle(t, (96, 66, 24), l[i] * z, 3.6 * z); pygame.draw.circle(t, (214, 172, 84), l[i] * z, 3.0 * z); pygame.draw.circle(t, (255, 236, 176), (l[i] - .9) * z, 1.0 * z)
    t = pygame.transform.smoothscale(t, (W, H)); ombre(s, t, 2.5, 3, 1.6, (24, 16, 10), 150); s.blit(t, (0, 0))
def bois(w, h, a, b, r=5, graine=3):
    """Une planchette : le fil du bois court de gauche a droite."""
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32); f = .5 + .28 * np.sin(Y * .55 + 1.6 * np.sin(X * .010 + graine) + .7 * np.sin(X * .031 + 2 * graine)) + .13 * np.sin(Y * 1.9 + 2. * np.sin(X * .017 + graine)); c = np.array(a) + (np.array(b) - np.array(a)) * np.clip(f, 0, 1)[..., None]
    c[:2] += 22; c[-3:] -= 26; s = pygame.Surface((w, h), pygame.SRCALPHA); pygame.surfarray.pixels3d(s)[:] = np.clip(c, 0, 255).transpose(1, 0, 2).astype(np.uint8); m = plaque(w, h, r, (255, 255, 255)); pygame.surfarray.pixels_alpha(s)[:] = pygame.surfarray.array_alpha(m); return s
def flou_bords(s, haut=70, bas=110, r=2.2):
    """La faible profondeur de champ : le haut et le bas de la table sont un peu flous."""
    a = pygame.surfarray.array3d(s).astype(np.float32); f = np.stack([flou(a[..., i], r) for i in range(3)], -1); y = np.arange(H); m = np.clip(np.maximum((haut - y) / haut, (y - H + bas) / bas), 0, 1)[None, :, None]; m = m * m * (3 - 2 * m); pygame.surfarray.blit_array(s, (a * (1 - m) + f * m).astype(np.uint8))
def maquette(P):
    s = P.peindre(S.MAQ1, S.MAQ2); cordon(s, P); flou_bords(s); L = G.tous(s, P, "volume", (30, 20, 12), 165, 1.0, clan=G.pions, vill=G.village_bois, cle="bois")
    def cartel(n, k, x, y, gros):
        t = 21 if gros else 18; w1, w2 = largeur(n, "sans-black", t), largeur(k, "sans-black", t); h = 28 if gros else 24; w = w1 + w2 + 22; X, Y = round(x - w / 2), round(y - h / 2)
        f = plaque(w, h, 2, (250, 242, 222), bord=(206, 188, 152)); ombre(s, (f, X, Y), 2, 3, 1.6, (30, 18, 8), 170); s.blit(f, (X, Y)); ecrire(s, n, X + 8, y, "sans-black", t, (52, 34, 24)); ecrire(s, k, X + w - 8, y, "sans-black", t, (190, 24, 22), "d")
    cartels(s, L, cartel, 6)
    def fond(x, y, w, h):
        f = bois(w, h, (214, 172, 118), (236, 202, 150)); ombre(s, (f, x, y), 3, 5, 3.5, (20, 10, 4), 170); s.blit(f, (x, y))
    barre(s, fond, (84, 56, 36), (44, 26, 16), (178, 24, 16), (110, 66, 36), h=42, nom="sans-black", seps=lambda x, y, h: (pygame.draw.line(s, (178, 134, 86), (x, y + 8), (x, y + h - 10)), pygame.draw.line(s, (248, 222, 178), (x + 1, y + 8), (x + 1, y + h - 10))), dedans=20)
    return s
def signe(s, l, x, y, c=(222, 36, 28)):
    """Un signe de carte : la silhouette, cernee de blanc."""
    im, _ = l; w, h = im.get_size(); X, Y = round(x - w / 2), round(y - h + 8); m = pygame.surfarray.array_alpha(im).astype(np.float32) / 255; f = np.clip(flou(np.pad(m, 6), 1.5) * 5.2, 0, 1); b = pygame.Surface((w + 12, h + 12), pygame.SRCALPHA); b.fill((255, 255, 255, 0)); pygame.surfarray.pixels_alpha(b)[:] = (f * 255).astype(np.uint8)
    ombre(s, (b, X - 6, Y - 6), 0, 1.5, 1.8, (40, 50, 70), 90); s.blit(b, (X - 6, Y - 6)); s.blit(im, (X, Y))
class Rouge(G.Teintes): rouge = (222, 36, 28); peau = cheveu = noir = (92, 18, 20); cuir = fourrure = bois = pierre = vannerie = (150, 22, 22); paille = (222, 36, 28); terre = (150, 22, 22)
def atlas(P):
    s = P.peindre(S.ATL1, S.ATL2); g, (vx, vy) = P.groupes(); L = []
    def vil(T): T.oy = T.h - 26.; T.Y = T.Y + (T.h - 8.) - T.oy; G.village_signe(T, Rouge)
    signe(s, G.lutin("anmae", 140, 104, "signe", vil), vx, vy + 14)
    for n, k, x, y in g: signe(s, G.lutin(f"clan{k}", 104, 76, "signe", lambda T: G.groupe(T, k, 42, Rouge)), x, y + 10); L.append((n, k, x, y + 10))
    L.append(("Anmae", 116, vx, vy + 14))
    def cartel(n, k, x, y, gros):
        t = 24 if gros else 19; w1, w2 = largeur(n, "sans-bold", t), largeur(k, "sans-black", t); X = round(x - (w1 + w2 + 6) / 2); ecrire(s, n, X, y, "sans-black" if gros else "sans-bold", t, (28, 34, 46), halo=(255, 255, 255), r=3); ecrire(s, k, X + w1 + 7, y, "sans-black", t, (206, 26, 20), halo=(255, 255, 255), r=3)
    cartels(s, L, cartel, -2)
    def fond(x, y, w, h): f = plaque(w, h, 8, (255, 255, 255)); ombre(s, (f, x, y), 0, 2, 5, (30, 40, 60), 95); s.blit(f, (x, y))
    barre(s, fond, (92, 100, 114), (24, 30, 42), (206, 26, 20), (60, 70, 88), seps=lambda x, y, h: pygame.draw.line(s, (216, 220, 226), (x, y + 10), (x, y + h - 11)))
    return s
def decoupe(s, l, x, y, marge=1.4, a=120, bas=8, papier_=(252, 246, 234), omb=(46, 30, 40)):
    """Une figure de papier debout : une marge claire laissee par les ciseaux, une ombre nette couchee au sol."""
    im, o = l; w, h = im.get_size(); X, Y = round(x - w / 2), round(y - h + bas); ombre(s, (o, X, Y), 0, 0, .8, omb, a); m = pygame.surfarray.array_alpha(im).astype(np.float32) / 255; f = np.clip(flou(np.pad(m, 6), marge * .75) * 5.0, 0, 1); b = pygame.Surface((w + 12, h + 12), pygame.SRCALPHA); b.fill((*papier_, 0)); pygame.surfarray.pixels_alpha(b)[:] = (f * 255).astype(np.uint8)
    ombre(s, (b, X - 6, Y - 6), 1.5, 1.5, 1.2, omb, 90); s.blit(b, (X - 6, Y - 6)); s.blit(im, (X, Y))
class Feuilles(G.Teintes): rouge = (216, 40, 34); paille = (246, 214, 140); terre = (196, 138, 92); cuir = (232, 178, 112); vannerie = (246, 206, 122)
def papier(P):
    s = P.peindre(S.PAP1, S.PAP2); g, (vx, vy) = P.groupes(); L = []; f = P.f; rng = np.random.default_rng(11); occ = [(vx, vy + 14, 84, 76)] + [(x, y + 10, 66, 58) for _, _, x, y in g]; A = []
    for _ in range(4000):                                            # les arbres : le long de l'eau et en bosquets, jamais sous une figure ni un nom
        x, y = rng.uniform(8, W - 8), rng.uniform(66, H - 6); i, j = int(y), int(x)
        if f["vue"][i, j] < 14 or f["riv"][i, j] < 13 or f["bois"][i, j] > -10 or abs(f["zone"][i, j]) < 11 or abs(f["val"][i, j]) < 7: continue
        v = f["val"][i, j] > 0; d = 1. if v and f["riv"][i, j] < 34 else .16 if v else .10
        if rng.random() > d or any(abs(x - a) < l and abs(y - b) < h for a, b, l, h in occ) or any((x - a) ** 2 + ((y - b) * 1.3) ** 2 < (24 if v else 48) ** 2 for a, b, *_ in A): continue
        A.append((x, y, int(v), int(rng.integers(0, 3))))
        if len(A) > 95: break
    objs = [(y, "a", (x, v, k)) for x, y, v, k in A] + [(y + 10, "c", (n, k, x)) for n, k, x, y in g] + [(vy + 16, "v", vx)]
    for y, t, q in sorted(objs, key=lambda q: q[0]):
        if t == "a": x, v, k = q; decoupe(s, G.lutin(f"arbre{v}{k}", 40, 44, "papier", lambda T: G.arbre(T, v, k)), x, y, .8, 100)
        elif t == "c": n, k, x = q; decoupe(s, G.lutin(f"p{k}", 104, 76, "papier", lambda T: G.groupe(T, k, 45, Feuilles)), x, y); L.append((n, k, x, y))
        else:
            def vil(T): T.oy = T.h - 26.; T.Y = T.Y + (T.h - 8.) - T.oy; G.village(T, Feuilles, 16.)
            decoupe(s, G.lutin("anmaep", 144, 112, "papier", vil), q, y, bas=26); L.append(("Anmae", 116, q, y + 6))
    def cartel(n, k, x, y, gros):
        t = 21 if gros else 18; w1, w2 = largeur(n, "sans-black", t), largeur(k, "sans-black", t); h = 28 if gros else 24; w = w1 + w2 + 24; X, Y = round(x - w / 2), round(y - h / 2)
        z = 4; f = toile(w, h, z); pygame.draw.polygon(f, (253, 248, 236), [(3 * z, 0), (w * z, 1 * z), ((w - 3) * z, h * z), (0, (h - 1) * z)]); f = pygame.transform.smoothscale(f, (w, h)); ombre(s, (f, X, Y), 2.5, 3, 1.4, (46, 30, 40), 130); s.blit(f, (X, Y)); ecrire(s, n, X + 9, y, "sans-black", t, (58, 40, 52)); ecrire(s, k, X + w - 9, y, "sans-black", t, (206, 32, 28), "d")
    cartels(s, L, cartel, 3)
    def fond(x, y, w, h):
        z = 3
        for c, dx, dy, e in (((216, 40, 34), 0, 5, 0), ((253, 248, 236), 0, 0, 0)):
            f = toile(w, h, z); pygame.draw.polygon(f, c, [((4 + dy) * z, 0), ((w - dy) * z, 2 * z), ((w - 5) * z, h * z), (0, (h - 2) * z)]); f = pygame.transform.smoothscale(f, (w, h)); ombre(s, (f, x + dx, y + dy), 2.5, 3.5, 2, (30, 18, 28), 140); s.blit(f, (x + dx, y + dy))
    barre(s, fond, (112, 88, 100), (58, 40, 52), (206, 32, 28), (98, 80, 108), y=10, nom="sans-black", seps=lambda x, y, h: pygame.draw.line(s, (222, 208, 198), (x, y + 9), (x - 1, y + h - 10)), dedans=22)
    return s
if __name__ == "__main__":
    P = Pays()
    for n in sys.argv[1:] or ["realiste", "maquette", "atlas", "papier"]:
        t = []; f = P.peindre; P.peindre = lambda *a: [(f(*a), t.append(P.ms)) for _ in range(9)] and f(*a)      # la carte graphique est partagee : le plus court des essais
        s = globals()[n](P); P.peindre = f; garder(n, s); print(n, round(min(t), 2), "ms")
