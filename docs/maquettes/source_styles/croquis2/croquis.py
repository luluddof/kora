"""QUATRE CROQUIS DE STYLE pour la carte de Kora : la ligne claire (bd), la broderie, la mosaique, le carnet.
    python croquis.py [bd] [broderie] [mosaique] [carnet]      (sans rien : les quatre)
Ecrit docs/maquettes/styles2/<nom>.png (1536x864). Un style = un fragment shader (le terrain) + des dessins pygame
(les gens, les arbres, les noms, la barre). Les LIGNES (rivieres, bords des sols, frontiere, bord du visible) sont
suivies une fois (champs.npz) : pour chaque point, la distance a la ligne et la place le long d'elle. Les points de
laine et les pierres suivent ainsi les formes, sans calcul au moment du dessin."""
import math, random, sys, time
from pathlib import Path
MOI = Path(__file__).resolve().parent
sys.path.insert(0, str(MOI.parent / "kit"))
from rendu import *
SORTIE = Path("./docs/maquettes/styles2")
POLICES = Path("./data/fonts")
GROUPES = [("Tadita", 48, 729, 302), ("Nera", 50, 672, 369), ("Emaemae", 31, 888, 332), ("Arare", 60, 869, 529), ("Illi", 57, 645, 569)]
VILLAGE = ("Anmae", 116, 768, 458)
LARGEUR = {2: 3.2, 4: 6.0, 7: 11.0}                 # ruisseau, riviere, fleuve (pixels 1x)
_P = {}
def police(nom, t):
    if (nom, t) not in _P: _P[nom, t] = pygame.font.Font(str(POLICES / f"Alegreya{nom}.ttf"), t)
    return _P[nom, t]
def mel(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

# ---------------------------------------------------------------- les lignes que tout suit
def contours(m):
    """Les bords d'un masque, en lignes suivies, lissees, un point par pixel."""
    voisins = {}
    def arete(a, b): voisins.setdefault(a, []).append(b); voisins.setdefault(b, []).append(a)
    for y, x in zip(*np.nonzero(m[:, 1:] != m[:, :-1])): arete((x + 1, y), (x + 1, y + 1))
    for y, x in zip(*np.nonzero(m[1:] != m[:-1])): arete((x, y + 1), (x + 1, y + 1))
    faits = set(); lignes = []
    for d in sorted(voisins, key=lambda k: len(voisins[k]) != 1):
        if d in faits: continue
        l = [d]; faits.add(d); c = d
        while True:
            s = [n for n in voisins[c] if n not in faits]
            if not s: break
            c = s[0]; faits.add(c); l.append(c)
        if len(l) < 24: continue
        ferme = d in voisins[c] and len(voisins[d]) != 1
        lignes.append(lisser(np.array(l, np.float32), 9, ferme))
    return lignes
def lisser(p, n, ferme=False):
    k = n // 2; q = np.concatenate([p[-k:], p, p[:k]]) if ferme else np.concatenate([np.repeat(p[:1], k, 0), p, np.repeat(p[-1:], k, 0)])
    c = np.cumsum(np.concatenate([[[0, 0]], q]), 0); r = (c[n:] - c[:-n]) / n
    if ferme: r = np.concatenate([r, r[:1]])
    return pas_egal(r)
def pas_egal(p, pas=1.0):
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); t = np.arange(0, s[-1], pas)
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1).astype(np.float32)
def suivre(lignes, demi=None):
    """Pour chaque pixel 2x : (distance signee, place le long, distance au bord si `demi`) de la ligne la plus proche."""
    P, S, B, base = [], [], [], 0.0
    for i, l in enumerate(lignes):
        s = np.arange(len(l), dtype=np.float32) + (base if demi is None else demi[i][1]); base = s[-1] + 40
        P.append(l); S.append(s); B.append(np.full(len(l), 0 if demi is None else demi[i][0], np.float32))
    fin = np.cumsum([len(l) for l in P]) - 1; P, S, B = map(np.concatenate, (P, S, B)); n = len(P)
    ix = np.full((H, W), -1, np.int32); x, y = P[:, 0].astype(int), P[:, 1].astype(int); ok = (x >= 0) & (x < W) & (y >= 0) & (y < H); ix[y[ok], x[ok]] = np.nonzero(ok)[0]
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32); X += .5; Y += .5
    def cout(i): return np.where(i < 0, 1e9, np.hypot(X - P[i, 0], Y - P[i, 1]) - B[i])
    best = cout(ix); k = 512
    while k:
        for oy in (-k, 0, k):
            for ox in (-k, 0, k):
                if not (oy or ox): continue
                c = np.full_like(ix, -1); c[max(0, oy):H + min(0, oy), max(0, ox):W + min(0, ox)] = ix[max(0, -oy):H + min(0, -oy), max(0, -ox):W + min(0, -ox)]
                d = cout(c); m = d < best; best[m] = d[m]; ix[m] = c[m]
        k //= 2
    i = np.repeat(np.repeat(ix, 2, 0), 2, 1); Y, X = np.mgrid[0:H * 2, 0:W * 2].astype(np.float32); X = X / 2 + .25; Y = Y / 2 + .25
    bouts = np.zeros(n, bool); bouts[fin] = True; a = np.where(bouts[i], np.maximum(i - 1, 0), i); a = np.where((a > 0) & ~bouts[a - 1], a - 1, a); b = np.minimum(i + 1, n - 1); b = np.where(bouts[i], i, b)
    v = P[b] - P[a]; L = np.hypot(v[..., 0], v[..., 1]) + 1e-6; w = np.stack([X, Y], -1) - P[a]
    t = np.clip((w * v).sum(-1) / L, 0, L); q = P[a] + v * (t / L)[..., None]; d = np.hypot(X - q[..., 0], Y - q[..., 1]); sg = np.where(v[..., 0] * w[..., 1] - v[..., 1] * w[..., 0] >= 0, 1, -1)
    return np.stack([d * sg, S[a] + t, d - B[i]], -1).astype(np.float32)
def champs(v):
    f = MOI / "champs.npz"
    if f.exists(): return {k: a for k, a in np.load(f).items()}
    c = {k: v.c[k][::2, ::2] for k in ("sol", "zone", "brume")}; out = {}
    riv = [r for r in v.obj["rivieres"] if len(r["pts"]) > 1]; suite = {tuple(r["pts"][0]): r for r in riv}; amont = {}
    for r in riv: amont.setdefault(tuple(r["pts"][-1]), r)
    place = {}
    def debut(r, prof=0):                              # la place le long : celle de l'amont, plus sa longueur
        k = id(r)
        if k not in place:
            place[k] = 0.0; a = amont.get(tuple(r["pts"][0]))
            if a and prof < 200: place[k] = debut(a, prof + 1) + float(np.hypot(*np.diff(np.array(a["pts"]), axis=0).T).sum())
        return place[k]
    lignes, demi = [], []
    for r in riv: lignes.append(pas_egal(np.array(r["pts"], np.float32), 1.0)); demi.append((LARGEUR[r["large"]] / 2, debut(r)))
    out["riv"] = suivre(lignes, demi)
    out["sol"] = suivre(contours(c["sol"] == 1) + contours(c["sol"] == 13)); out["zone"] = suivre(contours(c["zone"] == 0)); out["vue"] = suivre(contours(c["brume"] == 2)); out["brume"] = suivre(contours(c["brume"] > 0))
    np.savez(f, **out); return out
def poser_champs(v):
    for k, a in champs(v).items():
        x = ctx().texture((W * 2, H * 2), 3, np.ascontiguousarray(a).tobytes(), dtype="f4"); x.filter = (moderngl.NEAREST, moderngl.NEAREST); v.tex["l_" + k] = x
LIGNES = """
uniform sampler2D l_riv, l_sol, l_zone, l_vue, l_brume;    // distance signee, place le long, (rivieres : distance au bord) ; pixels 1x
vec3 L(sampler2D t, ivec2 p){ return texelFetch(t,lim(p),0).rgb; }
float pas_(float b, float x){ return clamp((x-b)*2.+.5,0.,1.); }        // un bord net, lisse sur un demi-pixel
vec2 au_sol(ivec2 p){ vec3 m=monde(p); return vec2(atan(m.x,m.z), asin(m.y))/CASE*casePx*.5; }      // longitude, latitude en pixels 1x
"""
# ---------------------------------------------------------------- la planche a dessin (y vers le haut, en unites `u`)
K = 6
class Planche:
    def __init__(self, w, h, ox=None, oy=6, u=1.0): self.w, self.h, self.ox, self.oy, self.u = w, h, w / 2 if ox is None else ox, oy, u; self.s = pygame.Surface((int(w * K), int(h * K)), pygame.SRCALPHA)
    def p(self, x, y): return (float(x * self.u + self.ox) * K, float(self.h - self.oy - y * self.u) * K)
    def poly(self, pts, c): pygame.draw.polygon(self.s, c, [self.p(*q) for q in pts])
    def rond(self, x, y, r, c): pygame.draw.circle(self.s, c, self.p(x, y), r * self.u * K)
    def ovale(self, x, y, a, b, c): self.poly([(x + a * math.cos(t * math.tau / 40), y + b * math.sin(t * math.tau / 40)) for t in range(40)], c)
    def ligne(self, pts, w, c, w1=None):
        """w, w1 : largeur au debut et a la fin, en pixels d'ecran."""
        q = [self.p(*a) for a in pts]; n = len(q) - 1; w1 = w if w1 is None else w1
        for i in range(n):
            (x0, y0), (x1, y1) = q[i], q[i + 1]; l = math.hypot(x1 - x0, y1 - y0) or 1; r0 = (w + (w1 - w) * i / n) * K / 2; r1 = (w + (w1 - w) * (i + 1) / n) * K / 2; nx, ny = -(y1 - y0) / l, (x1 - x0) / l
            pygame.draw.polygon(self.s, c, [(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1), (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)]); pygame.draw.circle(self.s, c, (x0, y0), r0); pygame.draw.circle(self.s, c, (x1, y1), r1)
    def image(self, ech=1.0): return pygame.transform.smoothscale(self.s, (int(self.w * ech), int(self.h * ech)))
    def poser(self, dst, x, y): dst.blit(self.image(), (round(x - self.ox), round(y - self.h + self.oy)))
def courbe(pts, ferme=False, n=6):
    """une courbe douce qui passe par les points (Catmull-Rom)."""
    m = len(pts); o = []
    for i in range(m if ferme else m - 1):
        a, b, c, d = (pts[(i + j) % m] if ferme else pts[min(max(i + j, 0), m - 1)] for j in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n; o.append(tuple(.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t ** 3) for q in (0, 1)))
    return o if ferme else o + [pts[-1]]
def semer(v, ok, pas, graine, marge=0):
    """Des places espacees d'au moins `pas` pixels, la ou ok(x, y) ; triees du fond vers l'avant."""
    r = random.Random(graine); pts = []
    for _ in range(int(W * H / pas / pas * 9)):
        x, y = r.uniform(-marge, W + marge), r.uniform(0, H + marge)
        if ok(x, y) and all((x - a) ** 2 + (y - b) ** 2 > pas * pas for a, b in pts): pts.append((x, y))
    return sorted(pts, key=lambda q: q[1])
class Lieu:
    """Lire la carte en un point (pixels 1x)."""
    def __init__(self, v): self.c = v.c; self.f = champs(v)
    def __call__(self, k, x, y): return self.c[k][min(max(int(y * 2), 0), H * 2 - 1), min(max(int(x * 2), 0), W * 2 - 1)]
    def loin(self, k, x, y, i=0): return self.f[k][min(max(int(y * 2), 0), H * 2 - 1), min(max(int(x * 2), 0), W * 2 - 1), i]
    def gens(self, x, y, r=1.0): return min([math.hypot((x - a) / 62, (y - b) / 46) for _, _, a, b in GROUPES] + [math.hypot((x - 768) / 95, (y - 455) / 62)]) < r
