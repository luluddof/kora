"""LE STYLE « PAROI » : le monde est peint par le peuple, sur la matiere de son temps, eclaire par son feu.
    python paroi.py                  refait tout (docs/maquettes/esthetique/paroi/*.png)
    python paroi.py debut pays ...   seulement ces images ; --brouillon : les essais dans le dossier de travail
Les fichiers : matieres.py (les supports), tampons.py (les formes peintes), nuanceur.py (le shader),
objets.py (l'interface en os, ardoise, argile, bronze) ; ici : les palettes, le semis, la composition."""
import math, sys, time
from pathlib import Path
ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "kit")); sys.path.insert(0, str(ICI))
import numpy as np, pygame, moderngl
import rendu
from rendu import Vue, ctx, W, H, SS
import matieres, tampons as T, nuanceur as NU
SORTIE = ICI.parents[4] / "docs" / "maquettes" / "esthetique" / "paroi"
CASE = 2 * math.pi / 1536
hx = lambda s: np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255

# --- les pigments ---------------------------------------------------------------------------------
CHARBON, MANGANESE, ARGILE = hx("241b19"), hx("3b2a2c"), hx("f3e9d2")
OCRE_R, OCRE_J, SANGUINE = hx("a23c22"), hx("d59a3a"), hx("7c2a1c")
TERRE_V, VERT_S, VERT_N = hx("8b9660"), hx("56683c"), hx("33422a")

# (lavis r g b, densite) par sol, puis les couleurs des feuilles par saison
def lavis(saison, mat):
    p = dict(PLAINE=("dcc27c", .62), VALLEE=("8a9f62", .95), STEPPE=("d9b565", .66), FORET=("8d8a50", .78), COLLINE=("cfa869", .62), MONTAGNE=("b89a78", .60), SOMMET=("cdbfa8", .6),
             EAU=("33505c", 1), COTE=("ecd9ae", .8), DESERT=("ecc98a", .7), TOUNDRA=("b9ad8e", .6), GLACE=("f0ece2", .95), MARAIS=("7d9084", .85), JUNGLE=("5c7044", .92), SAVANE=("dfae52", .70))
    if saison == "AUTOMNE": p.update(PLAINE=("d8b065", .50), VALLEE=("8f9450", .95), FORET=("8e5a30", .95), SAVANE=("dba247", .74), JUNGLE=("5f6c3c", .92))
    if saison == "PRINTEMPS": p.update(PLAINE=("cbc37a", .66), VALLEE=("7da05c", .97), FORET=("6f7f46", .92), SAVANE=("d8b860", .68), STEPPE=("cdbb6e", .66))
    if saison == "HIVER": p.update(PLAINE=("d6c7a4", .55), VALLEE=("a2a888", .85), FORET=("a09a80", .66), SAVANE=("d6bf8e", .56), JUNGLE=("66745a", .85))
    if mat == "bronze":                     # sur le metal : des emaux et des patines
        return dict(PLAINE=("e0b264", .5), VALLEE=("5f9a78", .95), STEPPE=("d8a858", .4), FORET=("4f7f62", .9), COLLINE=("c48a4a", .5), MONTAGNE=("a8794a", .6), SOMMET=("e6dcc4", .8), EAU=("2a7a80", 1), COTE=("f0d090", .9), DESERT=("ecc27a", .4), TOUNDRA=("b8a684", .5), GLACE=("e8eae6", .9), MARAIS=("4f8c8a", .9), JUNGLE=("2f5f4a", .95), SAVANE=("e2ae5a", .4))
    if mat == "enduit":                     # sur la chaux : des pigments plus clairs, plus nets
        q = dict(PLAINE=("e2cf94", .55), VALLEE=("93ab6c", 1.0), STEPPE=("e6cb84", .6), FORET=("7f9258", .95), COLLINE=("dcb880", .6), MONTAGNE=("c9a98a", .65), MARAIS=("86a59a", .95), JUNGLE=("55704a", 1.0), SAVANE=("e8c680", .60), DESERT=("f0d8a4", .6))
        if saison == "PRINTEMPS": q.update(VALLEE=("8bb06a", 1.0), SAVANE=("e2cd86", .60), PLAINE=("d3cd8c", .6))
        if saison == "AUTOMNE": q.update(VALLEE=("a3a45c", 1.0), SAVANE=("e6b866", .62), PLAINE=("dfbf74", .6))
        if saison == "HIVER": q.update(VALLEE=("aeb79e", .95), SAVANE=("e0cfa8", .5), JUNGLE=("5f7560", 1.0))
        p.update(q)
    return p

