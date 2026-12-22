"""LE DECOR : ce que le peuple peint sur la paroi (plantes, monts, betes, frontieres, gens, villages)."""
import math
import numpy as np, pygame
from paroi import CASE, SS, W, H, hx, hache, lavis, FEUILLES, SAPINS, JUNGLES, ACACIAS, CHARBON, MANGANESE, ARGILE, OCRE_R, OCRE_J, SANGUINE
import tampons as T


EMAUX = ("4f8f72", "3f7d68", "62a07c", "376e5e")


def choix(noms, h):
    a = np.array([hx(n) for n in noms], np.float32); return a[np.minimum((h * len(a)).astype(int), len(a) - 1)]


def nappe(g):
    """Une valeur 0..1 qui change lentement d'un lieu a l'autre (les essences vont par nappes)."""
    p = g["P"]; return np.clip(.5 + .30 * np.sin(p[:, 0] * 83 + 2 * np.sin(p[:, 1] * 47)) + .28 * np.sin(p[:, 1] * 97 + p[:, 2] * 41), 0, .999)


def plantes(s):
    feuilles, sapins, jungles, acacias = (FEUILLES[s.saison], SAPINS, JUNGLES, ACACIAS[s.saison]) if s.mat != "bronze" else (EMAUX,) * 4
    """Les arbres et les herbes : un geste par arbre. La saison change le pigment."""
    sa, S = s.saison, s.sols; hiver = sa == "HIVER"
    ok = lambda g, sols: np.isin(g["sol"], [S[n] for n in sols]) & (g["brume"] > 0) & (g["db"] > 10) & g["libre"] & (g["champ"] < .1)
    var = lambda g, amp=.10: 1 + (g["h3"][:, None] - .5) * 2 * amp
    # la foret : serree, les cimes se recouvrent
    g = s.grille(44, 1); m = ok(g, ["FORET"]) & (g["dsol"] > 9) & (g["drive"] > 16)
    con = m & (g["h2"] < np.clip(1.05 - g["temp"] * 1.2, .05, .7) * (1.5 - nappe(g))); feu = m & ~con
    taille = 60 * (.86 + .3 * g["h"])
    s.pose("peint", "sapin_neige" if hiver else "sapin", g["x"][con], g["y"][con] + 22, taille[con] * .94, taille[con] * 1.22, choix(sapins, g["h3"][con]) * var(g)[con], v=g["h"][con])
    s.pose("peint", "feuillu_neige" if hiver else "feuillu", g["x"][feu], g["y"][feu] + 22, taille[feu] * 1.02, taille[feu] * 1.10, choix(feuilles, np.clip(nappe(g) + (g["h3"] - .5) * .34, 0, .999)[feu]) * var(g, .08)[feu], v=g["h"][feu])
    # la jungle : sombre, pleine
    m = ok(g, ["JUNGLE"]) & (g["dsol"] > 8) & (g["drive"] > 16)
    s.pose("peint", "jungle_neige" if hiver else "jungle", g["x"][m], g["y"][m] + 24, taille[m] * 1.16, None, choix(jungles, g["h3"][m]) * var(g)[m], v=g["h"][m])
    # la vallee : des bosquets pres de l'eau, des herbes
    g = s.grille(66, 2); m = ok(g, ["VALLEE"]) & (g["dsol"] > 13) & (g["drive"] > 24) & (g["h2"] < .52)
    chaud = g["temp"] > .8
    for t, nom in ((m & ~chaud, "feuillu"), (m & chaud, "acacia")):
        nn = nom + "_neige" if hiver else nom; pal = feuilles if nom == "feuillu" else acacias
        s.pose("peint", nn, g["x"][t], g["y"][t] + 16, 46 * (.85 + .3 * g["h"][t]) * (1.15 if nom == "acacia" else 1), None, choix(pal, g["h3"][t]) * var(g)[t], v=g["h"][t])
    m = (s.mat == "paroi") & ok(g, ["VALLEE"]) & (g["drive"] > 12) & (g["h2"] > .62)
    s.pose("peint", "herbe", g["x"][m], g["y"][m] + 8, 30 * (.8 + .4 * g["h"][m]), None, hx("5f7340" if not hiver else "8b8468"), v=g["h"][m], a=.9)
    if sa == "PRINTEMPS":
        s.pose("peint", "fleur", g["x"][m] + 22, g["y"][m] - 4, 13, None, choix(("f3e9d2", "d9705a", "e8c04e"), g["h3"][m]), OCRE_J, v=0, pied=False)
    # la savane, la plaine, la steppe : de l'air ; un arbre ici ou la, des touffes
    g = s.grille(118, 3); touffe = np.sin(g["P"][:, 0] * 61) + np.sin(g["P"][:, 1] * 73 + 1) + np.sin(g["P"][:, 2] * 67 + 2)
    m = ok(g, ["SAVANE"]) & (g["dsol"] > 22) & (g["drive"] > 26) & (g["h2"] < .30 + .12 * touffe)
    s.pose("peint", "acacia_neige" if hiver else "acacia", g["x"][m], g["y"][m] + 20, 62 * (.82 + .36 * g["h"][m]), None, choix(acacias, g["h3"][m]) * var(g)[m], v=g["h"][m])
    m = ok(g, ["PLAINE"]) & (g["dsol"] > 24) & (g["drive"] > 26) & (g["h2"] < .05 + .05 * touffe)
    s.pose("peint", "feuillu_neige" if hiver else "feuillu", g["x"][m], g["y"][m] + 20, 50 * (.85 + .3 * g["h"][m]), None, choix(feuilles, g["h3"][m]) * var(g)[m], v=g["h"][m])
    g = s.grille(92, 4); m = (s.mat == "paroi") & ok(g, ["PLAINE", "SAVANE", "STEPPE", "TOUNDRA"]) & (g["dsol"] > 14) & (g["drive"] > 12) & (g["h2"] < .42)
    s.pose("peint", "herbe", g["x"][m], g["y"][m] + 8, 38 * (.75 + .5 * g["h"][m]), None, hx({"HIVER": "a08a62", "PRINTEMPS": "7d8a3c", "ETE": "98702a", "AUTOMNE": "96591f"}[sa]), v=g["h"][m], a=.92)
    if s.mat == "enduit":                   # au village, le geste se range : des semis reguliers
        g = s.grille(46, 4, .10); m = ok(g, ["PLAINE", "SAVANE", "STEPPE"]) & (g["dsol"] > 16) & (g["drive"] > 14)
        s.pose("peint", "point", g["x"][m], g["y"][m], 6.5 * (.8 + .4 * g["h"][m]), None, hx({"HIVER": "b09a72", "PRINTEMPS": "a99a48", "ETE": "c08a34", "AUTOMNE": "bd7a34"}[sa]), v=g["h"][m], a=.85, pied=False)
        g = s.grille(46, 5, .10); m = ok(g, ["VALLEE"]) & (g["dsol"] > 12) & (g["drive"] > 14)
        s.pose("peint", "herbe", g["x"][m], g["y"][m] + 6, 21, None, hx("5d7a40" if not hiver else "8b8f78"), v=g["h"][m], a=.85)
    m = ok(g, ["MARAIS"]) & (g["h2"] < .75); s.pose("peint", "roseaux", g["x"][m], g["y"][m] + 14, 44 * (.85 + .3 * g["h"][m]), None, OCRE_R, hx("3a4438"), v=g["h"][m])
    m = ok(g, ["DESERT"]) & (g["h2"] < .5); s.pose("peint", "dune", g["x"][m], g["y"][m], 70, None, hx("b98544"), v=g["h"][m])