def monts(v, l):
    """Les hautes terres de l'ouest (la vraie hauteur) : quelques sommets, espaces."""
    r = random.Random(11); c = sorted(((float(l("hauteur", x, y)) + r.random() * .07, x + r.uniform(-9, 9), y) for x in range(8, W, 13) for y in range(120, H - 6, 11) if l("sol", x, y) == 14 and l("brume", x, y) > 0 and l("brume", x + 34, y - 20) > 0 and (x < 40 or l("brume", x - 34, y - 34) > 0) and abs(l.loin("sol", x, y)) > 20 and l("hauteur", x, y) > .285), reverse=True); o = []
    for h, x, y in c:
        if all(math.hypot((x - a) / 1.5, y - b) > 41 for _, a, b in o) and len(o) < 24: o.append((h, x, y))
    return sorted(o, key=lambda q: q[2])
def texte(dst, s, pol, c, x, y, ancre="mg"):
    """y : le milieu des capitales ; tous les textes d'une ligne partagent ainsi la meme ligne d'ecriture."""
    t = pol.render(s, True, c); w = t.get_width(); dst.blit(t, (round(x - (w / 2 if ancre[1] == "c" else w if ancre[1] == "d" else 0)), round(y + pol.get_height() * .27 - pol.get_ascent()))); return w

# ================================================================= 1. LA LIGNE CLAIRE
BD = LIGNES + """
const vec3 NOIR=vec3(.10,.09,.12);
vec3 plat(ivec2 p,bool vu){ int s=sol(p); vec3 c=vu?(s==VALLEE?vec3(.690,.847,.518):s==JUNGLE?vec3(.42,.70,.42):vec3(.988,.886,.596)):(s==VALLEE?vec3(.800,.772,.878):s==JUNGLE?vec3(.700,.660,.806):vec3(.893,.874,.940)); return c; }
vec3 style(ivec2 p){ int b=brume(p);
 vec3 inconnu=vec3(.604,.566,.706); float dB=L(l_brume,p).x; dB=b==0?-abs(dB):abs(dB);
 float dV=L(l_vue,p).x; dV=b==2?abs(dV):-abs(dV); vec3 c; bool vu=b==2; vec3 trait=vu?NOIR:vec3(.36,.32,.50);
 if(b==0){ c=inconnu; ivec2 q=p-ivec2(14,16); if(brume(q)>0) c*=.82; }
 else { c=plat(p,vu); int s=sol(p);
  // l'ombre d'une seule teinte : la vallee est en contrebas, la foret porte une ombre
  if(s==VALLEE && sol(p-ivec2(9,13))!=VALLEE) c*=vu?vec3(.80,.86,.84):vec3(.90,.89,.94);
  if(zone(p)==0){ float z=abs(L(l_zone,p).x); if(vu) c=mix(c,s==VALLEE?vec3(1.,.90,.50):vec3(1.,.74,.50),.40); c=mix(c,vec3(.93,.25,.20),1.-pas_(5.2,z)); c=mix(c,NOIR,1.-pas_(.55,z)); }
  else if(zone(p)<0 && abs(L(l_zone,p).x)<.7) c=mix(c,NOIR,1.-pas_(.55,abs(L(l_zone,p).x)));
  float ds=abs(L(l_sol,p).x); c=mix(trait,c,max(pas_(.45,ds),zone(p)==0&&abs(L(l_zone,p).x)<5.2?1.:0.));
  float r=L(l_riv,p).z; vec3 e=vu?vec3(.36,.70,.93):vec3(.60,.63,.86); vec3 rv=L(l_riv,p); float demi=abs(rv.x)-r;
  if(vu && demi>2.4){ float f=fract(rv.y/64.+hash1(vec3(floor(rv.y/64.)))*.0); if(abs(rv.x-demi*.25)<.75 && f<.5) e=vec3(.90,.97,1.); }
  c=mix(c,trait,1.-pas_(1.05,r)); c=mix(c,e,1.-pas_(0.,r)); }
 c=mix(NOIR,c,pas_(.8,abs(dB)));
 return c; }
"""
NOIR, PEAU = (24, 21, 28), (176, 112, 74)
def bd():
    v = Vue("pays"); poser_champs(v); im = v.nuancer(BD); l = Lieu(v); T = 1.05
    def bulles(pl, ronds, c, clair, trait, w=T):
        for x, y, r in ronds: pl.rond(x, y, r + w, trait)
        for x, y, r in ronds: pl.rond(x, y, r, c)
        for x, y, r in ronds: pl.rond(x - r * .16, y + r * .20, r * .74, clair)
    def ombre(pl, a, b): pl.ovale(a * .55, -.5, a, b, (*NOIR, 52))
    def buisson(vu, g):
        r = random.Random(g); pl = Planche(46, 46); s = r.uniform(.85, 1.15); c, cl = r.choice([((92, 158, 84), (124, 186, 104)), ((92, 158, 84), (124, 186, 104)), ((226, 140, 48), (246, 172, 74)), ((206, 92, 54), (230, 124, 76))]) if vu else ((178, 168, 206), (196, 187, 220)); t = NOIR if vu else (92, 82, 128)
        if vu: ombre(pl, 9 * s, 2.6 * s)
        pl.ligne([(0, 0), (0, 9 * s)], 4.2, t); pl.ligne([(0, .8), (0, 9 * s)], 2.2, (150, 100, 66) if vu else cl); bulles(pl, [(-4.5 * s, 12 * s, 5.6 * s), (4.2 * s, 12.5 * s, 5.8 * s), (0, 17 * s, 6.6 * s)], c, cl, t); return pl
    def acacia(vu, g):
        r = random.Random(g); pl = Planche(64, 50); s = r.uniform(.9, 1.2); c, cl = ((132, 150, 62), (166, 180, 84)) if r.random() < .6 else ((214, 142, 44), (238, 174, 72))
        if not vu: c, cl = (178, 168, 206), (200, 191, 223)
        t = NOIR if vu else (92, 82, 128); br = [[(0, 0), (.5 * s, 9 * s), (-7 * s, 17 * s)], [(.4 * s, 8 * s), (7 * s, 17 * s)], [(.4 * s, 9 * s), (0, 18 * s)]]
        if vu: ombre(pl, 13 * s, 2.8 * s)
        for b in br: pl.ligne(b, 3.8, t, 2.8)
        for b in br: pl.ligne([(b[0][0], b[0][1] + .7), *b[1:]], 1.8, (150, 100, 66) if vu else cl, 1.0)
        ro = [(-11 * s, 18.5 * s, 3.6 * s), (-5.5 * s, 20.5 * s, 4.7 * s), (1.5 * s, 21.5 * s, 5.2 * s), (8 * s, 20 * s, 4.3 * s), (12.5 * s, 18.3 * s, 3.0 * s)]; bulles(pl, ro, c, cl, t); return pl
    def mont(h, g, vu):
        r = random.Random(g); pl = Planche(170, 110, oy=14); s = .50 + (h - .28) * 4.2 + r.uniform(-.06, .06); t = NOIR if vu else (104, 94, 142); a, b = ((238, 206, 140), (206, 166, 104)) if vu else ((214, 206, 230), (186, 175, 212))
        d = [(-38, 0), (-27, 13 + r.uniform(-2, 2)), (-15, 22), (-3, 40 + r.uniform(-3, 4)), (7, 31), (17, 27), (27, 12), (40, 0)]; d = [(x * s, y * s) for x, y in d]; f = courbe(d); pl.poly(f, a)
        ar = courbe([d[3], (0, 28 * s), (-5 * s, 19 * s), (3 * s, 9 * s), (0, 0)]); mir = g % 2; i = min(range(len(f)), key=lambda k: abs(f[k][0] - d[3][0])); pl.poly(ar + f[i:][::-1], b); pl.ligne(f, T, t); pl.ligne(ar[:int(len(ar) * .75)], T, t, .5)
        if r.random() < .5: pl.ligne(courbe([(-22 * s, 14 * s), (-20 * s, 9 * s), (-23 * s, 4 * s)]), .8, t, .4)
        return pl
    # le decor, du fond vers l'avant : peu, et calme
    dec = [(y, mont(h, i, l("brume", x, y) == 2), x) for i, (h, x, y) in enumerate(monts(v, l))]; pris = [(x, y) for y, _, x in dec]
    def libre(x, y, m): return all(abs(x - gx - 10) > 72 or not gy + 4 < y < gy + 62 for _, _, gx, gy in GROUPES) and min(l.loin("riv", x, y, 2), l.loin("riv", x, y - 17, 2)) > 11 and abs(l.loin("zone", x, y)) > 13 and not l.gens(x, y - 8, 1.12) and abs(l.loin("vue", x, y)) > 14 and abs(l.loin("brume", x, y)) > 26 and all(math.hypot((x - a) / 1.7, y - b) > 40 for a, b in pris) and not (x < 640 and y < 92)
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) == 14 and abs(l.loin("sol", x, y)) > 16 and libre(x, y, 0), 92, 3)): dec.append((y, acacia(l("brume", x, y) == 2, i), x))
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) == 1 and abs(l.loin("sol", x, y)) > 11 and libre(x, y, 0), 54, 8)): dec.append((y, buisson(l("brume", x, y) == 2, i), x))
    # la foret : les memes arbres, serres
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) == 13 and abs(l.loin("sol", x, y)) > 7 and abs(l.loin("brume", x, y)) > 12, 15.5, 4, 20)): dec.append((y, buisson(False, i + 900), x))
    for y, pl, x in sorted(dec, key=lambda q: q[0]): pl.poser(im, x, y)
    # les gens : de petites silhouettes, le meme trait
    ROUGE, SOMBRE = (222, 58, 46), (176, 38, 38)
    def cerne(pl, pts, w, c, w1=None): pl.ligne(pts, w + 2 * T, NOIR, (w if w1 is None else w1) + 2 * T); pl.ligne(pts, w, c, w1)
    def personne(pl, x, h, role, c=ROUGE):
        k = lambda *q: [(x + a * h, b * h) for a, b in q]
        cerne(pl, k((-.04, .36), (-.15, .03), (-.10, .02)), .085 * h, PEAU); cerne(pl, k((.05, .36), (.13, .02), (.19, .02)), .085 * h, PEAU)
        if role == "lance": cerne(pl, k((.30, .0), (.27, 1.22)), .8, (190, 130, 70)); pl.poly(k((.235, 1.18), (.27, 1.40), (.31, 1.18)), NOIR)
        if role == "hotte": q = k((-.15, .48), (-.36, .52), (-.40, .92), (-.13, .86)); pl.poly(q, (240, 190, 84)); pl.ligne(q + q[:1], T, NOIR); pl.ligne(k((-.38, .72), (-.15, .67)), .8, NOIR)
        t = courbe(k((-.10, .80), (.09, .80), (.17, .52), (.19, .28), (-.19, .28), (-.16, .54)), True, 4); pl.poly(t, c); pl.poly(k((-.10, .78), (-.02, .78), (-.05, .52), (-.04, .29), (-.18, .29), (-.15, .54)), mel(c, NOIR, .22)); pl.ligne(t + t[:1], T, NOIR); pl.ligne(k((-.16, .52), (.165, .52)), 1.6, (250, 240, 220))
        cerne(pl, k((.07, .72), (.16, .56), (.28, .60)) if role == "lance" else k((.05, .72), (.14, .52), (.21, .46)), .07 * h, PEAU)
        pl.rond(x + .02 * h, .97 * h, .145 * h + T, NOIR); pl.rond(x + .02 * h, .97 * h, .145 * h, PEAU); pl.poly(courbe(k((-.13, .90), (-.14, 1.05), (.0, 1.135), (.13, 1.08), (.05, 1.04), (-.02, .98), (-.04, .88)), True, 4), NOIR); pl.rond(x + .095 * h, .965 * h, .62, NOIR)
    ROLES = ["lance", "hotte", "marche", "lance", "hotte"]
    for g, (nom, n, x, y) in enumerate(GROUPES):
        m = 3 if n < 40 else 4 if n < 55 else 5; pl = Planche(m * 18 + 60, 74, oy=9); pl.ovale(6, -.6, m * 9 + 6, 4.4, (*NOIR, 52))
        for i in range(m): personne(pl, (i - (m - 1) / 2) * 17.5, 38 if i % 3 != 2 else 28, ROLES[(m - 1 - i) % 5], ROUGE if i % 2 else SOMBRE if n % 2 else ROUGE)
        pl.poser(im, x, y + 6)
    # le village : de vraies maisons rondes, une fumee
    pl = Planche(200, 140, oy=20); pl.ovale(8, -4, 78, 16, (*NOIR, 46))
    def maison(x, y, s, c=(246, 200, 104)):
        q = lambda *a: [(x + i * s, y + j * s) for i, j in a]; mur = q((-13, 0), (-13, 12), (13, 12), (13, 0)); mur = [(a, b) for a, b in mur]; pl.poly(mur, (252, 240, 214)); pl.poly(q((4, 0), (4, 12), (13, 12), (13, 0)), (222, 200, 170)); pl.ligne(mur + mur[:1], T, NOIR)
        pl.poly(courbe(q((-4, 0), (-4, 7), (0, 9.5), (4, 7), (4, 0))), NOIR); toit = q((-19, 9), (-9, 21), (0, 34), (9, 21), (19, 9), (0, 6)); f = courbe(toit, True, 5); pl.poly(f, c); pl.poly(courbe(q((0, 34), (9, 21), (19, 9), (6, 7), (4, 20))), mel(c, (150, 70, 40), .38)); pl.ligne(f + f[:1], T, NOIR)
        for a in (-9, -2): pl.ligne(q((a, 11), (a * .45, 22)), .8, NOIR, .5)
        pl.ligne(q((-2, 32), (2, 38)), 1.5, NOIR); pl.ligne(q((2, 32), (-2, 38)), 1.5, NOIR)
    maison(-34, 17, 1.0); maison(33, 18, 1.0); maison(0, 22, 1.3); maison(-54, -4, 1.02); maison(52, -4, 1.04)
    personne(pl, -22, 27, "hotte", ROUGE); personne(pl, 24, 27, "marche", SOMBRE); personne(pl, 36, 19, "marche", ROUGE)
    pl.poly(courbe([(-5, -4), (-6, 3), (-2, 6), (0, 13), (4, 7), (6, 3), (5, -4)], True), NOIR); pl.poly(courbe([(-4, -3), (-4.6, 2.6), (-1, 5), (0, 10), (3, 6), (4.6, 2.4), (4, -3)], True), (246, 130, 40)); pl.ovale(0, -.5, 2, 3, (255, 226, 120)); pl.ligne([(-8, -5), (8, -3)], 2.6, NOIR); pl.ligne([(8, -5), (-8, -3)], 2.6, NOIR)
    pl.ligne([(-20, 30), (-20, 84)], 2.8, NOIR); f = courbe([(-20, 84), (-34, 86), (-48, 80)]) + courbe([(-48, 80), (-36, 74), (-20, 65)]); pl.poly(f, ROUGE); pl.ligne(f, T, NOIR); pl.poser(im, 768, 474)
    # les noms : une bulle, et sa queue vers le groupe
    def bulle(nom, n, x, y, grand=False):
        f1, f2 = police("Sans-Bold", 22 if grand else 18), police("Sans-ExtraBold", 23 if grand else 19); w1, w2 = f1.size(nom)[0], f2.size(str(n))[0]; w, h = w1 + w2 + 7 + 20, 29 if grand else 24; pl = Planche(w + 12, h + 18, oy=6); r = h / 2 - 1
        co = [(math.cos(a) * r + sx * (w / 2 - r), h / 2 + math.sin(a) * (h / 2)) for sx, d in ((1, -90), (-1, 90)) for a in (math.radians(d + 12 * i) for i in range(16))]
        qu = [(-6, h - 1), (1, h + 8.5), (6, h - 1)]; pl.poly(co, (255, 255, 255)); pl.ligne(co + co[:1], 1.25, NOIR); pl.poly(qu, (255, 255, 255)); pl.ligne(qu, 1.25, NOIR); pl.poly([(-5, h - 3), (0, h + 5), (5.2, h - 3)], (255, 255, 255)); pl.poser(im, x, y + h + 8)
        cy = y + 8 + h / 2; texte(im, nom, f1, NOIR, x - w / 2 + 10, cy); texte(im, str(n), f2, (196, 36, 34), x + w / 2 - 10, cy, "md")
    for nom, n, x, y in GROUPES: bulle(nom, n, x + (nom == "Tadita") * 24 - (nom == "Nera") * 8, y + 9)
    bulle(*VILLAGE[:2], 760, 486, True)
    # la barre : une bande de trois cases
    x = 14
    for tx, w, fond in (("Automne, an 20", 186, (255, 232, 140)), ("362 gens", 132, (255, 255, 255)), ("Vivres 2767, -64 par semaine", 316, (255, 255, 255))):
        pygame.draw.rect(im, NOIR, (x, 12, w, 42)); pygame.draw.rect(im, fond, (x + 2, 14, w - 4, 38)); f = police("Sans-Bold", 20); cy = 33
        if tx[0] == "A": pl = buisson(True, 9); im.blit(pl.image(), (x - 1, 8)); texte(im, tx, f, NOIR, x + 42, cy)
        elif tx[0] == "3": pl = Planche(40, 40, oy=5); personne(pl, 0, 27, "marche"); pl.poser(im, x + 22, 47); texte(im, tx, f, NOIR, x + 42, cy)
        else:
            pl = Planche(40, 44, oy=4); pl.ligne([(0, 0), (0, 16)], 1.6, NOIR); [(pl.ovale(d * 4.1, 10 + j * 6, 3 + T, 4 + T, NOIR), pl.ovale(d * 4.1, 10 + j * 6, 3, 4, (246, 190, 60))) for j in range(3) for d in (-1, 1)]; pl.ovale(0, 29, 2.8 + T, 4 + T, NOIR); pl.ovale(0, 29, 2.8, 4, (246, 190, 60)); pl.poser(im, x + 23, 51)
            a = texte(im, "Vivres 2767,", f, NOIR, x + 44, cy); texte(im, "-64 par semaine", f, (196, 36, 34), x + 50 + a, cy)
        x += w + 7
    return im, v.ms