FEUILLES = dict(PRINTEMPS=("7f9a4a", "9bb255", "688a44"), ETE=("5d7a3a", "6f8a3f", "4c6a36"), AUTOMNE=("a94a26", "bd6a2a", "c88a34", "8a3a1f"), HIVER=("8a7f6a", "7d745f", "968a72"))
SAPINS = ("3f5836", "4a6238", "33492f")
JUNGLES = ("4b6632", "3d5a30", "5d7436", "34502c")
ACACIAS = dict(PRINTEMPS=("6f8c3c", "7f9640"), ETE=("63793a", "758238"), AUTOMNE=("8a7a30", "9a6a2c"), HIVER=("7c7a58", "8a8466"))


# --- les reglages de chaque support ------------------------------------------------------------------
def reglages(s, **plus):
    """Les nombres du nuanceur pour cette scene : les pigments, le feu, la matiere."""
    la = lavis(s.saison, s.mat); f = [q for q in s.o["villages"] if not q.get("souvenir")] or s.o["jetons"]
    u = dict(lavis=[tuple(hx(la[n][0])) + (la[n][1],) for n in s.o["sols"]] + [(0, 0, 0, 0)], feu=(f[0]["x"] * SS - 330.0, f[0]["y"] * SS - 460.0), neige=.95 if s.saison == "HIVER" else 0.0, vignette=.30, tuile=28.0, forceTerre=6.0)
    if s.mat == "paroi": u.update(cNu=tuple(hx("f2e8d4")), cNuO=tuple(hx("d2b48c")), cEau=tuple(hx("456b76")), cEauP=tuple(hx("233c49")), cEcume=tuple(hx("e8e2cf")), cRiv=tuple(hx("2c5a6e")), cRivB=tuple(hx("f3e9d0")),
        cFeu=(1.04, .975, .87), cPenombre=(.425, .378, .362), cNuit=(.112, .103, .108), relief=19.0, reliefNuit=44.0)
    if s.mat == "enduit": u.update(cNu=tuple(hx("faf4e6")), cNuO=tuple(hx("ead9bb")), cEau=tuple(hx("3d7f93")), cEauP=tuple(hx("1f4a63")), cEcume=tuple(hx("f1ead6")), cRiv=tuple(hx("23607c")), cRivB=tuple(hx("f8f0dc")),
        cFeu=(1.0, .965, .895), cPenombre=(.515, .447, .415), cNuit=(.27, .225, .20), relief=15.0, reliefNuit=30.0)
    if s.mat == "bronze": u.update(cNu=tuple(hx("ecbd6c")), cNuO=tuple(hx("c08a48")), cEau=tuple(hx("2a7a80")), cEauP=tuple(hx("1a4f60")), cEcume=tuple(hx("ffe2a0")), cRiv=tuple(hx("dfe8e6")), cRivB=tuple(hx("2a1c14")),
        cFeu=(1.0, .955, .87), cPenombre=(.47, .43, .42), cNuit=(.40, .40, .42), relief=17.0, reliefNuit=17.0, neige=0.0)
    u.update(plus); return u