def reliefs(s):
    S = s.sols; neige = s.saison == "HIVER"
    for nom, but, l, t in (("COLLINE", 74, 92, "colline"), ("MONTAGNE", 78, 118, "montagne"), ("SOMMET", 78, 132, "sommet")):
        g = s.grille(but, 6); m = (g["sol"] == S[nom]) & (g["brume"] > 0) & (g["db"] > 14) & g["libre"] & (g["drive"] > 20)
        s.pose("peint", "sommet" if neige and nom == "MONTAGNE" else t, g["x"][m], g["y"][m] + 24, l * (.85 + .3 * g["h"][m]), None, choix(("b98a5e", "a97c55"), g["h3"][m]), v=g["h2"][m])


def eaux(s, nom="vague"):
    S = s.sols; g = s.grille(150, 7); m = (g["sol"] == S["EAU"]) & (g["brume"] > 0) & (g["dcote"] < -96) & (g["db"] > 26) & (g["h2"] < .62)
    s.pose("peint", nom, g["x"][m], g["y"][m], 64 if nom == "vague" else 58, None, c2=hx("d9dccb"), a=.62, v=g["h"][m], pied=False)


def troupeaux(s, betes, graine=9, but=560, part=.55, ecart=170):
    """Le gibier : quelques betes ensemble, la ou la chasse est bonne."""
    S = s.sols; g = s.grille(but, graine); m = np.isin(g["sol"], [S[n] for n in ("PLAINE", "SAVANE", "STEPPE", "TOUNDRA")]) & (g["brume"] > 0) & (g["db"] > 60) & (g["dsol"] > 60) & (g["h2"] < part) & (g["drive"] > 58)
    for ox, oy, _ in s.occupe: m &= np.hypot(g["x"] - ox, g["y"] - oy) > ecart
    n = 0
    for i in np.nonzero(m)[0]:
        troupeau(s, g["x"][i], g["y"][i], betes[int(g["h"][i] * len(betes) * .999)], 3 + int(g["h3"][i] * 2.99), g["h"][i] * 97); n += 1
    return n