# ================================================================= 2. LA BRODERIE
BRODERIE = LIGNES + """
vec3 lin(ivec2 p,vec3 c){ vec2 m=au_sol(p); float a=sin(m.x*1.75), b=sin(m.y*1.75); float t=a*b>0.?a*a:-b*b; return c*(1.+.030*t+.035*(bruit(vec3(m.x*.012,m.y*.35,1.))-.5)+.035*(bruit(vec3(m.x*.35,m.y*.012,7.))-.5)); }
// un rang de points : u le long, v en travers ; rend (ombre, ton du point), et le centre du point dans `ce`
vec2 rang(vec2 uv,float lon,float lar,float tors,out vec2 ce,out float id){ float k=floor(uv.y/lar), y=uv.y/lar-k; float o=.5*mod(k,2.)+.35*hash1(vec3(k,3.1,1.7)); float f=(uv.x+tors*(y-.5)*lar)/lon+o, i=floor(f), x=f-i;
 ce=vec2((i+.5-o)*lon,(k+.5)*lar); id=hash1(vec3(i,k,5.3)); float h=1.-pow(abs(2.*y-1.),2.6), e=smoothstep(0.,1.6/lon,x)*smoothstep(0.,1.6/lon,1.-x); return vec2(h*mix(.45,1.,e), id); }
vec3 laine(vec3 c,vec2 r,float brin){ return c*(mix(.77,1.025,smoothstep(0.,.75,r.x))+(r.y-.5)*.055+brin); }
float brin(vec2 uv){ return .028*sin(uv.x*2.1+uv.y*3.4); }
vec3 style(ivec2 p){ int b=brume(p), s=sol(p); vec2 m=au_sol(p); float dB=abs(L(l_brume,p).x); vec3 riv=L(l_riv,p); vec2 ce; float id;
 if(b==0){ vec3 c=lin(p,vec3(.765,.700,.590)); vec2 g=abs(fract(m/62.)-.5)*62.; float craie=(1.-pas_(.55,31.-max(g.x,g.y)))*.0; vec2 q=31.-g; craie=max(1.-pas_(.6,q.x),1.-pas_(.6,q.y))*smoothstep(.30,.62,bruit(vec3(m*.22,3.)))*.34; craie*=smoothstep(0.,26.,dB);
  float e=abs(dB-5.); craie=max(craie,(1.-pas_(.8,e))*smoothstep(.25,.5,bruit(vec3(m*.5,9.)))*.75); return mix(c,vec3(.97,.95,.90),craie); }
 bool val=s==VALLEE, vu=b==2; vec3 fond=lin(p,vec3(.905,.858,.755)); vec3 c=fond;
 float d=riv.x; vec2 N=normalize(vec2(L(l_riv,p+ivec2(3,0)).x-L(l_riv,p-ivec2(3,0)).x, L(l_riv,p+ivec2(0,3)).x-L(l_riv,p-ivec2(0,3)).x)+1e-5), T=vec2(N.y,-N.x);
 // les aplats : la plaine en rangs couches, la vallee en rangs qui suivent la riviere
 vec2 uv=val?riv.yx:vec2(m.x,m.y+5.*bruit(vec3(m*.012,2.))); vec2 r=rang(uv,val?19.:23.,4.6,.5,ce,id); vec2 k=ce-uv; ivec2 cp=p+ivec2(round(2.*(val?k.x*T+k.y*N:vec2(k.x,-k.y))));
 bool plein=brume(cp)==2; vec3 teinte=val?vec3(.565,.655,.375):s==JUNGLE?vec3(.28,.42,.27):vec3(.900,.745,.430); teinte*=.985+.05*(bruit(vec3(m*.016,4.))-.5)*2.;
 if(zone(p)==0) teinte=mix(teinte,val?vec3(.86,.76,.42):vec3(.93,.60,.42),.40);
 if(plein && !(vu==false && abs(L(l_vue,p).x)>14.)){ if(!val) r.x=.35+.65*r.x; c=laine(teinte,r,brin(uv)); }
 else { // le souvenir : quelques points passes, le lin se voit
  vec2 r2=rang(uv,val?17.:26.,val?8.4:11.,.0,ce,id); float y=abs(uv.y-ce.y), x=abs(uv.x-ce.x); float pt=(1.-pas_(1.35,y))*(1.-pas_(val?5.:5.,x)); vec3 f=mix(teinte,vec3(.80,.77,.68),.30); if(s!=JUNGLE) c=mix(c,f*(1.03-.10*y),pt*(val?.90:.42)); if(val) c=mix(c,c*vec3(.93,.965,.87),.8); }
 if(s==JUNGLE){ // la foret : des noeuds serres
  vec2 q=m/8.4; float best=9.; vec2 bi=vec2(0.); for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){ vec2 o=floor(q)+vec2(i,j); vec2 h=hash3(vec3(o,2.)).xy; vec2 w=o+.5+(h-.5)*.42-q; float l=length(w); if(l<best){best=l;bi=o;} }
  float h=hash1(vec3(bi,8.)); vec3 g=mix(vec3(.30,.43,.29),vec3(.44,.55,.36),step(.55,h)); if(h>.93&&vu) g=vec3(.72,.45,.22); if(!vu) g=mix(g,vec3(.80,.78,.68),.26); float R=best*8.4; c=mix(g*.62,g*(1.04-.05*sin(R*2.6)),1.-pas_(3.5,R)); c=mix(c,g*.52,pas_(4.3,R)); }
 // le bord des sols : un point de tige
 vec3 ls=L(l_sol,p); { vec2 q=vec2(ls.y+ls.x*1.9,ls.x+1.4); vec2 t=rang(q,7.5,2.8,.0,ce,id); vec3 f=vu?vec3(.36,.38,.20):vec3(.60,.58,.42); c=mix(laine(f,t,0.),c,pas_(1.4,abs(ls.x))); }
 // l'eau : de longs points bleus
 float demi=abs(riv.x)-riv.z; { float n=max(1.,floor(demi*2./3.4+.5)), w=demi*2./n; vec2 q=vec2(riv.y,riv.x+demi); vec2 t=rang(q,26.,w,.3,ce,id); float kk=floor(q.y/w); vec3 f=mod(kk,2.)>.5?vec3(.42,.63,.78):vec3(.17,.39,.60); if(n<2.) f=vec3(.20,.43,.64); if(!vu) f=mix(f,vec3(.72,.76,.76),.45); c=mix(c,(vu?vec3(.10,.20,.32):vec3(.55,.58,.58)),1.-pas_(1.0,riv.z)); c=mix(c,laine(f,t,brin(q)),1.-pas_(0.,riv.z)); }
 // la frontiere : une chainette rouge
 vec3 z=L(l_zone,p); float dz=abs(z.x); if(dz<9.){ float w=3.4; vec2 q=vec2(z.y-dz*1.5,0.); float f=fract(q.x/8.5); vec3 rg=vec3(.76,.165,.135); float bo=1.-pow(clamp(dz/w,0.,1.),3.); float cr=smoothstep(0.,.20,f)*smoothstep(1.,.80,f); vec3 cc=rg*mix(.62,1.08,bo*mix(.55,1.,cr))*(1.-.22*(1.-smoothstep(0.,.8,dz))); c=mix(vec3(.36,.09,.08),c,pas_(w+.9,dz)); c=mix(cc,c,pas_(w,dz)); }
 return c; }
"""
def halo(pl, r, c):
    """la forme grossie de r pixels, d'une couleur, sous elle-meme."""
    m = pygame.mask.from_surface(pl.s, 90).to_surface(setcolor=(*c, 255), unsetcolor=(0, 0, 0, 0)); o = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA)
    for i in range(28): o.blit(m, (r * K * math.cos(i * math.tau / 28), r * K * math.sin(i * math.tau / 28)))
    o.blit(pl.s, (0, 0)); pl.s = o; return pl