# --- l'atlas des tampons --------------------------------------------------------------------------
GOUTTES = matieres.onde(np.random.default_rng(77), 34, 80, .2, n=512)
class Atlas:
    COLS = 10
    def __init__(self):
        f = ICI / "atlas.npz"; self.n = {}; moi = (ICI / "paroi.py").read_text(encoding="utf-8"); src = (ICI / "tampons.py").read_bytes() + moi[moi.index("GOUTTES ="):moi.index("    def _mettre(self")].encode()
        import hashlib; h = hashlib.md5(src).hexdigest()
        if f.exists():
            z = np.load(f, allow_pickle=True)
            if str(z["h"]) == h: self.n = z["n"].item(); self._mettre(z["a"]); return
        L = []
        def aj(nom, a): self.n.setdefault(nom, []).append(len(L)); L.append(a)
        for i in range(4): aj("feuillu", T.feuillu(20 + i)); aj("sapin", T.sapin(30 + i)); aj("acacia", T.acacia(40 + i)); aj("jungle", T.jungle(50 + i))
        for i in range(3): aj("feuillu_nu", T.feuillu(60 + i, True)); aj("feuillu_neige", T.feuillu(60 + i, True, True)); aj("sapin_neige", T.sapin(30 + i, True)); aj("acacia_neige", T.acacia(40 + i, True)); aj("jungle_neige", T.jungle(50 + i, True))
        for i in range(3): aj("herbe", T.herbe(70 + i)); aj("roseaux", T.roseaux(80 + i)); aj("colline", T.colline(90 + i)); aj("montagne", T.montagne(100 + i)); aj("sommet", T.montagne(110 + i, True)); aj("point", T.point(120 + i)); aj("dune", T.dune(130 + i))
        aj("vague", T.vague(1)); aj("vague", T.vague(2)); aj("chevrons", T.chevrons(1)); aj("dents", T.dents(1)); aj("fleur", T.fleur(1))
        for b in T.BETES: aj(b, T.bete(b, 3)); aj(b, T.bete(b, 8))
        # les gens : une bande = deux ou trois silhouettes en marche
        for i, (armes, chef) in enumerate((("lance arc", 0), ("lance arc panier", 0), ("arc lance lance", 1), ("panier lance", 0), ("lance bras", 0))):
            t = T.Toile(200 + i); q = armes.split(); k = len(q)
            for j, a in enumerate(q):
                if k == 2: T.homme(t, (.27, .67)[j], .94, .72, 1, a, gros=1.22, pas=.72)
                else: T.homme(t, (.19, .52, .83)[j], (.88, .96, .88)[j], (.56, .68, .56)[j], 1, a, coiffe=chef and j == 1, gros=1.25, pas=.56)
            aj("bande_chef" if chef else "bande", t.a)
        aj("main", T.main())
        # le souffle : un pigment souffle au tube, dense au milieu, moucheté au bord ; et le meme, la main reservee
        for i in range(3):
            t = T.Toile(300 + i); d = np.hypot(t.X - .5, (t.Y - .5)) / .40 + .16 * t._bruit(T._B1) + .05 * t._bruit(T._B2); g = .5 + .13 * t._bruit(GOUTTES)
            dens = np.clip(1.30 - d, 0, 1) ** .9; cov = np.clip((dens * 1.25 - (g - .42) * 2.4 * np.clip(1.25 - dens, 0, 1)), 0, 1) * np.clip((1.24 - d) * 6, 0, 1)
            t.a[..., 0] = cov * (.86 + .14 * np.clip(t._bruit(T._B1) + .4, 0, 1)); gx = t.r.random((90, 3))
            for u, w, q in gx:                                                      # des gouttes parties plus loin
                a, k = u * 6.283, .36 + .12 * w; t.doigt(0, .5 + k * np.cos(a), .5 + k * np.sin(a), .004 + .006 * q, efface=False)
            aj("souffle", t.a.copy())
        # les villages
        def village(n, seed, genre):
            t = T.Toile(seed)
            if genre == "huttes":
                P = [(.50, .46, .30), (.24, .56, .30), (.76, .57, .30), (.38, .74, .34), (.68, .78, .34), (.50, .93, .30)][:n] if n > 3 else [(.52, .50, .36), (.27, .74, .40), (.70, .80, .42)][:n]
                for x, y, w in sorted(P, key=lambda q: q[1]): T.hutte(t, x, y, w)
            else:
                P = {3: [(.36, .52, .40), (.72, .66, .42), (.34, .86, .44)], 5: [(.50, .42, .36), (.22, .58, .36), (.78, .60, .37), (.42, .78, .40), (.76, .92, .38)], 7: [(.50, .36, .32), (.20, .48, .32), (.80, .50, .32), (.48, .62, .36), (.18, .76, .34), (.80, .78, .36), (.48, .93, .38)]}[n]
                for x, y, w in sorted(P, key=lambda q: q[1]): T.maison(t, x, y, w, w * .64)
            return t.a
        for n in (1, 3, 6): aj(f"huttes{n}", village(n, 400 + n, "huttes"))
        for n in (3, 5, 7): aj(f"maisons{n}", village(n, 420 + n, "maisons"))
        t = T.Toile(500)                                                              # l'enceinte : un anneau de pieux, le derriere puis le devant
        for q in sorted(np.linspace(0, 2 * math.pi, 46, endpoint=False), key=math.sin):
            if abs(q - math.pi / 2) < .16: continue
            x, y = .5 + .455 * math.cos(q), .52 + .335 * math.sin(q); h = .105 + .012 * t.r.random(); t.trait(1, [(x, y + .03, .0190), (x, y - h * .7, .0180), (x, y - h, .004)], rug=.1); t.trait(0, [(x - .002, y + .022, .0105), (x - .002, y - h * .66, .0095), (x, y - h * .86, .002)], rug=.1)
        aj("enceinte", t.a)
        t = T.Toile(503); t.doigt(1, .5, .5, .47, rug=.03); t.doigt(2, .5, .5, .445, rug=.02); t.doigt(1, .5, .5, .385, rug=.02); t.doigt(0, .5, .5, .365, rug=.02); t.a[..., 0] = np.minimum(1, t.a[..., 0] * 1.3); aj("cabochon", t.a)
        t = T.Toile(502)                                                             # un feu
        t.trait(1, [(.24, .84, .030), (.76, .72, .026)]); t.trait(1, [(.24, .72, .026), (.76, .84, .030)])
        t.plein(0, [(.5, .12), (.58, .34), (.70, .50), (.66, .70), (.5, .78), (.34, .70), (.31, .52), (.42, .40)]); t.plein(2, [(.50, .40), (.58, .56), (.56, .70), (.5, .74), (.43, .69), (.43, .56)]); aj("feu", t.a)
        n = len(L); nl = -(-n // self.COLS); a = np.zeros((nl * T.G, self.COLS * T.G, 4), np.uint8)
        for i, s in enumerate(L): y, x = divmod(i, self.COLS); a[y * T.G:y * T.G + T.G, x * T.G:x * T.G + T.G, :3] = np.clip(s, 0, 1) * 255
        np.savez_compressed(f, a=a, n=self.n, h=h); self._mettre(a)
    # ATLAS_FIN
    def _mettre(self, a):
        self.a = a; self.lig = a.shape[0] // T.G; c = ctx(); self.t = c.texture((a.shape[1], a.shape[0]), 4, a.tobytes()); self.t.build_mipmaps(0, 3); self.t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)

    def cel(self, nom, h=0.0):
        L = self.n[nom]; i = L[int(h * len(L) * .9999)]; return i % self.COLS, i // self.COLS


# --- le semis : ou poser les tampons, ancre sur la sphere ------------------------------------------
def hache(a, b, k):
    v = np.sin(a * 127.1 + b * 311.7 + k * 74.7) * 43758.5453; return (v - np.floor(v)).astype(np.float32)


class Scene:
    """Une vue + son support + sa saison : les tampons poses, les passes, les millisecondes."""
    def __init__(self, nom, mat="paroi", saison=None, sauf=None):
        self.v = v = Vue(nom); self.nom = nom; self.mat = mat; self.c = v.c; self.o = v.obj
        sa = self.o["saisons"][int(np.bincount(v.c["saison"][::16, ::16].ravel()).argmax())]; self.saison = saison or sa
        self.sols = {n: i for i, n in enumerate(self.o["sols"])}; self.px = v.case_px * SS       # pixels 2x par case
        self.cam = self.o["camera"]; self.at = Atlas(); self.inst = {"peint": [], "gens": []}; self.grave = np.zeros((H * SS, W * SS), np.uint8)
        self.rive = self._rive(); self.occupe = [(q["x"] * SS, q["y"] * SS, 74) for q in self.o["villages"]] + [(q["x"] * SS, q["y"] * SS, 58) for q in self.o["jetons"]]

    def projeter(self, P):
        k = self.cam; cw, sw = math.cos(k["yaw"]), math.sin(k["yaw"]); cp, sp = math.cos(k["pitch"]), math.sin(k["pitch"])
        x1 = P[:, 0] * cw + P[:, 2] * sw; z1 = -P[:, 0] * sw + P[:, 2] * cw; y2 = P[:, 1] * cp - z1 * sp; z2 = P[:, 1] * sp + z1 * cp
        d = np.maximum(k["dist"] - z2, 1e-6)
        return (k["cx"] + k["focal"] * x1 / d) * SS, (k["cy"] - k["focal"] * y2 / d) * SS, z2 > 1 / k["dist"] + .02

    def _rive(self):
        """La distance a la rive (pixels 2x, negative dans l'eau) de la riviere la plus proche."""
        hh, ww = H * SS, W * SS; d = np.full((hh, ww), 60.0, np.float32); gros = {1: 1.0, 2: 1.25, 3: 1.35, 5: 1.35, 7: 1.4}
        for r in self.o["rivieres"]:
            p = np.array(r["pts"], np.float32) * SS; half = r["large"] * SS / 2 * gros.get(r["large"], 1.3)
            x0, y0 = np.maximum(p.min(0) - 40, 0).astype(int); x1, y1 = np.minimum(p.max(0) + 40, (ww, hh)).astype(int)
            if x1 <= x0 or y1 <= y0: continue
            Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32); best = np.full(X.shape, 1e9, np.float32)
            for a, b in zip(p[:-1], p[1:]):
                w = b - a; L = float(w @ w) + 1e-6; t = np.clip(((X - a[0]) * w[0] + (Y - a[1]) * w[1]) / L, 0, 1)
                best = np.minimum(best, (X - a[0] - t * w[0]) ** 2 + (Y - a[1] - t * w[1]) ** 2)
            s = (slice(y0, y1), slice(x0, x1)); d[s] = np.minimum(d[s], np.sqrt(best) - half)
        return d

    def grille(self, but, graine, jeu=.42):
        """Des points jetes sur la sphere, a peu pres tous les `but` pixels 2x (le pas double quand on s'eloigne)."""
        pas = 2.0 ** round(math.log2(but / self.px)); self.pas = pas; m = self.c["monde"][::24, ::24].reshape(-1, 3); m = m[np.abs(m).sum(1) > .5]
        lat = np.arcsin(np.clip(m[:, 1], -1, 1)); lon = np.arctan2(m[:, 0], m[:, 2]); mid = np.arctan2(np.sin(lon).mean(), np.cos(lon).mean()); dl = np.angle(np.exp(1j * (lon - mid)))
        r0, r1 = int(lat.min() / (pas * CASE)) - 2, int(lat.max() / (pas * CASE)) + 2; out = []
        for r in range(r0, r1 + 1):
            la = r * pas * CASE; cl = max(.12, math.cos(la)); n = max(6, int(round(2 * math.pi * cl / (pas * CASE)))); dlo = 2 * math.pi / n
            i = np.arange(int((mid + dl.min()) / dlo) - 2, int((mid + dl.max()) / dlo) + 3); i = i[:n]; i0 = np.mod(i, n).astype(np.float64)
            h = [hache(i0, float(r), graine + k) for k in range(5)]
            lo = (i + .5 * (r % 2) + (h[0] - .5) * 2 * jeu) * dlo; l = la + (h[1] - .5) * 2 * jeu * pas * CASE
            out.append(np.stack([np.cos(l) * np.sin(lo), np.sin(l), np.cos(l) * np.cos(lo), h[2], h[3], h[4]], 1))
        q = np.concatenate(out); x, y, ok = self.projeter(q[:, :3]); ix, iy = x.astype(int), y.astype(int); ok &= (x > -60) & (y > -20) & (x < W * SS + 60) & (y < H * SS + 90)
        q, x, y = q[ok], x[ok], y[ok]; ix = np.clip(x.astype(int), 0, W * SS - 1); iy = np.clip(y.astype(int), 0, H * SS - 1)
        c = self.c; d = dict(x=x, y=y, h=q[:, 3], h2=q[:, 4], h3=q[:, 5], sol=c["sol"][iy, ix], brume=c["brume"][iy, ix], dsol=c["d_sol"][iy, ix], dcote=c["d_cote"][iy, ix], drive=self.rive[iy, ix], db=c["d_brume"][iy, ix], hum=c["humidite"][iy, ix], haut=c["hauteur"][iy, ix], champ=c["champ"][iy, ix], temp=c["temperature"][iy, ix], P=q[:, :3])
        d["libre"] = np.ones(len(x), bool)
        for ox, oy, r in self.occupe: d["libre"] &= ((x - ox) ** 2 + ((y - oy) * 1.25) ** 2) > r * r
        return d

    def pose(self, couche, nom, x, y, w, h=None, c0=OCRE_R, c1=CHARBON, c2=ARGILE, a=1.0, rot=0.0, v=0.0, pied=True):
        """Pose un tampon (ou des tableaux) : (x, y) le pied (pixels 2x), w la largeur ; v choisit la variante (0..1)."""
        x, y, w, v, rot, a = np.broadcast_arrays(*[np.atleast_1d(np.asarray(q, np.float32)) for q in (x, y, w, v, rot, a)]); n = len(x)
        if not n: return
        hh = np.abs(w) if h is None else np.broadcast_to(np.float32(h), (n,)); L = np.array(self.at.n[nom]); i = L[np.minimum((v * len(L)).astype(int), len(L) - 1)]
        cy = y - hh * .44 if pied else y; col = lambda c: np.broadcast_to(np.asarray(c, np.float32), (n, 3))
        self.inst[couche].append(np.concatenate([x[:, None], cy[:, None], w[:, None], hh[:, None], rot[:, None], (i % Atlas.COLS)[:, None], (i // Atlas.COLS)[:, None], col(c0), col(c1), col(c2), a[:, None], y[:, None]], 1).astype(np.float32))

    def graver(self, nom, x, y, l, sens=1, force=1.0):
        """Une grande bete gravee dans la roche de l'inconnu : (x, y) son milieu et l sa largeur, en pixels 1x."""
        f = ICI / f"gravure_{nom}.npy"
        if not f.exists(): np.save(f, (T.gravure(nom, 3) * 255).astype(np.uint8))
        a = np.load(f); s = pygame.image.frombuffer(np.repeat(a[..., None], 3, -1).tobytes(), a.shape[::-1], "RGB"); n = int(l * SS)
        s = pygame.transform.smoothscale(s, (n, n)); s = pygame.transform.flip(s, sens < 0, False); b = pygame.surfarray.array3d(s)[..., 0].T
        x0, y0 = int(x * SS - n / 2), int(y * SS - n / 2); X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W * SS, x0 + n), min(H * SS, y0 + n)
        if X1 > X0 and Y1 > Y0: z = self.grave[Y0:Y1, X0:X1]; np.maximum(z, (b[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] * force).astype(np.uint8), out=z)

    def astres(self, grands=()):
        """L'inconnu de l'age du bronze : le ciel de Nebra, des clous d'or dans la patine. grands : (genre, x, y, rayon 1x)."""
        s = pygame.Surface((W * SS, H * SS)); g = self.grille(150, 21, .46); m = g["brume"] == 0
        for x, y, h, h2 in zip(g["x"][m], g["y"][m], g["h"][m], g["h2"][m]):
            if h < .62: pygame.draw.circle(s, (255,) * 3, (float(x), float(y)), 3.2 + 7.5 * h2 ** 3)
        for genre, x, y, r in grands:
            c = (x * SS, y * SS); r = r * SS
            if genre == "pleiades":
                for i in range(7): a = i / 6 * 6.283; pygame.draw.circle(s, (255,) * 3, (c[0] + (r * math.cos(a) if i else 0), c[1] + (r * math.sin(a) if i else 0)), r * .27)
            else:
                pygame.draw.circle(s, (0,) * 3, c, r * 1.18); pygame.draw.circle(s, (255,) * 3, c, r)
                if genre == "lune": pygame.draw.circle(s, (0,) * 3, (c[0] - r * .52, c[1] - r * .34), r * .92)
                if genre == "barque":                                                # l'arc de la barque solaire
                    pygame.draw.circle(s, (0,) * 3, (c[0], c[1] - r * .62), r * 1.16)
        k = matieres.lisse(pygame.surfarray.array3d(s)[..., 0].T.astype(np.float32), 1.0) if 0 else pygame.surfarray.array3d(pygame.transform.box_blur(s, 1))[..., 0].T
        self.grave = np.maximum(self.grave, k * (self.c["brume"] == 0))

    # --- les passes
    def _passe(self, couche, tri=True):
        c = ctx(); t = c.texture((W * SS, H * SS), 4, dtype="f1"); f = c.framebuffer([t]); f.use(); f.clear(0, 0, 0, 0); L = self.inst[couche]
        if not L: return t, 0.0
        a = np.concatenate(L)
        if tri: a = a[np.argsort(a[:, -1], kind="stable")]
        a = a[:, :-1]; p = c.program(vertex_shader=NU.TAMPON_V, fragment_shader=NU.TAMPON_F); p["taille"].value = (W * SS, H * SS); p["pasAtlas"].value = (1 / Atlas.COLS, 1 / self.at.lig); self.at.t.use(0); p["atlas"].value = 0
        q = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes()); b = c.buffer(a.astype("f4").tobytes())
        vao = c.vertex_array(p, [(q, "2f", "coin"), (b, "2f 2f 1f 2f 3f 3f 3f 1f /i", "centre", "dim", "rot", "cel", "c0", "c1", "c2", "alpha")])
        c.enable(moderngl.BLEND); c.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA); c.finish(); k = c.query(time=True)
        with k: vao.render(moderngl.TRIANGLE_STRIP, instances=len(a))
        c.disable(moderngl.BLEND); return t, k.elapsed / 1e6

    def rendre(self, corps, brut=False, temps=.6, **u):
        c = ctx(); ms = {}; tp, ms["peint"] = self._passe("peint"); tg, ms["gens"] = self._passe("gens", False)
        A, B = matieres.charger(self.mat); unite = 8; v = self.v
        def tex(arr, comps, dt, filtre=None):
            t = c.texture((arr.shape[1], arr.shape[0]), comps, np.ascontiguousarray(arr).tobytes(), dtype=dt)
            if filtre: t.build_mipmaps(); t.filter = filtre
            else: t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            return t
        F = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); L = {"tA": tex(A, 4, "f2", F), "tB": tex(B, 4, "f1", F), "tPeint": tp, "tGens": tg, "tGrave": tex(self.grave[..., None], 1, "f1"), "tRive": tex(self.rive.astype(np.float16)[..., None], 1, "f2")}
        for i, (n, t) in enumerate(L.items()): t.use(unite + i); u[n] = unite + i
        L = []
        for _ in range(7): img = v.nuancer(corps, temps=temps, brut=True, **u); L.append(v.ms)          # sept fois : la carte graphique est partagee
        ms["fond"] = min(L); ms["fond, mediane"] = float(np.median(L)); self.ms = ms
        return img if brut else v.nuancer(corps, temps=temps, **u)