def troupeau(s, x, y, nom, n, graine, l=78, a=.96):
    r = np.random.default_rng(int(graine * 1000)); place = [(0, 0), (74, -22), (62, 34), (-70, 26), (138, 10), (-58, -30)][:n]
    c = {"bison": ("8a3a20", "6d2e1c"), "cheval": ("b8702c", "a85a26"), "cerf": ("a4492a", "b45c30"), "mammouth": ("6d4030", "5a3428"), "auroch": ("33231f", "7a3420")}[nom]
    sens = -1 if r.random() < .5 else 1
    if s.mat == "bronze": c = ("b8532e", "9c4126")
    for i, (dx, dy) in enumerate(place):
        k = l * (1 if i == 0 else r.uniform(.70, .90)) * {"mammouth": 1.25, "cerf": .92}.get(nom, 1)
        s.pose("peint", nom, x + dx * sens + r.normal() * 5, y + dy + r.normal() * 4 + k * .3, -k * sens if sens < 0 else k, k, hx(c[i % 2]) * r.uniform(.92, 1.1), MANGANESE, a=a, v=r.random())


# --- les frontieres -------------------------------------------------------------------------------
def contours(s):
    """Le tour de chaque terre : (numero du peuple, points 2x dans l'ordre, ferme)."""
    z = s.c["zone"][::2, ::2]; out = []
    for k in np.unique(z):
        if k < 0: continue
        m = pygame.mask.from_surface(_surf(z == k), 127)
        for c in m.connected_components(60):
            p = np.array(c.outline(1), np.float32)
            if len(p) < 30: continue
            q = np.concatenate([p[-6:], p, p[:6]]); ker = np.array([1, 3, 6, 9, 10, 9, 6, 3, 1], np.float32); ker /= ker.sum()
            p = np.stack([np.convolve(q[:, i], ker, "same")[6:-6] for i in (0, 1)], 1); out.append((int(k), p * SS + 1))
    return out


def _surf(m):
    s = pygame.Surface((m.shape[1], m.shape[0]), pygame.SRCALPHA); a = pygame.surfarray.pixels_alpha(s); a[:] = (m.T * 255).astype(np.uint8); del a; return s


def le_long(p, pas):
    """Des points tous les `pas` le long du contour ferme, avec leur direction."""
    q = np.vstack([p, p[:1]]); d = np.hypot(*np.diff(q, axis=0).T); L = np.concatenate([[0], np.cumsum(d)]); n = max(3, int(round(L[-1] / pas))); t = np.linspace(0, L[-1], n, endpoint=False)
    f = lambda t: np.stack([np.interp(t % L[-1], L, q[:, i]) for i in (0, 1)], 1)
    a = f(t); b = f(t + 6) - f(t - 6); return a, np.arctan2(b[:, 1], b[:, 0])


def frontieres(s, genre="points"):
    zc = s.c["zone_couleurs"] / 255.0; bronze = s.mat == "bronze"
    for k, p in contours(s):
        c = np.clip(zc[k], 0, 1); jeu = np.random.default_rng(k * 7 + len(p)); fonce = c * .62 + c * c * .20
        if genre == "points":
            a, ang = le_long(p, 21); bon = (a[:, 0] > 6) & (a[:, 1] > 6) & (a[:, 0] < W * SS - 8) & (a[:, 1] < H * SS - 8); a, ang = a[bon], ang[bon]; n = len(a)
            s.pose("peint", "point", a[:, 0] + jeu.normal(size=n) * 1.2, a[:, 1] + jeu.normal(size=n) * 1.2, 23 * jeu.uniform(.9, 1.12, n), None, fonce, v=jeu.random(n), rot=ang, pied=False)
        elif genre == "dents":
            q = max(.55, min(1., s.px / 40)); a, ang = le_long(p, 27 * q); bon = (a[:, 0] > 6) & (a[:, 1] > 6) & (a[:, 0] < W * SS - 8) & (a[:, 1] < H * SS - 8); a, ang = a[bon], ang[bon]
            aire = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); s.pose("peint", "dents", a[:, 0], a[:, 1], 29 * q if aire > 0 else -29 * q, 30 * q if aire < 0 else -30 * q, fonce, rot=ang, pied=False)


# --- les gens -------------------------------------------------------------------------------------
def pigment(c):
    """La couleur d'un peuple, en terre : la meme teinte, un peu moins vive que l'ecran."""
    g = float(np.dot(c, (.3, .55, .15))); return np.clip((c * .88 + g * .12) * .94, 0, 1)