def fil(pl, pts, w, c, pas=6.5):
    """un cordon de laine : des points penches, l'un contre l'autre."""
    p = np.array([(x * pl.u, y * pl.u) for x, y in pts], np.float32); L = float(np.hypot(*np.diff(p, axis=0).T).sum()); q = pas_egal(p, max(.8, min(pas, L / 2) / 4)); u = pl.u; pl.u = 1.0
    pl.ligne([tuple(a) for a in q], w + 1.1, mel(c, (30, 16, 10), .55))
    for i in range(0, len(q) - 1, 4): a, b = q[i], q[min(i + 4, len(q) - 1)]; pl.ligne([tuple(a), tuple(b)], w * .92, mel(c, (30, 16, 10), .16)); d = b - a; pl.ligne([tuple(a + d * .18), tuple(b - d * .12)], w * .55, mel(c, (255, 244, 220), .16))
    pl.u = u
def aplat(pl, poly, c, angle=90, pas=2.3, bord=None, wb=1.7):
    """un aplat au passe plat : des fils cote a cote, coupes a la forme."""
    t = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA); q = [pl.p(*a) for a in poly]; pygame.draw.polygon(t, c, q); xs, ys = [a[0] for a in q], [a[1] for a in q]; cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2; R = math.hypot(max(xs) - min(xs), max(ys) - min(ys)) / 2 + 4; a = math.radians(angle); dx, dy = math.cos(a), -math.sin(a); n = int(R / (pas * K)) + 1
    for i in range(-n, n + 1):
        ox, oy = cx - dy * i * pas * K, cy + dx * i * pas * K; pygame.draw.line(t, mel(c, (30, 16, 10), .26), (ox - dx * R, oy - dy * R), (ox + dx * R, oy + dy * R), int(.55 * K)); ox -= dy * .9 * K; oy += dx * .9 * K; pygame.draw.line(t, mel(c, (255, 244, 220), .10 + .05 * (i % 2)), (ox - dx * R, oy - dy * R), (ox + dx * R, oy + dy * R), int(.6 * K))
    m = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA); pygame.draw.polygon(m, (255, 255, 255, 255), q); t.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MIN); pl.s.blit(t, (0, 0))
    if bord: fil(pl, list(poly) + [poly[0]], wb, bord, 5)
def broderie():
    v = Vue("pays"); poser_champs(v); im = v.nuancer(BRODERIE); l = Lieu(v)
    GAR, GARF, BLEU, OR, VERT, BRUN, LIN = (186, 40, 34), (150, 30, 32), (44, 84, 128), (222, 170, 78), (96, 122, 66), (66, 42, 30), (240, 228, 202)
    def mont(h, g, vu):
        r = random.Random(g); s = .55 + (h - .28) * 3.6; pl = Planche(150, 90, oy=10); f = courbe([(-36 * s, 0), (-25 * s, 17 * s), (-10 * s, 30 * s + r.uniform(-3, 3)), (3 * s, 36 * s), (15 * s, 27 * s), (27 * s, 14 * s), (36 * s, 0)]); pl.poly(f, (226, 212, 182))
        for i, c in enumerate([(150, 116, 82), (196, 160, 110), (142, 152, 150)]): fil(pl, [(x * (1 - i * .25), y * (1 - i * .25)) for x, y in f], 2.5, mel(c, (226, 214, 188), .22), 7)
        return pl
    def arbre(vu, g):
        r = random.Random(g); pl = Planche(56, 60); s = r.uniform(.9, 1.1); c = r.choice([VERT, (204, 104, 40), (212, 146, 52)]); t = BRUN
        if not vu: c, t = mel(c, (226, 214, 188), .50), mel(t, (226, 214, 188), .45)
        fil(pl, courbe([(0, 0), (1, 8 * s), (0, 15 * s)]), 2.3, t); fil(pl, courbe([(0, 13 * s), (-6 * s, 18 * s), (-9 * s, 17 * s)]), 1.6, t, 4); fil(pl, courbe([(0, 13 * s), (6 * s, 19 * s), (9 * s, 17 * s)]), 1.6, t, 4)
        for x, y, a in ((-9, 20, 60), (0, 26, 90), (9, 20, 120)): aplat(pl, courbe([(x * s - 5.4 * s, y * s), (x * s, y * s + 6.4 * s), (x * s + 5.4 * s, y * s), (x * s, y * s - 3.4 * s)], True, 5), c, a, 2.1, mel(c, (30, 16, 10), .45), 1.2)
        return pl
    dec = [(y, mont(h, i, False), x) for i, (h, x, y) in enumerate(monts(v, l))]; pris = [(x, y) for y, _, x in dec]
    def libre(x, y): return abs(l.loin("riv", x, y, 2)) > 15 and abs(l.loin("zone", x, y)) > 16 and not l.gens(x, y - 10, 1.2) and abs(l.loin("vue", x, y)) > 18 and abs(l.loin("brume", x, y)) > 30 and abs(l.loin("sol", x, y)) > 14 and all(math.hypot((x - a) / 1.7, y - b) > 42 for a, b in pris) and not (x < 760 and y < 100)
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) in (1, 14) and libre(x, y), 104, 21)): dec.append((y, arbre(l("brume", x, y) == 2, i), x))
    for y, pl, x in sorted(dec, key=lambda q: q[0]): pl.poser(im, x, y)
    def personne(pl, x, h, role, c, chausse):
        k = lambda *q: [(x + a * h, b * h) for a, b in q]
        for j in (((-.05, .36), (-.12, .18), (-.17, .03), (-.10, .015)), ((.06, .36), (.13, .19), (.15, .03), (.24, .015))): fil(pl, courbe(k(*j), n=3), .085 * h, chausse, 4)
        if role == "lance": fil(pl, k((.36, .0), (.29, 1.24)), 1.5, OR, 6); pl.poly(k((.24, 1.20), (.285, 1.42), (.33, 1.20)), BRUN)
        if role == "hotte": aplat(pl, k((-.16, .46), (-.40, .52), (-.43, .88), (-.13, .84)), OR, 0, 2.2, BRUN, 1.2)
        aplat(pl, courbe(k((-.09, .82), (.09, .82), (.15, .56), (.23, .27), (.02, .30), (-.22, .25), (-.14, .56)), True, 4), c, 90, 2.1, BRUN, 1.3); fil(pl, k((-.14, .54), (.15, .54)), 1.5, OR, 4)
        b = k((.05, .76), (.20, .62), (.33, .68)) if role == "lance" else k((.05, .76), (.18, .60), (.32, .74)) if role == "montre" else k((.05, .74), (.13, .56), (.22, .50)); fil(pl, courbe(b, n=3), .085 * h, mel(c, (30, 16, 10), .18), 4)
        pl.rond(x + .03 * h, .965 * h, .135 * h + .9, BRUN); pl.rond(x + .03 * h, .965 * h, .135 * h - .3, (236, 206, 168)); aplat(pl, courbe(k((-.12, .87), (-.14, 1.05), (.02, 1.13), (.16, 1.07), (.05, 1.03), (-.03, .97), (-.04, .87)), True, 4), BRUN, 60, 2); pl.rond(x + .10 * h, .965 * h, .7, BRUN)
    ROLES = ["lance", "hotte", "montre", "lance", "hotte"]
    for nom, n, x, y in GROUPES:
        m = 3 if n < 55 else 4; m = 2 if n < 40 else m; pl = Planche(m * 22 + 60, 84, oy=10)
        for i in range(m): personne(pl, (i - (m - 1) / 2) * 21, 44, ROLES[(m - 1 - i + n) % 5 if i < m - 1 else 0], GAR if i % 2 else GARF, (BLEU, OR, VERT, BLEU)[i])
        halo(pl, 2.6, LIN).poser(im, x, y + 10)
    pl = Planche(230, 150, oy=22)
    def maison(x, y, s, t):
        q = lambda *a: [(x + i * s, y + j * s) for i, j in a]; aplat(pl, q((-14, 0), (-14, 13), (14, 13), (14, 0)), (232, 214, 176), 90, 2.4, BRUN, 1.5); aplat(pl, courbe(q((-5, 0), (-5, 7), (0, 10), (5, 7), (5, 0))), BRUN, 90)
        for i, (a, b) in enumerate(((0, .36), (.36, .70), (.70, 1.0))): w = lambda e: 21 - 20.4 * e ** .85; z = lambda e: 10 + 26 * e; aplat(pl, q((-w(a), z(a)), (-w(b), z(b)), (w(b), z(b)), (w(a), z(a))), (OR, t, OR)[i], 90, 2.2)
        f = q((-21, 10), (-9.6, 24), (0, 37), (9.6, 24), (21, 10), (-21, 10)); fil(pl, f, 1.7, BRUN, 5)
    maison(-34, 16, 1.0, GAR); maison(34, 16, 1.0, GAR); maison(0, 24, 1.28, BLEU); maison(-58, -6, .98, BLEU); maison(58, -6, .98, BLEU); personne(pl, -26, 32, "hotte", GAR, BLEU); personne(pl, 27, 32, "montre", GARF, OR)
    aplat(pl, courbe([(-6, -6), (-6, 3), (-2, 6), (0, 14), (4, 7), (7, 2), (5, -6)], True), (226, 116, 40), 90, 2, GARF, 1.3); fil(pl, [(-9, -8), (9, -5)], 2.2, BRUN, 5); fil(pl, [(9, -8), (-9, -5)], 2.2, BRUN, 5)
    halo(pl, 3, LIN).poser(im, 768, 476)
    # les noms : un ruban de lin cousu a ses deux bouts
    def ruban(w, h, frise=False):
        pl = Planche(w + 10, h + 10, oy=5); a, b = -w / 2, w / 2; pl.poly([(a + 1.2, -1.6), (b + 1.2, -1.6), (b + 1.2, h - 1.6), (a + 1.2, h - 1.6)], (60, 40, 24, 110)); pl.poly([(a, 0), (b, 0), (b, h), (a, h)], (246, 237, 215))
        for i in range(int(w / 1.5)): pl.ligne([(a + i * 1.5, 0), (a + i * 1.5, h)], .4, (238, 227, 202))
        if frise:
            for y0, sg in ((h - 8, 1), (2, 1)):
                fil(pl, [(a + 2, y0 - .4), (b - 2, y0 - .4)], 1.2, GAR, 6); fil(pl, [(a + 2, y0 + 6.4), (b - 2, y0 + 6.4)], 1.2, GAR, 6); n = int((w - 6) / 9)
                for i in range(n): x0 = a + 3 + i * (w - 6) / n; e = (w - 6) / n; aplat(pl, [(x0 + .6, y0 + .9), (x0 + e / 2, y0 + 5.2), (x0 + e - .6, y0 + .9)], (BLEU, OR, VERT)[i % 3], 90, 1.8)
        else:
            for x0 in (a + 4.5, b - 4.5): [pl.ligne([(x0 - 2, y1 - 2), (x0 + 2, y1 + 2)], 1.3, GAR) or pl.ligne([(x0 + 2, y1 - 2), (x0 - 2, y1 + 2)], 1.3, GAR) for y1 in (h * .28, h * .72)]
        return pl
    def nommer(nom, n, x, y, grand=False):
        f1, f2 = police("SC-Bold", 23 if grand else 19), police("Sans-ExtraBold", 23 if grand else 19); w1, w2 = f1.size(nom)[0], f2.size(str(n))[0]; w, h = w1 + w2 + 7 + 26, 29 if grand else 24; ruban(w, h).poser(im, x, y + h); cy = y + h / 2; texte(im, nom, f1, (56, 32, 22), x - w / 2 + 13, cy - 1); texte(im, str(n), f2, GAR, x + w / 2 - 13, cy, "md")
    for nom, n, x, y in GROUPES: nommer(nom, n, x + (nom == "Tadita") * 24 - (nom == "Nera") * 12, y + 15)
    nommer(*VILLAGE[:2], 756, 492, True)
    w = 664; ruban(w, 58, True).poser(im, 14 + w / 2, 12 + 58); f = police("Sans-Bold", 21); E = (56, 32, 22)
    im.blit(pygame.transform.smoothscale(arbre(True, 0).s, (40, 43)), (22, 20)); texte(im, "Automne, an 20", f, E, 62, 40)
    pl = Planche(40, 50, oy=5); personne(pl, 0, 33, "marche", GAR, BLEU); pl.poser(im, 234, 62); texte(im, "362 gens", f, E, 252, 40)
    pl = Planche(40, 50, oy=5); fil(pl, [(0, 0), (0, 16)], 1.6, BRUN, 4); [aplat(pl, courbe([(d * 1, 10 + j * 6), (d * 6, 14 + j * 6), (d * 3, 19 + j * 6)], True, 4), OR, 60 * d, 1.8, BRUN, .9) for j in range(3) for d in (-1, 1)]; pl.poser(im, 374, 61)
    a = 392 + texte(im, "Vivres 2767,", f, E, 392, 40); texte(im, "-64 par semaine", f, GAR, a + 6, 40)
    # l'aiguille : la toile attend la suite
    pl = Planche(190, 150, 0, 0); q = courbe([(4, 26), (30, 12), (62, 30), (84, 62), (112, 58), (120, 84)]); fil(pl, q, 1.7, (170, 60, 48), 7); pl.ligne([(118, 80), (146, 132)], 3.4, (96, 92, 92), 1.0); pl.ligne([(118.6, 82), (145, 131)], 1.5, (226, 226, 226), .4); pl.ligne([(119.2, 82.5), (121.6, 87)], .9, (90, 70, 60)); pl.poser(im, 1196, 636)
    return im, v.ms