# --- ce que disent les ecrans (les vrais noms, les vrais nombres de ses parties) ----------------------
BANDE = dict(nom="Bande d'Ilta", gens="15 personnes", couleur=(60, 176, 176), jauges=[("Vivres", "150", 1, None, None), ("Collecte", "53 / 15", 1, .5, None)],
             actes=[("scinder", 0), ("reunir", 1), ("pas", 1), ("chef", 0), ("hutte", 0), ("camp", 0), ("cache", 0), ("vivres", 0), ("honorer", 0), ("armee", 0)])
ANMAE = dict(nom="Anmae", gens="116 personnes", couleur=(206, 66, 58), jauges=[("Vivres", "2767", .86, None, None), ("Récolte", "2559", .80, None, None)], actes=[(q, 1) for q in ("feu", "hutte", "grenier", "cache", "eau", "totem", "mine")])
ILSEN = dict(nom="Ilsen", gens="200 personnes", couleur=(60, 176, 176), jauges=[("Vivres", "1439", .42, None, None), ("Trésor", "121 sicles", .5, None, None)], actes=[(q, 1) for q in ("hutte", "grenier", "cache", "hache", "palissade", "armee", "mine")])
T48 = ["savoir", "village", "peuples", "journal", "couronne", "combat", "commerce", "tresor", "balance"]
AN48 = dict(saison="PRINTEMPS", saison_nom="Printemps sec", age="Néolithique", date="an 48 · semaine 11", vitesse=1, biens=[("vivres", "1439", "vivres", 0), ("gens", "200", "gens", 0), ("pieces", "121", "sicles", 0), ("prestige", "99", "prestige", 0)], onglets=T48, chaud="couronne",
            alertes=[("grenier", "Disette en vue à Ilsen", "", "info"), ("politique", "Une offre d'alliance", "10 sem.", "decision"), ("epidemie", "La fièvre au village", "10 sem.", "grave")])