def gens(s):
    """Les bandes : un souffle a la couleur du peuple, et ses silhouettes en marche."""
    chef = set(s.o.get("chef", []))
    for i, j in sorted(enumerate(s.o["jetons"]), key=lambda q: q[1]["y"]):
        c = np.array(j["couleur"], np.float32) / 255; x, y = j["x"] * SS, j["y"] * SS; est_chef = i in chef and not s.o["villages"]
        k = 1.14 if est_chef else 1.0
        s.pose("gens", "souffle", x, y + 2, 196 * k, 168 * k, pigment(c), v=(i * .37) % 1, pied=False)
        s.pose("gens", "bande_chef" if est_chef else "bande", x, y + 42 * k, 116 * k, None, hx("2a1a17"), hx("1c1311"), v=(i * .29) % 1)


def villages(s, genre="maisons"):
    for v in sorted(s.o["villages"], key=lambda q: q["y"]):
        c = np.array(v["couleur"], np.float32) / 255; x, y = v["x"] * SS, v["y"] * SS; mien = not v["souvenir"]
        n = 1 if not mien else (3 if v.get("gens", 0) < 60 else 5 if v["gens"] < 160 else 7); k = (1.0 if n == 5 else 1.14) if mien else .74
        if s.px < 24: k *= .74
        if not mien: c = np.clip(c * 1.5, 0, 1)
        if s.mat == "bronze": s.pose("gens", "cabochon", x, y + 2, 206 * k, 178 * k, pigment(c), CHARBON, hx("f0c468"), pied=False)
        else: s.pose("gens", "souffle", x, y - 4, 250 * k, 206 * k, pigment(c), v=.2, pied=False, a=1.0)
        if mien and v.get("enceinte"): s.pose("gens", "enceinte", x, y + 4 * k, 244 * k, 244 * k, hx("a87a48" if s.mat != "bronze" else "f0c468"), CHARBON, pied=False)
        if n == 1: s.pose("gens", "huttes1", x, y + 40 * k, 118 * k, None, hx("a8763c"), CHARBON, ARGILE)
        else: s.pose("gens", f"{genre}{n}" if genre == "maisons" else f"huttes{ {3: 1, 5: 3, 7: 6}[n]}", x, y + (74 if not v.get("enceinte") else 60) * k, (176 if not v.get("enceinte") else 142) * k, None, c * .86 if genre == "maisons" else hx("b57f3a"), CHARBON, ARGILE if s.mat != "bronze" else hx("ffe6ac"))


def choisi(s):
    """Qui est choisi : un cercle de points d'argile blanche autour de lui."""
    v = [q for q in s.o["villages"] if not q.get("souvenir")]; q = (v or s.o["jetons"])[0]; k = .74 if s.px < 24 else 1
    a, b = ((152, 136) if v and v[0].get("enceinte") else (116, 98) if v else (88, 78)); t = np.linspace(0, 2 * math.pi, 40 if v else 30, endpoint=False)
    s.pose("gens", "point", q["x"] * SS + np.cos(t) * a * k, q["y"] * SS + 3 + np.sin(t) * b * k, 11, None, hx("fff6e0") if s.mat != "bronze" else hx("ffe9b0"), v=.5, pied=False)


def noms(s, e):
    """Les noms des peuples et les nombres, par-dessus (pygame)."""
    pris = []
    for q in sorted(s.o["etiquettes"], key=lambda q: q["y"]):
        t = q["texte"]
        if t.isdigit():
            v = next((v for v in s.o["villages"] if abs(v["x"] - q["x"]) < 45 and abs(v["y"] - q["y"]) < 20), None)
            if v: k = .74 if s.px < 24 else 1; e.nombre(t, v["x"] + (58 if v.get("enceinte") else 50) * k, v["y"] + (46 if v.get("enceinte") else 34) * k)
            else:
                j = min(s.o["jetons"], key=lambda j: abs(j["x"] - q["x"]) + abs(j["y"] - q["y"])); e.nombre(t, j["x"] + 33, j["y"] + 22)
        else:
            t = t.replace(" ", ""); v = min(s.o["villages"], key=lambda v: abs(v["x"] - q["x"]) + abs(v["y"] - q["y"])); mien = not v.get("souvenir")
            if q["y"] > H: continue
            f = .74 if s.px < 24 else 1; y = v["y"] - ((76 if v.get("enceinte") else 64) if mien else 40) * f; l = len(t) * (8 if mien else 7)
            if any(abs(v["x"] - a) < l + b and abs(y - c) < 18 for a, b, c in pris): y = v["y"] + 34 * f
            pris.append((v["x"], l, y)); e.nom(t, v["x"], y, v["couleur"], 21 if mien else 17)