# ================================================================= 3. LA MOSAIQUE
MOSAIQUE = LIGNES + """
uniform sampler2D tCarton; uniform vec4 disque[6];
// une pierre : distance au bord (>0 dedans), son numero, l'ecart a son centre
float pierre(vec2 uv,float lon,float lar,float jeu,out float id,out vec2 ec){ float k=floor(uv.y/lar); float f=uv.x/lon+.5*mod(k,2.)+.3*hash1(vec3(k,2.2,9.1)), i=floor(f);
 float a=i+(hash1(vec3(i,k,1.7))-.5)*jeu; if(f<a){ i-=1.; } else { float b1=i+1.+(hash1(vec3(i+1.,k,1.7))-.5)*jeu; if(f>b1) i+=1.; } a=i+(hash1(vec3(i,k,1.7))-.5)*jeu; float b=i+1.+(hash1(vec3(i+1.,k,1.7))-.5)*jeu;
 id=hash1(vec3(i,k,6.1)); ec=vec2((f-.5*(a+b))*lon, uv.y-(k+.5)*lar); vec2 h=vec2((b-a)*lon,lar)*.5-.42; vec2 q=abs(ec)-h+1.1; return 1.1-length(max(q,0.))-min(max(q.x,q.y),0.); }
vec3 choix(vec3 a,vec3 b,vec3 c,float id){ return id<.42?a:id<.76?b:c; }
vec3 fonte(vec3 c){ float g=dot(c,vec3(.3,.55,.15)); return mix(vec3(g),c,.46)*.56+vec3(.385,.375,.350); }      // le souvenir : des pierres de calcaire
vec3 matiere(int s,float id){ return s==VALLEE?choix(vec3(.555,.690,.430),vec3(.600,.735,.470),vec3(.500,.645,.400),id):s==JUNGLE?choix(vec3(.17,.38,.27),vec3(.22,.45,.30),vec3(.31,.52,.32),id):choix(vec3(.945,.860,.670),vec3(.925,.825,.610),vec3(.960,.890,.735),id); }
vec3 mortier(vec2 m){ return vec3(.725,.660,.605)*(1.+.030*(bruit(vec3(m*.045,1.))-.5)+.022*(bruit(vec3(m.x*.05+m.y*.10,m.y*.5-m.x*.25,5.))-.5)); }
vec3 orr(float id){ return id>.95?vec3(1.,.95,.72):mix(vec3(.84,.60,.15),vec3(.98,.80,.32),fract(id*7.3)); }
vec3 style(ivec2 p){ int b=brume(p), s=sol(p); vec2 m=au_sol(p), pp=vec2(p)*.5; float dB=abs(L(l_brume,p).x); if(b==0) dB=-dB; vec3 riv=L(l_riv,p), ls=L(l_sol,p), z=L(l_zone,p); float id; vec2 ec; bool vu=b==2;
 vec3 joint=vec3(.925,.895,.835);
 float demi=abs(riv.x)-riv.z, dz=abs(z.x), ds=abs(ls.x); vec3 c; float e; vec3 mat; bool pose=true;
 if(b==0 && dB<-15.) return mortier(m);
 vec4 ca=texelFetch(tCarton,lim(p),0);
 // les medaillons d'or des miens
 for(int i=0;i<6;i++){ vec2 w=pp-disque[i].xy; float R=disque[i].z, r=length(w); if(r<R+9.){ float k=floor(r/5.), kk=floor((r-R)/4.5), rr=r<R?(k+.5)*5.:R+(kk+.5)*4.5; float n=max(4.,floor(6.2832*rr/6.4)); vec2 uv=vec2((atan(w.y,w.x)/6.2832+.5)*n*6.4, 0.); float f=fract(uv.x/6.4+.37*k), y=r<R?abs(fract(r/5.)-.5)*5.:abs(fract((r-R)/4.5)-.5)*4.5; float x=abs(f-.5)*6.2832*rr/n; id=hash1(vec3(floor(uv.x/6.4+.37*k),r<R?k:kk+50.,float(i))); float lx=3.1416*rr/n-.42, ly=(r<R?2.5:2.25)-.42; vec2 q=vec2(x-lx,y-ly)+1.; e=1.-length(max(q,0.))-min(max(q.x,q.y),0.);
   mat=r<R?orr(id):kk<1.?choix(vec3(.72,.13,.12),vec3(.64,.10,.11),vec3(.80,.19,.15),id):vec3(.97,.95,.90); vec3 jo=r<R?vec3(.70,.50,.17):vec3(.93,.89,.80);
   if(ca.a>.5){ float e2=pierre(pp*mat2(.96,.28,-.28,.96),3.5,3.3,.3,id,ec); mat=ca.rgb*(.95+.10*id); jo=ca.rgb*.80+.05; e=e2+.25; }
   return mix(jo,mat,pas_(0.,e)); } }
 // les rangs, du plus fort au plus calme : la frontiere d'or, l'eau et sa rive, le bord des sols, le fond
 if(b>0 && dz<11.6 && (zone(p)==0 || dz<.6)){ if(dz>=3.4&&dz<8.6){ e=pierre(vec2(z.y,dz-3.4),6.6,5.2,.25,id,ec); mat=orr(id); joint=vec3(.60,.38,.14); } else { e=pierre(vec2(z.y,dz<4.?dz:dz-8.2),7.5,3.4,.25,id,ec)+.25; joint=vec3(.50,.09,.09); mat=choix(vec3(.74,.14,.12),vec3(.66,.11,.11),vec3(.82,.22,.17),id); } if(!vu) mat=mix(mat,fonte(mat),.35); }
 else if(b>0 && riv.z<4.2){ if(riv.z<0.){ float n=max(1.,floor(demi*2./4.+.5)), w=demi*2./n; vec2 q=vec2(riv.y,riv.x+demi); e=pierre(q,8.5,w,.35,id,ec); float k=floor(q.y/w); mat=abs(k-(n-1.)*.5)<.6&&n>2.?choix(vec3(.36,.70,.80),vec3(.45,.76,.83),vec3(.28,.62,.76),id):choix(vec3(.10,.38,.60),vec3(.14,.45,.66),vec3(.08,.32,.54),id); joint=vec3(.66,.80,.84); if(n<2.) mat=choix(vec3(.13,.45,.67),vec3(.18,.52,.71),vec3(.10,.40,.62),id); }
  else { e=pierre(vec2(riv.y,riv.z),6.5,4.2,.3,id,ec); mat=vec3(.975,.955,.900)-.03*id; if(!vu) joint=vec3(.86,.84,.80); } if(!vu) mat=fonte(mat); }
 else { if(ds<6.){ e=pierre(vec2(ls.y,ds),7.2,6.,.3,id,ec); mat=s==VALLEE?choix(vec3(.330,.480,.290),vec3(.370,.520,.310),vec3(.300,.440,.270),id):s==JUNGLE?vec3(.13,.29,.22):matiere(s,id)*1.02; }
  else if(s==VALLEE){ vec2 q=vec2(riv.y,abs(riv.z)-4.2); e=pierre(q,8.4,6.6,.4,id,ec); mat=matiere(s,id); }
  else if(s==JUNGLE){ vec2 q=m/vec2(23.,17.); float best=9.; vec2 bi=vec2(0.),bw=vec2(0.); for(int j=-2;j<=1;j++)for(int i=-1;i<=1;i++){ vec2 o=floor(q)+vec2(i,j); vec2 w=(q-o-vec2(.5+.5*mod(o.y,2.),.5))*vec2(23.,17.); float l=length(w); if(l<15. && (best>8. || o.y<bi.y)){ best=0.; bi=o; bw=w; } }
   float l=length(bw), k=floor(l/5.), n=max(3.,floor(6.2832*(k+.5)*5./6.2)); float a=(atan(bw.y,bw.x)/6.2832+.5)*n; id=hash1(vec3(floor(a),k,bi.x*7.+bi.y)); e=min((.5-abs(fract(a)-.5))*6.2,(.5-abs(fract(l/5.)-.5))*5.)-.42; float h=hash1(vec3(bi,3.)); mat=mix(k>1.5?vec3(.12,.30,.22):k>.5?vec3(.20,.44,.29):vec3(.36,.58,.33),vec3(.86,.55,.20),h>.86&&k<1.5?.75:0.)*(.95+.10*id); }
  else { vec2 q=vec2(m.x,m.y+7.*bruit(vec3(m*.011,2.))); e=pierre(q,9.,7.8,.4,id,ec); mat=matiere(s,id); vu=brume(p+ivec2(-ec.x*2.,ec.y*2.))==2; }
  if(zone(p)==0) mat=mix(mat,s==VALLEE?vec3(.90,.84,.44):vec3(.98,.66,.44),.40);
  if(ca.a>.5){ e=pierre(m,4.6,4.2,.3,id,ec)+.2; mat=ca.rgb*(.96+.08*id); joint=mix(ca.rgb,joint,.16); }
  else if(!vu){ mat=fonte(mat); joint=vec3(.885,.865,.825); }
  else joint=mix(joint,mat,.30);
 }
 // le bord du connu : les pierres ne sont pas encore toutes posees
 if(dB<34.){ float e2=e; if(b==0){ e2=pierre(m,8.6,7.6,.4,id,ec); mat=fonte(matiere(SAVANE,id)); } pose = b==0 ? (id*24.<dB+13.) : (id*30.<dB+16.); e=e2; }
 if(b==0 && dB<-14.) pose=false;
 if(!pose) return mortier(m);
 if(b==0 || dB<18.){ joint=mix(vec3(.75,.685,.63),joint,smoothstep(2.,18.,dB)); }
 return mix(joint,mat*(1.+.05*(id-.5)),pas_(0.,e)); }
"""
def mosaique():
    v = Vue("pays"); poser_champs(v); l = Lieu(v); carton = pygame.Surface((W * 2, H * 2), pygame.SRCALPHA)
    def coller(pl, x, y): im2 = pl.image(2); carton.blit(im2, (round((x - pl.ox) * 2), round((y - pl.h + pl.oy) * 2)))
    calc = lambda c: tuple(int(k * .30 + g * .22 + 104) for g in [c[0] * .3 + c[1] * .55 + c[2] * .15] for k in c)
    # --- le carton : les monts, les arbres, puis les gens
    dec = [("m", y, x, h, i) for i, (h, x, y) in enumerate(monts(v, l))]; pris = [(x, y) for _, y, x, _, _ in dec]
    def libre(x, y): return min(l.loin("riv", x, y, 2), l.loin("riv", x, y - 24, 2)) > 19 and min(abs(l.loin("zone", x, y)), abs(l.loin("zone", x, y - 24))) > 22 and not l.gens(x, y - 10, 1.3) and abs(l.loin("vue", x, y)) > 20 and abs(l.loin("brume", x, y)) > 40 and abs(l.loin("sol", x, y)) > 17 and all(math.hypot((x - a) / 1.7, y - b) > 44 for a, b in pris) and not (x < 780 and y < 110)
    dec += [("a", y, x, 0, i) for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) in (1, 14) and libre(x, y), 118, 12))]
    for g, y, x, h, i in sorted(dec, key=lambda q: q[1]):
        vu = l("brume", x, y) == 2; f = (lambda c: c) if vu else calc
        if g == "m":
            s = .62 + (h - .28) * 3.6; pl = Planche(150, 90, oy=10); q = courbe([(-36, 0), (-26, 15), (-13, 23), (-2, 40), (10, 27), (24, 18), (36, 0)])
            for t, c in ((1, (96, 84, 80)), (.86, (150, 128, 108)), (.66, (188, 164, 134)), (.44, (222, 204, 174))): pl.poly([(a * s * t, b * s * t) for a, b in q], calc(c))
        else:
            r = random.Random(i); pl = Planche(60, 60); au = r.random() < .5; c1, c2, c3 = ((150, 74, 26), (222, 128, 40), (246, 184, 84)) if au else ((38, 84, 56), (74, 128, 70), (136, 172, 92)); pl.ligne([(0, 0), (0, 16)], 4.4, f((92, 60, 40))); lob = [(-9, 17), (9, 17), (0, 27)]; [pl.rond(a, b, 9.2, f(c1)) for a, b in lob]; [pl.rond(a, b, 6.4, f(c2)) for a, b in lob]; [pl.rond(a - .8, b + 1.4, 3.3, f(c3)) for a, b in lob]
        coller(pl, x, y)
    NUIT = (44, 22, 26)
    def orant(pl, x, y, h, role, rob):
        """une figure de face, comme au mur d'une basilique."""
        k = lambda *q: [(x + a * h, y + b * h) for a, b in q]; t = 1.5
        pie = [k((-.09, .30), (-.09, .02)), k((.09, .30), (.09, .02))]; corps = courbe(k((-.13, .78), (.13, .78), (.20, .50), (.24, .16), (-.24, .16), (-.20, .50)), True, 4); bras = [k((-.12, .72), (-.27, .56), (-.20, .44)), k((.12, .72), (.29, .60), (.33, .74) if role == "lance" else (.20, .44))]
        for q in pie: pl.ligne(q, .10 * h + t, NUIT)
        if role == "lance": pl.ligne(k((.34, .0), (.34, 1.22)), 1.4 + t, NUIT)
        for q in bras: pl.ligne(q, .11 * h + t, NUIT)
        pl.poly(corps, NUIT); pl.ligne(corps + corps[:1], t, NUIT); pl.rond(x, y + .95 * h, .165 * h + t * .5, NUIT)
        for q in pie: pl.ligne(q, .10 * h, (150, 92, 60))
        if role == "lance": pl.ligne(k((.34, .02), (.34, 1.05)), 1.3, (120, 76, 40)); pl.poly(k((.29, 1.04), (.34, 1.28), (.39, 1.04)), (240, 240, 232))
        pl.poly(corps, rob); pl.poly(k((-.06, .77), (.06, .77), (.05, .17), (-.05, .17)), mel(rob, (255, 230, 210), .30)); pl.ligne(k((-.17, .50), (.17, .50)), 1.8, (250, 240, 220))
        for q in bras: pl.ligne(q, .10 * h, mel(rob, NUIT, .22)); pl.rond(q[-1][0], q[-1][1], .055 * h, (176, 112, 74))
        pl.rond(x, y + .95 * h, .165 * h - t * .3, (52, 30, 28)); pl.ovale(x, y + .925 * h, .105 * h, .125 * h, (190, 124, 84)); [pl.rond(x + d * .045 * h, y + .945 * h, .55, NUIT) for d in (-1, 1)]
        if role == "hotte": pl.poly(k((-.30, .42), (-.12, .42), (-.09, .56), (-.33, .56)), (238, 214, 160)); pl.ligne(k((-.33, .56), (-.30, .42), (-.12, .42), (-.09, .56), (-.33, .56)), .9, NUIT)
    ROB = [(196, 40, 36), (160, 28, 36), (210, 74, 44)]; disques = []
    for nom, n, x, y in GROUPES:
        m = 2 if n < 40 else 3; pl = Planche(110, 80, oy=6); disques.append((x, y - 8, 35 if m == 3 else 31, 0))
        for i in sorted(range(m), key=lambda i: i == m // 2): orant(pl, (i - (m - 1) / 2) * 18.5, 1 if i == m // 2 and m == 3 else 0, 48 if i == m // 2 else 41, ["hotte", "lance", "marche"][i] if m == 3 else ["hotte", "lance"][i], ROB[i])
        coller(pl, x, y + 14)
    disques.append((768, 448, 56, 0)); pl = Planche(150, 130, oy=12)
    def maison(x, y, s, c):
        q = lambda *a: [(x + i * s, y + j * s) for i, j in a]; pl.poly(q((-15.5, -1), (-15.5, 14), (15.5, 14), (15.5, -1)), NUIT); pl.poly(q((-14, .6), (-14, 13), (14, 13), (14, .6)), (246, 238, 220)); pl.poly(q((4, .6), (4, 13), (14, 13), (14, .6)), (214, 200, 180)); pl.poly(q((-4, 0), (-4, 9), (4, 9), (4, 0)), NUIT); pl.poly(q((-21, 10), (0, 38), (21, 10)), NUIT); pl.poly(q((-17.8, 11.6), (0, 35), (17.8, 11.6)), c); pl.poly(q((-10, 22), (0, 35), (10, 22)), mel(c, (255, 236, 200), .35))
    maison(-21, 34, .92, (150, 70, 46)); maison(21, 34, .92, (150, 70, 46)); maison(0, 20, 1.18, (176, 52, 40)); maison(-33, 6, .86, (150, 70, 46)); maison(33, 6, .86, (150, 70, 46)); orant(pl, -12, -5, 34, "hotte", ROB[0]); orant(pl, 12, -5, 34, "marche", ROB[1]); coller(pl, 768, 480)
    a = np.concatenate([pygame.surfarray.array3d(carton), pygame.surfarray.array_alpha(carton)[..., None]], -1).transpose(1, 0, 2); t = ctx().texture((W * 2, H * 2), 4, np.ascontiguousarray(a).tobytes()); t.filter = (moderngl.NEAREST, moderngl.NEAREST); v.tex["tCarton"] = t
    im = v.nuancer(MOSAIQUE, disque=[tuple(map(float, d)) for d in disques])
    # les noms : une plaque de marbre
    def plaque(w, h):
        pl = Planche(w + 10, h + 10, oy=5); a, b = -w / 2, w / 2; q = lambda e, y=0: [(a + e, e + y), (b - e, e + y), (b - e, h - e + y), (a + e, h - e + y)]; pl.poly([(x + 1.5, y - 1.8) for x, y in q(0)], (40, 26, 20, 110)); pl.poly(q(0), (90, 62, 50)); pl.poly(q(1.3), (250, 247, 240)); return pl
    for nom, n, x, y in [(a, b, c + (a == "Tadita") * 22 - (a == "Nera") * 14, d + 30) for a, b, c, d in GROUPES] + [(*VILLAGE[:2], 760, 503)]:
        gd = nom == "Anmae"; f1, f2 = police("SC-Bold", 23 if gd else 19), police("Sans-ExtraBold", 23 if gd else 19); w1, w2 = f1.size(nom)[0], f2.size(str(n))[0]; w, h = w1 + w2 + 7 + 16, 29 if gd else 24; plaque(w, h).poser(im, x, y + h); cy = y + h / 2; texte(im, nom, f1, NUIT, x - w / 2 + 8, cy); texte(im, str(n), f2, (178, 28, 30), x + w / 2 - 8, cy, "md")
    # la barre : une dalle de marbre, un rang de pierres autour
    w, h = 640, 54; plaque(w, h).poser(im, 14 + w / 2, 12 + h); r = random.Random(1); T = pygame.Surface((w * 4, h * 4), pygame.SRCALPHA); L = [(x, y) for x in np.arange(3, w - 8, 7.03) for y in (3, h - 9)] + [(x, y) for y in np.arange(9.6, h - 14, 6.5) for x in (3, w - 9)]
    for i, (x, y) in enumerate(L): c = ((214, 156, 44), (246, 200, 84), (178, 34, 32))[(int(x / 7) + int(y / 7)) % 3]; pygame.draw.rect(T, mel(c, (255, 255, 255), r.random() * .12), (x * 4 + 1, y * 4 + 1, 23, 21), border_radius=4)
    im.blit(pygame.transform.smoothscale(T, (w, h)), (14, 12)); f = police("Sans-Bold", 21); cy = 39
    texte(im, "Automne, an 20", f, NUIT, 36, cy); texte(im, "362 gens", f, NUIT, 222, cy); a = 356 + texte(im, "Vivres 2767,", f, NUIT, 356, cy); texte(im, "-64 par semaine", f, (178, 28, 30), a + 6, cy)
    for x in (198, 332): pygame.draw.line(im, (190, 170, 150), (x, 26), (x, 52), 2)
    return im, v.ms

# ================================================================= 4. LE CARNET D'EXPLORATION
CARNET = LIGNES + """
const vec3 MINE=vec3(.27,.265,.29);
float grain(vec2 m){ return bruit(vec3(m*.62,1.)); }
float trait(float d,float w,vec2 m){ return (1.-pas_(w,abs(d)))*smoothstep(.12,.52,grain(m)+.12); }     // une mine sur le grain du papier
vec3 lavis(vec3 papier,vec3 pig,float t){ return papier*pow(pig,vec3(max(t,0.))); }
vec3 style(ivec2 p){ int b=brume(p), s=sol(p); vec2 m=au_sol(p); float g=grain(m); vec3 blanc=vec3(.992,.988,.972)*(1.-.016*(g-.4)); float dB=abs(L(l_brume,p).x);
 if(b==0) return blanc;
 vec3 lb=L(l_brume,p), ls=L(l_sol,p), z=L(l_zone,p), riv=L(l_riv,p); float n1=bruit(vec3(m*.022,3.)), n2=bruit(vec3(m*.085,5.)), n3=bruit(vec3(m*.30,6.));
 float dV=abs(L(l_vue,p).x); if(b!=2) dV=-dV; float fr=dV+13.*(n2-.5)+4.*(n3-.5)-3.; vec3 c=blanc*vec3(.978,.976,.972);
 float main_=1.3*(bruit(vec3(ls.y*.06,1.,2.))-.5)+.8*(n3-.5), ds=abs(ls.x);
 if(fr<=0.){ // le souvenir : la mine seule
  if(s==VALLEE){ vec2 q=vec2(m.x*.78+m.y*.62, 0.); float f=abs(fract(q.x/8.+.12*n2)-.5)*8.; c=mix(c,MINE,trait(f,.42,m)*.36*smoothstep(.34,.52,n2)); }
  c=mix(c,MINE,trait(ls.x+main_*2.,.85,m)*.72);
  if(riv.z<0.){ float f=abs(fract((abs(riv.x)+.6)/2.7)-.5)*2.7; c=mix(blanc,vec3(.36,.55,.76),trait(f,.75,m)*.62); }
  c=mix(c,vec3(.25,.33,.46),trait(riv.z+.6*(n3-.5),.62,m)*.85);
  float k=floor(lb.y/5.2), f=abs(fract(lb.y/5.2)-.5)*5.2; if(dB<7.+13.*hash1(vec3(k,1.,1.))) c=mix(c,MINE,trait(f,.42,m)*.42);
  c=mix(c,MINE,trait(lb.x+1.5*(n2-.5),.8,m)*.75);
 } else { // ce que l'on voit : le lavis, plus dense a son bord, le papier en reserve entre deux couleurs
  float e=min(fr*.9,ds+2.6*(n2-.5)+1.2*(n3-.5)); if(riv.z<9.) e=min(e,riv.z-.9+.9*(n3-.5)); float bord=smoothstep(.3,1.5,e), cerne=exp(-max(e-1.,0.)/1.7);
  float t=.64+.40*(n1-.5)+.16*(n2-.5)+.42*cerne+.07*(g-.5); t+=.13*smoothstep(.555,.575,bruit(vec3(m*.014,8.)));
  vec3 pig=s==VALLEE?mix(vec3(.700,.800,.500),vec3(.520,.700,.450),exp(-max(riv.z,0.)/15.)*.75):s==JUNGLE?vec3(.36,.56,.38):mix(vec3(.985,.850,.560),vec3(.960,.785,.480),n1);
  c=mix(blanc,lavis(blanc,pig,t),bord);
  if(zone(p)==0) c=lavis(c,s==VALLEE?vec3(1.,.93,.80):vec3(1.,.86,.76),.9*bord);
  c=mix(c,MINE,trait(ls.x+main_*3.,.62,m)*.50*pas_(1.,riv.z));
  if(riv.z<.9){ float r=-riv.z+.7*(n3-.5); float dd=max(1.,L(l_riv,p).z*-1.); float tt=.85+.55*exp(-max(r,0.)/1.1)+.35*(bruit(vec3(riv.y*.05,riv.x*.2,2.))-.5); vec3 eau=lavis(blanc,vec3(.36,.62,.82),tt); float clair=(1.-pas_(.9,abs(riv.x+1.2)))*step(4.,abs(riv.x)-riv.z)*smoothstep(.50,.62,bruit(vec3(riv.y*.045,4.,1.))); c=mix(c,mix(eau,blanc,.75*clair),smoothstep(-.3,.5,r)); }
  c=mix(c,vec3(.20,.30,.44),trait(riv.z,.45,m)*.55);
 }
 // la frontiere : un coup de pinceau rouge, qui s'epaissit et s'amincit
 float dz=abs(z.x+1.4*(bruit(vec3(z.y*.03,1.,1.))-.5)), ep=2.0+1.7*bruit(vec3(z.y*.022,7.,1.)); if(dz<ep+1.){ float t=.80+.55*exp(-max(ep-dz,0.)/.8)+.5*(bruit(vec3(z.y*.05,dz*.4,3.))-.5); float sec=fr<=0.?smoothstep(.2,.5,g+.1):1.; c=mix(c,lavis(blanc,vec3(.86,.20,.16),t),(1.-pas_(ep,dz))*.94*sec); }
 return c; }
"""
def carnet():
    v = Vue("pays"); poser_champs(v); im = v.nuancer(CARNET); l = Lieu(v); MINE, PAPIER, ROUGE = (58, 56, 64), (253, 251, 245), (208, 44, 36); R = random.Random(4)
    def mine(pl, pts, w=.95, a=225, fois=2, c=MINE):
        """un trait de crayon : la main repasse, jamais tout a fait au meme endroit."""
        q = courbe(pts, n=5) if len(pts) > 2 else [(pts[0][0] + (pts[1][0] - pts[0][0]) * t / 5, pts[0][1] + (pts[1][1] - pts[0][1]) * t / 5) for t in range(6)]
        for i in range(fois):
            dx, dy, ph = R.uniform(-.55, .55), R.uniform(-.45, .45), R.uniform(0, 6); t = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA); s0 = pl.s; pl.s = t; pl.ligne([(x + dx + .3 * math.sin(k * .7 + ph), y + dy + .3 * math.cos(k * .6 + ph)) for k, (x, y) in enumerate(q)], w * (1.05 if i == 0 else .7), (*c, a if i == 0 else int(a * .55)), w * .55); pl.s = s0; s0.blit(t, (0, 0))
    def tache(pl, pts, c, a=165, dx=.8, dy=-.6):
        """une tache d'aquarelle, plus dense a son bord, un peu a cote du trait."""
        q = [(x + dx, y + dy) for x, y in (courbe(pts, True, 5) if len(pts) > 2 else pts)]; t = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA); s0 = pl.s; pl.s = t; pl.poly(q, (*c, a)); pl.ligne(q + q[:1], 1.0, (*mel(c, (60, 30, 40), .22), min(255, a + 35))); pl.s = s0; s0.blit(t, (0, 0))
    def reserve(pl, r=2.6, a=235):
        m = pygame.mask.from_surface(pl.s, 40).to_surface(setcolor=(*PAPIER, 255), unsetcolor=(0, 0, 0, 0)); o = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA)
        for i in range(24): o.blit(m, (r * K * math.cos(i * math.tau / 24), r * K * math.sin(i * math.tau / 24)))
        o.blit(m, (0, 0)); o.set_alpha(a); f = pygame.Surface(pl.s.get_size(), pygame.SRCALPHA); f.blit(o, (0, 0)); f.blit(pl.s, (0, 0)); pl.s = f; return pl
    def arbre(vu, g, s=1.0):
        r = random.Random(g); pl = Planche(64, 60); s *= r.uniform(.9, 1.15); c = r.choice([(120, 148, 74), (222, 140, 50), (206, 92, 48), (226, 168, 62)])
        h = [((11.5 + 2.0 * math.sin(5 * t + g)) * s * math.cos(t) + r.uniform(-.5, .5), (21 + (8.6 + 1.5 * math.sin(5 * t + g)) * math.sin(t)) * s + r.uniform(-.5, .5)) for t in np.linspace(0, math.tau, 21)[:-1]]
        if vu: pl.ovale(6, -.5, 11, 2.4, (90, 90, 120, 60)); tache(pl, h, c, 190); tache(pl, [(a * .5 + 3 * s, b * .5 + 8 * s) for a, b in h], mel(c, (60, 50, 60), .2), 90)
        else: pl.poly(h, (*PAPIER, 255))
        a = 225 if vu else 185; mine(pl, h + h[:1], .85, a, 2); mine(pl, [(-1, 0), (-.4, 9 * s), (.2, 19 * s)], 1.2, a); mine(pl, [(-.2, 12 * s), (-3 * s, 17 * s), (-6 * s, 20 * s)], .7, a, 1); mine(pl, [(.2, 14 * s), (3 * s, 18 * s), (5 * s, 23 * s)], .7, a, 1)
        if not vu: [mine(pl, [((3.5 + i * 2) * s, (14.5 + i * .8) * s), ((6.5 + i * 1.6) * s, (21 - i * .6) * s)], .55, 140, 1) for i in range(4)]
        return pl
    def mont(h, g):
        r = random.Random(g); s = .62 + (h - .28) * 4.0; pl = Planche(170, 110, oy=12); k = lambda *q: [(a * s + r.uniform(-1, 1), b * s + r.uniform(-1, 1)) for a, b in q]
        d, e = k((-38, 0), (-26, 14), (-14, 24), (-3, 41)), k((-3, 41), (7, 30), (18, 24), (28, 10), (40, 0)); pl.poly(courbe(d) + courbe(e), (248, 246, 240)); mine(pl, d, 1.1, 220); mine(pl, [d[-1]] + e[1:], 1.1, 220); mine(pl, k((-3, 40), (-1, 28), (-7, 19), (-2, 9)), .8, 180, 1)
        for i in range(7): x = 2 + i * 4.4; y = 36 - i * 4.9; mine(pl, k((x - 1, y - 2), (x - 5 + i * .5, y - 13 + i * .8)), .6, 150, 1)
        return pl
    dec = [(y, mont(h, i), x) for i, (h, x, y) in enumerate(monts(v, l))]; pris = [(x, y) for y, _, x in dec]
    def libre(x, y): return min(l.loin("riv", x, y, 2), l.loin("riv", x, y - 20, 2)) > 13 and abs(l.loin("zone", x, y)) > 17 and not l.gens(x, y - 8, 1.2) and abs(l.loin("vue", x, y)) > 18 and abs(l.loin("brume", x, y)) > 32 and abs(l.loin("sol", x, y)) > 13 and all(math.hypot((x - a) / 1.7, y - b) > 44 for a, b in pris) and not (x < 740 and y < 104)
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) in (1, 14) and libre(x, y), 98, 33)): dec.append((y, arbre(l("brume", x, y) == 2, i), x))
    for i, (x, y) in enumerate(semer(v, lambda x, y: l("brume", x, y) and l("sol", x, y) == 13 and abs(l.loin("sol", x, y)) > 6 and abs(l.loin("brume", x, y)) > 14, 19, 4, 20)): dec.append((y, reserve(arbre(False, i + 500, .82), .2), x))
    for y, pl, x in sorted(dec, key=lambda q: q[0]): pl.poser(im, x, y)
    def personne(pl, x, h, role, c=ROUGE):
        k = lambda *q: [(x + a * h, b * h) for a, b in q]; pe = (170, 104, 66)
        tache(pl, k((-.10, .80), (.10, .81), (.16, .54), (.20, .24), (-.20, .24), (-.15, .54)), c, 225); tache(pl, k((-.10, .74), (-.02, .74), (-.04, .27), (-.18, .27)), mel(c, (70, 10, 40), .35), 120)
        for q in (k((-.06, .27), (-.12, .13), (-.14, .0), (-.06, -.01)), k((.07, .27), (.13, .14), (.15, .0), (.23, .0))): tache(pl, [(a + d, b) for d in (-.028 * h, .028 * h) for a, b in (q if d < 0 else q[::-1])], pe, 170, .3, 0); mine(pl, q, 1.0, 230, 1)
        if role == "lance": mine(pl, k((.34, -.02), (.28, 1.24)), 1.1, 240); mine(pl, k((.25, 1.16), (.285, 1.36), (.325, 1.16)), 1.0, 240, 1); b = k((.08, .74), (.20, .60), (.32, .66))
        elif role == "hotte": q = k((-.15, .48), (-.38, .52), (-.42, .88), (-.13, .84)); tache(pl, q, (216, 168, 88), 210); mine(pl, q + q[:1], .9, 230, 1); mine(pl, k((-.40, .70), (-.14, .66)), .6, 190, 1); b = k((.06, .74), (.15, .57), (.23, .52))
        else: b = k((.06, .74), (.17, .58), (.29, .62))
        mine(pl, k((-.09, .81), (-.14, .56), (-.20, .25)), 1.0, 235); mine(pl, k((.10, .81), (.15, .54), (.20, .25)), 1.0, 235); mine(pl, k((-.20, .25), (.0, .22), (.20, .25)), .9, 230, 1); mine(pl, k((-.14, .52), (.15, .51)), .8, 220, 1); mine(pl, b, 1.3, 240)
        t = [(x + (.03 + .125 * math.cos(a)) * h, (.95 + .145 * math.sin(a)) * h) for a in np.linspace(0, math.tau, 11)[:-1]]; tache(pl, t, pe, 215, .2, 0); mine(pl, t + t[:1], .8, 225, 1); tache(pl, k((-.11, .88), (-.12, 1.04), (.02, 1.12), (.15, 1.06), (.04, 1.01), (-.03, .90)), (52, 40, 44), 235, 0, 0); pl.rond(x + .095 * h, .96 * h, .6, (*MINE, 240))
    ROLES = ["lance", "hotte", "marche", "lance", "hotte"]
    for nom, n, x, y in GROUPES:
        m = 2 if n < 40 else 3 if n < 55 else 4; o = Planche(m * 20 + 64, 80, oy=9); o.ovale(8, -.5, m * 10 + 4, 3.6, (70, 66, 100, 80)); o.poser(im, x, y + 8); pl = Planche(m * 20 + 64, 80, oy=9)
        for i in range(m): personne(pl, (i - (m - 1) / 2) * 20, 42 if i % 3 != 1 or m < 3 else 33, ROLES[(m - 1 - i) % 5])
        reserve(pl).poser(im, x, y + 8)
    o = Planche(210, 160, oy=22); o.ovale(8, -5, 80, 13, (70, 66, 100, 64)); o.poser(im, 768, 474); pl = Planche(210, 160, oy=22)
    def maison(x, y, s):
        q = lambda *a: [(x + i * s, y + j * s) for i, j in a]; pl.poly(q((-14, 0), (-14, 12), (14, 12), (14, 0)), (250, 246, 236)); tache(pl, q((3, 0), (3, 12), (14, 12), (14, 0)), (196, 170, 150), 120, 0, 0); pl.poly(q((-20, 10), (-9, 23), (0, 35), (9, 23), (20, 10)), PAPIER); tache(pl, q((-20, 10), (-9, 23), (0, 35), (9, 23), (20, 10), (0, 7)), (226, 172, 84), 215); tache(pl, q((0, 33), (9, 23), (19, 10), (5, 9)), (150, 90, 60), 120, 0, 0)
        for a in ((-20, 10), (20, 10)): mine(pl, q(a, (a[0] * .47, 23), (a[0] * -.06, 38)), 1.1, 240)
        mine(pl, q((-20, 10), (0, 7), (20, 10)), .9, 230); [mine(pl, q((a, 10), (a * .4, 24)), .6, 170, 1) for a in (-12, -6, 1, 7, 13)]; mine(pl, q((-14, 9), (-14, 0), (14, 0), (14, 9)) if False else q((-14, 9), (-14, 0)), 1, 230, 1); mine(pl, q((14, 9), (14, 0)), 1, 230, 1); mine(pl, q((-14, 0), (14, 0)), .8, 200, 1); tache(pl, q((-4, 0), (-4, 6), (0, 8.5), (4, 6), (4, 0)), (62, 48, 50), 235, 0, 0)
    maison(-35, 18, .98); maison(35, 18, .98); maison(0, 24, 1.28); maison(-60, -5, 1.0); maison(60, -5, 1.0); personne(pl, -27, 31, "hotte"); personne(pl, 27, 31, "marche")
    tache(pl, [(-5, -5), (-5, 3), (0, 13), (5, 3), (5, -5)], (236, 124, 44), 230, 0, 0); mine(pl, [(-5, -5), (-6, 3), (0, 13), (6, 3), (5, -5)], .8, 220, 1); mine(pl, [(-9, -7), (9, -4)], 1.4, 240); mine(pl, [(9, -7), (-9, -4)], 1.4, 240); mine(pl, [(2, 66), (8, 76), (0, 84), (8, 94), (2, 104)], .9, 150, 1); reserve(pl).poser(im, 768, 474)
    # les noms : ecrits a la main dans une reserve de papier, le nombre entoure de rouge
    def nommer(nom, n, x, y, gd=False):
        f1, f2 = police("Sans-MediumItalic", 25 if gd else 21), police("Sans-Bold", 22 if gd else 18); w1, w2 = f1.size(nom)[0], f2.size(str(n))[0]; w, h = w1 + w2 + 30, 31 if gd else 26; pl = Planche(w + 16, h + 14, oy=7); r = random.Random(n); a, b = -w / 2, w / 2
        pl.poly(courbe([(a + r.uniform(-1, 1), 3), (a - 2, h * .5), (a + 2, h - 2), (a + w * .3, h + r.uniform(-1, 1.5)), (a + w * .7, h + r.uniform(-1.5, 1)), (b - 1, h - 2), (b + 2, h * .5), (b, 2), (a + w * .6, r.uniform(-1.5, 1)), (a + w * .3, r.uniform(-1, 1.5))], True), (*PAPIER, 244)); mine(pl, [(a + 5, 4.2), (a + 5 + w1 * .5, 3.2), (a + 7 + w1, 4.4)], .9, 190)
        rx, ry, cx, cy = w2 / 2 + 7, h / 2 - 1.5, b - w2 / 2 - 9, h / 2; mine(pl, [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in np.linspace(.5, .5 + math.tau * 1.06, 14)], 1.4, 235, 1, ROUGE); pl.poser(im, x, y + h); texte(im, nom, f1, (36, 34, 42), x + a + 6, y + h / 2 - 1); texte(im, str(n), f2, (186, 28, 26), x + cx, y + h / 2, "mc")
    for nom, n, x, y in GROUPES: nommer(nom, n, x + (nom == "Tadita") * 24 - (nom == "Nera") * 12, y + 14)
    nommer(*VILLAGE[:2], 756, 489, True)
    # la barre : une bande de papier, deux bouts d'adhesif
    w, h = 660, 50; pl = Planche(w + 40, h + 30, oy=12); a, b = -w / 2, w / 2; bas = [(a + i * w / 40, R.uniform(-1.4, 1.2)) for i in range(41)]; pl.poly([(x + 2, y - 2.4) for x, y in bas] + [(b + 2, h - 2), (a + 2, h - 2)], (70, 60, 60, 80)); pl.poly(bas + [(b, h), (a, h)], (248, 240, 220))
    for x0, an in ((a + 4, 38), (b - 4, -38)): ca, sa = math.cos(math.radians(an)), math.sin(math.radians(an)); pl.poly([(x0 + u * ca - t * sa, h - 5 + u * sa + t * ca) for u, t in ((-19, -6.5), (19, -6.5), (19, 6.5), (-19, 6.5))], (226, 190, 110, 175))
    ar = arbre(True, 7); pl.s.blit(ar.s, (int((a + 26 - 32 + pl.ox) * K), int((pl.h - pl.oy - 9 - 54) * K)))
    personne(pl, a + 218, 33, "marche"); q = a + 362; [tache(pl, [(q + d * 1, 14 + j * 7), (q + d * 7, 19 + j * 7), (q + d * 3, 25 + j * 7)], (226, 160, 50), 220, 0, 0) for j in range(3) for d in (-1, 1)]; mine(pl, [(q, 5), (q + .5, 20), (q, 40)], 1.0, 230); [mine(pl, [(q, 15 + j * 7), (q + d * 6, 22 + j * 7)], .7, 200, 1) for j in range(3) for d in (-1, 1)]
    f = police("Sans-MediumItalic", 23); x0 = 18 + w / 2; pl.poser(im, x0, 12 + h); E = (36, 34, 42); cy = 37; texte(im, "Automne, an 20", f, E, 62, cy); texte(im, "362 gens", f, E, 250, cy); d = 394 + texte(im, "Vivres 2767,", f, E, 394, cy); e = texte(im, "-64 par semaine", f, (186, 28, 26), d + 7, cy)
    pl = Planche(200, 20, 10, 10); mine(pl, [(0, 0), (e * .5, -1.4), (e, .6)], 1.3, 230, 1, ROUGE); pl.poser(im, d + 7, cy + 13)
    return im, v.ms

if __name__ == "__main__":
    SORTIE.mkdir(exist_ok=True); noms = sys.argv[1:] or ["bd", "broderie", "mosaique", "carnet"]
    for n in noms:
        t = time.time(); im, ms = globals()[n](); pygame.image.save(im, str(SORTIE / f"{n}.png")); print(n, ms, "ms (carte graphique, 3072x1728) ; en tout", round(time.time() - t, 1), "s")