AN20 = dict(saison="AUTOMNE", saison_nom="Automne", age="Néolithique", date="an 20 · semaine 36", vitesse=3, biens=[("vivres", "8425", "vivres", 1), ("gens", "362", "gens", 0), ("prestige", "100", "prestige", 0)], onglets=["savoir", "tribu", "peuples", "journal", "couronne", "combat", "commerce"], chaud="couronne",
            alertes=[("grenier", "Disette en vue à Anmae", "", "info"), ("migration", "Le grand troupeau", "3 sem.", "decision"), ("ble", "Manger les semences ?", "16 sem.", "decision")], fiche=ANMAE)
DEBUT = dict(saison="AUTOMNE", saison_nom="Automne", age="Âge tribal", date="an 3 · semaine 40", vitesse=1, biens=[("vivres", "670", "vivres", 1), ("gens", "67", "gens", 0), ("prestige", "30", "prestige", 0)], savoir=("Propulseur", .47), onglets=["savoir", "tribu", "peuples", "journal", "couronne"],
             alertes=[("camp", "Savoir camper", "1 / 4", "but")], fiche=BANDE)
IMAGES = {
    "debut": dict(vue="debut", mat="paroi", d=DEBUT, betes=["cheval", "bison", "cerf"], grave=[("auroch", 1272, 300, 540, 1), ("cheval", 1290, 660, 390, -1)]),
    "pays": dict(marques=[("grenier", "decision", -50, -34)], vue="pays", mat="enduit", d=AN20, betes=["bison", "cheval", "cerf"], grave=[("mammouth", 1368, 330, 400, 1), ("cerf", 1330, 690, 330, -1)]),
    "royaume": dict(marques=[("epidemie", "grave", 62, -44)], vue="royaume", mat="enduit", d=dict(AN48, fiche=ILSEN), betes=["bison", "cheval", "cerf"], grave=[("bison", 250, 380, 430, -1), ("cheval", 780, 90, 300, 1)]),
    "planete": dict(marques=[("epidemie", "grave", 46, -32)], vue="planete", mat="enduit", d=AN48, betes=[], grave=[("auroch", 380, 330, 380, -1), ("mammouth", 1000, 170, 300, 1), ("cheval", 300, 640, 300, -1)]),
    "hiver": dict(marques=[("grenier", "decision", -50, -34)], vue="pays", mat="enduit", saison="HIVER", d=dict(AN20, saison="HIVER", saison_nom="Hiver", date="an 20 · semaine 46"), betes=["bison", "cheval", "cerf"], grave=[("mammouth", 1368, 330, 400, 1), ("cerf", 1330, 690, 330, -1)]),
    "age": dict(marques=[("epidemie", "grave", 62, -44)], vue="royaume", mat="bronze", d=dict(AN48, age="Âge du bronze", fiche=ILSEN), betes=["cheval", "bison", "cerf"], astres=[("lune", 330, 250, 58), ("soleil", 250, 540, 50), ("pleiades", 470, 380, 17)]),
}


def peindre(nom, k=1, interface=True):
    """Une image finie, a l'echelle k (1 : l'ecran ; 2 : pour l'agrandissement)."""
    import decor as D, objets as O
    q = IMAGES[nom]; s = Scene(q["vue"], q["mat"], q.get("saison")); mat = s.mat
    D.plantes(s); D.reliefs(s); D.eaux(s, "vague" if mat == "paroi" else "chevrons"); D.frontieres(s, "points" if mat == "paroi" else "dents")
    if q["betes"]: D.troupeaux(s, q["betes"])
    for g in q.get("grave", []): s.graver(*g)
    if "astres" in q: s.astres(q["astres"])
    D.villages(s); D.gens(s); D.choisi(s) if q["d"].get("fiche") else None; u = reglages(s)
    corps = "#define MATIERE %d\n" % dict(paroi=0, enduit=1, bronze=2)[mat] + ("#define PLANETE\n" if q["vue"] == "planete" else "") + NU.PIGMENTS
    img = s.rendre(corps, brut=(k == 2), **u)
    if k == 2: img = pygame.image.frombuffer(np.ascontiguousarray(img).tobytes(), (W * SS, H * SS), "RGB").convert()
    e = O.Ecran(img, k, mat); D.noms(s, e)
    for ic, genre, dx, dy in q.get("marques", []): v = s.o["villages"][-1 if q["vue"] != "pays" else 0]; e.marque(ic, genre, v["x"] + dx, v["y"] + dy)
    if interface:
        nue = pygame.surfarray.array3d(img).astype(np.int16) if k == 1 else None; O.interface(e, q["d"])
        if k == 1: print(nom, "carte couverte par l'interface :", round(100 * float((np.abs(pygame.surfarray.array3d(img) - nue).max(2) > 40).mean()), 1), "%")
    print(nom, "carte graphique (ms, 3072x1728) :", {a: round(b, 2) for a, b in s.ms.items()}); return img


def main(quoi, brouillon):
    ou = ICI / "essais" if brouillon else SORTIE; ou.mkdir(parents=True, exist_ok=True)
    for nom in quoi or [*IMAGES, "detail"]:
        t = time.time()
        if nom == "detail": img = peindre("debut", 2).subsurface((DETAIL[0] * 2, DETAIL[1] * 2, W, H)).copy()
        else: img = peindre(nom)
        pygame.image.save(img, str(ou / f"{nom}.png")); print(nom, "en", round(time.time() - t, 1), "s")


DETAIL = (450, 340)          # le coin (pixels 1x) de la partie agrandie : 768 x 432
if __name__ == "__main__":
    a = sys.argv[1:]; sys.modules["paroi"] = sys.modules["__main__"]; main([x for x in a if not x.startswith("-")], "--brouillon" in a)
